"""Negative-obstacle + shadow-ambiguity estimator.

First principles:
 1. A hole is dangerous because of its WALL SLOPE / DROP, which you can only
    measure where you have trusted depth.
 2. In harsh low-angle light, the near wall of a crater is in black shadow.
    Stereo returns nothing there. A learned mono net returns a confident lie
    ("flat"). So: dark + no trusted depth = BLIND, never "safe".
 3. Shadows still carry information: a shadow of length L cast by a sun at
    elevation e implies relief of at least ~ L * tan(e). (Same trick used to
    estimate lunar topography from orbital images.) [APPROXIMATION: assumes a
    sharp rim and the shadow falling on roughly level ground.]
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from ..config import RoverConfig
from ..types import BoolGrid, GridSpec, HazardMap, SensorFrame, Sun

_SIGMA_TRUSTED_M = 0.12


class WorldModel:
    """Fuses frames over time into one elevation map (inverse-variance weighting)."""

    def __init__(self, grid: GridSpec):
        self.grid = grid
        self.mean = np.full(grid.shape, np.nan)
        self.var = np.full(grid.shape, np.inf)
        self.ever_dark = np.zeros(grid.shape, bool)
        self.ever_in_view = np.zeros(grid.shape, bool)
        self.ever_in_range = np.zeros(grid.shape, bool)
        self.t_capture_s = -np.inf

    def update(self, f: SensorFrame, sensor_range_m: float) -> None:
        xs, ys = self.grid.xy_mesh()
        self.ever_in_range |= np.hypot(xs - f.pose_xy[0], ys - f.pose_xy[1]) <= sensor_range_m
        self.ever_in_view |= f.in_view
        self.ever_dark |= f.dark
        ok = np.isfinite(f.elevation_m)
        v_new = f.sigma_m**2
        first = ok & ~np.isfinite(self.mean)
        self.mean[first], self.var[first] = f.elevation_m[first], v_new[first]
        both = ok & ~first
        w = self.var[both] / (self.var[both] + v_new[both])
        self.mean[both] = self.mean[both] + w * (f.elevation_m[both] - self.mean[both])
        self.var[both] = 1.0 / (1.0 / self.var[both] + 1.0 / v_new[both])
        self.t_capture_s = max(self.t_capture_s, f.t_capture_s)


def _nan_smooth(z: np.ndarray, size: int = 3) -> np.ndarray:
    ok = np.isfinite(z)
    num = ndimage.uniform_filter(np.where(ok, z, 0.0), size)
    den = ndimage.uniform_filter(ok.astype(float), size)
    out = np.where(den > 0.3, num / np.maximum(den, 1e-9), np.nan)
    return np.where(ok, out, np.nan)


def _slope_deg(z: np.ndarray, res: float) -> np.ndarray:
    gy, gx = np.gradient(z, res)  # NaN propagates -> no slope where no data
    return np.rad2deg(np.arctan(np.hypot(gx, gy)))


def shadow_relief_lower_bound(mask: BoolGrid, grid: GridSpec, sun: Sun) -> float:
    """Longest shadow run along the sun direction * tan(sun elevation)."""
    rr, cc = np.nonzero(mask)
    if rr.size == 0:
        return 0.0
    ux, uy = sun.unit_xy()
    proj = (cc * ux + rr * uy) * grid.resolution_m
    perp = np.rint((-cc * uy + rr * ux)).astype(int)  # bucket into sun-parallel lines
    best = 0.0
    for p in np.unique(perp):
        sel = proj[perp == p]
        best = max(best, sel.max() - sel.min() + grid.resolution_m)
    return float(best * np.tan(np.deg2rad(sun.elevation_deg)))


def rover_window(rover: RoverConfig, res: float) -> int:
    """Slope that matters is slope across the rover's wheels, not across one grid cell.
    Smoothing window ~ one footprint radius (odd, at least 3 cells)."""
    return max(3, 2 * int(round(0.5 * rover.footprint_radius_m / res)) + 1)


class NegativeObstacleEstimator:
    """Hazard-aware estimator. `trust_dark_depth=False` is the key design choice."""

    def __init__(self, grid: GridSpec, sun: Sun, rover: RoverConfig, trust_dark_depth: bool = False,
                 sigma_trusted_m: float = _SIGMA_TRUSTED_M * 2.5):
        self.grid, self.sun, self.rover = grid, sun, rover
        self.trust_dark_depth = trust_dark_depth
        self.sigma_trusted_m = sigma_trusted_m

    def estimate(self, wm: WorldModel) -> HazardMap:
        res = self.grid.resolution_m
        has_depth = np.isfinite(wm.mean) & (np.sqrt(wm.var) < self.sigma_trusted_m)
        dark = wm.ever_dark
        known = has_depth & (~dark | self.trust_dark_depth)
        shadow_blind = dark & ~known
        z = _nan_smooth(np.where(known, wm.mean, np.nan), rover_window(self.rover, res))
        geom_hazard = known & (_slope_deg(z, res) > self.rover.max_slope_deg)
        geom_hazard = ndimage.binary_opening(geom_hazard, np.ones((2, 2)))  # drop 1-cell noise
        occluded = wm.ever_in_range & ~wm.ever_in_view
        blind_edge = known & ndimage.binary_dilation(shadow_blind, iterations=1)
        return HazardMap(self.grid, z, known, shadow_blind, occluded, blind_edge,
                         geom_hazard, regions=[], t_capture_s=wm.t_capture_s)


class BaselineEstimator:
    """The 'basic map': mono depth only, slope threshold, no notion of shadow."""

    def __init__(self, grid: GridSpec, rover: RoverConfig):
        self.grid, self.rover = grid, rover

    def estimate(self, wm: WorldModel) -> HazardMap:
        known = np.isfinite(wm.mean)
        z = _nan_smooth(wm.mean, rover_window(self.rover, self.grid.resolution_m))
        geom = known & (_slope_deg(z, self.grid.resolution_m) > self.rover.max_slope_deg)
        empty = np.zeros(self.grid.shape, bool)
        return HazardMap(self.grid, z, known, empty, empty, empty, geom, [], wm.t_capture_s)
