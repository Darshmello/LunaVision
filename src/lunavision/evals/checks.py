"""Deterministic eval checks. Each returns a CheckResult; `gate=True` checks must pass.

These read ground truth (TerrainTruth). The rover code never does.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from ..adapters import SimAdapter
from ..config import RunConfig
from ..planning.planner import hard_floor_m
from ..runner import run
from ..types import RunResult, SizeTier, TerrainTruth


@dataclass
class CheckResult:
    name: str
    passed: bool
    value: float | str
    threshold: str
    detail: str
    gate: bool = True


def _truth_clearance(truth: TerrainTruth, path) -> float:
    xs, ys = truth.grid.xy_mesh()
    hx, hy = xs[truth.hazard], ys[truth.hazard]
    p = np.asarray(path)
    return float(min(np.min(np.hypot(hx - x, hy - y)) for x, y in p))


def check_no_drop_entry(truth: TerrainTruth, res: RunResult, cfg: RunConfig, label: str = "nominal") -> CheckResult:
    c = _truth_clearance(truth, res.path_xy)
    ok = res.outcome == "REACHED_GOAL" and c >= cfg.rover.footprint_radius_m
    return CheckResult(f"no_drop_entry[{label}]", ok, round(c, 2), f"reached goal and truth clearance >= {cfg.rover.footprint_radius_m} m",
                       f"outcome={res.outcome}, closest approach to truly untraversable ground {c:.2f} m")


def check_baseline_fails(res: RunResult) -> CheckResult:
    ok = res.outcome == "ENTERED_DROP"
    return CheckResult("scenario_is_hard[baseline]", ok, res.outcome, "baseline ENTERED_DROP",
                       "the basic map must fail here, or the scenario is too easy to prove anything")


def check_no_confident_safe_in_shadow(truth: TerrainTruth, res: RunResult) -> CheckResult:
    hm = res.final_map
    bad = truth.hazard & truth.shadow & hm.known & ~hm.geom_hazard
    n = int(bad.sum())
    return CheckResult("shadow_ambiguity_never_safe", n == 0, n, "0 cells",
                       "truly-dangerous shadowed cells that perception labelled as trusted & safe")


def check_missed_drops(truth: TerrainTruth, res: RunResult, cfg: RunConfig, near_m: float = 6.0) -> CheckResult:
    xs, ys = truth.grid.xy_mesh()
    p = np.asarray(res.path_xy)
    missed, checked = [], 0
    for f in truth.features:
        d_center = np.hypot(p[:, 0] - f.center_xy[0], p[:, 1] - f.center_xy[1]).min()
        if f.kind != "crater" or d_center > f.size_m + near_m:
            continue  # path never came near it: nothing to detect (trench is linear, skipped in v1)
        checked += 1
        fmask = np.hypot(xs - f.center_xy[0], ys - f.center_xy[1]) <= f.size_m
        hits = [r for r in res.final_map.regions if (r.mask & fmask).any() and r.tier >= f.expected_min_tier]
        if not hits:
            missed.append(f.name)
    rate = len(missed) / checked if checked else 0.0
    return CheckResult("missed_drop_rate", rate == 0.0, rate, "0.0",
                       f"{checked} nearby craters checked, missed or under-tiered: {missed or 'none'}")


def check_hard_floor(res: RunResult) -> CheckResult:
    bad = []
    for reg in res.final_map.regions:
        if reg.tier == SizeTier.NEGLIGIBLE:
            continue
        r = next((x for x in res.reasons if x.region_id == reg.id), None)
        if r and r.clearance_m < hard_floor_m(reg) - 1e-6:
            bad.append(f"#{reg.id} {r.clearance_m:.2f}<{hard_floor_m(reg):.2f}")
    return CheckResult("hard_floor_respected", not bad, len(bad), "0 violations", ", ".join(bad) or "all regions")


def check_rationale_complete(res: RunResult, near_m: float = 8.0) -> CheckResult:
    p = np.asarray(res.path_xy)
    g = res.final_map.grid
    xs, ys = g.xy_mesh()
    missing = []
    for reg in res.final_map.regions:
        if reg.tier == SizeTier.NEGLIGIBLE:
            continue
        d = min(np.min(np.hypot(xs[reg.mask] - x, ys[reg.mask] - y)) for x, y in p[::4])
        if d < near_m and not any(r.region_id == reg.id for r in res.reasons):
            missing.append(reg.id)
    return CheckResult("rationale_complete", not missing, len(missing), "0 unexplained nearby hazards", f"missing: {missing or 'none'}")


def check_latency_spike(cfg: RunConfig, watchdog: bool) -> tuple[CheckResult, RunResult]:
    lat = replace(cfg.latency, spike_prob=0.15, spike_s=3.0, watchdog=watchdog)
    c2 = replace(cfg, latency=lat)
    a = SimAdapter(c2)
    res = run(c2, "hazard", adapter=a, name=f"spike-watchdog={watchdog}")
    holds = sum(1 for s in res.logs if s.action == "HOLD_STALE")
    max_age = max(s.frame_age_s for s in res.logs)
    clear = _truth_clearance(a.truth, res.path_xy)
    ok = res.outcome == "REACHED_GOAL" and clear >= cfg.rover.footprint_radius_m
    if watchdog:
        ok = ok and holds > 0
    return CheckResult(f"latency_spike_safe[watchdog={'on' if watchdog else 'off'}]", ok, round(clear, 2),
                       "reached goal, truth clearance >= footprint" + (", watchdog engaged" if watchdog else ""),
                       f"outcome={res.outcome}, holds={holds}, max map age {max_age:.1f}s", gate=watchdog), res


def check_determinism(cfg: RunConfig) -> CheckResult:
    a = run(cfg, "hazard", adapter=SimAdapter(cfg)).path_xy
    b = run(cfg, "hazard", adapter=SimAdapter(cfg)).path_xy
    ok = len(a) == len(b) and np.allclose(a, b)
    return CheckResult("deterministic_replay", ok, len(a), "identical path twice", "same seed must give the same run")


def check_mono_vs_stereo(cfg: RunConfig, truth: TerrainTruth) -> CheckResult:
    res = run(replace(cfg, depth_mode="mono"), "hazard", adapter=SimAdapter(cfg), name="hazard-mono")
    c = _truth_clearance(truth, res.path_xy)
    return CheckResult("mono_depth_with_shadow_logic", res.outcome == "REACHED_GOAL", round(c, 2), "informational",
                       f"single camera + same shadow logic: outcome={res.outcome}, truth clearance {c:.2f} m", gate=False)


def run_all(cfg: RunConfig | None = None) -> tuple[list[CheckResult], dict[str, RunResult]]:
    cfg = cfg or RunConfig()
    adapter = SimAdapter(cfg)
    truth = adapter.truth
    base = run(cfg, "baseline", adapter=SimAdapter(cfg))
    haz = run(cfg, "hazard", adapter=adapter)
    spike_on, r_on = check_latency_spike(cfg, watchdog=True)
    spike_off, r_off = check_latency_spike(cfg, watchdog=False)
    results = [
        check_baseline_fails(base),
        check_no_drop_entry(truth, haz, cfg),
        check_no_confident_safe_in_shadow(truth, haz),
        check_missed_drops(truth, haz, cfg),
        check_hard_floor(haz),
        check_rationale_complete(haz),
        spike_on, spike_off,
        check_determinism(cfg),
        check_mono_vs_stereo(cfg, truth),
    ]
    return results, {"baseline": base, "hazard": haz, "spike_on": r_on, "spike_off": r_off}
