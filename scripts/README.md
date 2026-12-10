# `scripts/`: the buttons you press

> Each script is a thin wrapper around the package. All outputs land in `outputs/` (git-ignored).

```mermaid
flowchart LR
  subgraph sim ["Simulation [SYNTHETIC]"]
    D["run_demo.py"] --> D1["overlay.png<br/>debug_layers.png"]
    E["run_evals.py"] --> E1["eval_report.md<br/>rubric.md"]
  end
  subgraph real ["Real lab data (NASA POLAR)"]
    F["fetch_polar.sh<br/>~930 MB, ask first"] --> P["run_polar.py"]
    P --> P1["polar_report.md<br/>polar_overlay_v1*.png<br/>polar_results.json"]
  end
  subgraph docs ["README diagrams"]
    A["draw_architecture.py"] --> A1["docs/architecture.png"]
    R["draw_real_data_flow.py"] --> R1["docs/real_data_flow.png"]
  end
```

| Script | What it does | Time | Needs |
|---|---|---|---|
| `run_demo.py` | runs baseline + hazard-aware on the sim, prints the detour reasons, renders the overlay | ~4 s on a CPU | `pip install -e ".[dev]"` |
| `run_evals.py` | runs every check in `evals/`, writes the report, exits non-zero if a gate fails | seconds | same |
| `fetch_polar.sh [dest]` | downloads terrain 11 of POLAR and unzips only what we need into `data/polar/` | download-bound | `curl`, `unzip`. **~930 MB: ask the repo owner before running it on their machine** |
| `run_polar.py` | runs v1 and v1.1 (`trust_dark_depth`) on 4 sun angles and scores them against LIDAR | a few minutes | `pip install -e ".[real]"` + the POLAR data |
| `draw_architecture.py` | redraws the architecture image | seconds | matplotlib |
| `draw_real_data_flow.py` | redraws the real-data flow image | seconds | matplotlib |

`run_polar.py` options: `--data <folder>` (default `data/polar/Terrain11_FreshCrater`), `--exposure 256`, `--main-sun Sun_270` (which sun angle gets the overlay picture).

To update a docs image, run its `draw_*` script, then copy the result from `outputs/` to `docs/` only if it's a small image used by a README.
