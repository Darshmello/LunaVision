# `sim/`: the fake world `[SYNTHETIC]` `[SIMULATED]`

> A cheap, repeatable world where we know the truth. Nothing here is real lunar data.

```mermaid
flowchart LR
  T["terrain.py<br/>build_terrain()"] -->|TerrainTruth<br/>height, shadow, hazard| S["sensors.py"]
  S --> ST["StereoDepth<br/>blank in shadow,<br/>error grows with range²"]
  S --> MO["MonoDepth<br/>always answers,<br/>guesses 'flat' in shadow"]
  ST & MO -->|SensorFrame| P["perception/"]
  T -. truth only .-> E["evals/"]
```

## What each file does

| File | What it makes | Key idea |
|---|---|---|
| [`terrain.py`](terrain.py) | procedural craters + a trench (`_crater`, `_trench`), sun shadows (`cast_shadows`), slope (`slope_deg`), all bundled into a `TerrainTruth` | a low sun (8° elevation) casts long, black shadows into craters, like near the lunar poles |
| [`sensors.py`](sensors.py) | `visibility` (line of sight from a camera 1.5 m up), `StereoDepth`, `MonoDepth` | you can't see into a hole until you're at its rim, because the rim blocks the view |

## Why two depth sensors?

- **Stereo** finds depth by matching texture between two cameras. No light → no texture → **no answer**. Honest, but leaves a gap.
- **Mono** (here a stand-in, **not** a neural net) always gives *an* answer. In shadow it copies nearby lit ground, so it says "flat". A **confident lie**.

The baseline "basic map" uses mono and drives into the crater. That failure is the whole point of the project.

## Honest limits

- The sim assumed stereo sees **nothing** in shadow. Real POLAR data showed real 12-bit cameras still get depth in 37-58% of shadowed ground (see [`../real/`](../real/)). The sim is pessimistic here.
- `SensorFrame` skips the image → point cloud → grid steps: sensors write straight onto the grid `[SIMPLIFICATION]`.
- To use real elevation data (LOLA for the Moon, HiRISE for Mars), replace `build_terrain` with a loader. Everything downstream only needs a `TerrainTruth`.

## Try it

Change `ScenarioConfig.sun` in [`../config.py`](../config.py) from 8° to 30° elevation and run `python scripts/run_demo.py`. **Predict first:** does the baseline still crash?
