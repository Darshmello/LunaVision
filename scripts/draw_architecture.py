"""Draws docs/architecture.png (the same flow as the Mermaid diagram in the README)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

BG, FG = "#0d1117", "#e6edf3"
C = {"sim": "#8957e5", "perc": "#1f6feb", "plan": "#d29922", "out": "#238636", "eval": "#da3633"}
BOXES = {  # name: (x, y, colour, title, body)
    "terrain": (0.5, 6.2, "sim", "SimAdapter  [SYNTHETIC]", "terrain + craters + sun shadows\n(swap: real rover / DEM / Earth log)"),
    "sensors": (0.5, 4.2, "sim", "Sensors  [SIMULATED]", "stereo: no depth in shadow\nmono: guesses 'flat' in shadow"),
    "latency": (4.3, 4.2, "perc", "SimulatedLatency", "seeded delay + spikes\n1 worker, drops stale frames"),
    "world": (4.3, 6.2, "perc", "WorldModel", "fuse frames over time\n(inverse-variance)"),
    "est": (8.1, 6.2, "perc", "NegativeObstacleEstimator", "slope hazards + BLIND shadow\n+ occluded + blind edges"),
    "tiers": (8.1, 4.2, "plan", "Size tiers + clearance budget", "NEGLIGIBLE/CAUTION/DETOUR/NO_GO\nbody + tier + blind + lag"),
    "planner": (8.1, 2.2, "plan", "Cost map + A*", "hard floor = lethal\nsoft band = keep margin if cheap"),
    "drive": (4.3, 2.2, "plan", "Drive + watchdog", "follow plan; HOLD if map\nolder than max_frame_age"),
    "explain": (11.9, 2.2, "out", "explain()", "why each detour:\nkept vs wanted clearance"),
    "overlay": (11.9, 4.2, "out", "Overlay renderer", "basic map vs hazard-aware\n+ 'why it detoured here'"),
    "evals": (11.9, 6.2, "eval", "Evals (read TRUTH)", "missed drops, shadow-safe,\nlatency spikes, determinism"),
}
EDGES = [("terrain", "sensors"), ("sensors", "latency"), ("latency", "world"), ("world", "est"), ("est", "tiers"),
         ("tiers", "planner"), ("planner", "drive"), ("drive", "sensors"), ("planner", "explain"), ("explain", "overlay"),
         ("terrain", "evals")]
W, H = 3.3, 1.45

fig, ax = plt.subplots(figsize=(16, 8), facecolor=BG)
ax.set_xlim(0, 15.6); ax.set_ylim(1.2, 8.9); ax.axis("off")
centers = {}
for k, (x, y, c, t, b) in BOXES.items():
    ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.05,rounding_size=0.15", fc=C[c] + "33", ec=C[c], lw=2))
    ax.text(x + W / 2, y + H - 0.32, t, ha="center", color=FG, fontsize=11, weight="bold")
    ax.text(x + W / 2, y + 0.55, b, ha="center", va="center", color=FG, fontsize=9)
    centers[k] = (x + W / 2, y + H / 2)
def anchor(k, toward):
    x, y = BOXES[k][0], BOXES[k][1]
    cx, cy = x + W / 2, y + H / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if abs(dx) * H > abs(dy) * W:  # leave through left/right side
        return (x + W + 0.05, cy) if dx > 0 else (x - 0.05, cy)
    return (cx, y + H + 0.05) if dy > 0 else (cx, y - 0.05)


for a, b in EDGES:
    if b == "evals":  # route over the top
        x1, y1 = centers[a][0], BOXES[a][1] + H + 0.05
        x2, y2 = centers[b][0], BOXES[b][1] + H + 0.05
        ax.plot([x1, x1, x2], [y1, 7.95, 7.95], color="#da3633", ls="--", lw=1.4)
        ax.add_patch(FancyArrowPatch((x2, 7.95), (x2, y2), arrowstyle="-|>", mutation_scale=16, color="#da3633", lw=1.4))
        ax.text((x1 + x2) / 2, 8.02, "ground truth goes ONLY to evals, never to the rover", ha="center", color="#da3633", fontsize=9)
        continue
    p1, p2 = anchor(a, centers[b]), anchor(b, centers[a])
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=18, color="#8b949e", lw=1.8,
                                 connectionstyle="arc3,rad=0.0"))
ax.text(0.5, 8.6, "LunaVision v1: closed loop (sense, delay, fuse, estimate, tier, plan, drive), then explain and evaluate",
        color=FG, fontsize=14, weight="bold")
ax.text(4.3 + W / 2, 1.5, "loop repeats every 0.5 s of simulated time", ha="center", color="#8b949e", fontsize=9, style="italic")
Path("docs").mkdir(exist_ok=True)
fig.savefig("docs/architecture.png", dpi=100, facecolor=BG, bbox_inches="tight")
