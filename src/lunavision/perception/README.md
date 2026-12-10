# `perception/`: from depth samples to "known / blind / hazard"

> The heart of LunaVision. The key rule lives here: **dark + no trusted depth = BLIND, never safe.**

```mermaid
flowchart LR
  F["SensorFrame"] --> L["latency.py<br/>SimulatedLatency<br/>delay, spikes, drops stale frames"]
  L --> W["WorldModel<br/>fuse frames:<br/>mean + variance per cell"]
  W --> N["NegativeObstacleEstimator<br/>known / shadow_blind /<br/>occluded / blind_edge / geom_hazard"]
  N -->|HazardMap| P["planning/"]
  W --> B["BaselineEstimator<br/>(basic map: no 'unknown' at all)"]
```

## The three cell states (the whole project in one picture)

```
  green  = KNOWN safe      trusted depth, gentle slope
  red    = KNOWN hazard    trusted depth, slope too steep
  grey   = UNKNOWN         dark with no trusted depth (shadow_blind)
                           or never in line of sight (occluded)
```

Most simple maps forget grey and paint it green. LunaVision never does.

## What each piece does

| Piece | File | What it does | Why it exists |
|---|---|---|---|
| `SimulatedLatency` | [`latency.py`](latency.py) | stamps each frame with a seeded processing delay. One worker, one "latest frame" slot, so a slow frame makes newer ones wait or get dropped | real depth inference is slow and spiky; the map can go stale while the wheels turn |
| `WorldModel` | [`negative_obstacle.py`](negative_obstacle.py) | fuses frames with **inverse-variance weighting**: a sure measurement counts more than a shaky one, and variance shrinks as views add up | one frame is noisy and partial |
| `NegativeObstacleEstimator` | same | labels every cell `known`, `shadow_blind`, `occluded`, `blind_edge`, `geom_hazard` | turns heights into decisions |
| `shadow_relief_lower_bound` | same | a shadow of length `L` from a sun at elevation `e` means at least `L·tan(e)` of relief | gives a depth guess even where depth is blind |
| `BaselineEstimator` | same | slope threshold on mono depth, no shadow logic | the "basic map" we compare against |

## The switch to know: `trust_dark_depth`

- `False` (v1, default): any dark cell is blind, even if stereo found depth there. Safer, more false alarms.
- `True` (v1.1): use stereo depth inside shadow when its uncertainty is low. On POLAR at sun 270 it cut false alarms 65% → 41% but raised missed drops 6% → 17%. **A trade-off, not a free win.**

## Learner zone

The `known` / `shadow_blind` boolean logic and the shadow-length bound are 🔴 learner-written topics (see [`agents/03-zones.md`](../../../agents/03-zones.md)). Agents coach; they don't rewrite these lines.
