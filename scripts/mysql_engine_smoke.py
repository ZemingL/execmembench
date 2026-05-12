#!/usr/bin/env python3
"""Small MySQL engine sanity check for the query-maintenance artifact.

This is not the main experiment. It verifies that the generated workload has
the expected physical-design behavior on a second relational engine available
through a local Docker container named `mysql`.
"""

from __future__ import annotations

import argparse
import csv
import random
import statistics
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def mysql(sql: str) -> str:
    cmd = [
        "docker",
        "exec",
        "-i",
        "mysql",
        "sh",
        "-lc",
        'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot --batch --raw --skip-column-names',
    ]
    proc = subprocess.run(cmd, input=sql, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return proc.stdout


def make_rows(seed: int, rows: int) -> list[tuple]:
    rng = random.Random(seed)
    out = []
    for i in range(1, rows + 1):
        out.append(
            (
                i,
                rng.randint(1, 20_000),
                rng.randint(1, 5_000),
                rng.randint(1, 500),
                rng.randint(1, 50),
                rng.randint(1_000, 200_000),
                rng.choice([0, 2, 4, 5, 6, 8, 10]),
                rng.randint(0, 2190),
            )
        )
    return out


def setup_database(seed: int, rows: int) -> None:
    statements = [
        "DROP DATABASE IF EXISTS cam_mysql_smoke",
        "CREATE DATABASE cam_mysql_smoke",
        "USE cam_mysql_smoke",
        """
        CREATE TABLE lineitem (
          id INT PRIMARY KEY,
          l_orderkey INT NOT NULL,
          l_partkey INT NOT NULL,
          l_suppkey INT NOT NULL,
          l_quantity INT NOT NULL,
          l_extendedprice INT NOT NULL,
          l_discount INT NOT NULL,
          l_shipdate INT NOT NULL
        ) ENGINE=InnoDB
        """,
    ]
    batch = []
    for row in make_rows(seed, rows):
        batch.append("(" + ",".join(str(x) for x in row) + ")")
        if len(batch) == 1_000:
            statements.append("INSERT INTO lineitem VALUES " + ",".join(batch))
            batch = []
    if batch:
        statements.append("INSERT INTO lineitem VALUES " + ",".join(batch))
    mysql(";\n".join(statements) + ";\n")


def profile_query(label: str, repeats: int) -> list[dict]:
    query = (
        "SELECT SQL_NO_CACHE SUM(l_extendedprice * l_discount) FROM lineitem "
        "WHERE l_discount = 6 AND l_shipdate >= 400 AND l_shipdate < 430 "
        "AND l_quantity < 10"
    )
    sql = ["USE cam_mysql_smoke", "SET profiling = 1"]
    sql.extend([query for _ in range(repeats)])
    sql.append("SHOW PROFILES")
    output = mysql(";\n".join(sql) + ";\n")
    rows = []
    for line in output.strip().splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].isdigit() and "SELECT SQL_NO_CACHE" in parts[2]:
            rows.append({"label": label, "duration_ms": float(parts[1]) * 1000.0})
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["label", "duration_ms"])
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--rows", type=int, default=80_000)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "mysql_engine_smoke.csv")
    args = parser.parse_args()

    setup_database(args.seed, args.rows)
    rows = profile_query("before_index", args.repeats)
    mysql("USE cam_mysql_smoke; CREATE INDEX idx_l_discount_shipdate_quantity ON lineitem(l_discount, l_shipdate, l_quantity);\n")
    rows.extend(profile_query("after_index", args.repeats))
    write_csv(args.out, rows)

    grouped = {}
    for row in rows:
        grouped.setdefault(row["label"], []).append(float(row["duration_ms"]))
    for label, values in grouped.items():
        print(label, "median_ms", round(statistics.median(values), 3), "mean_ms", round(statistics.mean(values), 3))
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
