"""Fetch checksum-verified public CEX candles and bounded Ethereum block windows.

Run from the repository root with ``.venv/Scripts/python scripts/fetch_historical_data.py``.
No raw payload is tracked by Git. The JSON manifest is the reproducibility record.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "manifest.json"
BASE = "https://data.binance.vision/data/spot/monthly/klines"
PERIODS = ("2022-11", "2024-08")
SYMBOLS = ("ETHUSDT", "BTCUSDT")
RPC_DEFAULT = "https://ethereum-rpc.publicnode.com"
RETRY_EVENTS: list[dict[str, object]] = []


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def request(session: requests.Session, method: str, url: str, **kwargs: object) -> requests.Response:
    last: Exception | None = None
    for attempt in range(6):
        response: requests.Response | None = None
        try:
            response = session.request(method, url, timeout=40, **kwargs)
            if response.status_code in (429, 500, 502, 503, 504):
                raise RuntimeError(f"transient HTTP {response.status_code}: {url}")
            response.raise_for_status()
            return response
        except (requests.RequestException, RuntimeError) as exc:
            last = exc
            RETRY_EVENTS.append({"url": url, "attempt": attempt + 1, "http_status": response.status_code if response else None,
                                 "error": str(exc), "utc": utc_now()})
            if response is not None and 400 <= response.status_code < 500 and response.status_code != 429:
                break
            if attempt == 5:
                break
            time.sleep(min(0.5 * 2**attempt, 8.0))
    raise RuntimeError(f"request failed after retries: {url}: {last}")


def fetch_zip(session: requests.Session, period: str, symbol: str, expected_sha256: str | None = None) -> dict[str, object]:
    name = f"{symbol}-5m-{period}.zip"
    url = f"{BASE}/{symbol}/5m/{name}"
    archive = request(session, "GET", url).content
    published = request(session, "GET", url + ".CHECKSUM").text.strip()
    match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?" + re.escape(name), published)
    if not match:
        raise ValueError(f"unexpected publisher checksum format for {name}: {published!r}")
    digest = sha256(archive)
    if digest != match.group(1).lower():
        raise ValueError(f"SHA-256 mismatch for {name}: {digest} != {match.group(1)}")
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"archive changed since locked manifest: {name}: {digest} != {expected_sha256}")
    if not zipfile.is_zipfile(io.BytesIO(archive)):
        raise ValueError(f"invalid ZIP payload: {name}")
    path = RAW / name
    path.write_bytes(archive)
    return {
        "kind": "binance_spot_5m", "symbol": symbol, "period": period,
        "url": url, "checksum_url": url + ".CHECKSUM", "file": str(path.relative_to(ROOT)).replace("\\", "/"),
        "bytes": len(archive), "sha256": digest, "publisher_sha256": match.group(1).lower(),
        "downloaded_utc": utc_now(), "timestamp_unit": "milliseconds",
    }


def worst_hour_end_ms(path: Path) -> tuple[int, float]:
    """Earliest largest 12-candle close-to-close drawdown within the monthly archive."""
    with zipfile.ZipFile(path) as archive:
        with archive.open(archive.namelist()[0]) as binary:
            rows = list(csv.reader(io.TextIOWrapper(binary, encoding="utf-8")))
    candles = [(int(row[0]), float(row[4])) for row in rows if row]
    if len(candles) < 13:
        raise ValueError(f"not enough candles in {path}")
    best: tuple[float, int] | None = None
    for i in range(12, len(candles)):
        ratio = candles[i][1] / candles[i - 12][1] - 1.0
        candidate = (ratio, candles[i][0])
        if best is None or candidate < best:
            best = candidate
    assert best is not None
    return best[1], best[0]


def rpc(session: requests.Session, endpoint: str, calls: list[dict[str, object]]) -> list[dict[str, object]]:
    payload: object = calls if len(calls) > 1 else calls[0]
    response = request(session, "POST", endpoint, json=payload, headers={"Content-Type": "application/json"})
    result = response.json()
    answers = result if isinstance(result, list) else [result]
    by_id = {item["id"]: item for item in answers}
    if set(by_id) != {call["id"] for call in calls}:
        raise ValueError("RPC batch returned missing/extra IDs")
    ordered = [by_id[call["id"]] for call in calls]
    for answer in ordered:
        if "error" in answer or answer.get("result") is None:
            raise RuntimeError(f"RPC error: {answer.get('error', 'null result')}")
    return [answer["result"] for answer in ordered]


def block(session: requests.Session, endpoint: str, number: int | str) -> dict[str, object]:
    tag = hex(number) if isinstance(number, int) else number
    return rpc(session, endpoint, [{"jsonrpc": "2.0", "method": "eth_getBlockByNumber", "params": [tag, False], "id": 1}])[0]


def block_at_or_after(session: requests.Session, endpoint: str, timestamp: int) -> int:
    lo = 15_500_000  # PublicNode's observed oldest available block in Gate 0.
    hi = int(block(session, endpoint, "latest")["number"], 16)
    if timestamp > int(block(session, endpoint, hi)["timestamp"], 16):
        raise ValueError("target timestamp is later than latest block")
    if timestamp < int(block(session, endpoint, lo)["timestamp"], 16):
        raise ValueError("target timestamp precedes provider's available history")
    while lo < hi:
        mid = (lo + hi) // 2
        if int(block(session, endpoint, mid)["timestamp"], 16) < timestamp:
            lo = mid + 1
        else:
            hi = mid
    return lo


def fetch_window(session: requests.Session, endpoint: str, period: str, count: int, peak_ms: int,
                 drawdown: float, expected_sha256: str | None = None) -> dict[str, object]:
    center = block_at_or_after(session, endpoint, peak_ms // 1000)
    start = center - count // 2
    end = start + count - 1
    records: list[dict[str, int]] = []
    for offset in range(0, count, 10):
        nums = list(range(start + offset, min(end + 1, start + offset + 10)))
        calls = [{"jsonrpc": "2.0", "method": "eth_getBlockByNumber", "params": [hex(n), False], "id": n} for n in nums]
        for raw in rpc(session, endpoint, calls):
            records.append({key: int(raw[field], 16) for key, field in (
                ("block_number", "number"), ("timestamp_utc", "timestamp"),
                ("base_fee_per_gas_wei", "baseFeePerGas"), ("gas_used", "gasUsed"), ("gas_limit", "gasLimit")
            )})
        time.sleep(0.1)
    if [row["block_number"] for row in records] != list(range(start, end + 1)):
        raise AssertionError("RPC window is not contiguous")
    path = RAW / f"ethereum_blocks_{period}.jsonl"
    payload = "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in records).encode()
    if expected_sha256 is not None and sha256(payload) != expected_sha256:
        raise ValueError(f"block window changed since locked manifest: {period}: {sha256(payload)} != {expected_sha256}")
    path.write_bytes(payload)
    return {
        "kind": "ethereum_block_window", "period": period, "rpc_url": endpoint,
        "selection": f"earliest minimum ETHUSDT 5m close-to-close 12-candle return; center nearest block at/after end candle; {count} contiguous blocks centered",
        "shock_end_utc": datetime.fromtimestamp(peak_ms / 1000, timezone.utc).isoformat(),
        "one_hour_return": drawdown, "center_block": center, "start_block": start, "end_block": end,
        "first_block_utc": datetime.fromtimestamp(records[0]["timestamp_utc"], timezone.utc).isoformat(),
        "last_block_utc": datetime.fromtimestamp(records[-1]["timestamp_utc"], timezone.utc).isoformat(),
        "record_count": len(records), "file": str(path.relative_to(ROOT)).replace("\\", "/"),
        "bytes": len(payload), "sha256": sha256(payload), "downloaded_utc": utc_now(),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rpc", default=RPC_DEFAULT)
    parser.add_argument("--count", type=int, default=300)
    args = parser.parse_args()
    if not 300 <= args.count <= 600:
        parser.error("--count must be within 300..600")
    RAW.mkdir(parents=True, exist_ok=True)
    existing = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else None
    locked = existing if existing and not existing.get("errors") and len(existing.get("entries", [])) == 6 else None
    locked_hashes = {entry["file"]: entry["sha256"] for entry in locked["entries"]} if locked else {}
    manifest: dict[str, object] = {
        "schema_version": 1, "created_utc": utc_now(), "rpc_provider": args.rpc,
        "scope": "CEX/USDT shock input plus Ethereum mainnet block headers; not AMM or oracle observations",
        "entries": [], "errors": [], "retry_events": RETRY_EVENTS,
    }
    with requests.Session() as session:
        for period in PERIODS:
            price_paths: dict[str, Path] = {}
            for symbol in SYMBOLS:
                try:
                    expected = locked_hashes.get(f"data/raw/{symbol}-5m-{period}.zip")
                    if locked is not None and expected is None:
                        raise ValueError("archive not recorded in locked manifest")
                    entry = fetch_zip(session, period, symbol, expected)
                    manifest["entries"].append(entry)
                    price_paths[symbol] = ROOT / entry["file"]
                    print(f"verified {entry['file']} {entry['sha256']}", flush=True)
                except Exception as exc:
                    manifest["errors"].append({"period": period, "symbol": symbol, "error": str(exc), "utc": utc_now()})
                    print(f"ERROR {period} {symbol}: {exc}", flush=True)
            if "ETHUSDT" in price_paths:
                try:
                    peak_ms, drawdown = worst_hour_end_ms(price_paths["ETHUSDT"])
                    expected = locked_hashes.get(f"data/raw/ethereum_blocks_{period}.jsonl")
                    if locked is not None and expected is None:
                        raise ValueError("block window not recorded in locked manifest")
                    entry = fetch_window(session, args.rpc, period, args.count, peak_ms, drawdown, expected)
                    manifest["entries"].append(entry)
                    print(f"verified blocks {entry['start_block']}..{entry['end_block']} {entry['sha256']}", flush=True)
                except Exception as exc:
                    manifest["errors"].append({"period": period, "source": "rpc", "error": str(exc), "utc": utc_now()})
                    print(f"ERROR {period} RPC: {exc}", flush=True)
            if locked is None:
                MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if manifest["errors"]:
        raise SystemExit("fetch incomplete; inspect manifest errors")
    if locked is None:
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        locked["last_verified_utc"] = utc_now()
        locked["retry_events"] = RETRY_EVENTS
        MANIFEST.write_text(json.dumps(locked, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
