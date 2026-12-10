"""Run all deterministic checks and write outputs/eval_report.md (+ rubric template)."""
from __future__ import annotations

import sys
from pathlib import Path

from lunavision.evals.checks import run_all
from lunavision.evals.rubric import template

OUT = Path(__file__).resolve().parents[1] / "outputs"


def main() -> int:
    results, _ = run_all()
    lines = ["# Eval report [SYNTHETIC scenario]\n", "| check | gate | result | value | threshold | detail |", "|---|---|---|---|---|---|"]
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        lines.append(f"| {r.name} | {'gate' if r.gate else 'info'} | {status} | {r.value} | {r.threshold} | {r.detail} |")
        print(f"{status:4}  {'gate' if r.gate else 'info'}  {r.name:42} {r.detail}")
    OUT.mkdir(exist_ok=True)
    (OUT / "eval_report.md").write_text("\n".join(lines) + "\n")
    (OUT / "rubric.md").write_text(template())
    failed = [r.name for r in results if r.gate and not r.passed]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed. Gate failures: {failed or 'none'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
