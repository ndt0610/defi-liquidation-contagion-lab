"""Audit committed Gate 2B deliverables against the frozen protocol."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

import pytest

from scripts.gate2_common import DATA_HASH, MATH_HASH, OUT, PROTOCOL_HASH, ROOT, candidates


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _rows(name: str) -> list[dict[str, str]]:
    with (OUT / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _require_artifacts() -> None:
    if not (OUT / "gate2_manifest.json").exists():
        pytest.skip("Gate 2B artifacts have not yet been generated")


def test_locked_hashes_and_artifact_manifest() -> None:
    _require_artifacts()
    manifest = json.loads((OUT / "gate2_manifest.json").read_text(encoding="utf-8"))
    assert _sha(ROOT / "docs/MATH_SPEC.md") == manifest["math_spec_sha256"] == MATH_HASH
    assert _sha(ROOT / "data/manifest.json") == manifest["data_manifest_sha256"] == DATA_HASH
    assert _sha(ROOT / "docs/EXPERIMENT_PROTOCOL.md") == manifest["experiment_protocol_sha256"] == PROTOCOL_HASH
    frozen_hash = _sha(OUT / "frozen_config.json")
    assert frozen_hash == manifest["frozen_config_sha256"]
    assert frozen_hash == (OUT / "frozen_config.json.sha256").read_text(encoding="ascii").strip()
    for name, digest in manifest["artifact_files"].items():
        assert _sha(OUT / name) == digest, name


def test_csv_shape_schema_and_no_nan() -> None:
    _require_artifacts()
    counts = {"dev_runs.csv": 132, "dev_summary_pareto.csv": 11,
              "heldout_runs.csv": 96, "heldout_holm_stats.csv": 12,
              "heldout_by_family_summary.csv": 12, "sensitivity_runs.csv": 240,
              "historical_stress_runs.csv": 8, "heldout_block_traces.csv": 3840,
              "historical_block_traces.csv": 1920}
    for name, expected in counts.items():
        rows = _rows(name)
        assert len(rows) == expected, name
        assert all("nan" not in str(value).lower() for row in rows for value in row.values()), name
    for name in ("dev_runs.csv", "heldout_runs.csv", "sensitivity_runs.csv", "historical_stress_runs.csv"):
        rows = _rows(name)
        assert all("unsolved_rate" in row and "degenerate_rate" in row for row in rows)
        assert all(float(row["unsolved_rate"]) == 0 and float(row["control_unsolved_rate"]) == 0 for row in rows)


def test_frozen_selection_recomputed_from_all_dev_rows() -> None:
    _require_artifacts()
    dev = _rows("dev_runs.csv")
    frozen = json.loads((OUT / "frozen_config.json").read_text(encoding="utf-8"))
    summary = {row["candidate_id"]: row for row in _rows("dev_summary_pareto.csv")}
    assert len(summary) == 11
    for name in ("M1", "M2", "M3"):
        scores = {}
        for candidate_id, mechanism in candidates():
            if mechanism.name != name:
                continue
            subset = [row for row in dev if row["candidate_id"] == candidate_id]
            assert len(subset) == 12
            mean_d = sum(float(row["net_bad_debt_ratio"]) for row in subset) / 12
            mean_s = sum(float(row["causal_b_spillover_count"]) / 6 for row in subset) / 12
            score = .5 * (mean_d + mean_s)
            assert math.isclose(score, float(summary[candidate_id]["J"]), abs_tol=1e-12)
            scores[candidate_id] = score
        best = min(scores.values())
        assert frozen["selected"][name] == min(k for k, v in scores.items() if v - best <= 1e-12)


def test_holm_recomputed_from_raw_p() -> None:
    _require_artifacts()
    rows = sorted(_rows("heldout_holm_stats.csv"), key=lambda row: int(row["holm_rank"]))
    assert len(rows) == 12
    running = 0.0
    for rank, row in enumerate(rows):
        running = max(running, min(1.0, float(row["raw_p"]) * (12 - rank)))
        assert math.isclose(float(row["holm_adjusted_p"]), running, abs_tol=1e-12)
        assert row["holm_reject_0_05"] == str(running <= .05)


def test_five_nonempty_300dpi_figures() -> None:
    _require_artifacts()
    from PIL import Image

    names = ("dev_pareto_frontier", "heldout_primary_endpoints", "heldout_by_family_tradeoff",
             "sensitivity_ablations", "historical_stress_windows")
    for i, name in enumerate(names, 1):
        path = OUT / "figures" / f"fig{i}_{name}.png"
        assert path.stat().st_size > 0
        with Image.open(path) as img:
            assert img.info["dpi"][0] >= 299
