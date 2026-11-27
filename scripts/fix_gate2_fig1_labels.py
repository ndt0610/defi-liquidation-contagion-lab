"""Resolve coincident labels in the frozen Dev Pareto figure from its CSV."""

from __future__ import annotations

from collections import defaultdict
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from scripts.gate2_common import OUT, read_csv, sha


def main() -> None:
    rows = read_csv(OUT / "dev_summary_pareto.csv")
    groups = defaultdict(list)
    for row in rows:
        groups[(float(row["mean_d"]), float(row["mean_s"]))].append(row)
    fig, ax = plt.subplots(figsize=(10, 6.8), layout="constrained")
    for (x, y), group in sorted(groups.items(), key=lambda item: -item[0][1]):
        pareto = any(row["is_pareto"] == "True" for row in group)
        selected = [row["candidate_id"] for row in group if row["selected_for_mechanism"] == "True"]
        ax.scatter(x, y, s=150 if selected else 85, marker="*" if selected else "o",
                   color="#2377b8" if pareto else "#8b98a3", edgecolor="black", zorder=3)
        labels = ", ".join(row["candidate_id"] + (" ★" if row["candidate_id"] in selected else "")
                           for row in group)
        ax.annotate(labels, (x, y), xytext=(20, 0), textcoords="offset points",
                    va="center", fontsize=10)
    ax.set_xlim(-.00015, .002)
    ax.set_ylim(.34, .575)
    ax.set(xlabel="Mean net bad debt / initial debt (lower is better)",
           ylabel="Mean B spillover count / 6 (lower is better)",
           title="Dev Pareto: all 11 candidates; exact coincident points grouped")
    ax.grid(alpha=.2)
    ax.text(.99, .03, "★ selected by J   • blue = Pareto frontier",
            transform=ax.transAxes, ha="right", fontsize=9)
    target = OUT / "figures/fig1_dev_pareto_frontier.png"
    fig.savefig(target, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    manifest_path = OUT / "gate2_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["artifact_files"]["figures/fig1_dev_pareto_frontier.png"] = sha(target)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
