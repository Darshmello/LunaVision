"""Draws docs/real_data_flow.png: how real POLAR data flows through the unchanged v1 pipeline."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

BG, FG, DIM = "#0d1117", "#e6edf3", "#8b949e"
STEPS = [  # title, what, why, colour
    ("1  Real stereo images", "two cameras 30 cm apart,\nlamp at 8 deg like the lunar poles", "the input a real rover gets", "#8957e5"),
    ("2  Stereo matcher", "OpenCV finds each pixel in both\nimages: depth Z = f x B / disparity", "turns pictures into distance", "#1f6feb"),
    ("3  Ground plane + grid", "fit the floor from our own\npoints, bin into 2 cm cells", "planners think in maps,\nnot pixels", "#1f6feb"),
    ("4  v1 estimator (unchanged)", "slopes too steep + dark cells\nwith no depth = BLIND", "the idea we are testing", "#d29922"),
    ("5  Tiers + no-go zones", "size each hazard, add margins\n(rover scaled 1:8 to the lab)", "decides where it may drive", "#d29922"),
    ("6  Score vs laser truth", "LIDAR scan (2 mm accurate):\nwhich real drops did we call safe?", "the scoreboard", "#da3633"),
]
W, H, GAP = 2.45, 2.2, 0.35
fig, ax = plt.subplots(figsize=(18, 5.2), facecolor=BG)
ax.set_xlim(0, len(STEPS) * (W + GAP)); ax.set_ylim(-0.9, 3.6); ax.axis("off")
for i, (t, what, why, c) in enumerate(STEPS):
    x = i * (W + GAP) + 0.1
    ax.add_patch(FancyBboxPatch((x, 0.3), W, H, boxstyle="round,pad=0.04,rounding_size=0.12", fc=c + "30", ec=c, lw=2))
    ax.text(x + W / 2, 0.3 + H - 0.3, t, ha="center", color=FG, fontsize=11.5, weight="bold")
    ax.text(x + W / 2, 0.3 + H / 2 - 0.05, what, ha="center", va="center", color=FG, fontsize=9)
    ax.text(x + W / 2, 0.55, "WHY: " + why, ha="center", va="center", color=c, fontsize=8.8, style="italic")
    if i:
        ax.add_patch(FancyArrowPatch((x - GAP - 0.02, 0.3 + H / 2), (x - 0.02, 0.3 + H / 2), arrowstyle="-|>",
                                     mutation_scale=18, color=DIM, lw=1.8))
x6 = 5 * (W + GAP) + 0.1 + W / 2
ax.plot([0.1 + W / 2, 0.1 + W / 2, x6, x6], [0.3, -0.45, -0.45, 0.3], color="#da3633", ls="--", lw=1.3)
ax.text((0.1 + W / 2 + x6) / 2, -0.7, "separate laser scan (ground truth) goes ONLY to the scoreboard, never into steps 2-5",
        ha="center", color="#da3633", fontsize=9.5)
ax.text(0.1, 3.3, "Real data through LunaVision: only steps 1-3 are new. Steps 4-5 are the v1 logic, scaled to the lab.",
        color=FG, fontsize=14, weight="bold")
Path("docs").mkdir(exist_ok=True)
fig.savefig("docs/real_data_flow.png", dpi=100, facecolor=BG, bbox_inches="tight")
