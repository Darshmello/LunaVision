# `tests/`

```bash
pytest -q        # 14 tests (6 unit + 8 eval gates), a few seconds, no GPU or data download needed
```

| File | What it checks |
|---|---|
| [`test_units.py`](test_units.py) | small pieces with hand-checkable answers: tiers grow with size, a 1 m wall under a 10° sun casts a ~5.7 m shadow, the shadow-length depth bound, latency is seeded and drops stale frames, A* goes around a wall |
| [`test_evals.py`](test_evals.py) | turns every **gate** check in [`src/lunavision/evals/`](../src/lunavision/evals/) into a pytest test, so a safety regression fails CI |

**Unit test vs. eval:** a unit test asks "does this function do what I think?" An eval asks "does the whole rover behave safely in this world?" Both matter. A function can be correct while the system still drives into a crater.

The POLAR real-data run is **not** in the test suite, because it needs a ~930 MB download.
