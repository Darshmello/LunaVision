# `docs/`: images and result tables used by the READMEs

| File | What it shows | Made by |
|---|---|---|
| `architecture.png` | the full closed loop: sim → sensors → latency → world model → estimator → tiers → planner → drive, plus evals and outputs | `scripts/draw_architecture.py` |
| `overlay_v1.png` | **the demo picture** `[SYNTHETIC]`: basic map crashes (left), hazard-aware detours and explains why (right) | `scripts/run_demo.py` |
| `debug_layers_v1.png` | raw layers behind the overlay: truth, known, blind, occluded, cost | `scripts/run_demo.py` |
| `real_data_flow.png` | how real POLAR images flow through the unchanged v1 pipeline, in 6 steps | `scripts/draw_real_data_flow.py` |
| `polar_overlay_v1.png` | real POLAR at sun 270: the camera image, the basic map, and LunaVision v1, with true drop walls (from LIDAR) outlined in cyan | `scripts/run_polar.py` |
| `polar_results.md` | full POLAR numbers for v1 and v1.1 across 4 sun angles | `scripts/run_polar.py` |

How to read the POLAR table: see [`src/lunavision/real/README.md`](../src/lunavision/real/README.md).

Only small images used by a README belong here. Everything else stays in `outputs/` (git-ignored).
