"""pytest wrapper: every gate check from the eval harness becomes a test."""
import pytest

from lunavision.evals.checks import run_all

RESULTS, _ = run_all()


@pytest.mark.parametrize("res", [r for r in RESULTS if r.gate], ids=lambda r: r.name)
def test_gate(res):
    assert res.passed, f"{res.name}: {res.detail}"
