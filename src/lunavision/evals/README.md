# `evals/`: what "safe" and "good" mean, as numbers

> The rover code never reads ground truth. **Only the evals do.** That's what makes them a fair referee.

```mermaid
flowchart LR
  T["TerrainTruth<br/>(the real answer)"] --> C["checks.py<br/>run_all()"]
  R["RunResult<br/>(what the rover did)"] --> C
  C --> G["gate checks<br/>must pass"]
  C --> I["info checks<br/>reported only"]
  G --> P["tests/test_evals.py<br/>(pytest fails if a gate fails)"]
  G & I --> O["outputs/eval_report.md"]
  RB["rubric.py<br/>human scores the picture"] --> O2["outputs/rubric.md"]
```

## The checks (current: 10/10 pass)

| Check | Gate? | What failure it catches |
|---|---|---|
| `scenario_is_hard[baseline]` | gate | the basic map must fail, or the scenario proves nothing |
| `no_drop_entry[nominal]` | gate | reaches the goal and stays a body radius from truly dangerous ground |
| `shadow_ambiguity_never_safe` | gate | no dangerous shadowed cell is ever labelled "trusted and safe" |
| `missed_drop_rate` | gate | every crater near the path found at or above its expected tier |
| `hard_floor_respected` | gate | no hard clearance floor crossed |
| `rationale_complete` | gate | every nearby hazard has a written reason |
| `latency_spike_safe[watchdog=on]` | gate | with 15% of frames spiking +3 s, still safe and the watchdog fired |
| `latency_spike_safe[watchdog=off]` | info | same, no watchdog |
| `deterministic_replay` | gate | same seed → identical path |
| `mono_depth_with_shadow_logic` | info | single camera + the same blind-shadow rule |

## The human rubric ([`rubric.py`](rubric.py))

Six questions scored 0/1/2 by a person looking at `outputs/overlay.png` (glance test, blind vs. known, proportional response, honest labels, failure contrast, numbers add up). Pass bar for posting: ≥ 10/12 and no zeros. It's a stub on purpose: a human checks the picture before it goes public.

## Known gap

With this seed, the watchdog-off run also survives, so the latency eval can't yet tell the two apart. A spike that lands right at a crater rim would fix that (milestone M2).

## Run it

```bash
python scripts/run_evals.py   # prints each check, writes outputs/eval_report.md + rubric.md
pytest -q                     # every gate check is also a test
```

## Learner zone

Designing a new eval (what failure it catches, what threshold, why) is 🔴 learner-written. Agents can scaffold the test, not decide the logic.
