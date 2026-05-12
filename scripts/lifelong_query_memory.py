#!/usr/bin/env python3
"""Lifelong query-workload benchmark for executable optimization memory.

The script intentionally uses only the Python standard library. It creates a
synthetic SQLite database, exposes query-template failures round by round, and
compares maintainers that differ in how they store and validate optimization
experience.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import shutil
import sqlite3
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class QueryTemplate:
    name: str
    introduction_round: int
    sql: str
    param_fn: Callable[[random.Random], tuple]
    candidates: tuple[str, ...]
    workload_weight: int


@dataclass
class EvalMetrics:
    read_p50_ms: float
    read_p95_ms: float
    write_p50_ms: float
    write_p95_ms: float
    total_p95_ms: float
    index_count: int
    db_size_kib: float
    slow_read_violations: int
    regressions: int
    known_templates: int
    replay_tests: int


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lower = int(pos)
    upper = min(lower + 1, len(ordered) - 1)
    frac = pos - lower
    return ordered[lower] * (1.0 - frac) + ordered[upper] * frac


def timed(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> float:
    start = time.perf_counter()
    conn.execute(sql, params).fetchall()
    return (time.perf_counter() - start) * 1000.0


def timed_write(conn: sqlite3.Connection, rng: random.Random, round_id: int) -> float:
    user_id = rng.randint(1, 50_000)
    amount_cents = rng.randint(100, 80_000)
    status = rng.choice(("pending", "paid", "refunded", "cancelled"))
    category = rng.choice(("food", "ride", "grocery", "retail", "travel", "health"))
    created_at = 1_700_000_000 + round_id * 10_000 + rng.randint(0, 9_999)
    start = time.perf_counter()
    conn.execute(
        "INSERT INTO orders(user_id, amount_cents, status, category, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (user_id, amount_cents, status, category, created_at),
    )
    conn.commit()
    return (time.perf_counter() - start) * 1000.0


def create_base_db(path: Path, seed: int, scale: int) -> None:
    if path.exists():
        path.unlink()
    rng = random.Random(seed)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.executescript(
        """
        CREATE TABLE users (
          id INTEGER PRIMARY KEY,
          city TEXT NOT NULL,
          segment TEXT NOT NULL,
          signup_day INTEGER NOT NULL
        );
        CREATE TABLE orders (
          id INTEGER PRIMARY KEY,
          user_id INTEGER NOT NULL,
          amount_cents INTEGER NOT NULL,
          status TEXT NOT NULL,
          category TEXT NOT NULL,
          created_at INTEGER NOT NULL
        );
        CREATE TABLE events (
          id INTEGER PRIMARY KEY,
          user_id INTEGER NOT NULL,
          event_type TEXT NOT NULL,
          device TEXT NOT NULL,
          created_at INTEGER NOT NULL
        );
        """
    )
    cities = ["sf", "nyc", "la", "chi", "sea", "aus", "den", "bos", "atl", "mia"]
    segments = ["new", "active", "vip", "dormant"]
    categories = ["food", "ride", "grocery", "retail", "travel", "health"]
    statuses = ["pending", "paid", "refunded", "cancelled"]
    event_types = ["open", "search", "click", "checkout", "support", "cancel"]
    devices = ["ios", "android", "web"]

    user_count = scale * 10_000
    order_count = scale * 70_000
    event_count = scale * 90_000

    users = [
        (i, rng.choice(cities), rng.choice(segments), rng.randint(0, 1_800))
        for i in range(1, user_count + 1)
    ]
    conn.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", users)

    base_ts = 1_680_000_000
    orders = []
    for i in range(1, order_count + 1):
        orders.append(
            (
                i,
                rng.randint(1, user_count),
                rng.randint(100, 100_000),
                rng.choice(statuses),
                rng.choice(categories),
                base_ts + rng.randint(0, 365 * 86_400),
            )
        )
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", orders)

    events = []
    for i in range(1, event_count + 1):
        events.append(
            (
                i,
                rng.randint(1, user_count),
                rng.choice(event_types),
                rng.choice(devices),
                base_ts + rng.randint(0, 365 * 86_400),
            )
        )
    conn.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?)", events)
    conn.commit()
    conn.close()


def query_templates() -> list[QueryTemplate]:
    return [
        QueryTemplate(
            name="orders_by_user_recent",
            introduction_round=1,
            sql=(
                "SELECT id, amount_cents, status FROM orders "
                "WHERE user_id = ? AND created_at BETWEEN ? AND ? "
                "ORDER BY created_at DESC LIMIT 20"
            ),
            param_fn=lambda r: (
                r.randint(1, 50_000),
                1_680_000_000 + r.randint(0, 200) * 86_400,
                1_680_000_000 + r.randint(201, 365) * 86_400,
            ),
            candidates=(
                "CREATE INDEX IF NOT EXISTS idx_orders_user_created ON orders(user_id, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at)",
            ),
            workload_weight=3,
        ),
        QueryTemplate(
            name="paid_orders_by_category_window",
            introduction_round=3,
            sql=(
                "SELECT COUNT(*), SUM(amount_cents) FROM orders "
                "WHERE status = 'paid' AND category = ? AND created_at BETWEEN ? AND ?"
            ),
            param_fn=lambda r: (
                r.choice(("food", "ride", "grocery", "retail", "travel", "health")),
                1_680_000_000 + r.randint(0, 250) * 86_400,
                1_680_000_000 + r.randint(251, 365) * 86_400,
            ),
            candidates=(
                "CREATE INDEX IF NOT EXISTS idx_orders_status_category_created ON orders(status, category, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_orders_category_created ON orders(category, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_orders_status_created ON orders(status, created_at)",
            ),
            workload_weight=3,
        ),
        QueryTemplate(
            name="events_by_user_type_recent",
            introduction_round=5,
            sql=(
                "SELECT COUNT(*) FROM events "
                "WHERE user_id = ? AND event_type = ? AND created_at > ?"
            ),
            param_fn=lambda r: (
                r.randint(1, 50_000),
                r.choice(("open", "search", "click", "checkout", "support", "cancel")),
                1_680_000_000 + r.randint(0, 360) * 86_400,
            ),
            candidates=(
                "CREATE INDEX IF NOT EXISTS idx_events_user_type_created ON events(user_id, event_type, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_events_type_created ON events(event_type, created_at)",
            ),
            workload_weight=2,
        ),
        QueryTemplate(
            name="city_segment_order_join",
            introduction_round=7,
            sql=(
                "SELECT u.city, COUNT(*), AVG(o.amount_cents) "
                "FROM orders o JOIN users u ON u.id = o.user_id "
                "WHERE u.city = ? AND u.segment = ? AND o.created_at BETWEEN ? AND ? "
                "GROUP BY u.city"
            ),
            param_fn=lambda r: (
                r.choice(("sf", "nyc", "la", "chi", "sea", "aus", "den", "bos", "atl", "mia")),
                r.choice(("new", "active", "vip", "dormant")),
                1_680_000_000 + r.randint(0, 250) * 86_400,
                1_680_000_000 + r.randint(251, 365) * 86_400,
            ),
            candidates=(
                "CREATE INDEX IF NOT EXISTS idx_users_city_segment ON users(city, segment)",
                "CREATE INDEX IF NOT EXISTS idx_orders_user_created ON orders(user_id, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_orders_created_user ON orders(created_at, user_id)",
            ),
            workload_weight=2,
        ),
        QueryTemplate(
            name="device_event_window",
            introduction_round=9,
            sql=(
                "SELECT device, event_type, COUNT(*) FROM events "
                "WHERE device = ? AND created_at BETWEEN ? AND ? "
                "GROUP BY device, event_type"
            ),
            param_fn=lambda r: (
                r.choice(("ios", "android", "web")),
                1_680_000_000 + r.randint(0, 250) * 86_400,
                1_680_000_000 + r.randint(251, 365) * 86_400,
            ),
            candidates=(
                "CREATE INDEX IF NOT EXISTS idx_events_device_created_type ON events(device, created_at, event_type)",
                "CREATE INDEX IF NOT EXISTS idx_events_created_device ON events(created_at, device)",
            ),
            workload_weight=2,
        ),
        QueryTemplate(
            name="high_value_recent_orders",
            introduction_round=11,
            sql=(
                "SELECT id, user_id, amount_cents FROM orders "
                "WHERE amount_cents > ? AND created_at > ? "
                "ORDER BY amount_cents DESC LIMIT 50"
            ),
            param_fn=lambda r: (
                r.randint(60_000, 95_000),
                1_680_000_000 + r.randint(0, 360) * 86_400,
            ),
            candidates=(
                "CREATE INDEX IF NOT EXISTS idx_orders_amount_created ON orders(amount_cents, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_orders_created_amount ON orders(created_at, amount_cents)",
            ),
            workload_weight=1,
        ),
    ]


def index_name(create_sql: str) -> str:
    tokens = create_sql.replace("(", " ").split()
    return tokens[tokens.index("EXISTS") + 1] if "IF" in tokens else tokens[tokens.index("INDEX") + 1]


def list_indexes(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def apply_index(conn: sqlite3.Connection, create_sql: str) -> None:
    conn.execute(create_sql)
    conn.commit()


def drop_index(conn: sqlite3.Connection, name: str) -> None:
    conn.execute(f"DROP INDEX IF EXISTS {name}")
    conn.commit()


def active_templates(round_id: int) -> list[QueryTemplate]:
    return [t for t in query_templates() if t.introduction_round <= round_id]


def weighted_queries(round_id: int) -> list[QueryTemplate]:
    expanded: list[QueryTemplate] = []
    for tmpl in active_templates(round_id):
        expanded.extend([tmpl] * tmpl.workload_weight)
    return expanded


def evaluate(
    conn: sqlite3.Connection,
    round_id: int,
    seed: int,
    samples_per_round: int,
    replay_tests: list[tuple[str, tuple]],
    baseline_by_test: dict[str, float],
    regression_tolerance: float,
    slow_violation_threshold_ms: float,
) -> EvalMetrics:
    rng = random.Random(seed + round_id * 10_007)
    templates = weighted_queries(round_id)
    reads: list[float] = []
    for _ in range(samples_per_round):
        tmpl = rng.choice(templates)
        reads.append(timed(conn, tmpl.sql, tmpl.param_fn(rng)))
    slow_read_violations = sum(1 for ms in reads if ms > slow_violation_threshold_ms)

    writes = [timed_write(conn, rng, round_id) for _ in range(max(3, samples_per_round // 5))]

    regressions = 0
    for key, params in replay_tests:
        tmpl = next(t for t in query_templates() if t.name == key)
        ms = timed(conn, tmpl.sql, params)
        base = baseline_by_test.get(test_key(key, params), ms)
        if ms > base * regression_tolerance + 0.2:
            regressions += 1

    db_path = Path(conn.execute("PRAGMA database_list").fetchone()[2])
    return EvalMetrics(
        read_p50_ms=percentile(reads, 0.50),
        read_p95_ms=percentile(reads, 0.95),
        write_p50_ms=percentile(writes, 0.50),
        write_p95_ms=percentile(writes, 0.95),
        total_p95_ms=percentile(reads + writes, 0.95),
        index_count=len(list_indexes(conn)),
        db_size_kib=db_path.stat().st_size / 1024.0,
        slow_read_violations=slow_read_violations,
        regressions=regressions,
        known_templates=len(active_templates(round_id)),
        replay_tests=len(replay_tests),
    )


def test_key(name: str, params: tuple) -> str:
    return json.dumps([name, list(params)], sort_keys=True)


class Maintainer:
    name = "base"

    def __init__(self, conn: sqlite3.Connection, seed: int, slow_threshold_ms: float) -> None:
        self.conn = conn
        self.seed = seed
        self.slow_threshold_ms = slow_threshold_ms
        self.max_indexes = 6
        self.max_replay_checks = 18
        self.replay_tests: list[tuple[str, tuple]] = []
        self.baseline_by_test: dict[str, float] = {}
        self.memory_log: list[dict] = []
        self.applied_order: list[str] = []

    def observe_round(self, round_id: int) -> None:
        raise NotImplementedError

    def record_replay_test(self, tmpl: QueryTemplate, params: tuple) -> None:
        key = test_key(tmpl.name, params)
        if key in self.baseline_by_test:
            return
        self.baseline_by_test[key] = timed(self.conn, tmpl.sql, params)
        self.replay_tests.append((tmpl.name, params))

    def refresh_replay_baselines(self) -> None:
        for key, params in self.replay_subset():
            tmpl = next(t for t in query_templates() if t.name == key)
            self.baseline_by_test[test_key(key, params)] = timed(self.conn, tmpl.sql, params)

    def replay_subset(self) -> list[tuple[str, tuple]]:
        return self.replay_tests[-self.max_replay_checks :]

    def remember_applied_index(self, idx: str) -> None:
        if idx not in self.applied_order:
            self.applied_order.append(idx)

    def close(self) -> None:
        pass


class NoMaintenance(Maintainer):
    name = "none"

    def observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 17)
        for tmpl in active_templates(round_id):
            self.record_replay_test(tmpl, tmpl.param_fn(rng))


class AllIndexes(Maintainer):
    name = "all_indexes"

    def observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 19)
        for tmpl in active_templates(round_id):
            self.record_replay_test(tmpl, tmpl.param_fn(rng))
            for sql in tmpl.candidates:
                before = set(list_indexes(self.conn))
                apply_index(self.conn, sql)
                after = set(list_indexes(self.conn))
                if after != before:
                    self.memory_log.append(
                        {
                            "round": round_id,
                            "event": "apply_all_candidate",
                            "template": tmpl.name,
                            "index": index_name(sql),
                        }
                    )


class ReactiveRecentBudget(Maintainer):
    name = "reactive_recent_budget"

    def observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 23)
        for tmpl in active_templates(round_id):
            params = tmpl.param_fn(rng)
            observed = timed(self.conn, tmpl.sql, params)
            if observed <= self.slow_threshold_ms:
                continue
            best_sql = None
            best_ms = observed
            for sql in tmpl.candidates:
                if index_name(sql) in list_indexes(self.conn):
                    continue
                tmp = clone_connection(self.conn)
                apply_index(tmp, sql)
                candidate_ms = timed(tmp, tmpl.sql, params)
                tmp.close()
                if candidate_ms < best_ms:
                    best_ms = candidate_ms
                    best_sql = sql
            if best_sql is not None:
                apply_index(self.conn, best_sql)
                idx = index_name(best_sql)
                self.remember_applied_index(idx)
                self.memory_log.append(
                    {
                        "round": round_id,
                        "event": "reactive_patch",
                        "template": tmpl.name,
                        "index": idx,
                        "before_ms": observed,
                        "after_ms": best_ms,
                    }
                )
                while len(list_indexes(self.conn)) > self.max_indexes and self.applied_order:
                    evicted = self.applied_order.pop(0)
                    if evicted in list_indexes(self.conn):
                        drop_index(self.conn, evicted)
                        self.memory_log.append(
                            {
                                "round": round_id,
                                "event": "budget_drop_fifo",
                                "index": evicted,
                            }
                        )


class ExecutableMemory(Maintainer):
    name = "exec_memory"

    def observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 29)
        for tmpl in active_templates(round_id):
            params = tmpl.param_fn(rng)
            self.record_replay_test(tmpl, params)
            observed = timed(self.conn, tmpl.sql, params)
            if observed <= self.slow_threshold_ms:
                continue
            best_sql = None
            best_score = 0.0
            best_ms = observed
            for sql in tmpl.candidates:
                idx = index_name(sql)
                if idx in list_indexes(self.conn):
                    continue
                tmp = clone_connection(self.conn)
                apply_index(tmp, sql)
                candidate_ms = timed(tmp, tmpl.sql, params)
                regressions = self.count_regressions(tmp, tolerance=1.35)
                write_penalty = median_write_probe(tmp, rng, round_id)
                tmp.close()
                speedup = max(0.0, observed - candidate_ms)
                score = speedup - regressions * 100.0 - write_penalty * 0.05
                if score > best_score:
                    best_score = score
                    best_sql = sql
                    best_ms = candidate_ms
            if best_sql is not None:
                apply_index(self.conn, best_sql)
                idx = index_name(best_sql)
                self.remember_applied_index(idx)
                self.refresh_replay_baselines()
                self.memory_log.append(
                    {
                        "round": round_id,
                        "event": "validated_patch",
                        "template": tmpl.name,
                        "index": idx,
                        "before_ms": observed,
                        "after_ms": best_ms,
                        "replay_tests": len(self.replay_tests),
                    }
                )
                self.prune_to_budget(round_id)
        if round_id > 1 and round_id % 4 == 0:
            self.compress(round_id)
            self.prune_to_budget(round_id)

    def count_regressions(self, conn: sqlite3.Connection, tolerance: float) -> int:
        regressions = 0
        for key, params in self.replay_subset():
            tmpl = next(t for t in query_templates() if t.name == key)
            ms = timed(conn, tmpl.sql, params)
            base = self.baseline_by_test.get(test_key(key, params), ms)
            if ms > base * tolerance + 0.2:
                regressions += 1
        return regressions

    def compress(self, round_id: int) -> None:
        current = list_indexes(self.conn)
        for idx in current:
            tmp = clone_connection(self.conn)
            drop_index(tmp, idx)
            regressions = self.count_regressions(tmp, tolerance=1.25)
            tmp.close()
            if regressions == 0:
                drop_index(self.conn, idx)
                self.memory_log.append(
                    {
                        "round": round_id,
                        "event": "compression_drop",
                        "index": idx,
                        "replay_tests": len(self.replay_tests),
                    }
                )

    def prune_to_budget(self, round_id: int) -> None:
        while len(list_indexes(self.conn)) > self.max_indexes:
            before = self.replay_latency_sum(self.conn)
            best_idx = None
            best_harm = None
            for idx in list_indexes(self.conn):
                tmp = clone_connection(self.conn)
                drop_index(tmp, idx)
                after = self.replay_latency_sum(tmp)
                regressions = self.count_regressions(tmp, tolerance=1.50)
                tmp.close()
                harm = (after - before) + regressions * 1_000.0
                if best_harm is None or harm < best_harm:
                    best_harm = harm
                    best_idx = idx
            if best_idx is None:
                return
            drop_index(self.conn, best_idx)
            if best_idx in self.applied_order:
                self.applied_order.remove(best_idx)
            self.memory_log.append(
                {
                    "round": round_id,
                    "event": "budget_drop_replay_min_harm",
                    "index": best_idx,
                    "estimated_harm": best_harm,
                    "replay_tests": len(self.replay_tests),
                }
            )

    def replay_latency_sum(self, conn: sqlite3.Connection) -> float:
        total = 0.0
        for key, params in self.replay_subset():
            tmpl = next(t for t in query_templates() if t.name == key)
            total += timed(conn, tmpl.sql, params)
        return total


def clone_connection(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.commit()
    tmp = sqlite3.connect(":memory:")
    conn.backup(tmp)
    tmp.execute("PRAGMA journal_mode=OFF")
    tmp.execute("PRAGMA synchronous=OFF")
    tmp.execute("PRAGMA temp_store=MEMORY")
    return tmp


def median_write_probe(conn: sqlite3.Connection, rng: random.Random, round_id: int) -> float:
    samples = [timed_write(conn, rng, round_id) for _ in range(2)]
    return statistics.median(samples)


def run_maintainer(
    maintainer_cls: type[Maintainer],
    base_db: Path,
    out_db: Path,
    seed: int,
    rounds: int,
    samples_per_round: int,
    slow_threshold_ms: float,
    max_indexes: int,
    max_replay_checks: int,
) -> tuple[list[dict], list[dict]]:
    if out_db.exists():
        out_db.unlink()
    shutil.copyfile(base_db, out_db)
    conn = sqlite3.connect(out_db)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    maintainer = maintainer_cls(conn, seed, slow_threshold_ms)
    maintainer.max_indexes = max_indexes
    maintainer.max_replay_checks = max_replay_checks
    rows: list[dict] = []
    for round_id in range(1, rounds + 1):
        maintainer.observe_round(round_id)
        metrics = evaluate(
            conn,
            round_id,
            seed,
            samples_per_round,
            maintainer.replay_tests,
            maintainer.baseline_by_test,
            regression_tolerance=1.50,
            slow_violation_threshold_ms=slow_threshold_ms,
        )
        rows.append(
            {
                "maintainer": maintainer.name,
                "round": round_id,
                "read_p50_ms": metrics.read_p50_ms,
                "read_p95_ms": metrics.read_p95_ms,
                "write_p50_ms": metrics.write_p50_ms,
                "write_p95_ms": metrics.write_p95_ms,
                "total_p95_ms": metrics.total_p95_ms,
                "index_count": metrics.index_count,
                "db_size_kib": metrics.db_size_kib,
                "slow_read_violations": metrics.slow_read_violations,
                "regressions": metrics.regressions,
                "known_templates": metrics.known_templates,
                "replay_tests": metrics.replay_tests,
            }
        )
    log = maintainer.memory_log
    conn.close()
    return rows, log


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    by_name: dict[str, list[dict]] = {}
    for row in rows:
        by_name.setdefault(str(row["maintainer"]), []).append(row)
    summary: list[dict] = []
    for name, group in sorted(by_name.items()):
        final = max(group, key=lambda r: int(r["round"]))
        avg_total = statistics.mean(float(r["total_p95_ms"]) for r in group)
        avg_read = statistics.mean(float(r["read_p95_ms"]) for r in group)
        avg_write = statistics.mean(float(r["write_p95_ms"]) for r in group)
        total_regressions = sum(int(r["regressions"]) for r in group)
        total_slow_read_violations = sum(int(r["slow_read_violations"]) for r in group)
        summary.append(
            {
                "maintainer": name,
                "avg_read_p95_ms": avg_read,
                "avg_write_p95_ms": avg_write,
                "avg_total_p95_ms": avg_total,
                "final_total_p95_ms": float(final["total_p95_ms"]),
                "final_index_count": int(final["index_count"]),
                "final_db_size_kib": float(final["db_size_kib"]),
                "total_slow_read_violations": total_slow_read_violations,
                "total_regressions": total_regressions,
                "final_replay_tests": int(final["replay_tests"]),
            }
        )
    return summary


def make_svg(rows: list[dict], out_path: Path) -> None:
    width, height = 920, 520
    margin = 70
    names = sorted({str(r["maintainer"]) for r in rows})
    colors = {
        "none": "#4c78a8",
        "all_indexes": "#f58518",
        "reactive_recent_budget": "#54a24b",
        "exec_memory": "#b279a2",
    }
    max_round = max(int(r["round"]) for r in rows)
    max_y = max(float(r["total_p95_ms"]) for r in rows) * 1.1

    def x(round_id: int) -> float:
        return margin + (round_id - 1) / max(1, max_round - 1) * (width - 2 * margin)

    def y(value: float) -> float:
        return height - margin - value / max_y * (height - 2 * margin)

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        f'<line x1="{margin}" y1="{height-margin}" x2="{width-margin}" y2="{height-margin}" stroke="#333"/>',
        f'<line x1="{margin}" y1="{margin}" x2="{margin}" y2="{height-margin}" stroke="#333"/>',
        '<text x="460" y="35" text-anchor="middle" font-family="Arial" font-size="18">Lifelong Query Workload: Total p95 Latency</text>',
        f'<text x="{width/2}" y="{height-20}" text-anchor="middle" font-family="Arial" font-size="13">Round</text>',
        f'<text x="18" y="{height/2}" transform="rotate(-90 18 {height/2})" text-anchor="middle" font-family="Arial" font-size="13">p95 ms</text>',
    ]
    for tick in range(0, 6):
        val = max_y * tick / 5
        yy = y(val)
        lines.append(f'<line x1="{margin-5}" y1="{yy:.1f}" x2="{width-margin}" y2="{yy:.1f}" stroke="#ddd"/>')
        lines.append(f'<text x="{margin-10}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial" font-size="11">{val:.1f}</text>')
    for name in names:
        group = sorted([r for r in rows if r["maintainer"] == name], key=lambda r: int(r["round"]))
        points = " ".join(f'{x(int(r["round"])):.1f},{y(float(r["total_p95_ms"])):.1f}' for r in group)
        color = colors.get(name, "#333")
        lines.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.5" points="{points}"/>')
        for r in group:
            lines.append(
                f'<circle cx="{x(int(r["round"])):.1f}" cy="{y(float(r["total_p95_ms"])):.1f}" r="2.5" fill="{color}"/>'
            )
    legend_x = width - margin - 210
    legend_y = margin + 8
    for i, name in enumerate(names):
        yy = legend_y + i * 24
        color = colors.get(name, "#333")
        lines.append(f'<rect x="{legend_x}" y="{yy-10}" width="12" height="12" fill="{color}"/>')
        lines.append(f'<text x="{legend_x+18}" y="{yy}" font-family="Arial" font-size="12">{name}</text>')
    lines.append("</svg>")
    out_path.write_text("\n".join(lines))


def patch_manifest(manifest_path: Path, generated: list[Path], command: str, seed: int) -> None:
    manifest = json.loads(manifest_path.read_text())
    known = {a["path"] for a in manifest["artifacts"]}
    for path in generated:
        rel = str(path.relative_to(ROOT))
        if rel in known:
            continue
        manifest["artifacts"].append(
            {
                "path": rel,
                "type": "generated",
                "description": "Generated by lifelong_query_memory.py",
                "command": command,
                "seed": seed,
            }
        )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--scale", type=int, default=3)
    parser.add_argument("--rounds", type=int, default=14)
    parser.add_argument("--samples-per-round", type=int, default=30)
    parser.add_argument("--slow-threshold-ms", type=float, default=3.0)
    parser.add_argument("--max-indexes", type=int, default=6)
    parser.add_argument("--max-replay-checks", type=int, default=18)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "lifelong_query_memory")
    args = parser.parse_args()

    if not args.out_dir.is_absolute():
        args.out_dir = ROOT / args.out_dir
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(exist_ok=True)
    base_db = ROOT / "data" / f"synthetic_workload_seed{args.seed}_scale{args.scale}.db"
    create_base_db(base_db, args.seed, args.scale)

    all_rows: list[dict] = []
    all_logs: dict[str, list[dict]] = {}
    maintainers: Iterable[type[Maintainer]] = [
        NoMaintenance,
        AllIndexes,
        ReactiveRecentBudget,
        ExecutableMemory,
    ]
    for maintainer_cls in maintainers:
        db_path = args.out_dir / f"{maintainer_cls.name}.db"
        rows, log = run_maintainer(
            maintainer_cls,
            base_db,
            db_path,
            args.seed,
            args.rounds,
            args.samples_per_round,
            args.slow_threshold_ms,
            args.max_indexes,
            args.max_replay_checks,
        )
        all_rows.extend(rows)
        all_logs[maintainer_cls.name] = log

    metrics_path = args.out_dir / "metrics_by_round.csv"
    summary_path = args.out_dir / "summary.csv"
    memory_path = args.out_dir / "memory_logs.json"
    figure_path = ROOT / "figures" / "lifelong_query_total_p95.svg"
    write_csv(metrics_path, all_rows)
    write_csv(summary_path, summarize(all_rows))
    memory_path.write_text(json.dumps(all_logs, indent=2) + "\n")
    make_svg(all_rows, figure_path)

    command = (
        f"python3 scripts/lifelong_query_memory.py --seed {args.seed} --scale {args.scale} "
        f"--rounds {args.rounds} --samples-per-round {args.samples_per_round} "
        f"--slow-threshold-ms {args.slow_threshold_ms} --max-indexes {args.max_indexes} "
        f"--max-replay-checks {args.max_replay_checks}"
    )
    patch_manifest(
        ROOT / "artifact_manifest.json",
        [base_db, metrics_path, summary_path, memory_path, figure_path],
        command,
        args.seed,
    )
    print(f"Wrote {metrics_path}")
    print(f"Wrote {summary_path}")
    print(f"Wrote {memory_path}")
    print(f"Wrote {figure_path}")


if __name__ == "__main__":
    main()
