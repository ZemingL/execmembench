#!/usr/bin/env python3
"""Aggregate per-seed lifelong query benchmark summaries."""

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
    by_seed = {}
    for row in rows:
        by_seed.setdefault(row["seed"], {})[row["maintainer"]] = row

    enriched: list[dict] = []
    for seed, per in by_seed.items():
        none = float(per["none"]["avg_total_p95_ms"])
        for name, row in per.items():
            item = dict(row)
            item["speedup_vs_none_avg_total_p95"] = none / float(row["avg_total_p95_ms"])
            enriched.append(item)

    by_name: dict[str, list[dict]] = {}
    for row in enriched:
        by_name.setdefault(row["maintainer"], []).append(row)

    out: list[dict] = []
    for name, group in sorted(by_name.items()):
        speedups = [float(r["speedup_vs_none_avg_total_p95"]) for r in group]
        avg_total = [float(r["avg_total_p95_ms"]) for r in group]
        final_indexes = [float(r["final_index_count"]) for r in group]
        db_size = [float(r["final_db_size_kib"]) for r in group]
        slow_violations = [float(r["total_slow_read_violations"]) for r in group]
        regressions = [float(r["total_regressions"]) for r in group]
        out.append(
            {
                "maintainer": name,
                "seeds": len(group),
                "mean_speedup_vs_none": mean(speedups),
                "stdev_speedup_vs_none": stdev(speedups),
                "mean_avg_total_p95_ms": mean(avg_total),
                "stdev_avg_total_p95_ms": stdev(avg_total),
                "mean_final_index_count": mean(final_indexes),
                "mean_final_db_size_kib": mean(db_size),
                "mean_total_slow_read_violations": mean(slow_violations),
                "mean_total_regressions": mean(regressions),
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
        raise SystemExit(f"no seed summaries found under {args.root}")
    write_csv(args.out, aggregate(rows))
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
