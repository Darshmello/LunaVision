"""Run the v1 hazard pipeline, unchanged, on real NASA POLAR stereo images and
score it against the LIDAR ground truth.

    bash scripts/fetch_polar.sh              # ~1.1 GB: Terrain 11 (fresh crater)
    python scripts/run_polar.py --data data/polar

Outputs: outputs/polar_overlay.png, outputs/polar_report.md
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage

from lunavision.config import LatencyConfig, PlannerConfig, RoverConfig
from lunavision.perception.negative_obstacle import BaselineEstimator, NegativeObstacleEstimator, WorldModel, rover_window
from lunavision.planning.planner import build_costmap, plan
from lunavision.planning.tiers import build_regions
from lunavision.real.polar import (STEREO_SIGMA_DISP_PX, GroundFrame, StereoCalib, grid_points, load_ground_truth,
                                   load_pair, project_cells_to_image, run_stereo)
from lunavision.sim.terrain import cast_shadows, slope_deg
from lunavision.types import GridSpec, SizeTier, Sun

ROOT = Path(__file__).resolve().parents[1]
SCALE = 1 / 8  # [ASSUMPTION] the sandbox is ~1:8 of a real scene: a 1.5 m lab crater ~ a 12 m crater for a 1 m rover
RES = 0.02
SUN_ELEV = 8.0  # from the dataset docs


def scaled_configs(s: float):
    rover = replace(RoverConfig(), footprint_radius_m=1.0 * s, max_step_m=0.3 * s, camera_height_m=1.5 * s)
    pc = PlannerConfig()
    pc = replace(pc, tier_margin_m=tuple(m * s for m in pc.tier_margin_m), shadow_margin_m=pc.shadow_margin_m * s,
                 no_go_depth_m=pc.no_go_depth_m * s, no_go_blind_extent_m=pc.no_go_blind_extent_m * s)
    lat = replace(LatencyConfig(), expected_p95_s=0.0)  # static scene: no motion during inference
    return rover, pc, lat


def otsu_threshold(x: np.ndarray) -> float:
    hist, edges = np.histogram(x, bins=256)
    c = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist); w1 = w0[-1] - w0
    m0 = np.cumsum(hist * c) / np.maximum(w0, 1)
    m1 = (np.sum(hist * c) - np.cumsum(hist * c)) / np.maximum(w1, 1)
    return float(c[np.argmax(w0 * w1 * (m0 - m1) ** 2)])


def fit_sun_azimuth(truth_z: np.ndarray, dark: np.ndarray, inside: np.ndarray) -> tuple[float, float]:
    """[CALIBRATION, uses truth] Lab lamp azimuth is not given in our grid's frame, so we pick the
    azimuth whose ray-cast shadows best match the observed dark cells. Stands in for ephemeris."""
    z = np.nan_to_num(truth_z, nan=np.nanmedian(truth_z))
    best = (0.0, -1.0)
    for az in range(0, 360, 5):
        sh = cast_shadows(z, RES, Sun(SUN_ELEV, az)) & inside
        iou = (sh & dark).sum() / max((sh | dark).sum(), 1)
        best = max(best, (float(az), float(iou)), key=lambda t: t[1])
    return best


def evaluate(data: Path, sun_dir: str, exposure: int, gt_cache: dict, trust_dark_depth: bool = False) -> dict:
    cal = StereoCalib.load(data / "stereo.calibration")
    L, R = load_pair(data / "PosA_1500_Loff" / sun_dir, exposure)
    st = run_stereo(cal, L, R)

    # --- rover side: frame + grid from its OWN stereo points
    frame = GroundFrame.fit(st.points_lidar, cal.t_cl)
    if "gt" not in gt_cache:
        gt_cache["gt"] = load_ground_truth(data / "GroundTruth_ascii" / "PosA.xyz")
    gt_local = frame.to_local(gt_cache["gt"])
    # grid extent = the sandbox (taken from the LIDAR crop; only defines WHERE we score, not WHAT we see)
    lo = np.percentile(gt_local[:, :2], 0.5, axis=0); hi = np.percentile(gt_local[:, :2], 99.5, axis=0)
    g = GridSpec(int((hi[1] - lo[1]) / RES) + 1, int((hi[0] - lo[0]) / RES) + 1, RES)
    st_local = frame.to_local(st.points_lidar)
    keep = np.abs(st_local[:, 2]) < 1.0  # rover-side gate: >1 m off the ground plane is wall/background, not ground
    st_local, st_depth = st_local[keep], st.depth_m[keep]
    sz, sn = grid_points(st_local, g, lo)
    sdepth, _ = grid_points(st_local, g, lo, values=st_depth)
    f_px, B = st.P1[0, 0], abs(cal.T[0])
    # dZ = Z^2 / (f B) * d(disparity); averaging the n pixels that land in a cell shrinks it by sqrt(n)
    sigma = np.where(np.isfinite(sz), sdepth**2 / (f_px * B) * STEREO_SIGMA_DISP_PX / np.sqrt(np.maximum(sn, 1)), np.inf)

    u, v, inside = project_cells_to_image(frame, cal, st, g, lo, 0.0)
    img = st.left_rect
    inten = np.full(g.shape, np.nan)
    inten[inside] = img[v[inside].astype(int), u[inside].astype(int)]
    logi = np.log(np.maximum(inten, 1.0))
    thr = otsu_threshold(logi[inside])
    dark = inside & (logi < thr)

    wm = WorldModel(g)
    if trust_dark_depth:  # v1.1: keep stereo depth found in shadow, but with double the uncertainty
        sigma = np.where(dark, sigma * 2, sigma)
    wm.mean, wm.var = sz.copy(), sigma**2
    wm.ever_dark, wm.ever_in_range = dark, inside
    wm.ever_in_view = (np.isfinite(sz) | dark) & inside
    wm.t_capture_s = 0.0
    rover, pc, lat = scaled_configs(SCALE)

    # --- truth side (evaluation only)
    tz, _ = grid_points(gt_local, g, lo)
    tz_f = ndimage.generic_filter(tz, np.nanmean, size=3, mode="nearest")  # fill 1-cell LIDAR gaps
    w = rover_window(rover, RES)  # judge truth at the same rover scale as perception
    truth_hazard = inside & np.isfinite(tz_f) & (slope_deg(ndimage.uniform_filter(np.nan_to_num(tz_f, nan=np.nanmedian(tz_f)), w), RES) > rover.max_slope_deg)
    truth_drop = truth_hazard & (tz_f < -0.01)  # negative obstacles: hazardous AND below the ground plane
    az, iou = fit_sun_azimuth(tz_f, dark, inside) if sun_dir != "NoSun" else (0.0, 0.0)
    sun = Sun(SUN_ELEV, az)

    # --- OUR pipeline, unchanged logic
    est = NegativeObstacleEstimator(g, sun, rover, trust_dark_depth=trust_dark_depth, sigma_trusted_m=0.3 * SCALE)
    hm = build_regions(est.estimate(wm), sun, rover, pc, lat)
    flagged = hm.shadow_blind | hm.occluded
    for reg in hm.regions:
        if reg.tier >= SizeTier.CAUTION:
            flagged |= reg.mask
    # --- BASIC MAP: same stereo, no-depth cells assumed flat and safe
    base = BaselineEstimator(g, rover).estimate(wm)
    base_flagged = base.geom_hazard

    def rates(fl):
        miss = truth_hazard & ~fl
        return dict(miss_hazard=int(miss.sum()), miss_rate=float(miss.sum() / max(truth_hazard.sum(), 1)),
                    miss_drop_rate=float((truth_drop & ~fl).sum() / max(truth_drop.sum(), 1)),
                    false_alarm=float((fl & ~truth_hazard & inside).sum() / max((~truth_hazard & inside).sum(), 1)))

    # plan across the sandbox, from the camera side to the far side
    start = (g.cols * RES * 0.95, g.rows * RES * 0.5); goal = (g.cols * RES * 0.05, g.rows * RES * 0.5)
    path_ours = plan(hm, start, goal, pc, rover)
    path_base = plan(base, start, goal, pc, rover, baseline=True)
    xs, ys = g.xy_mesh()
    hx, hy = xs[truth_drop], ys[truth_drop]

    def clearance(path):
        if not path or hx.size == 0:
            return None
        p = np.asarray(path)
        return float(min(np.min(np.hypot(hx - x, hy - y)) for x, y in p))

    crater_regions = [r for r in hm.regions if (r.mask & truth_drop).sum() > 0.2 * truth_drop.sum()]
    both = np.isfinite(sz) & np.isfinite(tz_f) & inside
    err = sz[both] - tz_f[both]
    dark_both = both & dark
    out = dict(
        sun=sun_dir, policy="v1.1 trust dark depth" if trust_dark_depth else "v1 as-is", exposure_ms=exposure,
        blind_frac=float((hm.shadow_blind & inside).sum() / inside.sum()),
        lethal_frac=float(build_costmap(hm, pc, rover)[1][inside].mean()), fitted_sun_azimuth=az, shadow_fit_iou=round(iou, 3),
        stereo_coverage=float((np.isfinite(sz) & inside).sum() / inside.sum()),
        stereo_coverage_dark=float((np.isfinite(sz) & dark).sum() / max(dark.sum(), 1)),
        dark_frac=float(dark.sum() / inside.sum()),
        depth_err_median_m=float(np.median(err)), depth_err_mad_m=float(np.median(np.abs(err - np.median(err)))),
        depth_err_dark_mad_m=float(np.median(np.abs(sz[dark_both] - tz_f[dark_both]))) if dark_both.any() else None,
        truth_hazard_cells=int(truth_hazard.sum()), truth_drop_cells=int(truth_drop.sum()),
        ours=rates(flagged), basic=rates(base_flagged),
        crater_tier=max((r.tier.name for r in crater_regions), default="MISSED", key=lambda n: SizeTier[n] if n != "MISSED" else -1),
        crater_depth_est_m=max((r.est_depth_m for r in crater_regions), default=None),
        crater_depth_truth_m=float(np.nanpercentile(tz_f[inside], 99.5) - np.nanpercentile(tz_f[inside], 0.5)),
        path_ours_drop_clearance_m=clearance(path_ours), path_basic_drop_clearance_m=clearance(path_base),
        rover_footprint_m=rover.footprint_radius_m,
    )
    out["_viz"] = dict(g=g, img=img, dark=dark, inside=inside, tz=tz_f, truth_hazard=truth_hazard, truth_drop=truth_drop,
                       hm=hm, base=base, path_ours=path_ours, path_base=path_base, sz=sz)
    return out


def hillshade(z, res):
    gy, gx = np.gradient(np.nan_to_num(z, nan=np.nanmedian(z)), res)
    return np.clip(0.6 + 0.6 * (-gx * 0.7 - gy * 0.7) / np.sqrt(1 + gx**2 + gy**2), 0, 1)


def render(r: dict, out: Path) -> None:
    V = r["_viz"]; g = V["g"]
    ext = (0, g.cols * RES, 0, g.rows * RES)
    fig, axs = plt.subplots(1, 3, figsize=(19, 6.6), facecolor="#0d1117")
    for ax in axs:
        ax.set_facecolor("#0d1117"); ax.tick_params(colors="#e6edf3", labelsize=8)
    a0, a1, a2 = axs
    a0.imshow(np.clip(V["img"] / 4095, 0, 1) ** 0.45, cmap="gray")
    a0.set_title(f"REAL camera image (NASA POLAR, terrain 11, sun {r['sun']})", color="#e6edf3", loc="left")
    a0.axis("off")
    for ax, title in ((a1, "BASIC MAP: no depth = assume flat"), (a2, "LUNAVISION v1: no depth in shadow = BLIND")):
        ax.imshow(hillshade(V["tz"], RES), cmap="gray", origin="lower", extent=ext, vmin=0, vmax=1)
        ax.contour(*g.xy_mesh(), V["truth_drop"].astype(float), levels=[0.5], colors=["#00e5ff"], linewidths=1.0)
        ax.set_title(title, color="#e6edf3", loc="left")
    xs, ys = g.xy_mesh()
    a1.contourf(xs, ys, V["base"].geom_hazard.astype(float), levels=[0.5, 1.5], colors=["#eb5757"], alpha=0.5)
    hm = V["hm"]
    colors = {1: "#f2c94c", 2: "#f2994a", 3: "#eb5757"}
    for reg in hm.regions:
        if reg.tier >= SizeTier.CAUTION:
            a2.contourf(xs, ys, reg.mask.astype(float), levels=[0.5, 1.5], colors=[colors[int(reg.tier)]], alpha=0.45)
    a2.contourf(xs, ys, hm.shadow_blind.astype(float), levels=[0.5, 1.5], colors="none", hatches=["////"])
    for ax, p, col in ((a1, V["path_base"], "#ff7b72"), (a2, V["path_ours"], "#56d364")):
        if p:
            p = np.asarray(p); ax.plot(p[:, 0], p[:, 1], color=col, lw=2.5)
    o, b = r["ours"], r["basic"]
    a1.text(0.01, 0.01, f"missed real drop cells: {b['miss_drop_rate']:.0%}", transform=a1.transAxes, color="#ff7b72",
            fontsize=11, weight="bold", bbox=dict(fc="#0d1117", ec="#ff7b72"))
    a2.text(0.01, 0.01, f"missed real drop cells: {o['miss_drop_rate']:.0%}  ·  crater tier {r['crater_tier']}",
            transform=a2.transAxes, color="#56d364", fontsize=11, weight="bold", bbox=dict(fc="#0d1117", ec="#56d364"))
    fig.suptitle("Real lab data, scored against LIDAR ground truth (cyan outline = true drop walls). Camera is off the right edge.",
                 color="#e6edf3", x=0.01, ha="left", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(out, dpi=100, facecolor="#0d1117")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "polar" / "Terrain11_FreshCrater")
    ap.add_argument("--exposure", type=int, default=256)
    ap.add_argument("--main-sun", default="Sun_270")
    a = ap.parse_args()
    (ROOT / "outputs").mkdir(exist_ok=True)
    cache: dict = {}
    rows = []
    for trust in (False, True):
        for sun in ["Sun_30", "Sun_180", "Sun_270", "Sun_350"]:  # NoSun + lights off = pitch black, nothing to test
            if not (a.data / "PosA_1500_Loff" / sun).exists():
                continue
            r = evaluate(a.data, sun, a.exposure, cache, trust_dark_depth=trust)
            if sun == a.main_sun:
                render(r, ROOT / "outputs" / f"polar_overlay_{'v1_1' if trust else 'v1'}.png")
            r.pop("_viz")
            rows.append(r)
            print(json.dumps({k: v for k, v in r.items() if k in ("sun", "policy", "ours", "basic", "crater_tier", "lethal_frac")}, default=float))
    md = ["# LunaVision on real NASA POLAR data (terrain 11, fresh crater, position A, rover lights off)\n",
          f"Exposure {a.exposure} ms, rover scaled 1:{int(1 / SCALE)} (body radius {rows[0]['rover_footprint_m']:.3f} m). "
          "Scored against LIDAR ground truth on a 2 cm grid. 'Missed' = truly hazardous drop cells the map marked as safe.\n",
          "| policy | sun | dark | stereo depth found (all / in dark) | depth error (lit / dark) | basic map missed drops | LunaVision missed drops | LunaVision false alarm | marked blind | no-go area | crater tier | crater depth est / true |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda x: "no path" if x is None else f"{x * 100:.0f} cm"
    for r in rows:
        md.append(f"| {r['policy']} | {r['sun']} | {r['dark_frac']:.0%} | {r['stereo_coverage']:.0%} / {r['stereo_coverage_dark']:.0%} | "
                  f"{r['depth_err_mad_m'] * 1000:.0f} / {r['depth_err_dark_mad_m'] * 1000:.0f} mm | {r['basic']['miss_drop_rate']:.0%} | {r['ours']['miss_drop_rate']:.0%} | "
                  f"{r['ours']['false_alarm']:.0%} | {r['blind_frac']:.0%} | {r['lethal_frac']:.0%} | {r['crater_tier']} | "
                  f"{r['crater_depth_est_m'] or 0:.2f} / {r['crater_depth_truth_m']:.2f} m |")
    (ROOT / "outputs" / "polar_report.md").write_text("\n".join(md) + "\n")
    (ROOT / "outputs" / "polar_results.json").write_text(json.dumps(rows, indent=1, default=float))
    print("\n".join(md))


if __name__ == "__main__":
    main()
