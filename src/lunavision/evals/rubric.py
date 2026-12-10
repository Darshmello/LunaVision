"""[STUB] Human rubric for the things a deterministic check cannot judge.

Score each 0 / 1 / 2 by looking at outputs/overlay.png. Later this could be
filled by a vision-LLM judge, but v1 deliberately keeps a human in the loop.
"""
from __future__ import annotations

RUBRIC: list[tuple[str, str]] = [
    ("glance_test", "A stranger understands WHY the path bends within 5 seconds, without reading the text box."),
    ("blind_vs_known", "Blind shadow is visibly different from measured hazard (never looks like 'safe ground')."),
    ("proportional_response", "Small pit, medium crater and big crater visibly get different margins."),
    ("honest_labels", "Every simulated/synthetic element is labelled; no number implies real-world validation."),
    ("failure_contrast", "Basic-map failure is obvious and the cause (shadow read as flat) is stated."),
    ("numbers_add_up", "Clearance budget in the text sums correctly and matches the dashed rings."),
]


def template() -> str:
    rows = "\n".join(f"| {k} | {q} | _ / 2 | |" for k, q in RUBRIC)
    return ("# Overlay rubric (manual)\n\n| id | question | score | note |\n|---|---|---|---|\n"
            f"{rows}\n\nPass bar for posting: total >= 10 / 12 and no zeros.\n")
