#!/usr/bin/env python3
"""Create SVG summary plots for the TPC-H-style aggregate table."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


COLORS = {
    "none": "#4c78a8",
    "q_learning_optimizer": "#e45756",
    "reactive_recent_budget": "#72b7b2",
    "cost_aware_recent_budget": "#f58518",
    "exec_memory_no_replay": "#54a24b",
    "exec_memory": "#7f9cf5",
    "greedy_oracle_budget": "#b279a2",
    "validation_greedy_budget": "#b279a2",
    "all_indexes": "#9d755d",
    "json_exact_state": "#b279a2",
    "json_rule_interpreter": "#72b7b2",
    "q_exact_table": "#e45756",
    "feature_rule_learner": "#4c78a8",
    "executable_rule_memory": "#54a24b",
    "transfer_probe_greedy": "#f58518",
    "all_transfer_indexes": "#9d755d",
}


LABELS = {
    "none": "No indexes",
    "q_learning_optimizer": "Q-learning",
    "reactive_recent_budget": "Reactive",
    "cost_aware_recent_budget": "Cost-aware",
    "exec_memory_no_replay": "Code memory",
    "exec_memory": "Replay guard",
    "greedy_oracle_budget": "Val-greedy",
    "validation_greedy_budget": "Val-greedy",
    "all_indexes": "All indexes",
    "json_exact_state": "JSON exact",
    "json_rule_interpreter": "JSON rule",
    "q_exact_table": "Exact Q-table",
    "feature_rule_learner": "Feature rule",
    "executable_rule_memory": "Executable rules",
    "transfer_probe_greedy": "Probe greedy",
    "all_transfer_indexes": "All transfer",
}


ORDER = [
    "none",
    "q_learning_optimizer",
    "reactive_recent_budget",
    "cost_aware_recent_budget",
    "exec_memory_no_replay",
    "exec_memory",
    "validation_greedy_budget",
    "greedy_oracle_budget",
    "all_indexes",
    "json_exact_state",
    "json_rule_interpreter",
    "q_exact_table",
    "feature_rule_learner",
    "executable_rule_memory",
    "transfer_probe_greedy",
    "all_transfer_indexes",
]


def read_rows(path: Path) -> list[dict]:
    with path.open() as f:
        rows = list(csv.DictReader(f))
    return [r for name in ORDER for r in rows if r["maintainer"] == name]


def make_svg(rows: list[dict], out: Path, title: str) -> None:
    width, height = 980, 520
    margin_l, margin_r, margin_t, margin_b = 80, 40, 55, 95
    panel_w = (width - margin_l - margin_r - 40) / 2
    panel_h = height - margin_t - margin_b

    p95 = [float(r["mean_avg_latency_p95_ms"]) for r in rows]
    violations = [float(r["mean_total_slow_violations"]) for r in rows]
    max_p95 = max(p95) * 1.12
    max_v = max(violations) * 1.12

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="490" y="28" text-anchor="middle" font-family="Arial" font-size="18">{title}</text>',
    ]

    def panel(x0: float, title: str, values: list[float], ymax: float, suffix: str) -> None:
        lines.append(f'<text x="{x0 + panel_w/2}" y="{margin_t-12}" text-anchor="middle" font-family="Arial" font-size="14">{title}</text>')
        lines.append(f'<line x1="{x0}" y1="{margin_t+panel_h}" x2="{x0+panel_w}" y2="{margin_t+panel_h}" stroke="#333"/>')
        lines.append(f'<line x1="{x0}" y1="{margin_t}" x2="{x0}" y2="{margin_t+panel_h}" stroke="#333"/>')
        for tick in range(0, 5):
            val = ymax * tick / 4
            y = margin_t + panel_h - (val / ymax) * panel_h
            lines.append(f'<line x1="{x0-4}" y1="{y:.1f}" x2="{x0+panel_w}" y2="{y:.1f}" stroke="#e6e6e6"/>')
            lines.append(f'<text x="{x0-8}" y="{y+4:.1f}" text-anchor="end" font-family="Arial" font-size="10">{val:.1f}</text>')
        gap = 8
        bar_w = (panel_w - gap * (len(rows) + 1)) / len(rows)
        for i, (row, value) in enumerate(zip(rows, values)):
            x = x0 + gap + i * (bar_w + gap)
            h = (value / ymax) * panel_h
            y = margin_t + panel_h - h
            name = row["maintainer"]
            lines.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{COLORS.get(name, "#555")}"/>')
            lines.append(f'<text x="{x+bar_w/2:.1f}" y="{y-4:.1f}" text-anchor="middle" font-family="Arial" font-size="10">{value:.1f}</text>')
            label = LABELS.get(name, name)
            lines.append(f'<text x="{x+bar_w/2:.1f}" y="{height-46}" transform="rotate(-35 {x+bar_w/2:.1f} {height-46})" text-anchor="end" font-family="Arial" font-size="10">{label}</text>')
        lines.append(f'<text x="{x0 + panel_w/2}" y="{height-16}" text-anchor="middle" font-family="Arial" font-size="11">{suffix}</text>')

    panel(margin_l, "Mean p95 latency", p95, max_p95, "lower is better")
    panel(margin_l + panel_w + 40, "Slow-query violations", violations, max_v, "lower is better")
    lines.append("</svg>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("aggregate_csv", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--title", default="Tight-Budget Lifelong Query Optimization")
    args = parser.parse_args()
    make_svg(read_rows(args.aggregate_csv), args.out, args.title)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
