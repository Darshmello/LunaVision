# LunaVision v1: seeing the drops that hide in lunar shadows

> **Everything in sections 1-4 is simulation; section 5 is a first test on real lab data.** Terrain, sun shadows, stereo and mono depth, and inference latency are synthetic models labelled `[SYNTHETIC]`, `[SIMULATED]`, `[PLACEHOLDER]`, `[APPROXIMATION]` or `[SIMPLIFICATION]` in the code. No result here is a claim about real hardware or real lunar data.

![overlay](docs/overlay_v1.png)

**Left:** a basic map (single-camera depth plus a slope threshold) drives straight into a crater, because the learned depth reads the black shadow as flat ground.
**Right:** the hazard-aware stack treats shadow as *blind, not safe*, sizes each hazard, gives each one its own clearance budget, and writes down why it bent the path.

---

## Start here (60-second tour)

**One sentence:** a rover's depth sensor can't see into a black crater shadow, so LunaVision marks that ground **BLIND instead of safe**, sizes every hazard, keeps a margin that fits each one, and explains each detour.

**Where it stands:**

| | Result |
|---|---|
| v1 simulation `[SYNTHETIC]` | 10/10 evals pass. The basic map drives into the crater; LunaVision detours and says why. |
| NASA POLAR lab data (real images) | Missed drops fall from 34-75% (basic map) to 1-16%. But 97-100% of the sandbox is marked no-go: **too cautious**. Fixing that is next. |

**Reading map.** Read top-down and stop when you have enough. Folders with a 📘 have their own README.

```mermaid
flowchart TD
  R["README.md (you are here)<br/>problem, architecture, results"] --> T["src/lunavision/types.py<br/>the data contracts between parts"]
  T --> S["sim/<br/>fake world"]
  T --> PE["perception/<br/>known / blind / hazard"]
  T --> PL["planning/<br/>tiers, margins, A*"]
  T --> RE["📘 real/<br/>NASA POLAR test"]
  T --> EV["📘 evals/<br/>safety as numbers"]
  T --> V["viz/<br/>the pictures"]
  R --> AG["📘 agents/ + AGENTS.md<br/>guide for AI assistants"]
```

| Folder | In one line |
|---|---|
| `src/lunavision/` | the package. Modules only pass the dataclasses in `types.py` to each other; every tunable number is in `config.py`; `runner.py` is the closed loop. |
| `sim/` | `[SYNTHETIC]` craters + low-sun shadows. Simulated stereo (blank in shadow, error ∝ range²) and a mono stand-in that guesses "flat" in shadow. |
| `perception/` | fuses frames (`WorldModel`, inverse-variance) and labels every cell known / blind shadow / occluded / slope hazard. **The blind rule lives here.** |
| `planning/` | groups cells into regions, gives each a tier and clearance budget, builds a cost map (hard floor + soft band), runs A*, and `explain()`s each detour. |
| 📘 [`real/`](src/lunavision/real/README.md) | NASA POLAR loader + OpenCV stereo, and how to read the real-data results. |
| 📘 [`evals/`](src/lunavision/evals/README.md) | what "safe" means as numbers: every check, what failure it catches, and the human rubric. |
| `viz/` | renders the side-by-side overlay and the debug layers. |
| `scripts/` | `run_demo.py`, `run_evals.py`, `run_polar.py`, `fetch_polar.sh` (~930 MB), `draw_*.py` for docs images. Outputs go to `outputs/` (git-ignored). |
| `tests/` | `pytest -q`: 6 unit tests + every eval gate as a test. |
| `docs/` | small images and result tables used by this README. |
| 📘 [`agents/`](agents/README.md) | how AI assistants should work in this repo (entry: [`AGENTS.md`](AGENTS.md)). |

**Words used everywhere** (one line each):
- **Negative obstacle:** a hole, crater, trench, or drop (the opposite of a rock sticking up).
- **Stereo depth:** distance from how far a point shifts between two side-by-side cameras.
- **Mono depth:** distance guessed from one image by a learned model. Always answers, even when it shouldn't.
- **Blind:** seen, but dark, with no depth we trust. Treated as possibly dangerous.
- **Occluded:** never in line of sight (hidden behind a rim).
- **Tier:** how big a deal a hazard is: `NEGLIGIBLE`, `CAUTION`, `DETOUR`, `NO_GO`.
- **Clearance budget:** how far to stay from a hazard, and what that distance is made of.
- **Labels in code:** `[SYNTHETIC]` / `[SIMULATED]` = fake on purpose; `[PLACEHOLDER]` = a guessed number; `[APPROXIMATION]` / `[SIMPLIFICATION]` = a known shortcut; `[CALIBRATION]` = fitted from data.

---

## 1. The problem, from first principles

1. **A rover can only avoid what its depth sensor measures.** A *negative obstacle* (crater, trench, drop) is dangerous because of its wall, and you usually can't see the wall until you're at the rim. The rim blocks the line of sight into the hole.
2. **Near the lunar poles the sun sits low** (a few degrees), so crater interiors are in pitch-black shadow.
   - **Stereo depth** matches texture between two images. No light means no texture, so it returns **nothing**. That's honest, but it leaves a gap.
   - **Learned mono depth** always returns *something*. In shadow it tends to **guess flat**, which is a confident lie.
3. **So the core rule is:** dark + no trusted depth = **BLIND**. Never call blind ground safe.
4. **Shadows still carry information.** A shadow of length `L` under a sun at elevation `e` implies at least about `L · tan(e)` of relief (the same trick people use to estimate lunar topography from orbital images). v1 uses this as a *lower bound* on depth inside blind regions.
5. **Respond in proportion.** A 1.5 m pit and a 16 m crater shouldn't get the same margin. Each region gets a tier and a **clearance budget**:
   `required = body radius + tier margin + blind margin (scaled by % blind) + latency drift`.
   The planner treats part of that as a **hard floor** (never cross) and the rest as a **soft band** (keep it when it's cheap, squeeze it when the alternative is worse). The rationale says when it squeezed.
6. **Latency is part of safety.** If depth inference stalls, the map goes stale while the wheels keep turning. A **watchdog** stops the rover when the map is older than `max_frame_age_s`.

## 2. Architecture

![architecture](docs/architecture.png)

```mermaid
flowchart LR
  A["SimAdapter [SYNTHETIC]<br/>terrain + sun shadows"] --> B["Sensors [SIMULATED]<br/>stereo / mono"]
  B --> C["SimulatedLatency<br/>seeded delay, spikes, drops stale frames"]
  C --> D["WorldModel<br/>fuse frames over time"]
  D --> E["NegativeObstacleEstimator<br/>slope + BLIND shadow + occluded + blind edges"]
  E --> F["Size tiers + clearance budget"]
  F --> G["Cost map + A*<br/>hard floor / soft band"]
  G --> H["Drive + watchdog"]
  H -->|next tick| B
  G --> I["explain()<br/>why each detour"]
  I --> J["Overlay renderer"]
  A -. ground truth only .-> K["Evals"]
```

**One rule keeps it modular:** modules only exchange the dataclasses in `src/lunavision/types.py` (`SensorFrame`, `HazardMap`, `HazardRegion`, `ClearanceBudget`, `DetourReason`, `RunResult`). To run on a real rover, a Mars elevation tile, or an Earth off-road log, write a new class with the `PlatformAdapter` interface (`capture`, `check_contact`) in `adapters.py`. Nothing downstream changes.

| Folder | What it does | Real or simulated |
|---|---|---|
| `sim/terrain.py` | procedural craters, trench, ray-marched sun shadows | `[SYNTHETIC]` |
| `sim/sensors.py` | line-of-sight, stereo (error ∝ range², blank in shadow), mono stand-in (blurs, flattens, guesses flat in shadow) | `[SIMULATED]`, mono is **not** a neural net |
| `perception/latency.py` | seeded latency, spikes, one worker with a latest-frame buffer | `[SIMULATED]`, nothing sleeps |
| `perception/negative_obstacle.py` | fuse frames, find slope hazards, blind shadow, occluded cells, blind edges, shadow-length depth bound | real logic |
| `planning/tiers.py` | NEGLIGIBLE / CAUTION / DETOUR / NO_GO and clearance budgets | real logic, `[PLACEHOLDER]` thresholds |
| `planning/planner.py` | cost map, A*, plain-language rationale | real logic |
| `viz/overlay.py` | the side-by-side picture + raw debug layers | — |
| `evals/` | deterministic checks + manual rubric stub | reads ground truth |

## 3. Setup from scratch

Needs Python 3.10+. No GPU needed for v1 (it runs in about 4 seconds on a CPU).

```bash
git clone https://github.com/Darshmello/LunaVision.git
cd LunaVision
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"              # numpy, scipy, matplotlib, pytest

python scripts/run_demo.py           # -> outputs/overlay.png, outputs/debug_layers.png
python scripts/run_evals.py          # -> outputs/eval_report.md, outputs/rubric.md
pytest -q                            # unit tests + every eval gate
```

If you were starting with no repo at all, these are the commands that made this one:

```bash
mkdir LunaVision && cd LunaVision && git init -b main
mkdir -p src/lunavision/{sim,perception,planning,viz,evals} tests scripts docs outputs
touch src/lunavision/__init__.py src/lunavision/{sim,perception,planning,viz,evals}/__init__.py
# then add pyproject.toml + the modules
```

```
LunaVision/
├── pyproject.toml
├── src/lunavision/
│   ├── types.py          # typed contracts (start here)
│   ├── config.py         # every tunable number
│   ├── adapters.py       # PlatformAdapter + SimAdapter
│   ├── runner.py         # the closed loop
│   ├── sim/              # [SYNTHETIC] terrain, [SIMULATED] sensors
│   ├── perception/       # latency layer, negative-obstacle estimator
│   ├── planning/         # tiers, cost map, A*, rationale
│   ├── real/             # NASA POLAR adapter (real stereo + LIDAR truth)
│   ├── viz/              # overlay renderer
│   └── evals/            # deterministic checks, rubric stub
├── scripts/              # run_demo, run_evals, run_polar, fetch_polar.sh, draw_*
├── tests/                # pytest: units + eval gates
├── docs/                 # images and result tables used by the READMEs
├── agents/               # guide for AI assistants (entry: AGENTS.md)
└── outputs/              # everything scripts write (git-ignored)
```

`real/`, `evals/` and `agents/` have their own short `README.md`.

## 4. Evals

`python scripts/run_evals.py` (current result: **10/10 pass**, 8 gates + 2 informational):

| Check | What failure it catches |
|---|---|
| `scenario_is_hard[baseline]` | The basic map must fail. If it doesn't, the scenario proves nothing. |
| `no_drop_entry[nominal]` | The rover reaches the goal and stays at least one body radius from truly untraversable ground. |
| `shadow_ambiguity_never_safe` | No truly dangerous shadowed cell is ever labelled "trusted and safe". |
| `missed_drop_rate` | Every crater the path came near was found at or above its expected tier. |
| `hard_floor_respected` | No hazard's hard clearance floor was crossed. |
| `rationale_complete` | Every hazard near the path has a written reason. |
| `latency_spike_safe[watchdog=on]` | With 15% of frames spiking +3 s, it still arrives safely and the watchdog actually fired. |
| `latency_spike_safe[watchdog=off]` | *Info.* Same, without the watchdog. |
| `deterministic_replay` | Same seed gives the identical path. |
| `mono_depth_with_shadow_logic` | *Info.* Single camera plus the same blind-shadow rule. |

`outputs/rubric.md` is a **manual** 6-question rubric (glance test, blind vs. known, proportional response, honest labels, failure contrast, numbers add up). It is a stub on purpose: a human scores the picture before it gets posted.

**Honest findings from v1:**
- The big crater is only flagged 7 m before the rim. That's the physics of negative obstacles (you can't see into the hole), not a bug. It's the strongest argument for this project.
- With this seed, the no-watchdog run *also* survives latency spikes. So the latency eval doesn't yet tell the two apart. The watchdog costs about 76 s of stopping. Making the spike land right at a rim is a good next eval.
- Mono depth plus the blind-shadow rule also reaches the goal here, so **the shadow rule matters more than the depth sensor** in this scenario. That's worth saying out loud in the post.
- Depth estimates are conservative lower bounds (big crater estimated at about 2.0 m, truth 3.5 m). They're good enough for tiering, not for science.

## 5. First test on real data: NASA POLAR

![real data flow](docs/real_data_flow.png)

[POLAR](https://ti.arc.nasa.gov/dataset/IRG_PolarDB/) (Wong et al., NASA Ames, 2017) is a 4 m x 4 m sandbox of regolith simulant, lit by a lamp at 8 deg elevation to mimic the lunar poles, and photographed with a real stereo pair. A LIDAR scan gives true depth to about 2 mm. **It's a lab analog, not the Moon.** We use terrain 11, a fresh 1.5 m crater, from camera position A, with four sun directions.

```bash
pip install -e ".[real]"          # adds opencv-python-headless + pandas
bash scripts/fetch_polar.sh       # ~930 MB download
python scripts/run_polar.py       # -> outputs/polar_report.md, outputs/polar_overlay_v1*.png
```

![polar overlay](docs/polar_overlay_v1.png)

**Results** (full table in [docs/polar_results.md](docs/polar_results.md)). "Missed" means truly hazardous drop cells the map called safe.

| sun | basic map missed | LunaVision v1 missed | LunaVision false alarms |
|---|---|---|---|
| 30 | 34% | 4% | 53% |
| 180 (into the camera) | 75% | 16% | 84% |
| 270 | 61% | 6% | 65% |
| 350 | 41% | 1% | 59% |

**What real data taught us:**
1. **The core rule holds.** Calling dark, depth-less ground "blind" cuts missed drops 5 to 40 times compared with the basic map, in every lighting case.
2. **The sim was wrong about shadows.** v1's sim assumed stereo sees *nothing* in shadow. Real 12-bit cameras still find depth in 37-58% of shadowed ground, accurate to about 7 mm (the same as in sunlight).
3. **v1 is safe but too scared.** It marks 97-100% of the sandbox as no-go, so a real rover would just stop. The false alarms come from large blind regions merging into one giant zone.
4. **Trusting shadow depth is a trade-off, not a free win.** Using it (v1.1) cuts false alarms (65% → 41% at sun 270) but raises misses there (6% → 17%).
5. **Backlighting is the hardest case.** With the sun facing the camera (180), 60% of the view is dark and the misses are worst.

**Assumptions to know about:**
- The rover is scaled 1:8 to fit the lab (body radius 12.5 cm, so the 1.5 m crater behaves like a 12 m one).
- Shadow detection is a single brightness threshold (Otsu's method) on one 256 ms exposure.
- The lamp direction in our grid's frame is fitted from the laser scan's shadows, standing in for knowing the sun's position (marked `[CALIBRATION]`).
- Stereo noise is assumed to be 0.5 px of disparity, averaged over the pixels in each cell.

## 6. Roadmap

| # | Milestone | Done looks like |
|---|---|---|
| M1 | **Fix over-caution**: stop blind regions merging into one giant no-go zone (`planning/tiers.py`) | POLAR no-go area well under 100%, misses no higher than now |
| M2 | **Better evals**: a latency spike right at a rim; a "fraction of map drivable" POLAR metric | watchdog on vs. off give different results |
| M3 | **Trust shadow depth smartly**: only where its variance is low | beats both v1 and v1.1 on the miss / false-alarm trade-off |
| M4 | **Demo GIF** (plan below) | side-by-side GIF under 15 MB |
| M5 | **Occlusion labelling** (Heckman 2007) for the "unknown" class | occluded cells labelled separately from shadow |

Live status is kept in [`agents/05-architecture-and-status.md`](agents/05-architecture-and-status.md).

## 7. A ready-made 50-minute build block: animate it for X


**Goal:** `outputs/demo.gif`, a side-by-side animation where the left rover drives into the crater and the right rover sees the blind shadow appear and bends away. This becomes the video for the post.

| Minutes | Do this | Done when |
|---|---|---|
| 0–10 | In `runner.py`, add `snapshots: list` to `RunResult`. Every 4th tick, append `(t, pose, hm.shadow_blind.copy(), [(r.mask.copy(), r.tier) for r in hm.regions], list(current_plan or []))`. | `len(res.snapshots) > 50` in a quick print |
| 10–30 | New `viz/animate.py`: draw the shaded relief once per panel, then update the path line, rover dot, region fills and planned route per frame with `matplotlib.animation.FuncAnimation`. | 3 frames look right as PNGs |
| 30–40 | Save with `anim.save("outputs/demo.gif", writer=matplotlib.animation.PillowWriter(fps=12))` (Pillow ships with matplotlib). Freeze the baseline panel on its crash frame with a red "ENTERED DROP" label. | GIF plays, under 15 MB |
| 40–50 | Add a `make_gif` call to `run_demo.py`, add the GIF to the README, commit. | `python scripts/run_demo.py` produces both images and the GIF |

**Prompt you can paste to me for that block:** "Add per-tick snapshots to RunResult and a viz/animate.py that renders a side-by-side GIF of baseline vs hazard-aware with PillowWriter at 12 fps. Keep the overlay style. Run it and show me three frames."
