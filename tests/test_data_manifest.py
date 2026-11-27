from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_locked_data_manifest_matches_downloads() -> None:
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["errors"] == []
    assert len(manifest["entries"]) == 6
    for entry in manifest["entries"]:
        path = ROOT / entry["file"]
        assert path.exists(), f"run fetch script first: {path}"
        payload = path.read_bytes()
        assert len(payload) == entry["bytes"]
        assert hashlib.sha256(payload).hexdigest() == entry["sha256"]
        if entry["kind"] == "binance_spot_5m":
            assert entry["sha256"] == entry["publisher_sha256"]
        else:
            rows = [json.loads(line) for line in payload.splitlines()]
            assert len(rows) == entry["record_count"] == 300
            assert [row["block_number"] for row in rows] == list(range(entry["start_block"], entry["end_block"] + 1))
            assert all(row["base_fee_per_gas_wei"] >= 0 for row in rows)
