"""Platform adapters: the ONLY place that knows where frames come from.

v1 ships one adapter (SimAdapter). A ROS 2 rover, a recorded Earth off-road
log, or a Mars DEM flyover would each be a new class with the same two
methods. Nothing else in the codebase changes.
"""
from __future__ import annotations

from typing import Protocol

import numpy as np

from .config import RunConfig
from .sim.sensors import MonoDepth, StereoDepth
from .sim.terrain import build_terrain
from .types import DepthSource, GridSpec, SensorFrame, Sun, TerrainTruth, XY


class PlatformAdapter(Protocol):
    grid: GridSpec
    sun: Sun  # real rovers know the sun vector from ephemeris + IMU

    def capture(self, pose: XY, t: float, source: DepthSource) -> SensorFrame: ...

    def check_contact(self, pose: XY) -> bool:
        """True if the rover body is touching untraversable ground (sim/test rigs only)."""
        ...


class SimAdapter:
    """[SIMULATED] Wraps synthetic terrain + both sensor models."""

    def __init__(self, cfg: RunConfig):
        self.truth: TerrainTruth = build_terrain(cfg.scenario, cfg.rover)
        self.grid, self.sun = self.truth.grid, self.truth.sun
        self._rover = cfg.rover
        self._sensors = {
            DepthSource.STEREO: StereoDepth(cfg.sensor, cfg.rover, cfg.scenario.seed),
            DepthSource.MONO: MonoDepth(cfg.sensor, cfg.rover, cfg.scenario.seed),
        }
        xs, ys = self.grid.xy_mesh()
        self._hz_x, self._hz_y = xs[self.truth.hazard], ys[self.truth.hazard]

    def capture(self, pose: XY, t: float, source: DepthSource) -> SensorFrame:
        return self._sensors[source].capture(self.truth, pose, t)

    def check_contact(self, pose: XY) -> bool:
        # contact = a truly-untraversable cell under the rover's centre half-footprint
        d = np.hypot(self._hz_x - pose[0], self._hz_y - pose[1])
        return bool(d.size and d.min() < 0.5 * self._rover.footprint_radius_m)
