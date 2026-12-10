"""[SIMULATED] Sensor models. These are deliberately simple error models,
NOT physics-accurate camera simulation and NOT a real neural network.

Two honest, separate depth sources:
  * StereoDepth  - geometric. Accurate up close, error ~ range^2, and it
                   returns NOTHING in shadow (no light -> no texture to match).
  * MonoDepth    - stand-in for a learned single-camera depth net. Always
                   returns a value, but blurs small drops, flattens relief, and
                   in shadow it guesses "flat" (copies nearest lit ground).
                   That failure is the whole problem this project attacks.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage

from ..config import RoverConfig, SensorConfig
from ..types import DepthSource, SensorFrame, TerrainTruth, XY


def visibility(truth: TerrainTruth, pose: XY, rover: RoverConfig, n_samples: int = 40) -> tuple[np.ndarray, np.ndarray]:
    """Line-of-sight from a camera mounted camera_height_m above the ground.
    Returns (in_view mask, range grid). Cells hidden behind a rim are NOT in view:
    this is the main reason you cannot see into a hole until you are at its edge."""
    g = truth.grid
    xs, ys = g.xy_mesh()
    rng = np.hypot(xs - pose[0], ys - pose[1])
    cand = rng <= rover.sensor_range_m
    r0, c0 = g.to_cell(pose)
    cam_z = truth.height_m[r0, c0] + rover.camera_height_m
    tr, tc = np.nonzero(cand)
    tz = truth.height_m[tr, tc]
    f = np.linspace(0.05, 0.97, n_samples)[:, None]  # fractions along the ray
    sr = np.clip(np.rint(r0 + f * (tr - r0)).astype(int), 0, g.rows - 1)
    sc = np.clip(np.rint(c0 + f * (tc - c0)).astype(int), 0, g.cols - 1)
    ray_z = cam_z + f * (tz - cam_z)
    visible = np.all(truth.height_m[sr, sc] <= ray_z + 0.02, axis=0)
    in_view = np.zeros(g.shape, dtype=bool)
    in_view[tr[visible], tc[visible]] = True
    return in_view, rng


class StereoDepth:
    source = DepthSource.STEREO

    def __init__(self, cfg: SensorConfig, rover: RoverConfig, seed: int):
        self.cfg, self.rover = cfg, rover
        self.rng = np.random.default_rng(seed)

    def capture(self, truth: TerrainTruth, pose: XY, t: float) -> SensorFrame:
        in_view, rng = visibility(truth, pose, self.rover)
        dark = in_view & truth.shadow
        valid = in_view & ~truth.shadow
        sigma = np.where(valid, self.cfg.stereo_sigma_k * rng**2 + 0.01, np.inf)
        noise = self.rng.standard_normal(truth.grid.shape) * np.where(valid, sigma, 0.0)
        elev = np.where(valid, truth.height_m + noise, np.nan)
        return SensorFrame(t, pose, self.source, elev, sigma, in_view, dark)


class MonoDepth:
    source = DepthSource.MONO

    def __init__(self, cfg: SensorConfig, rover: RoverConfig, seed: int):
        self.cfg, self.rover = cfg, rover
        self.rng = np.random.default_rng(seed + 1)

    def capture(self, truth: TerrainTruth, pose: XY, t: float) -> SensorFrame:
        in_view, _ = visibility(truth, pose, self.rover)
        dark = in_view & truth.shadow
        smooth = ndimage.gaussian_filter(truth.height_m, self.cfg.mono_blur_cells)
        base = ndimage.gaussian_filter(truth.height_m, 20)
        est = base + self.cfg.mono_scale_error * (smooth - base)
        # in shadow the "network" hallucinates flat ground: copy nearest lit estimate
        _, (ir, ic) = ndimage.distance_transform_edt(truth.shadow, return_indices=True)
        est = np.where(truth.shadow, est[ir, ic], est)
        est = est + self.rng.standard_normal(est.shape) * self.cfg.mono_sigma_m * 0.3
        elev = np.where(in_view, est, np.nan)
        sigma = np.where(in_view, self.cfg.mono_sigma_m, np.inf)
        return SensorFrame(t, pose, self.source, elev, sigma, in_view, dark)
