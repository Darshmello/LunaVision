# `lunavision`: the Python package

> The whole rover brain lives here. If you read one file first, read [`types.py`](types.py).

## The loop, one tick at a time

```mermaid
flowchart LR
  A["adapters.py<br/>where frames come from"] -->|SensorFrame| B["perception/<br/>latency + WorldModel<br/>+ estimator"]
  B -->|HazardMap| C["planning/<br/>tiers + costmap + A*"]
  C -->|path| D["runner.py<br/>drive + watchdog"]
  D -->|next tick, new pose| A
  C -->|DetourReason| E["viz/<br/>overlay"]
  A -. ground truth only .-> F["evals/"]
```

Every tick the rover **senses → waits for (simulated) inference → fuses → labels hazards → sizes them → plans → drives one step**, then does it again from the new spot. That is the "closed loop" in [`runner.py`](runner.py).

## The one modularity rule

Modules only hand each other the dataclasses in [`types.py`](types.py). Think of them as the plugs between boxes:

| Dataclass | Made by | Used by | What it carries |
|---|---|---|---|
| `SensorFrame` | `adapters.py` (via `sim/` or `real/`) | `perception/` | one snapshot on the grid: elevation, uncertainty (`sigma_m`), `in_view`, `dark` |
| `HazardMap` | `perception/` | `planning/` | `known`, `shadow_blind`, `occluded`, `blind_edge`, `geom_hazard`, plus regions |
| `HazardRegion` + `ClearanceBudget` | `planning/tiers.py` | `planning/planner.py` | one hazard: tier, size, depth guess, how much margin it needs and why |
| `DetourReason` | `planning/planner.py` `explain()` | `viz/`, the README | a plain-language "why it detoured here" line |
| `RunResult` | `runner.py` | `evals/`, `viz/`, scripts | the path, per-tick logs, outcome, final map |

Because of this rule, a new data source (a real rover, a Mars elevation tile, an Earth off-road log) is **one new adapter class**. Nothing downstream changes. That is how the same code ran on both the sim and NASA's POLAR lab data.

## Files and folders

| Path | What it is | Why it exists (what breaks without it) |
|---|---|---|
| [`types.py`](types.py) | data contracts + `GridSpec` (metres ↔ grid cells) | modules get welded together |
| [`config.py`](config.py) | every tunable number, as frozen dataclasses. All `[PLACEHOLDER]` guesses for a ~1 m rover | magic numbers scattered everywhere |
| [`adapters.py`](adapters.py) | `PlatformAdapter` (the plug: `capture`, `check_contact`) + `SimAdapter` | everything downstream is tied to the sim |
| [`runner.py`](runner.py) | the closed loop, `mode="hazard"` or `"baseline"` | nothing moves |
| [`sim/`](sim/) | `[SYNTHETIC]` terrain + shadows, `[SIMULATED]` stereo and mono depth | no cheap, repeatable test world |
| [`perception/`](perception/) | latency layer, `WorldModel` fusion, `NegativeObstacleEstimator` | dark craters read as flat ground |
| [`planning/`](planning/) | size tiers, clearance budgets, cost map, A*, `explain()` | one margin for everything, no reasons |
| [`real/`](real/) | NASA POLAR loader + OpenCV stereo | no test on real images |
| [`viz/`](viz/) | the side-by-side overlay and debug layers | no picture for the demo |
| [`evals/`](evals/) | deterministic checks that read ground truth | "looks fine" instead of numbers |

## Units and frames (quick reference)

- Distances in **metres**, time in **seconds**, angles in **degrees**.
- `x` → grid column, `y` → grid row. `GridSpec.to_cell` / `to_xy` convert.
- `NaN` elevation means "no data". `inf` variance means "no idea". Neither ever means "safe".
- `Sun.azimuth_deg` points **toward** the sun, counter-clockwise from +x (180 = sun in the west).
