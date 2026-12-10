# Zones: who writes what

> Look this up before writing any code. Part of the agent guide. The entry point is [AGENTS.md](../AGENTS.md).

## 6. Zones: who writes what

Look this up before writing code. If a task is in two zones, split it.

### 🔴 The learner writes it (AI coaches, gives hints, writes failing tests and stubs)

These are the core ideas of the project. The learner must be able to derive them on a whiteboard.

| Topic | Where it lives | What the learner does |
|---|---|---|
| **Stereo depth** (disparity → depth, `Z = f·B/d`) | `real/polar.py` `run_stereo` (the `f*B/Z` disparity range), `sim/sensors.py` `StereoDepth` | Derive `Z = f·B/d` from similar triangles. Write a function that turns a disparity map into depth. Explain why error grows with `Z²`. |
| **The blind-shadow rule** (dark + no trusted depth = BLIND, never safe) | `perception/negative_obstacle.py` `NegativeObstacleEstimator.estimate` (`known`, `shadow_blind`) | Write the boolean logic for `known` and `shadow_blind`. Explain the `trust_dark_depth` trade-off using the POLAR numbers. |
| **Shadow-length depth bound** (`depth ≥ L·tan(sun elevation)`) | `negative_obstacle.py` `shadow_relief_lower_bound` | Derive it from a triangle. Explain why it's a *lower* bound. |
| **Margin math** (clearance budget, hard floor vs. soft band) | `types.py` `ClearanceBudget.required_m`, `planning/tiers.py`, `planning/planner.py` `hard_floor_m`, `build_costmap` | Write `required = footprint + tier + shadow·ambiguity + speed·latency_p95`. Decide which part is hard and which is soft, and defend it. |
| **Evals** (what "safe" and "good" mean, as numbers) | `evals/checks.py`, `scripts/run_polar.py` metrics | Design each new eval: what failure it catches, what threshold, why. Write the check function. |
| **Fixing over-caution** (the current open problem, section 10 in [05-architecture-and-status.md](05-architecture-and-status.md)) | `planning/tiers.py` `build_regions` | Diagnose why blind regions merge, propose a fix, implement it. |

### 🟡 Build together (AI drafts the skeleton, the learner fills the key lines or makes the key decision)

- Size tier thresholds in `classify` (`planning/tiers.py`) and numbers in `config.py`.
- The cost map shape (how cost rises inside the soft band).
- World model fusion (inverse-variance weighting in `WorldModel.update`): AI explains, the learner writes the 3 core lines in a re-implementation exercise.
- Occlusion / "unknown" labeling (the Heckman 2007 reimplementation track).
- Point cloud → height grid binning (`real/polar.py` `grid_points`).
- A* (`planning/planner.py` `astar`): the learner should be able to explain it; writing it once from scratch is a great optional exercise.

### 🟢 AI may build (explain briefly what and where, then just do it)

- Plotting and visuals: `viz/overlay.py`, the GIF animation, `scripts/draw_*.py`.
- Scripts, CLIs, file loading, dataset download helpers (`scripts/fetch_polar.sh`, image loaders).
- Config plumbing, dataclass wiring, `runner.py` loop bookkeeping, logging.
- Test scaffolding and fixtures (but the *eval logic* is 🔴).
- README formatting, docs images, repo hygiene, packaging (`pyproject.toml`).
- OpenCV boilerplate (rectification maps, resizing), as long as you explain *what* rectification does in one picture.

**Rule of thumb:** if the thing is core robotics knowledge, it's 🔴 or 🟡. If it would come up in a "can you use matplotlib" conversation, it's 🟢.
