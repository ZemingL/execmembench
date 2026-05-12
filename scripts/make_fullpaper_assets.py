#!/usr/bin/env python3
"""Generate compact data snippets for the full-paper draft."""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "papers" / "agentic-executable-memory-full" / "generated"


DISPLAY = {
    "none": "none",
    "q_learning_optimizer": "Q-learning",
    "probe_bandit_optimizer": "probe bandit",
    "cost_aware_recent_budget": "cost-aware",
    "json_state_memory": "JSON state",
    "exec_memory": "exec memory",
    "exec_memory_no_replay": "exec no replay",
    "validation_greedy_budget": "val-greedy",
    "all_indexes": "all indexes",
    "json_exact_state": "JSON exact",
    "q_exact_table": "exact Q-table",
    "json_rule_interpreter": "JSON-rule",
    "feature_rule_learner": "feature-rule",
    "executable_rule_memory": "Python rules",
    "agent_rule_memory": "agent patch",
    "transfer_probe_greedy": "probe greedy",
}


ORDER_MAIN = [
    "none",
    "q_learning_optimizer",
    "probe_bandit_optimizer",
    "cost_aware_recent_budget",
    "json_state_memory",
    "exec_memory",
    "validation_greedy_budget",
    "all_indexes",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open() as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main_bars() -> None:
    rows = {r["maintainer"]: r for r in read_csv(ROOT / "results/common_trace_multiseed_scale1_budget3/aggregate_summary.csv")}
    out_rows = []
    for i, name in enumerate(ORDER_MAIN, start=1):
        row = rows[name]
        out_rows.append(
            {
                "x": i,
                "maintainer": DISPLAY[name],
                "p95": f"{float(row['mean_avg_latency_p95_ms']):.3f}",
                "violations": f"{float(row['mean_total_slow_violations']):.1f}",
                "kib": f"{float(row['mean_final_db_size_kib']):.1f}",
            }
        )
    write_csv(OUT / "main_bars.csv", ["x", "maintainer", "p95", "violations", "kib"], out_rows)


def per_round_curves() -> None:
    selected = [
        "none",
        "q_learning_optimizer",
        "probe_bandit_optimizer",
        "json_state_memory",
        "exec_memory",
        "all_indexes",
    ]
    by_round: dict[tuple[str, int], list[float]] = {}
    for path in sorted((ROOT / "results/common_trace_multiseed_scale1_budget3").glob("seed*/metrics_by_round.csv")):
        for row in read_csv(path):
            name = row["maintainer"]
            if name not in selected:
                continue
            by_round.setdefault((name, int(row["round"])), []).append(float(row["latency_p95_ms"]))
    out_rows = []
    for name in selected:
        for round_id in range(1, 13):
            vals = by_round[(name, round_id)]
            out_rows.append(
                {
                    "round": round_id,
                    "maintainer": DISPLAY[name],
                    "p95": f"{statistics.mean(vals):.3f}",
                }
            )
    write_csv(OUT / "per_round_p95.csv", ["round", "maintainer", "p95"], out_rows)
    wide_rows = []
    for round_id in range(1, 13):
        wide_row = {"round": round_id}
        for name in selected:
            vals = by_round[(name, round_id)]
            wide_row[name] = f"{statistics.mean(vals):.3f}"
        wide_rows.append(wide_row)
    write_csv(OUT / "per_round_p95_wide.csv", ["round", *selected], wide_rows)


def paired_table() -> None:
    specs = [
        ("Q-learning", ROOT / "results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_qlearning.json"),
        ("cost-aware", ROOT / "results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_costaware.json"),
        ("JSON state", ROOT / "results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_json.json"),
        ("probe bandit", ROOT / "results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_probe_bandit.json"),
    ]
    rows = []
    for label, path in specs:
        stats = json.loads(path.read_text())
        p95 = stats[0]
        viol = stats[1]
        kib = stats[2]
        rows.append(
            {
                "baseline": label,
                "p95_delta": f"{p95['mean_difference_worse_minus_better']:.2f}",
                "p95_ci": f"[{p95['bootstrap95_difference_low']:.2f},{p95['bootstrap95_difference_high']:.2f}]",
                "viol_delta": f"{viol['mean_difference_worse_minus_better']:.1f}",
                "viol_ci": f"[{viol['bootstrap95_difference_low']:.1f},{viol['bootstrap95_difference_high']:.1f}]",
                "kib_delta": f"{kib['mean_difference_worse_minus_better']:.1f}",
            }
        )
    write_csv(OUT / "paired_effects.csv", list(rows[0].keys()), rows)


def sensitivity_table() -> None:
    budget3 = {r["maintainer"]: r for r in read_csv(ROOT / "results/common_trace_multiseed_scale1_budget3/aggregate_summary.csv")}
    budget4 = {r["maintainer"]: r for r in read_csv(ROOT / "results/common_trace_budget_sweep/budget4/aggregate_summary.csv")}
    long = {r["maintainer"]: r for r in read_csv(ROOT / "results/qlearning_catchup_round60_replay_seed5/aggregate_summary.csv")}
    mysql = {r["maintainer"]: r for r in read_csv(ROOT / "results/mysql_fullset_seed10_rows120k/aggregate_summary.csv")}
    rows = [
        {
            "setting": "SQLite B=3",
            "exec_p95": f"{float(budget3['exec_memory']['mean_avg_latency_p95_ms']):.2f}",
            "q_p95": f"{float(budget3['q_learning_optimizer']['mean_avg_latency_p95_ms']):.2f}",
            "probe_p95": f"{float(budget3['probe_bandit_optimizer']['mean_avg_latency_p95_ms']):.2f}",
            "json_p95": f"{float(budget3['json_state_memory']['mean_avg_latency_p95_ms']):.2f}",
            "exec_viol": f"{float(budget3['exec_memory']['mean_total_slow_violations']):.1f}",
        },
        {
            "setting": "SQLite B=4",
            "exec_p95": f"{float(budget4['exec_memory']['mean_avg_latency_p95_ms']):.2f}",
            "q_p95": f"{float(budget4['q_learning_optimizer']['mean_avg_latency_p95_ms']):.2f}",
            "probe_p95": f"{float(budget4['probe_bandit_optimizer']['mean_avg_latency_p95_ms']):.2f}",
            "json_p95": f"{float(budget4['json_state_memory']['mean_avg_latency_p95_ms']):.2f}",
            "exec_viol": f"{float(budget4['exec_memory']['mean_total_slow_violations']):.1f}",
        },
        {
            "setting": "60 rounds",
            "exec_p95": f"{float(long['exec_memory']['mean_avg_latency_p95_ms']):.2f}",
            "q_p95": f"{float(long['q_learning_optimizer']['mean_avg_latency_p95_ms']):.2f}",
            "probe_p95": "--",
            "json_p95": "--",
            "exec_viol": f"{float(long['exec_memory']['mean_total_slow_violations']):.1f}",
        },
        {
            "setting": "MySQL 120k",
            "exec_p95": f"{float(mysql['exec_memory']['mean_avg_latency_p95_ms']):.3f}",
            "q_p95": f"{float(mysql['q_learning_optimizer']['mean_avg_latency_p95_ms']):.3f}",
            "probe_p95": f"{float(mysql['probe_bandit_optimizer']['mean_avg_latency_p95_ms']):.3f}",
            "json_p95": f"{float(mysql['json_state_memory']['mean_avg_latency_p95_ms']):.3f}",
            "exec_viol": f"{float(mysql['exec_memory']['mean_total_slow_violations']):.1f}",
        },
    ]
    write_csv(OUT / "sensitivity.csv", list(rows[0].keys()), rows)


def main() -> None:
    main_bars()
    per_round_curves()
    paired_table()
    sensitivity_table()
    print(f"Wrote generated assets under {OUT}")


if __name__ == "__main__":
    main()
