"""Renderer: the 'why it detoured here' picture, plus a raw debug-layer sheet.

Uses only plain matplotlib (imshow / contour / contourf / plot / annotate).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy import ndimage

from ..config import RunConfig
from ..planning.planner import build_costmap
from ..types import RunResult, SizeTier, TerrainTruth

TIER_COLORS = {SizeTier.NEGLIGIBLE: "#9aa0a6", SizeTier.CAUTION: "#f2c94c",
               SizeTier.DETOUR: "#f2994a", SizeTier.NO_GO: "#eb5757"}
BG, FG = "#0d1117", "#e6edf3"


def shaded_relief(truth: TerrainTruth) -> np.ndarray:
    """Lambert shading from the real sun + black cast shadows: what a camera would see."""
    res = truth.grid.resolution_m
    gy, gx = np.gradient(truth.height_m, res)
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    e = np.deg2rad(truth.sun.elevation_deg)
    ux, uy = truth.sun.unit_xy()
    s = np.array([ux * np.cos(e), uy * np.cos(e), np.sin(e)])
    lam = np.clip(n @ s, 0, 1)
    img = 0.15 + 0.85 * lam / max(lam.max(), 1e-6)
    return np.where(truth.shadow, 0.04, img)


def _base(ax, truth: TerrainTruth, title: str):
    g = truth.grid
    ext = (0, (g.cols - 1) * g.resolution_m, 0, (g.rows - 1) * g.resolution_m)
    ax.imshow(shaded_relief(truth), cmap="gray", origin="lower", extent=ext, vmin=0, vmax=1)
    ax.set_title(title, color=FG, fontsize=12, loc="left", pad=8)
    ax.set_xlabel("x (m)", color=FG); ax.set_ylabel("y (m)", color=FG)
    ax.tick_params(colors=FG, labelsize=8)
    for s in ax.spines.values():
        s.set_color("#30363d")
    return ext


def _endpoints(ax, cfg: RunConfig):
    sx, sy = cfg.scenario.start_xy; gx, gy = cfg.scenario.goal_xy
    ax.plot(sx, sy, "o", ms=9, mfc="#2f81f7", mec="white", zorder=6)
    ax.plot(gx, gy, "*", ms=16, mfc="#3fb950", mec="white", zorder=6)
    ax.text(sx, sy - 2.2, "start", color=FG, ha="center", fontsize=8)
    ax.text(gx, gy - 2.4, "goal", color=FG, ha="center", fontsize=8)


def render_overlay(truth: TerrainTruth, cfg: RunConfig, baseline: RunResult, hazard: RunResult, out: Path) -> Path:
    g = truth.grid
    xs, ys = g.xy_mesh()
    fig = plt.figure(figsize=(17, 9.2), facecolor=BG)
    gs = fig.add_gridspec(2, 2, height_ratios=[4.2, 1.6], hspace=0.12, wspace=0.08,
                          left=0.04, right=0.99, top=0.9, bottom=0.02)
    axL, axR, axT = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    fig.suptitle("Shadowed negative-obstacle avoidance  |  low sun (8°) from the west  |  [SYNTHETIC TERRAIN]",
                 color=FG, fontsize=14, x=0.04, ha="left")

    # ---- left: basic map
    _base(axL, truth, "BASIC MAP  ·  single-camera depth + slope threshold")
    if baseline.final_map is not None:
        axL.contourf(xs, ys, baseline.final_map.geom_hazard.astype(float), levels=[0.5, 1.5], colors=["#eb5757"], alpha=0.35)
    p = np.asarray(baseline.path_xy)
    axL.plot(p[:, 0], p[:, 1], color="#ff7b72", lw=2.6, zorder=5)
    if baseline.outcome == "ENTERED_DROP":
        axL.plot(*p[-1], marker="X", ms=18, mfc="#ff7b72", mec="white", zorder=7)
        axL.annotate("drove off a shadowed edge:\nmono depth read the black\nshadow as flat ground", p[-1], xytext=(p[-1][0] - 8, p[-1][1] - 13),
                     color="#ff7b72", fontsize=10, ha="center", arrowprops=dict(arrowstyle="->", color="#ff7b72"))
    _endpoints(axL, cfg)
    axL.text(0.01, 0.01, f"outcome: {baseline.outcome}", transform=axL.transAxes, color="#ff7b72", fontsize=10, weight="bold",
             bbox=dict(fc=BG, ec="#ff7b72", alpha=0.85))

    # ---- right: hazard-aware
    _base(axR, truth, "HAZARD-AWARE  ·  stereo depth + shadow reasoning + size tiers")
    hm = hazard.final_map
    reasons = {r.region_id: r for r in hazard.reasons}
    if hm is not None:
        for reg in sorted(hm.regions, key=lambda r: r.tier):
            col = TIER_COLORS[reg.tier]
            axR.contourf(xs, ys, reg.mask.astype(float), levels=[0.5, 1.5], colors=[col], alpha=0.45, zorder=2)
            if reg.tier > SizeTier.NEGLIGIBLE:
                d = ndimage.distance_transform_edt(~reg.mask) * g.resolution_m
                axR.contour(xs, ys, d, levels=[reg.clearance.required_m], colors=[col], linestyles="--", linewidths=1.2, zorder=3)
        if hm.shadow_blind.any():
            axR.contourf(xs, ys, hm.shadow_blind.astype(float), levels=[0.5, 1.5], colors="none", hatches=["////"], zorder=3)
            axR.contour(xs, ys, hm.shadow_blind.astype(float), levels=[0.5], colors=["#d2a8ff"], linewidths=0.8, zorder=3)
        be = np.argwhere(hm.blind_edge)
        axR.scatter(be[:, 1] * g.resolution_m, be[:, 0] * g.resolution_m, s=4, c="#ff4fd8", zorder=4, linewidths=0)
    p = np.asarray(hazard.path_xy)
    axR.plot(p[:, 0], p[:, 1], color="#56d364", lw=2.8, zorder=5)
    for k, r in enumerate(hazard.reasons, 1):
        reg = next(x for x in hm.regions if x.id == r.region_id)
        cx, cy = reg.centroid_xy
        axR.text(cx, cy, str(k), color="white", fontsize=12, weight="bold", ha="center", va="center", zorder=8,
                 bbox=dict(boxstyle="circle,pad=0.25", fc=TIER_COLORS[r.tier], ec="white"))
        if r.first_seen_xy is not None:
            fx, fy = r.first_seen_xy
            axR.plot([fx, cx], [fy, cy], ls=":", color=TIER_COLORS[r.tier], lw=1, zorder=4)
            axR.plot(fx, fy, marker="o", ms=5, mfc="none", mec=TIER_COLORS[r.tier], zorder=6)
    _endpoints(axR, cfg)
    axR.text(0.01, 0.01, f"outcome: {hazard.outcome}", transform=axR.transAxes, color="#56d364", fontsize=10, weight="bold",
             bbox=dict(fc=BG, ec="#56d364", alpha=0.85))
    legend = [Patch(fc=TIER_COLORS[t], alpha=0.6, label=t.name) for t in SizeTier if t > SizeTier.NEGLIGIBLE]
    legend += [Patch(fc="none", ec="#d2a8ff", hatch="////", label="blind shadow (no trusted depth)"),
               Line2D([], [], marker="o", ls="", ms=4, color="#ff4fd8", label="blind edge (drop may hide here)"),
               Line2D([], [], ls="--", color="#bbbbbb", label="required clearance"),
               Line2D([], [], ls=":", marker="o", mfc="none", color="#bbbbbb", label="where it was first spotted")]
    axR.legend(handles=legend, loc="upper right", fontsize=7.5, facecolor=BG, edgecolor="#30363d", labelcolor=FG, framealpha=0.85)

    # ---- bottom: rationale
    axT.axis("off")
    lines = ["WHY IT DETOURED HERE"]
    for k, r in enumerate(hazard.reasons, 1):
        first, second = r.text.split("\n")
        lines += [f"({k}) {first}", f"    {second}"]
    axT.text(0.0, 1.0, "\n".join(lines[:11]), va="top", ha="left", color=FG, fontsize=9.2, family="monospace",
             transform=axT.transAxes, linespacing=1.35)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110, facecolor=BG)
    plt.close(fig)
    return out


def render_debug_layers(truth: TerrainTruth, cfg: RunConfig, hazard: RunResult, out: Path) -> Path:
    """Raw layers for development. Not for the X post."""
    hm = hazard.final_map
    cost, lethal = build_costmap(hm, cfg.planner, cfg.rover)
    layers = [("truth: untraversable (eval only)", truth.hazard, "Reds"),
              ("perceived: trusted depth", hm.known, "Greens"),
              ("perceived: blind shadow", hm.shadow_blind, "Purples"),
              ("perceived: occluded (behind rims)", hm.occluded, "Blues"),
              ("planner cost (log)", np.log1p(np.where(lethal, cost.max() * 2, cost)), "magma"),
              ("truth: cast shadow", truth.shadow, "Greys")]
    fig, axs = plt.subplots(2, 3, figsize=(15, 7), facecolor="white")
    for ax, (t, layer, cm) in zip(axs.flat, layers):
        ax.imshow(layer.astype(float), origin="lower", cmap=cm)
        p = np.asarray(hazard.path_xy) / truth.grid.resolution_m
        ax.plot(p[:, 0], p[:, 1], "c-", lw=1)
        ax.set_title(t, fontsize=10); ax.set_xticks([]); ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(out, dpi=90)
    plt.close(fig)
    return out
