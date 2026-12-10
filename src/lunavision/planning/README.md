# `planning/`: size the hazards, then pick a path

> Turns a `HazardMap` into a path, and writes down **why** each detour happened.

```mermaid
flowchart LR
  H["HazardMap"] --> R["tiers.py build_regions()<br/>group cells into regions"]
  R --> C["classify()<br/>NEGLIGIBLE / CAUTION / DETOUR / NO_GO"]
  C --> B["ClearanceBudget<br/>body + tier + blind + lag"]
  B --> M["planner.py build_costmap()<br/>hard floor = wall<br/>soft band = costly"]
  M --> A["astar()<br/>cheapest path"]
  A --> X["explain()<br/>DetourReason per hazard"]
```

## Respond in proportion

A 1.5 m pit and a 16 m crater should not get the same margin. Each region gets a **tier**:

| Tier | Meaning | Extra margin (`PlannerConfig.tier_margin_m`) |
|---|---|---|
| `NEGLIGIBLE` | drive over it | 0.0 m |
| `CAUTION` | avoid the cells, tight is fine | 0.3 m |
| `DETOUR` | real drop, keep a comfortable margin | 1.0 m |
| `NO_GO` | big, deep, or big-and-blind: wide arc | 2.0 m |

## The clearance budget

```
required = footprint (body radius)
         + tier margin
         + shadow margin × fraction of the region that is blind
         + speed × p95 latency (how far you drift while the map is late)
```

```
      hazard │ hard floor │   soft band    │ free ground
             │ (lethal,   │ (cost rises    │
             │  never)    │  toward edge)  │
             0     footprint+lag     required_m
             (NO_GO adds its tier margin to the hard floor)
```

The planner keeps the full margin when it's cheap and only squeezes into the soft band when the alternative is worse. `explain()` says when it squeezed.

## Files

| File | Main functions |
|---|---|
| [`tiers.py`](tiers.py) | `build_regions` (label connected hazard + blind cells, fill holes, estimate depth from measured relief or the shadow bound), `classify` |
| [`planner.py`](planner.py) | `hard_floor_m`, `build_costmap`, `astar` (8-connected, straight-line heuristic), `plan`, `explain` |

## Open problem (milestone M1)

On real POLAR data, `build_regions` merges large blind areas into **one giant region**, so 97-100% of the sandbox becomes `NO_GO` and a real rover would just stop. Fixing that without raising missed drops is the next milestone, and it's 🔴 learner-written (see [`agents/05-architecture-and-status.md`](../../../agents/05-architecture-and-status.md)).
