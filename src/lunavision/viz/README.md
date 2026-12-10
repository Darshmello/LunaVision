# `viz/`: the pictures

> Plain matplotlib. Turns two `RunResult`s into the demo image.

```mermaid
flowchart LR
  B["baseline RunResult"] --> O["overlay.py<br/>render_overlay()"]
  H["hazard RunResult<br/>+ DetourReasons"] --> O
  T["TerrainTruth<br/>(shaded relief backdrop)"] --> O
  O --> P1["outputs/overlay.png<br/>side-by-side + 'why it detoured'"]
  H --> D["render_debug_layers()"] --> P2["outputs/debug_layers.png<br/>truth, known, blind, occluded, cost"]
```

![overlay](../../../docs/overlay_v1.png)

- **Left panel:** the basic map drives into the crater.
- **Right panel:** the hazard-aware stack. Tier colours: grey `NEGLIGIBLE`, yellow `CAUTION`, orange `DETOUR`, red `NO_GO`. Dashed rings show each region's required clearance.
- **Text box:** the `explain()` lines: clearance kept vs. wanted, and what it's made of.

Made by `python scripts/run_demo.py`. Next up (milestone M4): an animated GIF version for the demo video.
