# Architecture and current status

> The system diagram, why each part exists, commands, results so far, and the milestones ahead. Update the status section when the project changes. Part of the agent guide. The entry point is [AGENTS.md](../AGENTS.md).

## 9. The architecture (keep this in your head)

```mermaid
flowchart LR
  A["PlatformAdapter<br/>SimAdapter [SYNTHETIC] or POLAR [REAL lab data]"] --> B["Sensors<br/>stereo / mono depth"]
  B --> C["SimulatedLatency<br/>delay, spikes, stale frames"]
  C --> D["WorldModel<br/>fuse frames → height grid + variance"]
  D --> E["NegativeObstacleEstimator<br/>known / BLIND shadow / occluded / slope hazard"]
  E --> F["Tiers + ClearanceBudget<br/>NEGLIGIBLE / CAUTION / DETOUR / NO_GO"]
  F --> G["Costmap + A*<br/>hard floor / soft band"]
  G --> H["Drive + watchdog"]
  H -->|next tick| B
  G --> I["explain()<br/>why each detour"]
  I --> J["Overlay / GIF"]
  A -. ground truth only .-> K["Evals"]
```

**Why each box exists** (what breaks without it):

| Box | Why it exists | Delete it and... |
|---|---|---|
| `adapters.py` `PlatformAdapter` | One plug for sim, lab data, a real rover, Mars tiles | everything downstream is welded to the sim |
| `sim/` | Cheap, repeatable worlds with known truth | no way to test before real data |
| `perception/latency.py` | Real inference is slow and spiky | you plan on stale maps and never notice |
| `WorldModel` | One frame is noisy and partial | the map flickers, distant hazards vanish |
| `NegativeObstacleEstimator` | Turns heights into known / blind / hazard | dark craters read as flat, rover drives in |
| `tiers.py` | Proportional response | one margin is either too scared or too brave |
| `planner.py` | Turns costs into a path + reasons | no motion, no "why it detoured" |
| `evals/` | Turns "looks fine" into numbers | regressions slip in silently |

**The one modularity rule:** modules talk only through dataclasses in `src/lunavision/types.py` (`SensorFrame`, `HazardMap`, `HazardRegion`, `ClearanceBudget`, `DetourReason`, `RunResult`). Keep it that way. New platform = new adapter class, nothing else changes.

**Repo map:**

```
src/lunavision/
  types.py       contracts (start here)      config.py   every tunable number
  adapters.py    PlatformAdapter + SimAdapter runner.py   the closed loop
  sim/           terrain + sun shadows, simulated stereo/mono
  perception/    latency layer, WorldModel, NegativeObstacleEstimator
  planning/      tiers + budgets, costmap, A*, explain()
  real/          NASA POLAR loader + OpenCV stereo
  viz/           overlay renderer
  evals/         deterministic checks, manual rubric stub
scripts/         run_demo, run_evals, run_polar, fetch_polar.sh, draw_*
tests/           pytest: unit tests + eval gates
docs/            README images, polar_results.md
```

**Commands:**

```bash
pip install -e ".[dev]"          # core + pytest
python scripts/run_demo.py       # outputs/overlay.png, debug_layers.png
python scripts/run_evals.py      # outputs/eval_report.md (currently 10/10)
pytest -q
pip install -e ".[real]"         # opencv + pandas, for POLAR
bash scripts/fetch_polar.sh      # ~930 MB: ASK THE OWNER FIRST
python scripts/run_polar.py      # outputs/polar_report.md
```

---

## 10. Where the project is now (update this when it changes)

**Done:**
- **v1 synthetic sim.** Procedural craters + trench, ray-marched sun shadows at 8° elevation, simulated stereo (blank in shadow, error ∝ range²) and a mono stand-in that guesses flat in shadow. Evals: **10/10 pass**. The basic map drives into the crater; the hazard stack detours and explains why.
- **First real-data test: NASA POLAR** (lab sandbox, terrain 11 fresh crater, camera position A, 4 sun angles, rover scaled 1:8, LIDAR truth).
  - Missed drop cells: **basic map 34-75%, LunaVision v1 1-16%.** The blind-shadow rule holds on real data.
  - But v1 is **over-cautious: 97-100% of the sandbox is no-go.** A real rover would just stop. Cause: large blind regions merge into one giant region in `build_regions`.
  - The sim was wrong about shadows: real 12-bit stereo finds depth in 37-58% of shadowed ground, ~7 mm error.
  - Trusting shadow depth (v1.1, `trust_dark_depth=True`) cuts false alarms (65% → 41% at sun 270) but raises misses (6% → 17%). A trade-off, not a free win.

**Known gaps:**
- The latency spike eval doesn't separate watchdog on vs. off with this seed.
- Depth estimates are conservative lower bounds (big crater ~2.0 m vs. 3.5 m truth).

**Milestones ahead (suggested order, check with the learner):**

| # | Milestone | Zone | Ladder rungs |
|---|---|---|---|
| M1 | **Fix over-caution**: stop blind regions merging into one giant no-go zone, without raising misses. Measure on POLAR. | 🔴 | 6, 7, 9 |
| M2 | **Better evals**: a latency eval where the spike lands at a rim; a POLAR "fraction of map drivable" metric next to misses. | 🔴 | 9 |
| M3 | **Trust shadow depth smartly**: trust dark depth only where its variance is low, not all or nothing. | 🔴/🟡 | 3, 9 |
| M4 | **Demo GIF** for X (README section 6 has a 50-minute plan). | 🟢 | 8 |
| M5 | **Occlusion labeling reimplementation** (Heckman 2007) for the "unknown" class. | 🟡 | 6 |
