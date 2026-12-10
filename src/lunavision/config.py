"""Every tunable number in one place. All values are [PLACEHOLDER] engineering
guesses for a small (~1 m radius) rover, not specs of any real vehicle."""
from __future__ import annotations

from dataclasses import dataclass, field

from .types import Sun


@dataclass(frozen=True)
class RoverConfig:
    footprint_radius_m: float = 1.0
    max_slope_deg: float = 20.0
    max_step_m: float = 0.3
    speed_mps: float = 0.5
    camera_height_m: float = 1.5
    sensor_range_m: float = 16.0


@dataclass(frozen=True)
class SensorConfig:
    # [APPROXIMATION] stereo error grows with range^2 (z^2 / (focal * baseline)).
    stereo_sigma_k: float = 0.0004  # sigma = k * r^2  -> ~0.10 m at 16 m
    mono_sigma_m: float = 0.15
    mono_scale_error: float = 0.7    # learned depth flattens relief by 30% [PLACEHOLDER]
    mono_blur_cells: float = 2.0     # learned depth is smooth: small drops get blurred away


@dataclass(frozen=True)
class LatencyConfig:
    """[SIMULATED] inference latency. Nothing sleeps; we move a simulated clock."""
    base_s: float = 0.2
    jitter_s: float = 0.05
    spike_prob: float = 0.0
    spike_s: float = 3.0
    expected_p95_s: float = 0.3    # what the planner budgets for
    max_frame_age_s: float = 1.5   # watchdog: older map than this -> stop and wait
    watchdog: bool = True


@dataclass(frozen=True)
class PlannerConfig:
    # extra clearance (beyond footprint) per tier. Case-aware, not one fixed margin.
    tier_margin_m: tuple[float, float, float, float] = (0.0, 0.3, 1.0, 2.0)
    shadow_margin_m: float = 1.5     # scaled by how much of the region is blind (shadow or occluded)
    soft_cost: tuple[float, float, float, float] = (0.0, 4.0, 12.0, 30.0)
    shadow_cell_cost: float = 8.0
    occluded_cell_cost: float = 1.5
    # tier thresholds
    no_go_depth_m: float = 1.5
    no_go_blind_extent_m: float = 6.0
    detour_ambiguity: float = 0.3


@dataclass(frozen=True)
class ScenarioConfig:
    name: str = "shadowed_crater_v1"
    seed: int = 7
    width_m: float = 70.0
    height_m: float = 44.0
    resolution_m: float = 0.5
    sun: Sun = field(default_factory=lambda: Sun(elevation_deg=8.0, azimuth_deg=180.0))
    start_xy: tuple[float, float] = (4.0, 22.0)
    goal_xy: tuple[float, float] = (66.0, 22.0)
    dt_s: float = 0.5
    max_ticks: int = 600


@dataclass(frozen=True)
class RunConfig:
    scenario: ScenarioConfig = field(default_factory=ScenarioConfig)
    rover: RoverConfig = field(default_factory=RoverConfig)
    sensor: SensorConfig = field(default_factory=SensorConfig)
    latency: LatencyConfig = field(default_factory=LatencyConfig)
    planner: PlannerConfig = field(default_factory=PlannerConfig)
    depth_mode: str = "stereo"  # "stereo" | "mono"
