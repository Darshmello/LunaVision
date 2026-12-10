"""The closed loop:  sense -> (simulated latency) -> fuse -> estimate -> tier -> plan -> drive."""
from __future__ import annotations

import numpy as np

from .adapters import PlatformAdapter, SimAdapter
from .config import RunConfig
from .perception.latency import SimulatedLatency
from .perception.negative_obstacle import BaselineEstimator, NegativeObstacleEstimator, WorldModel
from .planning.planner import explain, plan
from .planning.tiers import build_regions
from .types import DepthSource, HazardMap, RunResult, SizeTier, StepLog, XY


class _StableIds:
    """Region labels change every frame; keep a stable id by mask overlap with earlier regions."""

    def __init__(self) -> None:
        self.masks: dict[int, np.ndarray] = {}

    def assign(self, hm: HazardMap) -> None:
        for reg in hm.regions:
            overlaps = {i: int((m & reg.mask).sum()) for i, m in self.masks.items()}
            best = max(overlaps.items(), key=lambda kv: kv[1], default=(None, 0))
            reg.id = best[0] if best[1] > 0 else len(self.masks) + 1
            self.masks[reg.id] = self.masks.get(reg.id, np.zeros_like(reg.mask)) | reg.mask


def _advance(path: list[XY], pose: XY, dist: float) -> XY:
    p = np.asarray(path)
    i = int(np.argmin(np.hypot(p[:, 0] - pose[0], p[:, 1] - pose[1])))
    cur = np.asarray(pose, float)
    for j in range(i + 1, len(p)):
        seg = p[j] - cur
        L = float(np.hypot(*seg))
        if L >= dist:
            cur = cur + seg / max(L, 1e-9) * dist
            return (float(cur[0]), float(cur[1]))
        dist -= L
        cur = p[j].astype(float)
    return (float(cur[0]), float(cur[1]))


def run(cfg: RunConfig, mode: str = "hazard", adapter: PlatformAdapter | None = None, name: str | None = None) -> RunResult:
    """mode: "hazard" (this project) or "baseline" (basic mono slope map)."""
    sc, rover = cfg.scenario, cfg.rover
    adapter = adapter or SimAdapter(cfg)
    grid = adapter.grid
    source = DepthSource.MONO if (mode == "baseline" or cfg.depth_mode == "mono") else DepthSource.STEREO
    estimator = (BaselineEstimator(grid, rover) if mode == "baseline"
                 else NegativeObstacleEstimator(grid, adapter.sun, rover))
    wm, latency, ids = WorldModel(grid), SimulatedLatency(cfg.latency, sc.seed), _StableIds()
    pose: XY = sc.start_xy
    path_xy, logs = [pose], []
    current_plan: list[XY] | None = None
    hm: HazardMap | None = None
    first_seen: dict[int, tuple[XY, float]] = {}
    outcome, last_lat = "MAX_TICKS", 0.0

    for tick in range(sc.max_ticks):
        t = tick * sc.dt_s
        latency.submit(adapter.capture(pose, t, source))
        ready = latency.pop_ready(t + sc.dt_s * 0.999)  # finished within this tick
        if ready:
            for frame, last_lat in ready:
                wm.update(frame, rover.sensor_range_m)
            hm = estimator.estimate(wm)
            if mode != "baseline":
                hm = build_regions(hm, adapter.sun, rover, cfg.planner, cfg.latency)
                ids.assign(hm)
                for reg in hm.regions:
                    if reg.tier > SizeTier.NEGLIGIBLE and reg.id not in first_seen:
                        first_seen[reg.id] = (pose, t)
            current_plan = plan(hm, pose, sc.goal_xy, cfg.planner, rover, baseline=(mode == "baseline"))

        age = t - wm.t_capture_s if np.isfinite(wm.t_capture_s) else t  # no map yet = as old as the run
        if cfg.latency.watchdog and mode != "baseline" and age > cfg.latency.max_frame_age_s:
            action = "HOLD_STALE"  # map too old to trust: stop and wait for perception
        elif current_plan is None:
            action = "HALT_NO_PATH"
        else:
            action = "DRIVE"
            pose = _advance(current_plan, pose, rover.speed_mps * sc.dt_s)
            path_xy.append(pose)
        logs.append(StepLog(t, pose, float(age), action, last_lat))

        if adapter.check_contact(pose):
            outcome = "ENTERED_DROP"
            break
        if action == "HALT_NO_PATH" and ready:
            outcome = "HALTED"
            break
        if np.hypot(pose[0] - sc.goal_xy[0], pose[1] - sc.goal_xy[1]) < 1.0:
            outcome = "REACHED_GOAL"
            break

    reasons = explain(hm, path_xy, sc.start_xy, sc.goal_xy, first_seen) if (hm and mode != "baseline") else []
    return RunResult(name or f"{mode}-{cfg.depth_mode}", path_xy, logs, outcome, hm, reasons, first_seen)
