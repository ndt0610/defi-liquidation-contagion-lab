"""Render five 300-DPI figures from locked Gate 2 CSV artifacts only."""

from __future__ import annotations

from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from scripts.gate2_common import OUT, PRIMARY, read_csv

COLORS = {"M0": "#333333", "M1": "#2377b8", "M2": "#e28e24", "M3": "#4a9d67"}


def _save(fig, name: str) -> None:
    directory = OUT / "figures"
    directory.mkdir(parents=True, exist_ok=True)
    fig.savefig(directory / name, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def fig1() -> None:
    rows = read_csv(OUT / "dev_summary_pareto.csv")
    fig, ax = plt.subplots(figsize=(8.8, 6.2), layout="constrained")
    for row in rows:
        mechanism = row["mechanism"]
        x, y = float(row["mean_d"]), float(row["mean_s"])
        ax.scatter(x, y, s=145 if row["selected_for_mechanism"] == "True" else 70,
                   marker="*" if row["selected_for_mechanism"] == "True" else "o",
                   color=COLORS[mechanism], edgecolor="black" if row["is_pareto"] == "True" else "none",
                   linewidth=1.4, zorder=3)
        ax.annotate(row["candidate_id"], (x, y), xytext=(4, 4), textcoords="offset points", fontsize=8)
    frontier = sorted((float(x["mean_d"]), float(x["mean_s"])) for x in rows if x["is_pareto"] == "True")
    if len(frontier) > 1:
        ax.plot(*zip(*frontier), color="#666666", ls="--", lw=1, label="Pareto frontier")
    for mechanism, color in COLORS.items():
        ax.scatter([], [], color=color, label=mechanism)
    ax.set(xlabel="Mean net bad debt / initial debt (lower is better)",
           ylabel="Mean B spillover count / 6 (lower is better)",
           title="Dev: all 11 candidates; stars selected by frozen J")
    ax.grid(alpha=.2)
    ax.legend(loc="center left", bbox_to_anchor=(1.02, .5))
    _save(fig, "fig1_dev_pareto_frontier.png")


def fig2() -> None:
    rows = read_csv(OUT / "heldout_holm_stats.csv")
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.2), layout="constrained")
    labels = {"net_bad_debt_ratio": "Net bad debt / initial debt",
              "causal_b_spillover_count": "B spillover IDs",
              "peak_endogenous_drawdown": "Peak endogenous drawdown",
              "proposer_tip_plus_burned_usd": "Tip + burned gas (study USD)"}
    for ax, endpoint in zip(axes.flat, PRIMARY, strict=True):
        subset = sorted((x for x in rows if x["endpoint"] == endpoint), key=lambda x: x["mechanism"])
        for pos, row in enumerate(subset):
            mean = float(row["mean_diff"])
            low = float(row["bootstrap_ci_low"])
            high = float(row["bootstrap_ci_high"])
            ax.errorbar(mean, pos, xerr=[[max(0, mean-low)], [max(0, high-mean)]],
                        fmt="o", capsize=4, color=COLORS[row["mechanism"]], markersize=7)
            if row["holm_reject_0_05"] == "True":
                ax.annotate("Holm p≤.05", (mean, pos), xytext=(7, 6), textcoords="offset points", fontsize=8)
        ax.axvline(0, color="#777777", lw=1)
        ax.set(yticks=range(3), yticklabels=[x["comparison"] for x in subset],
               xlabel="Paired mean difference (Mk − M0), 95% bootstrap CI", title=labels[endpoint])
        ax.grid(axis="x", alpha=.2)
    fig.suptitle("Held-out primary endpoints: 24 paired scenarios, Holm family m=12")
    _save(fig, "fig2_heldout_primary_endpoints.png")


def fig3() -> None:
    rows = read_csv(OUT / "heldout_by_family_summary.csv")
    fig, axes = plt.subplots(3, 3, figsize=(15, 11), layout="constrained")
    families = ("H1", "H2", "H3")
    mechanisms = ("M0", "M1", "M2", "M3")
    for col, family in enumerate(families):
        lookup = {x["mechanism"]: x for x in rows if x["family"] == family}
        x = np.arange(4)
        ax = axes[0, col]
        ax.bar(x-.17, [float(lookup[m]["mean_gross_bad_debt_ratio"]) for m in mechanisms],
               .34, label="Gross", color="#b5c4d2")
        ax.bar(x+.17, [float(lookup[m]["mean_net_bad_debt_ratio"]) for m in mechanisms],
               .34, label="Net", color="#326a9b")
        ax.set(title=family + " — bad debt", ylabel="Ratio to initial debt", xticks=x, xticklabels=mechanisms)
        ax.legend(fontsize=8)
        ax = axes[1, col]
        ax.bar(x-.18, [float(lookup[m]["mean_causal_b_spillover_count"]) for m in mechanisms],
               .36, label="Same-block B excess", color="#e59d3b")
        ax.bar(x+.18, [float(lookup[m]["mean_strict_excess_b_breach_count"]) for m in mechanisms],
               .36, label="Strict excess B", color="#ad6048")
        ax.set(title="B eligibility", ylabel="Mean unique IDs", xticks=x, xticklabels=mechanisms)
        ax.legend(fontsize=8)
        ax = axes[2, col]
        width = .25
        for offset, field, label, color in ((-.25, "base_fee_burned_usd", "Burned", "#9a9a9a"),
                                             (0, "priority_tip_usd", "Tip", "#4b84aa")):
            ax.bar(x+offset, [float(lookup[m]["mean_"+field]) for m in mechanisms],
                   width, label=label, color=color)
        ax.bar(x+.25, [float(lookup[m]["mean_protocol_rebate_A"]) +
                        float(lookup[m]["mean_protocol_rebate_B"]) for m in mechanisms],
               width, label="Rebate A+B", color="#50a36c")
        ax.set(title="Gas and reserve transfer", ylabel="Mean study USD", xticks=x, xticklabels=mechanisms)
        ax.legend(fontsize=8)
        for axis in axes[:, col]:
            axis.grid(axis="y", alpha=.15)
    fig.suptitle("Held-out family breakdown (descriptive; no family p-values). Revert rates in CSV.")
    _save(fig, "fig3_heldout_by_family_tradeoff.png")


def fig4() -> None:
    rows = read_csv(OUT / "sensitivity_runs.csv")
    axes_meta = [("lambda", "Oracle transmission λ"), ("order_flow", "Transaction order"),
                 ("gamma_arb", "Arbitrage recovery γ"), ("oracle_gate", "Oracle gate"),
                 ("horizon", "Rolling horizon (8-block slice)")]
    fig, axes = plt.subplots(2, 3, figsize=(14, 8.5), layout="constrained")
    for ax, (axis, title) in zip(axes.flat, axes_meta):
        subset = [x for x in rows if x["axis"] == axis]
        if axis != "horizon":
            subset += [x for x in rows if x["axis"] == "baseline"]
        values = sorted(set(x["axis_value"] for x in subset), key=lambda x: str(x))
        for mechanism in ("M0", "M1", "M2", "M3"):
            means = []
            for value in values:
                sample = [float(x["net_bad_debt_ratio"]) for x in subset
                          if x["mechanism"] == mechanism and x["axis_value"] == value]
                means.append(float(np.mean(sample)) if sample else np.nan)
            ax.plot(range(len(values)), means, marker="o", label=mechanism, color=COLORS[mechanism])
        ax.set(title=title, xticks=range(len(values)), xticklabels=values, ylabel="Mean net bad debt ratio")
        ax.grid(alpha=.2)
    axes[1, 2].axis("off")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    axes[1, 2].legend(handles, labels, loc="center", title="Mechanism")
    fig.suptitle("Sensitivity ablations: one axis changed at a time; baseline refs from Held-out CSV")
    _save(fig, "fig4_sensitivity_ablations.png")


def fig5() -> None:
    traces = read_csv(OUT / "historical_block_traces.csv")
    fig, axes = plt.subplots(2, 4, figsize=(19, 8.5), layout="constrained")
    for row_index, period in enumerate(("2022-11", "2024-08")):
        subset = [x for x in traces if x["family"] == period and x["path"] == "treatment"]
        m0 = sorted((x for x in subset if x["mechanism"] == "M0"), key=lambda x: int(x["block_index"]))
        t = np.arange(120)
        ax = axes[row_index, 0]
        ax.step(t, [float(x["external_eth"]) for x in m0], where="post", label="ETH model price")
        ax.step(t, [float(x["external_btc_proxy"]) / 2 for x in m0], where="post", label="BTC proxy / 2")
        ax.set(title=period + " — closed-candle price", xlabel="Block in 120-block slice", ylabel="Index (start=100)")
        ax.legend(fontsize=8)
        ax = axes[row_index, 1]
        ax.plot(t, [float(x["base_fee_observed_wei"]) / 1e9 for x in m0], label="Observed", lw=1.5)
        ax.plot(t, [float(x["base_fee_simulated_wei"]) / 1e9 for x in m0], label="Simulated M0", lw=1.5)
        ax.set(title="Base fee", xlabel="Block", ylabel="gwei")
        ax.legend(fontsize=8)
        ax = axes[row_index, 2]
        for mechanism in ("M0", "M1", "M2", "M3"):
            series = sorted((x for x in subset if x["mechanism"] == mechanism),
                            key=lambda x: int(x["block_index"]))
            written_off = [float(x["cumulative_written_off_A"]) + float(x["cumulative_written_off_B"])
                           for x in series]
            ax.plot(t, written_off, color=COLORS[mechanism], label=mechanism)
        ax.set(title="Cumulative written-off debt (terminal net in CSV)", xlabel="Block", ylabel="Study USD")
        ax.legend(fontsize=8)
        ax = axes[row_index, 3]
        for mechanism in ("M0", "M1", "M2", "M3"):
            treatment = sorted((x for x in traces if x["family"] == period and x["path"] == "treatment" and
                                x["mechanism"] == mechanism), key=lambda x: int(x["block_index"]))
            control = sorted((x for x in traces if x["family"] == period and x["path"] == "control" and
                              x["mechanism"] == mechanism), key=lambda x: int(x["block_index"]))
            excess = [len(set(a["eligible_B_ids"].split("|")) - set(b["eligible_B_ids"].split("|")) - {""})
                      for a, b in zip(treatment, control, strict=True)]
            ax.step(t, excess, where="post", color=COLORS[mechanism], label=mechanism)
        ax.set(title="Same-block excess B eligibility", xlabel="Block", ylabel="B IDs")
        ax.legend(fontsize=8)
        for axis in axes[row_index]:
            axis.grid(alpha=.2)
    fig.suptitle("Historical stress windows: causal 5-minute step prices; modeled AMM and accounts")
    _save(fig, "fig5_historical_stress_windows.png")


def make_figures() -> None:
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "figure.titlesize": 13})
    fig1()
    fig2()
    fig3()
    fig4()
    fig5()
