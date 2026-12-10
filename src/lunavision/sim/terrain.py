"""[SYNTHETIC] Procedural lunar-ish terrain + physically simple sun shadows.

Not a real DEM. Later you can swap `build_terrain` for a loader of real
LOLA (Moon) / HiRISE (Mars) / lidar (Earth) elevation tiles: everything
downstream only needs a TerrainTruth.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from ..config import RoverConfig, ScenarioConfig
from ..types import FeatureTruth, GridSpec, SizeTier, Sun, TerrainTruth


def _crater(xs, ys, cx, cy, r, depth, rim_frac=0.12, p=4.0):
    d = np.hypot(xs - cx, ys - cy) / r
    bowl = np.where(d < 1.0, -depth * (1.0 - d**p), 0.0)  # flat-ish floor, steep walls
    rim = rim_frac * depth * np.exp(-(((d - 1.0) / 0.35) ** 2))
    return bowl + rim


def _trench(xs, ys, p0, p1, half_w, depth):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    v = p1 - p0
    t = np.clip(((xs - p0[0]) * v[0] + (ys - p0[1]) * v[1]) / (v @ v), 0.0, 1.0)
    d = np.hypot(xs - (p0[0] + t * v[0]), ys - (p0[1] + t * v[1])) / half_w
    return np.where(d < 1.0, -depth * (1.0 - d**4), 0.0)


def cast_shadows(height: np.ndarray, res: float, sun: Sun) -> np.ndarray:
    """Ray-march toward the sun. A cell is shadowed if any terrain along the
    sun ray rises above the line from that cell to the sun."""
    ux, uy = sun.unit_xy()
    tan_e = np.tan(np.deg2rad(sun.elevation_deg))
    rows, cols = height.shape
    shadow = np.zeros_like(height, dtype=bool)
    max_steps = int(np.ceil((height.max() - height.min()) / (tan_e * res))) + 2
    for k in range(1, max_steps + 1):
        dc, dr = int(round(ux * k)), int(round(uy * k))
        shifted = np.full_like(height, -np.inf)
        rs = slice(max(0, -dr), rows - max(0, dr))
        rd = slice(max(0, dr), rows - max(0, -dr))
        cs = slice(max(0, -dc), cols - max(0, dc))
        cd = slice(max(0, dc), cols - max(0, -dc))
        shifted[rs, cs] = height[rd, cd]  # terrain k steps toward the sun
        shadow |= shifted > height + k * res * tan_e
    return shadow


def slope_deg(height: np.ndarray, res: float) -> np.ndarray:
    gy, gx = np.gradient(height, res)
    return np.rad2deg(np.arctan(np.hypot(gx, gy)))


def build_terrain(sc: ScenarioConfig, rover: RoverConfig) -> TerrainTruth:
    grid = GridSpec(int(sc.height_m / sc.resolution_m) + 1, int(sc.width_m / sc.resolution_m) + 1, sc.resolution_m)
    xs, ys = grid.xy_mesh()
    rng = np.random.default_rng(sc.seed)

    # gentle rolling regolith: blurred noise at two scales + slight tilt
    h = 0.6 * ndimage.gaussian_filter(rng.standard_normal(grid.shape), 12) * 12
    h += 0.08 * ndimage.gaussian_filter(rng.standard_normal(grid.shape), 2) * 2
    h += 0.01 * xs

    features = [
        FeatureTruth("big_shadowed_crater", "crater", (33.0, 21.0), 8.0, 3.5, SizeTier.NO_GO),
        FeatureTruth("medium_crater", "crater", (21.0, 34.0), 3.0, 1.2, SizeTier.DETOUR),
        FeatureTruth("trench", "trench", (47.0, 8.0), 1.2, 1.0, SizeTier.DETOUR),
        FeatureTruth("small_pit", "crater", (52.0, 28.0), 1.0, 0.35, SizeTier.CAUTION),
    ]
    for f in features:
        if f.kind == "crater":
            h += _crater(xs, ys, *f.center_xy, f.size_m, f.depth_m)
    h += _trench(xs, ys, (44.0, 2.0), (50.0, 14.0), 1.2, 1.0)

    shadow = cast_shadows(h, grid.resolution_m, sc.sun)
    hazard = slope_deg(h, grid.resolution_m) > rover.max_slope_deg
    return TerrainTruth(grid, h, shadow, hazard, sc.sun, features)
