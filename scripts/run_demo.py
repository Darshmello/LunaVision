"""Run the shadowed-crater scenario end to end and render the overlay.

    python scripts/run_demo.py            # writes outputs/overlay.png + outputs/debug_layers.png
"""
from __future__ import annotations

import time
from pathlib import Path

from lunavision.adapters import SimAdapter
from lunavision.config import RunConfig
from lunavision.runner import run
from lunavision.viz.overlay import render_debug_layers, render_overlay

OUT = Path(__file__).resolve().parents[1] / "outputs"


def main() -> None:
    cfg = RunConfig()
    adapter = SimAdapter(cfg)
    t0 = time.time()
    baseline = run(cfg, "baseline", adapter=SimAdapter(cfg))
    hazard = run(cfg, "hazard", adapter=adapter)
    print(f"[sim] baseline: {baseline.outcome} | hazard-aware: {hazard.outcome} | {time.time() - t0:.1f}s")
    for k, r in enumerate(hazard.reasons, 1):
        print(f"  ({k}) " + r.text.replace("\n", "\n      "))
    print("[out]", render_overlay(adapter.truth, cfg, baseline, hazard, OUT / "overlay.png"))
    print("[out]", render_debug_layers(adapter.truth, cfg, hazard, OUT / "debug_layers.png"))


if __name__ == "__main__":
    main()
