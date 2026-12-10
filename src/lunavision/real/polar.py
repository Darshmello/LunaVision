"""Adapter for the NASA POLAR Stereo Dataset (real lab images, real LIDAR truth).

Dataset: Wong et al., "Polar Optical Lunar Analog Reconstruction (POLAR) Stereo
Dataset", NASA Ames Research Center, 2017. https://ti.arc.nasa.gov/dataset/IRG_PolarDB/
It is a 4 m x 4 m regolith-simulant sandbox lit by a lamp at 8 deg elevation:
a lab analog of the lunar poles, NOT the Moon.

What is real here: the stereo images, the calibration, the LIDAR ground truth,
and OpenCV's stereo matcher. What is ours: how we grid it and what we call "dark".

Rule kept from v1: perception never reads the ground truth. The world frame
(ground plane) is fitted from the rover's OWN stereo points.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from ..types import GridSpec

STEREO_SIGMA_DISP_PX = 0.5  # [ASSUMPTION] typical sub-pixel matching error


@dataclass
class StereoCalib:
    K1: np.ndarray
    D1: np.ndarray
    K2: np.ndarray
    D2: np.ndarray
    R: np.ndarray
    T: np.ndarray
    size: tuple[int, int]  # (w, h)
    R_cl: np.ndarray  # camera->LIDAR as given; p_cam = R_cl^T (p_lidar - t_cl)
    t_cl: np.ndarray

    @staticmethod
    def load(path: Path) -> "StereoCalib":
        c = {}
        for line in Path(path).read_text().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                c[k.strip()] = np.array(v.split(), float)
        w, h = c["IMAGE_WIDTH_HEIGHT"].astype(int)
        return StereoCalib(c["CAMERA_MATRIX_LEFT"].reshape(3, 3), c["DISTORTION_COEFFICIENTS_LEFT"],
                           c["CAMERA_MATRIX_RIGHT"].reshape(3, 3), c["DISTORTION_COEFFICIENTS_RIGHT"],
                           c["ROTATION_MATRIX"].reshape(3, 3), c["TRANSLATION_VECTOR"], (int(w), int(h)),
                           c["CAM_LIDAR_ROTATION"].reshape(3, 3), c["CAM_LIDAR_TRANSLATION"])

    def cam_to_lidar(self, p_cam: np.ndarray) -> np.ndarray:
        return p_cam @ self.R_cl.T + self.t_cl

    def lidar_to_cam(self, p: np.ndarray) -> np.ndarray:
        return (p - self.t_cl) @ self.R_cl


def load_pair(folder: Path, exposure_ms: int) -> tuple[np.ndarray, np.ndarray]:
    """POLAR images are 12-bit values in 16-bit PNGs. Returns float arrays (L, R)."""
    tag = f"_{exposure_ms:04d}.png"
    L = next(Path(folder).glob(f"CamL_*{tag}"))
    R = next(Path(folder).glob(f"CamR_*{tag}"))
    return (cv2.imread(str(L), cv2.IMREAD_UNCHANGED).astype(np.float32),
            cv2.imread(str(R), cv2.IMREAD_UNCHANGED).astype(np.float32))


@dataclass
class StereoResult:
    points_lidar: np.ndarray   # (N,3) metres, LIDAR frame
    depth_m: np.ndarray        # (N,) camera depth of each point
    left_rect: np.ndarray      # rectified left image (12-bit linear, downscaled)
    valid: np.ndarray          # (h,w) disparity valid
    R1: np.ndarray
    P1: np.ndarray             # rectified projection (downscaled pixels)
    scale: float


def run_stereo(cal: StereoCalib, L: np.ndarray, R: np.ndarray, scale: float = 0.5) -> StereoResult:
    """Standard OpenCV pipeline: rectify -> SGBM disparity -> 3D points."""
    w, h = cal.size
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(cal.K1, cal.D1, cal.K2, cal.D2, (w, h), cal.R, cal.T.reshape(3, 1), alpha=0)
    m1 = cv2.initUndistortRectifyMap(cal.K1, cal.D1, R1, P1, (w, h), cv2.CV_32FC1)
    m2 = cv2.initUndistortRectifyMap(cal.K2, cal.D2, R2, P2, (w, h), cv2.CV_32FC1)
    Lr, Rr = cv2.remap(L, *m1, cv2.INTER_LINEAR), cv2.remap(R, *m2, cv2.INTER_LINEAR)
    sz = (int(w * scale), int(h * scale))
    Lr, Rr = cv2.resize(Lr, sz, interpolation=cv2.INTER_AREA), cv2.resize(Rr, sz, interpolation=cv2.INTER_AREA)

    def to8(img):  # gamma-compress 12-bit linear so shadow texture is not crushed to 0
        return (np.clip(img / 4095.0, 0, 1) ** 0.5 * 255).astype(np.uint8)

    f = P1[0, 0] * scale
    B = abs(cal.T[0])
    # scene depth 2.4-5.7 m -> disparity f*B/Z
    dmin = int(np.floor(f * B / 6.0 / 16) * 16)
    ndisp = int(np.ceil((f * B / 2.2 - dmin) / 16) * 16)
    bs = 7
    sgbm = cv2.StereoSGBM_create(minDisparity=dmin, numDisparities=ndisp, blockSize=bs,
                                 P1=8 * bs * bs, P2=32 * bs * bs, disp12MaxDiff=1, uniquenessRatio=10,
                                 speckleWindowSize=100, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    disp = sgbm.compute(to8(Lr), to8(Rr)).astype(np.float32) / 16.0
    valid = disp > dmin
    Qs = Q.copy()
    Qs[0, 3] *= scale; Qs[1, 3] *= scale; Qs[2, 3] *= scale; Qs[3, 3] *= scale  # principal point + focal length scale with the image
    pts_rect = cv2.reprojectImageTo3D(disp, Qs)[valid]
    p_cam = pts_rect @ R1  # rectified -> original left camera frame (R1 rotates cam -> rect)
    P1s = P1.copy(); P1s[:2] *= scale
    return StereoResult(cal.cam_to_lidar(p_cam), pts_rect[:, 2], Lr, valid, R1, P1s, scale)


def load_ground_truth(xyz_path: Path) -> np.ndarray:
    """LIDAR points (N,3) in metres, LIDAR frame. File columns: row col x y z intensity."""
    return pd.read_csv(xyz_path, sep=" ", header=None, usecols=[2, 3, 4]).to_numpy(np.float64)


@dataclass
class GroundFrame:
    """World frame fitted to the rover's own stereo points: z = height above the ground plane."""
    origin: np.ndarray
    e1: np.ndarray
    e2: np.ndarray
    n: np.ndarray

    @staticmethod
    def fit(points: np.ndarray, camera_lidar: np.ndarray, iters: int = 5) -> "GroundFrame":
        p = points
        for _ in range(iters):  # trimmed least squares: ignore crater/rocks when fitting the plane
            c = p.mean(0)
            n = np.linalg.svd(p - c, full_matrices=False)[2][-1]
            r = np.abs((p - c) @ n)
            p = p[r < np.percentile(r, 80)]
        if (camera_lidar - c) @ n < 0:
            n = -n  # normal points up, toward the camera mast
        e1 = np.array([1.0, 0, 0]) - n[0] * n
        e1 /= np.linalg.norm(e1)
        return GroundFrame(c, e1, np.cross(n, e1), n)

    def to_local(self, p: np.ndarray) -> np.ndarray:
        d = p - self.origin
        return np.stack([d @ self.e1, d @ self.e2, d @ self.n], axis=1)

    def to_lidar(self, uvz: np.ndarray) -> np.ndarray:
        return self.origin + uvz[:, :1] * self.e1 + uvz[:, 1:2] * self.e2 + uvz[:, 2:3] * self.n


def grid_points(local: np.ndarray, grid: GridSpec, offset: np.ndarray, values: np.ndarray | None = None):
    """Bin local (u,v,z) points into grid cells. Returns (mean z, count)."""
    c = np.floor((local[:, 0] - offset[0]) / grid.resolution_m + 0.5).astype(int)
    r = np.floor((local[:, 1] - offset[1]) / grid.resolution_m + 0.5).astype(int)
    ok = (r >= 0) & (r < grid.rows) & (c >= 0) & (c < grid.cols)
    idx = r[ok] * grid.cols + c[ok]
    v = local[ok, 2] if values is None else values[ok]
    n = np.bincount(idx, minlength=grid.rows * grid.cols)
    s = np.bincount(idx, weights=v, minlength=grid.rows * grid.cols)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = (s / n).reshape(grid.shape)
    return np.where(n.reshape(grid.shape) > 0, mean, np.nan), n.reshape(grid.shape)


def project_cells_to_image(frame: GroundFrame, cal: StereoCalib, st: StereoResult, grid: GridSpec,
                           offset: np.ndarray, elevation: np.ndarray | float = 0.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where does each grid cell land in the rectified left image? (cols, rows, inside mask)"""
    xs, ys = grid.xy_mesh()
    z = np.broadcast_to(elevation, grid.shape)
    uvz = np.stack([xs.ravel() + offset[0], ys.ravel() + offset[1], np.nan_to_num(z).ravel()], axis=1)
    p_cam = cal.lidar_to_cam(frame.to_lidar(uvz))
    p_rect = p_cam @ st.R1.T
    hom = np.c_[p_rect, np.ones(len(p_rect))] @ st.P1.T
    u, v = hom[:, 0] / hom[:, 2], hom[:, 1] / hom[:, 2]
    h, w = st.left_rect.shape
    inside = (p_rect[:, 2] > 0) & (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1)
    return u.reshape(grid.shape), v.reshape(grid.shape), inside.reshape(grid.shape)
