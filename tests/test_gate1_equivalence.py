"""Machine-precision output regression against the untouched Gate 1 commit."""

from __future__ import annotations

import json
import math
from pathlib import Path

from reference_builder import build_cases


REFERENCE = Path(__file__).with_name("fixtures") / "gate1_reference_snapshot.json"


def assert_same(reference, current, path: str = "root") -> None:
    if isinstance(reference, dict):
        assert isinstance(current, dict) and reference.keys() == current.keys(), path
        for key in reference:
            assert_same(reference[key], current[key], f"{path}.{key}")
    elif isinstance(reference, list):
        assert isinstance(current, list) and len(reference) == len(current), path
        for index, (old, new) in enumerate(zip(reference, current, strict=True)):
            assert_same(old, new, f"{path}[{index}]")
    elif isinstance(reference, float):
        assert isinstance(current, (float, int)) and math.isclose(reference, current, rel_tol=0, abs_tol=1e-12), path
    else:
        assert reference == current, path


def test_full_state_receipts_payoffs_and_equilibria_match_gate1_reference() -> None:
    locked = json.loads(REFERENCE.read_text(encoding="utf-8"))
    assert locked["reference_commit"] == "c237f5a"
    current = build_cases()
    assert_same(locked["cases"], current)
