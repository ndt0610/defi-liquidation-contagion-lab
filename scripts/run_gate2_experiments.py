"""Execute the frozen Gate 2B protocol in strictly ordered phases."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import time
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

from defi_contagion.mechanisms import Mechanism
from scripts.gate2_common import (DATA_HASH, MATH_HASH, OUT, PRIMARY, PROTOCOL_HASH, ROOT,
                                  candidates, read_csv, run_pair, scenario_historical,
                                  scenario_synthetic, seed_for, sha, verify_locked, write_csv)

PHASES = ("dev", "heldout", "sensitivity", "historical", "plots", "manifest")
RUNTIME = OUT / "runtime_log.json"


def load_runtime() -> dict:
    if RUNTIME.exists():
        return json.loads(RUNTIME.read_text(encoding="utf-8"))
    return {"protocol_sha256": PROTOCOL_HASH, "logical_cores": os.cpu_count(),
            "workers": 1, "phases_seconds": {}, "total_seconds": 0.0, "unsolved_count": 0}


def save_runtime(data: dict) -> None:
    data["total_seconds"] = sum(data["phases_seconds"].values())
    RUNTIME.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def deadline(runtime: dict) -> float:
    left = 900.0 - runtime["total_seconds"]
    if left <= 0:
        raise TimeoutError("Gate 2B 15-minute budget already spent")
    return time.perf_counter() + left


def expected_previous(phase: str) -> None:
    index = PHASES.index(phase)
    if index == 0:
        if (OUT / "dev_runs.csv").exists():
            raise RuntimeError("Dev already run; refusing second execution")
        return
    runtime = load_runtime()
    missing = [x for x in PHASES[:index] if x not in runtime["phases_seconds"]]
    if missing:
        raise RuntimeError(f"phase order violation, missing {missing}")
    if phase in runtime["phases_seconds"]:
        raise RuntimeError(f"phase {phase} already executed; refusing rerun")


def locked_mechanisms() -> list[tuple[str, Mechanism]]:
    frozen_path = OUT / "frozen_config.json"
    sidecar = (OUT / "frozen_config.json.sha256").read_text(encoding="ascii").strip().upper()
    if sha(frozen_path) != sidecar:
        raise RuntimeError("frozen config SHA-256 mismatch")
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    if frozen["protocol_sha256"] != PROTOCOL_HASH:
        raise RuntimeError("wrong frozen protocol")
    selected = frozen["selected"]
    grid = dict(candidates())
    return [("M0", grid["M0"])] + [(name, grid[selected[name]]) for name in ("M1", "M2", "M3")]


def paired_row(scenario, candidate_id, mechanism, stop, **kwargs) -> tuple[dict, list[dict]]:
    row, traces = run_pair(scenario, mechanism, deadline=stop, **kwargs)
    row.update({"split": scenario.split, "family": scenario.family, "scenario_index": scenario.index,
                "scenario_id": scenario.scenario_id, "seed": scenario.seed,
                "candidate_id": candidate_id, "mechanism": mechanism.name})
    for trace in traces:
        trace.update({"split": scenario.split, "family": scenario.family,
                      "scenario_index": scenario.index, "candidate_id": candidate_id,
                      "mechanism": mechanism.name})
    if row.get("pair_unsolved_count", 0):
        raise RuntimeError("unsolved path, phase aborted")
    return row, traces


def require_complete(rows: list[dict]) -> None:
    bad = [row for row in rows if row.get("error") or float(row.get("unsolved_rate", 0)) > 0 or
           float(row.get("control_unsolved_rate", 0)) > 0]
    if bad:
        raise RuntimeError(f"{len(bad)} unsolved rows; stop before inference")


def dev(stop: float) -> None:
    rows = []
    for i in range(12):
        scenario = scenario_synthetic("dev", "Dev", i)
        for candidate_id, mechanism in candidates():
            row, _ = paired_row(scenario, candidate_id, mechanism, stop)
            rows.append(row)
        print(f"Dev {i+1}/12 completed", flush=True)
    write_csv(OUT / "dev_runs.csv", rows)
    require_complete(rows)
    by_candidate = []
    for candidate_id, mechanism in candidates():
        subset = [row for row in rows if row["candidate_id"] == candidate_id]
        d = statistics.mean(row["net_bad_debt_ratio"] for row in subset)
        s = statistics.mean(row["causal_b_spillover_count"] / 6 for row in subset)
        by_candidate.append({"candidate_id": candidate_id, "mechanism": mechanism.name,
                             "mean_d": d, "mean_s": s, "J": .5 * (d + s)})
    selected = {name: min((row for row in by_candidate if row["mechanism"] == name),
                          key=lambda row: (round(row["J"] / 1e-12), row["candidate_id"]))["candidate_id"]
                for name in ("M1", "M2", "M3")}
    # Ties within 1e-12 are resolved by candidate ID, including near a bin boundary.
    for name in selected:
        subset = [row for row in by_candidate if row["mechanism"] == name]
        best = min(row["J"] for row in subset)
        selected[name] = min(row["candidate_id"] for row in subset if row["J"] - best <= 1e-12)
    rank_order = sorted(by_candidate, key=lambda row: (row["J"], row["candidate_id"]))
    for row in by_candidate:
        row["is_pareto"] = not any(
            other is not row and other["mean_d"] <= row["mean_d"] and other["mean_s"] <= row["mean_s"] and
            (row["mean_d"] - other["mean_d"] > 1e-12 or row["mean_s"] - other["mean_s"] > 1e-12)
            for other in by_candidate)
        row["selected_for_mechanism"] = row["candidate_id"] == ("M0" if row["mechanism"] == "M0" else selected[row["mechanism"]])
        row["rank_by_J"] = rank_order.index(row) + 1
    write_csv(OUT / "dev_summary_pareto.csv", by_candidate)
    code_paths = ("src/defi_contagion/simulator.py", "src/defi_contagion/spe_solver.py",
                  "src/defi_contagion/parallel.py", "scripts/gate2_common.py",
                  "scripts/run_gate2_experiments.py", "scripts/plot_gate2_figures.py")
    frozen = {"status": "frozen_after_dev_before_heldout", "protocol_sha256": PROTOCOL_HASH,
              "math_spec_sha256": MATH_HASH, "data_manifest_sha256": DATA_HASH,
              "gate1_commit": "c237f5a", "code_files_sha256": {p: sha(ROOT / p) for p in code_paths},
              "seed_rule": "first_64_bits_sha256_utf8_gate2-v1|split|family|index",
              "python": "3.12.10", "selected": selected,
              "parameters": {name: vars(dict(candidates())[candidate_id]) for name, candidate_id in selected.items()},
              "selection_rule": "minimum J within 1e-12 then lexicographic candidate ID"}
    path = OUT / "frozen_config.json"
    path.write_text(json.dumps(frozen, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "frozen_config.json.sha256").write_text(sha(path) + "\n", encoding="ascii")
    print(f"FROZEN_CONFIG_SHA256={sha(path)} selected={selected}", flush=True)


def _stats(rows: list[dict]) -> list[dict]:
    by_id = {(x["family"], int(x["scenario_index"]), x["mechanism"]): x for x in rows}
    result = []
    for endpoint in PRIMARY:
        boot_seed = int.from_bytes(hashlib.sha256(f"gate2-v1|bootstrap|{endpoint}".encode()).digest()[:8], "big")
        rng = np.random.Generator(np.random.PCG64(boot_seed))
        indices = rng.integers(0, 8, size=(2000, 3, 8))
        for mechanism in ("M1", "M2", "M3"):
            matrix = np.array([[float(by_id[(family, i, mechanism)][endpoint]) -
                                float(by_id[(family, i, "M0")][endpoint]) for i in range(8)]
                               for family in ("H1", "H2", "H3")])
            diffs = matrix.reshape(-1)
            all_zero = bool(np.all(diffs == 0))
            p = 1.0 if all_zero else float(wilcoxon(diffs, zero_method="pratt", alternative="two-sided").pvalue)
            boot = matrix[np.arange(3)[None, :, None], indices].mean(axis=(1, 2))
            lo, hi = np.percentile(boot, [2.5, 97.5])
            result.append({"mechanism": mechanism, "comparison": mechanism + "-M0",
                           "endpoint": endpoint, "n": 24, "mean_diff": float(diffs.mean()),
                           "bootstrap_ci_low": float(lo), "bootstrap_ci_high": float(hi),
                           "median_diff": float(np.median(diffs)),
                           "win_count": int(np.sum(diffs < 0)), "loss_count": int(np.sum(diffs > 0)),
                           "tie_count": int(np.sum(diffs == 0)), "raw_p": p,
                           "all_zero": all_zero, "bootstrap_seed": boot_seed,
                           "bootstrap_replicates": 2000, "test": "Wilcoxon Pratt two-sided"})
    ordered = sorted(result, key=lambda x: (x["raw_p"], x["endpoint"], x["mechanism"]))
    running = 0.0
    for rank, row in enumerate(ordered):
        running = max(running, min(1.0, row["raw_p"] * (12 - rank)))
        row["holm_adjusted_p"] = running
        row["holm_reject_0_05"] = running <= .05
        row["holm_rank"] = rank + 1
    return result


def heldout(stop: float) -> None:
    rows = []
    traces = []
    for family in ("H1", "H2", "H3"):
        for i in range(8):
            scenario = scenario_synthetic("heldout", family, i)
            for candidate_id, mechanism in locked_mechanisms():
                row, block_rows = paired_row(scenario, candidate_id, mechanism, stop)
                rows.append(row)
                traces.extend(block_rows)
            print(f"Held-out {family} {i+1}/8 completed", flush=True)
    write_csv(OUT / "heldout_runs.csv", rows)
    write_csv(OUT / "heldout_block_traces.csv", traces)
    require_complete(rows)
    write_csv(OUT / "heldout_holm_stats.csv", _stats(rows))
    by_family = []
    fields = ("net_bad_debt_ratio", "gross_bad_debt_ratio", "causal_b_spillover_count",
              "strict_excess_b_breach_count", "peak_endogenous_drawdown", "proposer_tip_plus_burned_usd",
              "base_fee_burned_usd", "priority_tip_usd", "protocol_rebate_A", "protocol_rebate_B",
              "participation_rate", "inclusion_rate", "revert_rate")
    for family in ("H1", "H2", "H3"):
        for mechanism in ("M0", "M1", "M2", "M3"):
            subset = [x for x in rows if x["family"] == family and x["mechanism"] == mechanism]
            summary = {"family": family, "mechanism": mechanism, "n": 8,
                       "inferential_status": "descriptive_only"}
            for field in fields:
                values = [float(x[field]) for x in subset if x[field] != "N/A"]
                summary["mean_" + field] = statistics.mean(values) if values else "N/A"
            by_family.append(summary)
    write_csv(OUT / "heldout_by_family_summary.csv", by_family)


def sensitivity(stop: float) -> None:
    baseline = read_csv(OUT / "heldout_runs.csv")
    rows = []
    for family in ("H1", "H2", "H3"):
        for i in (0, 4):
            scenario = scenario_synthetic("heldout", family, i)
            for candidate_id, mechanism in locked_mechanisms():
                source = next(x for x in baseline if x["family"] == family and
                              int(x["scenario_index"]) == i and x["mechanism"] == mechanism.name)
                rows.append({**source, "axis": "baseline", "axis_value": "frozen",
                             "is_baseline_reference": True, "horizon": 2, "blocks": 20})
                variations = ([ ("lambda", x, {"lam": x}) for x in (0.0, .25, 1.0)] +
                              [("order_flow", x, {"order_flow": x}) for x in ("random", "adversarial")] +
                              [("gamma_arb", x, {"gamma_arb": x}) for x in (0.0, 1.0)] +
                              [("oracle_gate", "theta=.02,heartbeat=5", {"theta_dev": .02, "heartbeat": 5})])
                for axis, value, options in variations:
                    row, _ = paired_row(scenario, candidate_id, mechanism, stop, **options)
                    rows.append({**row, "axis": axis, "axis_value": value,
                                 "is_baseline_reference": False, "horizon": 2, "blocks": 20})
            print(f"Sensitivity {family} {i} completed", flush=True)
    for family in ("H1", "H2", "H3"):
        scenario = scenario_synthetic("heldout", family, 0, blocks=8)
        for candidate_id, mechanism in locked_mechanisms():
            for horizon in (2, 3):
                row, _ = paired_row(scenario, candidate_id, mechanism, stop, horizon=horizon)
                rows.append({**row, "axis": "horizon", "axis_value": horizon,
                             "is_baseline_reference": horizon == 2, "horizon": horizon, "blocks": 8})
        print(f"Sensitivity horizon {family} completed", flush=True)
    write_csv(OUT / "sensitivity_runs.csv", rows)
    require_complete(rows)


def historical(stop: float) -> None:
    rows = []
    traces = []
    for period in ("2022-11", "2024-08"):
        scenario = scenario_historical(period)
        for candidate_id, mechanism in locked_mechanisms():
            row, block_rows = paired_row(scenario, candidate_id, mechanism, stop)
            observed = [x["base_fee_observed_wei"] for x in block_rows if x["path"] == "treatment"]
            simulated = [x["base_fee_simulated_wei"] for x in block_rows if x["path"] == "treatment"]
            row["mean_base_fee_observed_gwei"] = statistics.mean(float(x) for x in observed) / 1e9
            row["mean_base_fee_simulated_gwei"] = statistics.mean(float(x) for x in simulated) / 1e9
            row["mean_abs_base_fee_gap_gwei"] = statistics.mean(abs(float(a) - float(b))
                                                            for a, b in zip(observed, simulated, strict=True)) / 1e9
            rows.append(row)
            traces.extend(block_rows)
        print(f"Historical {period} completed", flush=True)
    write_csv(OUT / "historical_stress_runs.csv", rows)
    write_csv(OUT / "historical_block_traces.csv", traces)
    require_complete(rows)


def manifest() -> None:
    required = ["dev_runs.csv", "dev_summary_pareto.csv", "frozen_config.json",
                "frozen_config.json.sha256", "heldout_runs.csv", "heldout_block_traces.csv",
                "heldout_holm_stats.csv", "heldout_by_family_summary.csv", "sensitivity_runs.csv",
                "historical_stress_runs.csv", "historical_block_traces.csv", "runtime_log.json"]
    required += [f"figures/fig{i}_{name}.png" for i, name in enumerate((
        "dev_pareto_frontier", "heldout_primary_endpoints", "heldout_by_family_tradeoff",
        "sensitivity_ablations", "historical_stress_windows"), 1)]
    files = {name: sha(OUT / name) for name in required}
    payload = {"gate1_commit": "c237f5a", "math_spec_sha256": MATH_HASH,
               "data_manifest_sha256": DATA_HASH, "experiment_protocol_sha256": PROTOCOL_HASH,
               "frozen_config_sha256": sha(OUT / "frozen_config.json"), "artifact_files": files}
    (OUT / "gate2_manifest.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=PHASES)
    phase = parser.parse_args().phase
    verify_locked()
    OUT.mkdir(parents=True, exist_ok=True)
    expected_previous(phase)
    runtime = load_runtime()
    stop = deadline(runtime)
    started = time.perf_counter()
    if phase == "dev":
        dev(stop)
    elif phase == "heldout":
        heldout(stop)
    elif phase == "sensitivity":
        sensitivity(stop)
    elif phase == "historical":
        historical(stop)
    elif phase == "plots":
        from scripts.plot_gate2_figures import make_figures
        make_figures()
    elif phase == "manifest":
        # Save runtime before hashing it into the final manifest.
        runtime["phases_seconds"][phase] = time.perf_counter() - started
        save_runtime(runtime)
        manifest()
        return
    runtime["phases_seconds"][phase] = time.perf_counter() - started
    save_runtime(runtime)
    if runtime["total_seconds"] > 900:
        raise TimeoutError("Gate 2B exceeded 15-minute total budget; stopped")
    print(f"phase={phase} seconds={runtime['phases_seconds'][phase]:.3f} total={runtime['total_seconds']:.3f}", flush=True)


if __name__ == "__main__":
    main()
