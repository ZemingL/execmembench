#!/usr/bin/env python3
"""Executable rule-memory transfer benchmark.

The main TPC-H-style experiment compares bounded executable patch memory with
online learned optimizers. This companion experiment isolates a narrower causal
question: does executable memory help because it can store a reusable program,
not only because it serializes state?

The task uses a local SQLite fact table. During warm-up, maintainers observe
several query families of the form

    SELECT SUM(amount) FROM fact
    WHERE <equality-column> = ? AND event_day BETWEEN ? AND ?

The executable-memory maintainer compresses these observations into a generated
Python module with a function that synthesizes a composite index for a new query
signature. Exact JSON memory and an exact Q-table store the same observed
training cases but cannot synthesize a patch for an unseen equality column. The
script also includes two representation-controlled baselines: JSON rules
interpreted by fixed runtime code, and a featurized rule learner that learns the
winning index order. The transfer evaluation then measures held-out query
families whose columns were not observed during warm-up.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import random
import shutil
import sqlite3
import statistics
import time
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


COLUMN_CARDINALITIES = {
    "tenant_id": 1200,
    "campaign_id": 2200,
    "product_id": 5000,
    "category_id": 600,
    "source_id": 180,
    "device_id": 260,
    "account_id": 3500,
    "session_bucket": 900,
}


@dataclass(frozen=True)
class QuerySpec:
    name: str
    eq_col: str
    range_col: str = "event_day"

    @property
    def cardinality(self) -> int:
        return COLUMN_CARDINALITIES[self.eq_col]

    def sql(self) -> str:
        return (
            f"SELECT SUM(amount) FROM fact "
            f"WHERE {self.eq_col} = ? AND {self.range_col} >= ? AND {self.range_col} < ?"
        )

    def signature(self) -> dict:
        return {
            "table": "fact",
            "shape": "single_table_eq_range_aggregate",
            "eq_col": self.eq_col,
            "range_col": self.range_col,
            "estimated_cardinality": self.cardinality,
        }


def specs() -> tuple[list[QuerySpec], list[QuerySpec]]:
    train = [
        QuerySpec("seen_tenant", "tenant_id"),
        QuerySpec("seen_campaign", "campaign_id"),
        QuerySpec("seen_product", "product_id"),
        QuerySpec("seen_category", "category_id"),
    ]
    transfer = [
        QuerySpec("new_source", "source_id"),
        QuerySpec("new_device", "device_id"),
        QuerySpec("new_account", "account_id"),
        QuerySpec("new_session", "session_bucket"),
    ]
    return train, transfer


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    pos = (len(ordered) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


def timed_query(conn: sqlite3.Connection, sql: str, params: tuple[int, int, int]) -> float:
    start = time.perf_counter()
    conn.execute(sql, params).fetchone()
    return (time.perf_counter() - start) * 1000.0


def create_base_db(path: Path, seed: int, rows: int) -> None:
    if path.exists():
        path.unlink()
    rng = random.Random(seed)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.executescript(
        """
        CREATE TABLE fact (
          id INTEGER PRIMARY KEY,
          event_day INTEGER NOT NULL,
          amount REAL NOT NULL,
          tenant_id INTEGER NOT NULL,
          campaign_id INTEGER NOT NULL,
          product_id INTEGER NOT NULL,
          category_id INTEGER NOT NULL,
          source_id INTEGER NOT NULL,
          device_id INTEGER NOT NULL,
          account_id INTEGER NOT NULL,
          session_bucket INTEGER NOT NULL
        );
        """
    )
    batch = []
    for i in range(1, rows + 1):
        batch.append(
            (
                i,
                rng.randint(0, 1_459),
                float(rng.randint(100, 50_000)) / 100.0,
                rng.randint(1, COLUMN_CARDINALITIES["tenant_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["campaign_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["product_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["category_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["source_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["device_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["account_id"]),
                rng.randint(1, COLUMN_CARDINALITIES["session_bucket"]),
            )
        )
        if len(batch) >= 5_000:
            conn.executemany("INSERT INTO fact VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", batch)
            batch.clear()
    if batch:
        conn.executemany("INSERT INTO fact VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", batch)
    conn.commit()
    conn.close()


def eq_range_index_sql(spec: QuerySpec, prefix: str = "idx_rule") -> str:
    idx = f"{prefix}_{spec.eq_col}_{spec.range_col}"
    return f"CREATE INDEX IF NOT EXISTS {idx} ON fact({spec.eq_col}, {spec.range_col})"


def range_eq_index_sql(spec: QuerySpec, prefix: str = "idx_alt") -> str:
    idx = f"{prefix}_{spec.range_col}_{spec.eq_col}"
    return f"CREATE INDEX IF NOT EXISTS {idx} ON fact({spec.range_col}, {spec.eq_col})"


def index_name(create_sql: str) -> str:
    tokens = create_sql.replace("(", " ").split()
    return tokens[tokens.index("EXISTS") + 1] if "IF" in tokens else tokens[tokens.index("INDEX") + 1]


def list_indexes(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row[0] for row in rows]


def apply_index(conn: sqlite3.Connection, create_sql: str) -> None:
    conn.execute(create_sql)
    conn.commit()


def clone_connection(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.commit()
    tmp = sqlite3.connect(":memory:")
    conn.backup(tmp)
    tmp.execute("PRAGMA journal_mode=OFF")
    tmp.execute("PRAGMA synchronous=OFF")
    tmp.execute("PRAGMA temp_store=MEMORY")
    return tmp


def db_size_kib(conn: sqlite3.Connection) -> float:
    path = Path(conn.execute("PRAGMA database_list").fetchone()[2])
    return path.stat().st_size / 1024.0 if path.exists() else 0.0


def build_suite(seed: int, query_specs: list[QuerySpec], per_spec: int, offset: int) -> dict[str, list[tuple[int, int, int]]]:
    rng = random.Random(seed + offset)
    suite: dict[str, list[tuple[int, int, int]]] = {}
    for spec in query_specs:
        rows = []
        for _ in range(per_spec):
            start = rng.randint(0, 1_399)
            rows.append((rng.randint(1, spec.cardinality), start, start + 45))
        suite[spec.name] = rows
    return suite


def evaluate(
    conn: sqlite3.Connection,
    query_specs: list[QuerySpec],
    suite: dict[str, list[tuple[int, int, int]]],
    threshold_ms: float,
) -> dict:
    latencies = []
    for spec in query_specs:
        for params in suite[spec.name]:
            latencies.append(timed_query(conn, spec.sql(), params))
    return {
        "query_count": len(latencies),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_mean_ms": statistics.mean(latencies) if latencies else 0.0,
        "slow_violations": sum(1 for ms in latencies if ms > threshold_ms),
        "index_count": len(list_indexes(conn)),
        "db_size_kib": db_size_kib(conn),
    }


def score_candidate(
    conn: sqlite3.Connection,
    spec: QuerySpec,
    params: list[tuple[int, int, int]],
    create_sql: str,
) -> tuple[float, float]:
    baseline = sum(timed_query(conn, spec.sql(), p) for p in params)
    tmp = clone_connection(conn)
    apply_index(tmp, create_sql)
    after = sum(timed_query(tmp, spec.sql(), p) for p in params)
    tmp.close()
    return baseline, after


def learn_training_winners(
    conn: sqlite3.Connection,
    train_specs: list[QuerySpec],
    train_suite: dict[str, list[tuple[int, int, int]]],
) -> tuple[list[dict], int]:
    observations = []
    candidate_trials = 0
    for spec in train_specs:
        eq_first_before, eq_first_after = score_candidate(conn, spec, train_suite[spec.name], eq_range_index_sql(spec))
        _, range_first_after = score_candidate(conn, spec, train_suite[spec.name], range_eq_index_sql(spec))
        candidate_trials += 2
        winner = "eq_range" if eq_first_after <= range_first_after else "range_eq"
        observations.append(
            {
                "signature": spec.signature(),
                "winner": winner,
                "baseline_ms": eq_first_before,
                "winner_ms": min(eq_first_after, range_first_after),
                "speedup_ms": eq_first_before - min(eq_first_after, range_first_after),
            }
        )
    return observations, candidate_trials


def write_executable_memory(memory_dir: Path, observations: list[dict]) -> Path:
    memory_dir.mkdir(parents=True, exist_ok=True)
    module_path = memory_dir / "executable_rule_memory.py"
    support = sum(1 for item in observations if item["winner"] == "eq_range")
    module_path.write_text(
        "\n".join(
            [
                '"""Generated executable rule memory for index transfer."""',
                f"OBSERVATIONS = {observations!r}",
                f"EQ_RANGE_SUPPORT = {support}",
                "",
                "def can_handle(signature):",
                "    return (",
                "        signature.get('table') == 'fact'",
                "        and signature.get('shape') == 'single_table_eq_range_aggregate'",
                "        and signature.get('range_col') == 'event_day'",
                "        and EQ_RANGE_SUPPORT >= 3",
                "    )",
                "",
                "def propose_index_sql(signature):",
                "    if not can_handle(signature):",
                "        return None",
                "    eq_col = signature['eq_col']",
                "    range_col = signature['range_col']",
                "    return f'CREATE INDEX IF NOT EXISTS idx_rule_{eq_col}_{range_col} ON fact({eq_col}, {range_col})'",
                "",
                "def priority(signature):",
                "    return float(signature.get('estimated_cardinality', 0))",
                "",
            ]
        )
        + "\n"
    )
    return module_path


def load_module(module_path: Path):
    spec = importlib.util.spec_from_file_location("generated_executable_rule_memory", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load generated module: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_json_memory(memory_dir: Path, observations: list[dict]) -> Path:
    memory_dir.mkdir(parents=True, exist_ok=True)
    path = memory_dir / "exact_state_memory.json"
    exact = {}
    for item in observations:
        sig = item["signature"]
        key = f"{sig['table']}:{sig['eq_col']}:{sig['range_col']}:{sig['shape']}"
        exact[key] = {
            "winner": item["winner"],
            "index_sql": (
                f"CREATE INDEX IF NOT EXISTS idx_json_{sig['eq_col']}_{sig['range_col']} "
                f"ON fact({sig['eq_col']}, {sig['range_col']})"
            ),
        }
    path.write_text(json.dumps({"exact_indexes": exact, "observations": observations}, indent=2) + "\n")
    return path


def write_json_rule_memory(memory_dir: Path, observations: list[dict]) -> Path:
    memory_dir.mkdir(parents=True, exist_ok=True)
    path = memory_dir / "rule_state_memory.json"
    eq_range_support = sum(1 for item in observations if item["winner"] == "eq_range")
    rule = {
        "table": "fact",
        "shape": "single_table_eq_range_aggregate",
        "range_col": "event_day",
        "index_order": "eq_range",
        "min_support": 3,
        "observed_support": eq_range_support,
    }
    path.write_text(json.dumps({"rules": [rule], "observations": observations}, indent=2) + "\n")
    return path


def write_feature_rule_model(memory_dir: Path, observations: list[dict]) -> Path:
    memory_dir.mkdir(parents=True, exist_ok=True)
    path = memory_dir / "feature_rule_model.json"
    eq_range_support = sum(1 for item in observations if item["winner"] == "eq_range")
    range_eq_support = sum(1 for item in observations if item["winner"] == "range_eq")
    model = {
        "shape": "single_table_eq_range_aggregate",
        "range_col": "event_day",
        "eq_range_weight": eq_range_support - range_eq_support,
        "min_margin": 2,
    }
    path.write_text(json.dumps({"model": model, "observations": observations}, indent=2) + "\n")
    return path


def apply_code_memory(
    conn: sqlite3.Connection,
    module_path: Path,
    transfer_specs: list[QuerySpec],
    budget: int,
) -> tuple[int, float]:
    start = time.perf_counter()
    module = load_module(module_path)
    proposals = []
    for spec in transfer_specs:
        signature = spec.signature()
        sql = module.propose_index_sql(signature)
        if sql:
            proposals.append((module.priority(signature), sql))
    proposals.sort(reverse=True, key=lambda item: item[0])
    applied = 0
    for _, sql in proposals[:budget]:
        apply_index(conn, sql)
        applied += 1
    return applied, (time.perf_counter() - start) * 1000.0


def apply_json_exact_memory(
    conn: sqlite3.Connection,
    state_path: Path,
    transfer_specs: list[QuerySpec],
    budget: int,
) -> tuple[int, float]:
    start = time.perf_counter()
    state = json.loads(state_path.read_text())
    applied = 0
    for spec in transfer_specs:
        sig = spec.signature()
        key = f"{sig['table']}:{sig['eq_col']}:{sig['range_col']}:{sig['shape']}"
        item = state["exact_indexes"].get(key)
        if item is None:
            continue
        apply_index(conn, item["index_sql"])
        applied += 1
        if applied >= budget:
            break
    return applied, (time.perf_counter() - start) * 1000.0


def apply_json_rule_interpreter(
    conn: sqlite3.Connection,
    rule_path: Path,
    transfer_specs: list[QuerySpec],
    budget: int,
) -> tuple[int, float]:
    start = time.perf_counter()
    state = json.loads(rule_path.read_text())
    proposals = []
    for spec in transfer_specs:
        sig = spec.signature()
        for rule in state["rules"]:
            if (
                rule["observed_support"] >= rule["min_support"]
                and rule["table"] == sig["table"]
                and rule["shape"] == sig["shape"]
                and rule["range_col"] == sig["range_col"]
                and rule["index_order"] == "eq_range"
            ):
                proposals.append((sig["estimated_cardinality"], eq_range_index_sql(spec, prefix="idx_json_rule")))
    proposals.sort(reverse=True, key=lambda item: item[0])
    applied = 0
    for _, sql in proposals[:budget]:
        apply_index(conn, sql)
        applied += 1
    return applied, (time.perf_counter() - start) * 1000.0


def apply_feature_rule_learner(
    conn: sqlite3.Connection,
    model_path: Path,
    transfer_specs: list[QuerySpec],
    budget: int,
) -> tuple[int, float]:
    start = time.perf_counter()
    state = json.loads(model_path.read_text())
    model = state["model"]
    proposals = []
    for spec in transfer_specs:
        sig = spec.signature()
        if (
            model["eq_range_weight"] >= model["min_margin"]
            and model["shape"] == sig["shape"]
            and model["range_col"] == sig["range_col"]
        ):
            proposals.append((sig["estimated_cardinality"], eq_range_index_sql(spec, prefix="idx_feature_rule")))
    proposals.sort(reverse=True, key=lambda item: item[0])
    applied = 0
    for _, sql in proposals[:budget]:
        apply_index(conn, sql)
        applied += 1
    return applied, (time.perf_counter() - start) * 1000.0


def apply_exact_q_table(
    conn: sqlite3.Connection,
    observations: list[dict],
    transfer_specs: list[QuerySpec],
    budget: int,
) -> tuple[int, float]:
    start = time.perf_counter()
    q_values = {}
    for item in observations:
        sig = item["signature"]
        q_values[f"{sig['table']}:{sig['eq_col']}:{sig['range_col']}:{sig['shape']}"] = item["speedup_ms"]
    applied = 0
    for spec in transfer_specs:
        sig = spec.signature()
        key = f"{sig['table']}:{sig['eq_col']}:{sig['range_col']}:{sig['shape']}"
        if q_values.get(key, 0.0) <= 0.0:
            continue
        apply_index(conn, eq_range_index_sql(spec, prefix="idx_q"))
        applied += 1
        if applied >= budget:
            break
    return applied, (time.perf_counter() - start) * 1000.0


def apply_transfer_probe_greedy(
    conn: sqlite3.Connection,
    transfer_specs: list[QuerySpec],
    probe_suite: dict[str, list[tuple[int, int, int]]],
    budget: int,
) -> tuple[int, int, float]:
    start = time.perf_counter()
    scored = []
    trials = 0
    for spec in transfer_specs:
        before, after = score_candidate(conn, spec, probe_suite[spec.name], eq_range_index_sql(spec, prefix="idx_probe"))
        trials += 1
        scored.append((before - after, eq_range_index_sql(spec, prefix="idx_probe")))
    scored.sort(reverse=True, key=lambda item: item[0])
    applied = 0
    for benefit, sql in scored[:budget]:
        if benefit <= 0:
            continue
        apply_index(conn, sql)
        applied += 1
    return applied, trials, (time.perf_counter() - start) * 1000.0


def run_variant(
    name: str,
    base_db: Path,
    out_db: Path,
    train_specs: list[QuerySpec],
    transfer_specs: list[QuerySpec],
    train_suite: dict[str, list[tuple[int, int, int]]],
    transfer_probe_suite: dict[str, list[tuple[int, int, int]]],
    transfer_test_suite: dict[str, list[tuple[int, int, int]]],
    observations: list[dict],
    code_path: Path,
    json_path: Path,
    json_rule_path: Path,
    feature_model_path: Path,
    budget: int,
    threshold_ms: float,
) -> dict:
    if out_db.exists():
        out_db.unlink()
    shutil.copyfile(base_db, out_db)
    conn = sqlite3.connect(out_db)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    applied = 0
    trials = 0
    maintenance_ms = 0.0
    if name == "none":
        pass
    elif name == "json_exact_state":
        applied, maintenance_ms = apply_json_exact_memory(conn, json_path, transfer_specs, budget)
    elif name == "json_rule_interpreter":
        applied, maintenance_ms = apply_json_rule_interpreter(conn, json_rule_path, transfer_specs, budget)
    elif name == "q_exact_table":
        applied, maintenance_ms = apply_exact_q_table(conn, observations, transfer_specs, budget)
    elif name == "feature_rule_learner":
        applied, maintenance_ms = apply_feature_rule_learner(conn, feature_model_path, transfer_specs, budget)
    elif name == "executable_rule_memory":
        applied, maintenance_ms = apply_code_memory(conn, code_path, transfer_specs, budget)
    elif name == "transfer_probe_greedy":
        applied, trials, maintenance_ms = apply_transfer_probe_greedy(conn, transfer_specs, transfer_probe_suite, budget)
    elif name == "all_transfer_indexes":
        start = time.perf_counter()
        for spec in transfer_specs:
            apply_index(conn, eq_range_index_sql(spec, prefix="idx_all"))
            applied += 1
        maintenance_ms = (time.perf_counter() - start) * 1000.0
    else:
        raise KeyError(name)

    metrics = evaluate(conn, transfer_specs, transfer_test_suite, threshold_ms)
    row = {
        "maintainer": name,
        "avg_latency_p95_ms": metrics["latency_p95_ms"],
        "avg_latency_mean_ms": metrics["latency_mean_ms"],
        "total_slow_violations": metrics["slow_violations"],
        "final_latency_p95_ms": metrics["latency_p95_ms"],
        "final_index_count": metrics["index_count"],
        "final_db_size_kib": metrics["db_size_kib"],
        "total_maintenance_ms": maintenance_ms,
        "total_candidate_trials": trials,
        "total_replay_checks": 0,
        "total_patches_applied": applied,
        "total_patches_dropped": 0,
    }
    conn.close()
    return row


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def update_manifest(paths: list[Path], command: str, seed: int) -> None:
    manifest_path = ROOT / "artifact_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    known = {item["path"] for item in manifest["artifacts"]}
    for path in paths:
        rel = str(path.relative_to(ROOT))
        if rel in known:
            continue
        manifest["artifacts"].append(
            {
                "path": rel,
                "type": "generated",
                "description": "Generated by rule_transfer_memory.py",
                "command": command,
                "seed": seed,
            }
        )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--rows", type=int, default=220_000)
    parser.add_argument("--budget", type=int, default=4)
    parser.add_argument("--threshold-ms", type=float, default=3.0)
    parser.add_argument("--train-per-spec", type=int, default=4)
    parser.add_argument("--probe-per-spec", type=int, default=1)
    parser.add_argument("--test-per-spec", type=int, default=12)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "rule_transfer_seed1")
    args = parser.parse_args()

    if not args.out_dir.is_absolute():
        args.out_dir = ROOT / args.out_dir
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(exist_ok=True)

    train_specs, transfer_specs = specs()
    base_db = ROOT / "data" / f"rule_transfer_seed{args.seed}_rows{args.rows}.db"
    create_base_db(base_db, args.seed, args.rows)
    train_suite = build_suite(args.seed, train_specs, args.train_per_spec, offset=10_000)
    transfer_probe_suite = build_suite(args.seed, transfer_specs, args.probe_per_spec, offset=50_000)
    transfer_test_suite = build_suite(args.seed, transfer_specs, args.test_per_spec, offset=80_000)

    learn_conn = sqlite3.connect(base_db)
    observations, training_trials = learn_training_winners(learn_conn, train_specs, train_suite)
    learn_conn.close()

    code_path = write_executable_memory(args.out_dir / "executable_rule_memory", observations)
    json_path = write_json_memory(args.out_dir / "json_exact_state", observations)
    json_rule_path = write_json_rule_memory(args.out_dir / "json_rule_interpreter", observations)
    feature_model_path = write_feature_rule_model(args.out_dir / "feature_rule_learner", observations)
    variants = [
        "none",
        "json_exact_state",
        "json_rule_interpreter",
        "q_exact_table",
        "feature_rule_learner",
        "executable_rule_memory",
        "transfer_probe_greedy",
        "all_transfer_indexes",
    ]
    rows = []
    for name in variants:
        row = run_variant(
            name,
            base_db,
            args.out_dir / f"{name}.db",
            train_specs,
            transfer_specs,
            train_suite,
            transfer_probe_suite,
            transfer_test_suite,
            observations,
            code_path,
            json_path,
            json_rule_path,
            feature_model_path,
            args.budget,
            args.threshold_ms,
        )
        if name in {
            "json_exact_state",
            "json_rule_interpreter",
            "q_exact_table",
            "feature_rule_learner",
            "executable_rule_memory",
        }:
            row["total_candidate_trials"] += training_trials
        rows.append(row)

    summary_path = args.out_dir / "summary.csv"
    observation_path = args.out_dir / "training_observations.json"
    suite_path = args.out_dir / "transfer_test_suite.json"
    write_csv(summary_path, rows)
    observation_path.write_text(json.dumps(observations, indent=2) + "\n")
    suite_path.write_text(json.dumps(transfer_test_suite, indent=2) + "\n")
    command = (
        f"python3 scripts/rule_transfer_memory.py --seed {args.seed} --rows {args.rows} "
        f"--budget {args.budget} --threshold-ms {args.threshold_ms} "
        f"--train-per-spec {args.train_per_spec} --probe-per-spec {args.probe_per_spec} "
        f"--test-per-spec {args.test_per_spec}"
    )
    update_manifest(
        [base_db, summary_path, observation_path, suite_path, code_path, json_path, json_rule_path, feature_model_path],
        command,
        args.seed,
    )
    print(f"Wrote {summary_path}")
    print(f"Wrote {observation_path}")
    print(f"Wrote {suite_path}")


if __name__ == "__main__":
    main()
