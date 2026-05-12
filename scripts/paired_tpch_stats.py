#!/usr/bin/env python3
"""Paired seed-level statistics for headline TPC-H-style comparisons."""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
from pathlib import Path


def read_by_seed(root: Path) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for summary in sorted(root.glob("seed*/summary.csv")):
        seed = summary.parent.name.replace("seed", "")
        out[seed] = {}
        with summary.open() as f:
            for row in csv.DictReader(f):
                out[seed][row["maintainer"]] = row
    return out


def bootstrap_ci(values: list[float], rng: random.Random, n: int = 10_000) -> tuple[float, float]:
    if not values:
        return (0.0, 0.0)
    means = []
    for _ in range(n):
        sample = [rng.choice(values) for _ in values]
        means.append(statistics.mean(sample))
    means.sort()
    return (means[int(0.025 * n)], means[int(0.975 * n)])


def paired_metric(
    rows: dict[str, dict[str, dict]],
    better: str,
    worse: str,
    metric: str,
    reduction: bool,
) -> dict:
    diffs = []
    reductions = []
    for seed, per in sorted(rows.items()):
        a = float(per[better][metric])
        b = float(per[worse][metric])
        diffs.append(b - a)
        if reduction:
            reductions.append((b - a) / b if abs(b) > 1e-12 else 0.0)
        else:
            reductions.append(a / b)
    rng = random.Random(17)
    ci = bootstrap_ci(diffs, rng)
    red_ci = bootstrap_ci(reductions, rng)
    return {
        "better": better,
        "worse": worse,
        "metric": metric,
        "seed_count": len(diffs),
        "mean_difference_worse_minus_better": statistics.mean(diffs),
        "bootstrap95_difference_low": ci[0],
        "bootstrap95_difference_high": ci[1],
        "mean_relative_reduction": statistics.mean(reductions),
        "bootstrap95_relative_low": red_ci[0],
        "bootstrap95_relative_high": red_ci[1],
        "per_seed_differences": diffs,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--better", default="exec_memory")
    parser.add_argument("--worse", default="q_learning_optimizer")
    args = parser.parse_args()
    rows = read_by_seed(args.root)
    stats = [
        paired_metric(rows, args.better, args.worse, "avg_latency_p95_ms", True),
        paired_metric(rows, args.better, args.worse, "total_slow_violations", True),
        paired_metric(rows, args.better, args.worse, "final_db_size_kib", True),
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(stats, indent=2) + "\n")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
