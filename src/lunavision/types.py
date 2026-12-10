"""Typed data contracts shared by every module.

Rule of thumb: modules talk to each other ONLY through these types.
That is what lets you later swap the synthetic sim for a real rover,
a Mars DEM, or an Earth off-road dataset without touching the planner.

Coordinates: x (metres) -> grid column, y (metres) -> grid row.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum

import numpy as np
from numpy.typing import NDArray

FloatGrid = NDArray[np.float64]
BoolGrid = NDArray[np.bool_]
XY = tuple[float, float]
Cell = tuple[int, int]  # (row, col)


@dataclass(frozen=True)
class GridSpec:
    rows: int
    cols: int
    resolution_m: float

    @property
    def shape(self) -> tuple[int, int]:
        return (self.rows, self.cols)

    def to_cell(self, xy: XY) -> Cell:
        r = int(round(xy[1] / self.resolution_m))
        c = int(round(xy[0] / self.resolution_m))
        return (min(max(r, 0), self.rows - 1), min(max(c, 0), self.cols - 1))

    def to_xy(self, cell: Cell) -> XY:
        return (cell[1] * self.resolution_m, cell[0] * self.resolution_m)

    def xy_mesh(self) -> tuple[FloatGrid, FloatGrid]:
        ys, xs = np.mgrid[0 : self.rows, 0 : self.cols].astype(float)
        return xs * self.resolution_m, ys * self.resolution_m


@dataclass(frozen=True)
class Sun:
    elevation_deg: float
    azimuth_deg: float  # direction TOWARD the sun, CCW from +x. 180 = sun in the west.

    def unit_xy(self) -> tuple[float, float]:
        a = np.deg2rad(self.azimuth_deg)
        return (float(np.cos(a)), float(np.sin(a)))


@dataclass(frozen=True)
class FeatureTruth:
    """Ground-truth label for one terrain feature. [SYNTHETIC] Only evals may read this."""
    name: str
    kind: str  # "crater" | "trench"
    center_xy: XY
    size_m: float  # crater radius, or trench half-width
    depth_m: float
    expected_min_tier: "SizeTier"


@dataclass
class TerrainTruth:
    """[SYNTHETIC] The 'real world'. The rover never sees this directly."""
    grid: GridSpec
    height_m: FloatGrid
    shadow: BoolGrid  # cast shadow from the sun (ray-marched)
    hazard: BoolGrid  # truly untraversable cells (slope > rover limit)
    sun: Sun
    features: list[FeatureTruth]


class DepthSource(str, Enum):
    STEREO = "stereo"  # geometric depth; fails where there is no light/texture
    MONO = "mono"      # learned single-camera estimate; always outputs *something*


@dataclass
class SensorFrame:
    """One perception snapshot, already projected onto the elevation grid.

    [SIMPLIFICATION] v1 skips image -> point cloud -> grid projection; the sensor
    model writes elevation samples straight onto the grid.
    """
    t_capture_s: float
    pose_xy: XY
    source: DepthSource
    elevation_m: FloatGrid  # NaN where this sensor produced no depth
    sigma_m: FloatGrid      # 1-sigma elevation uncertainty (inf where invalid)
    in_view: BoolGrid       # in range AND line-of-sight (camera got pixels here)
    dark: BoolGrid          # in view but in shadow (camera sees near-black pixels)
    is_synthetic: bool = True


class SizeTier(IntEnum):
    NEGLIGIBLE = 0  # drive over it
    CAUTION = 1     # avoid the cells, tight clearance is fine
    DETOUR = 2      # real drop: keep a comfortable margin
    NO_GO = 3       # big/deep/blind: wide arc, never skim the edge


@dataclass(frozen=True)
class ClearanceBudget:
    """Why the required clearance is what it is. Sums to required_m."""
    footprint_m: float
    tier_m: float
    shadow_m: float
    latency_m: float

    @property
    def required_m(self) -> float:
        return self.footprint_m + self.tier_m + self.shadow_m + self.latency_m


@dataclass
class HazardRegion:
    id: int
    tier: SizeTier
    mask: BoolGrid
    centroid_xy: XY
    extent_m: float
    est_depth_m: float
    depth_basis: str            # "stereo relief" | "shadow-length lower bound"
    ambiguity_frac: float       # fraction of the region that is blind shadow
    clearance: ClearanceBudget


@dataclass
class HazardMap:
    """The perception output the planner consumes."""
    grid: GridSpec
    elevation_m: FloatGrid
    known: BoolGrid          # has trusted depth
    shadow_blind: BoolGrid   # seen, but dark -> no trustworthy depth
    occluded: BoolGrid       # in range but never in line of sight
    blind_edge: BoolGrid     # known ground touching a blind shadow (where drops hide)
    geom_hazard: BoolGrid    # slope over rover limit, from trusted depth
    regions: list[HazardRegion]
    t_capture_s: float


@dataclass
class DetourReason:
    region_id: int
    tier: SizeTier
    text: str
    clearance_m: float
    required_m: float
    first_seen_xy: XY | None
    first_seen_t: float | None


@dataclass
class StepLog:
    t_s: float
    pose_xy: XY
    frame_age_s: float
    action: str  # DRIVE | HOLD_STALE | HALT_NO_PATH
    latency_s: float


@dataclass
class RunResult:
    name: str
    path_xy: list[XY]
    logs: list[StepLog]
    outcome: str  # REACHED_GOAL | ENTERED_DROP | HALTED | MAX_TICKS
    final_map: HazardMap | None
    reasons: list[DetourReason] = field(default_factory=list)
    first_seen: dict[int, tuple[XY, float]] = field(default_factory=dict)
