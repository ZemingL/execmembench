#!/usr/bin/env python3
"""Aggregate TPC-H-style lifelong benchmark summaries."""

from __future__ import annotations

import argparse
import csv
import statistics
from pathlib import Path


def read_rows(root: Path) -> list[dict]:
    rows: list[dict] = []
    for summary in sorted(root.glob("seed*/summary.csv")):
        seed = summary.parent.name.replace("seed", "")
        with summary.open() as f:
            for row in csv.DictReader(f):
                row["seed"] = seed
                rows.append(row)
    return rows


def mean(values: list[float]) -> float:
    return statistics.mean(values) if values else 0.0


def stdev(values: list[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else 0.0


def aggregate(rows: list[dict]) -> list[dict]:
    by_seed: dict[str, dict[str, dict]] = {}
    for row in rows:
        by_seed.setdefault(row["seed"], {})[row["maintainer"]] = row

    enriched: list[dict] = []
    for per_seed in by_seed.values():
        none = per_seed["none"]
        none_p95 = float(none["avg_latency_p95_ms"])
        none_violations = float(none["total_slow_violations"])
        for row in per_seed.values():
            item = dict(row)
            item["speedup_vs_none_p95"] = none_p95 / float(row["avg_latency_p95_ms"])
            item["violation_reduction_vs_none"] = 1.0 - (
                float(row["total_slow_violations"]) / max(1.0, none_violations)
            )
            enriched.append(item)

    by_name: dict[str, list[dict]] = {}
    for row in enriched:
        by_name.setdefault(row["maintainer"], []).append(row)

    out = []
    for name, group in sorted(by_name.items()):
        speedups = [float(r["speedup_vs_none_p95"]) for r in group]
        reductions = [float(r["violation_reduction_vs_none"]) for r in group]
        avg_p95 = [float(r["avg_latency_p95_ms"]) for r in group]
        violations = [float(r["total_slow_violations"]) for r in group]
        indexes = [float(r["final_index_count"]) for r in group]
        sizes = [float(r["final_db_size_kib"]) for r in group]
        maint_ms = [float(r["total_maintenance_ms"]) for r in group]
        trials = [float(r["total_candidate_trials"]) for r in group]
        replay = [float(r["total_replay_checks"]) for r in group]
        out.append(
            {
                "maintainer": name,
                "seeds": len(group),
                "mean_speedup_vs_none_p95": mean(speedups),
                "stdev_speedup_vs_none_p95": stdev(speedups),
                "mean_violation_reduction_vs_none": mean(reductions),
                "mean_avg_latency_p95_ms": mean(avg_p95),
                "stdev_avg_latency_p95_ms": stdev(avg_p95),
                "mean_total_slow_violations": mean(violations),
                "mean_final_index_count": mean(indexes),
                "mean_final_db_size_kib": mean(sizes),
                "mean_total_maintenance_ms": mean(maint_ms),
                "mean_total_candidate_trials": mean(trials),
                "mean_total_replay_checks": mean(replay),
            }
        )
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = read_rows(args.root)
    if not rows:
        raise SystemExit(f"no summaries found under {args.root}")
    write_csv(args.out, aggregate(rows))
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()

