#!/usr/bin/env python3
"""TPC-H-style lifelong query-maintenance benchmark.

This experiment is intentionally self-contained: it uses only Python's standard
library and SQLite. The workload is not TPC-H compliant; it is a compact
TPC-H-style schema and query stream designed to test executable memory under
bounded index capacity.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import itertools
import json
import os
import random
import shutil
import sqlite3
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class QueryTemplate:
    name: str
    introduction_round: int
    sql: str
    param_fn: Callable[[random.Random], tuple]
    candidates: tuple[str, ...]
    weight: int


@dataclass
class RoundCounters:
    maintenance_ms: float = 0.0
    candidate_trials: int = 0
    replay_checks: int = 0
    patches_applied: int = 0
    patches_dropped: int = 0


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


def timed_query(conn: sqlite3.Connection, sql: str, params: tuple) -> float:
    start = time.perf_counter()
    conn.execute(sql, params).fetchall()
    return (time.perf_counter() - start) * 1000.0


def apply_index(conn: sqlite3.Connection, create_sql: str) -> None:
    conn.execute(create_sql)
    conn.commit()


def drop_index(conn: sqlite3.Connection, idx: str) -> None:
    conn.execute(f"DROP INDEX IF EXISTS {idx}")
    conn.commit()


def index_name(create_sql: str) -> str:
    tokens = create_sql.replace("(", " ").split()
    return tokens[tokens.index("EXISTS") + 1] if "IF" in tokens else tokens[tokens.index("INDEX") + 1]


def list_indexes(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def clear_indexes(conn: sqlite3.Connection) -> None:
    for idx in list_indexes(conn):
        drop_index(conn, idx)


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


def date_window(rng: random.Random, max_start: int, width: int) -> tuple[int, int]:
    start = rng.randint(0, max_start)
    return start, start + width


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
        CREATE TABLE region (
          r_regionkey INTEGER PRIMARY KEY,
          r_name TEXT NOT NULL
        );
        CREATE TABLE nation (
          n_nationkey INTEGER PRIMARY KEY,
          n_name TEXT NOT NULL,
          n_regionkey INTEGER NOT NULL
        );
        CREATE TABLE supplier (
          s_suppkey INTEGER PRIMARY KEY,
          s_name TEXT NOT NULL,
          s_nationkey INTEGER NOT NULL
        );
        CREATE TABLE customer (
          c_custkey INTEGER PRIMARY KEY,
          c_name TEXT NOT NULL,
          c_mktsegment TEXT NOT NULL,
          c_nationkey INTEGER NOT NULL
        );
        CREATE TABLE orders (
          o_orderkey INTEGER PRIMARY KEY,
          o_custkey INTEGER NOT NULL,
          o_orderdate INTEGER NOT NULL,
          o_shippriority INTEGER NOT NULL,
          o_orderstatus TEXT NOT NULL
        );
        CREATE TABLE part (
          p_partkey INTEGER PRIMARY KEY,
          p_type TEXT NOT NULL,
          p_brand TEXT NOT NULL,
          p_container TEXT NOT NULL
        );
        CREATE TABLE lineitem (
          l_orderkey INTEGER NOT NULL,
          l_partkey INTEGER NOT NULL,
          l_suppkey INTEGER NOT NULL,
          l_quantity INTEGER NOT NULL,
          l_extendedprice REAL NOT NULL,
          l_discount REAL NOT NULL,
          l_tax REAL NOT NULL,
          l_returnflag TEXT NOT NULL,
          l_linestatus TEXT NOT NULL,
          l_shipdate INTEGER NOT NULL,
          l_commitdate INTEGER NOT NULL,
          l_receiptdate INTEGER NOT NULL,
          l_shipmode TEXT NOT NULL
        );
        """
    )

    regions = ["AFRICA", "AMERICA", "ASIA", "EUROPE", "MIDDLE EAST"]
    nations = [
        "ALGERIA",
        "ARGENTINA",
        "BRAZIL",
        "CANADA",
        "CHINA",
        "EGYPT",
        "ETHIOPIA",
        "FRANCE",
        "GERMANY",
        "INDIA",
        "INDONESIA",
        "IRAN",
        "IRAQ",
        "JAPAN",
        "JORDAN",
        "KENYA",
        "MOROCCO",
        "MOZAMBIQUE",
        "PERU",
        "ROMANIA",
        "SAUDI ARABIA",
        "VIETNAM",
        "RUSSIA",
        "UNITED KINGDOM",
        "UNITED STATES",
    ]
    conn.executemany("INSERT INTO region VALUES (?, ?)", list(enumerate(regions)))
    conn.executemany(
        "INSERT INTO nation VALUES (?, ?, ?)",
        [(i, name, i % len(regions)) for i, name in enumerate(nations)],
    )

    supplier_count = scale * 500
    customer_count = scale * 2_500
    order_count = scale * 10_000
    part_count = scale * 3_000
    line_count = scale * 45_000

    conn.executemany(
        "INSERT INTO supplier VALUES (?, ?, ?)",
        [(i, f"Supplier#{i:06d}", rng.randrange(len(nations))) for i in range(1, supplier_count + 1)],
    )
    segments = ["AUTOMOBILE", "BUILDING", "FURNITURE", "MACHINERY", "HOUSEHOLD"]
    conn.executemany(
        "INSERT INTO customer VALUES (?, ?, ?, ?)",
        [
            (i, f"Customer#{i:07d}", rng.choice(segments), rng.randrange(len(nations)))
            for i in range(1, customer_count + 1)
        ],
    )
    ptypes = ["PROMO BURNISHED", "PROMO ANODIZED", "STANDARD POLISHED", "ECONOMY BRUSHED"]
    brands = [f"Brand#{i}" for i in range(1, 6)]
    containers = ["SM BOX", "SM CASE", "MED BAG", "LG PACK"]
    conn.executemany(
        "INSERT INTO part VALUES (?, ?, ?, ?)",
        [
            (i, rng.choice(ptypes), rng.choice(brands), rng.choice(containers))
            for i in range(1, part_count + 1)
        ],
    )
    statuses = ["O", "F", "P"]
    orders = []
    for i in range(1, order_count + 1):
        orders.append(
            (
                i,
                rng.randint(1, customer_count),
                rng.randint(0, 2_190),
                rng.randint(0, 2),
                rng.choice(statuses),
            )
        )
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)

    returnflags = ["A", "N", "R"]
    linestatuses = ["O", "F"]
    shipmodes = ["AIR", "RAIL", "SHIP", "TRUCK", "MAIL"]
    lines = []
    for _ in range(line_count):
        orderkey = rng.randint(1, order_count)
        ship = rng.randint(0, 2_190)
        commit = ship + rng.randint(1, 12)
        receipt = commit + rng.randint(1, 12)
        lines.append(
            (
                orderkey,
                rng.randint(1, part_count),
                rng.randint(1, supplier_count),
                rng.randint(1, 50),
                float(rng.randint(1_000, 200_000)),
                rng.choice([0.00, 0.02, 0.04, 0.05, 0.06, 0.08, 0.10]),
                rng.choice([0.00, 0.02, 0.04, 0.06, 0.08]),
                rng.choice(returnflags),
                rng.choice(linestatuses),
                ship,
                commit,
                receipt,
                rng.choice(shipmodes),
            )
        )
    conn.executemany(
        "INSERT INTO lineitem VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        lines,
    )
    conn.commit()
    conn.close()


IDX = {
    "l_shipdate_discount_quantity": "CREATE INDEX IF NOT EXISTS idx_l_shipdate_discount_quantity ON lineitem(l_shipdate, l_discount, l_quantity)",
    "l_discount_shipdate_quantity": "CREATE INDEX IF NOT EXISTS idx_l_discount_shipdate_quantity ON lineitem(l_discount, l_shipdate, l_quantity)",
    "l_orderkey_shipdate": "CREATE INDEX IF NOT EXISTS idx_l_orderkey_shipdate ON lineitem(l_orderkey, l_shipdate)",
    "l_suppkey_orderkey": "CREATE INDEX IF NOT EXISTS idx_l_suppkey_orderkey ON lineitem(l_suppkey, l_orderkey)",
    "l_returnflag_orderkey": "CREATE INDEX IF NOT EXISTS idx_l_returnflag_orderkey ON lineitem(l_returnflag, l_orderkey)",
    "l_shipmode_receipt_commit": "CREATE INDEX IF NOT EXISTS idx_l_shipmode_receipt_commit ON lineitem(l_shipmode, l_receiptdate, l_commitdate)",
    "l_partkey_shipdate": "CREATE INDEX IF NOT EXISTS idx_l_partkey_shipdate ON lineitem(l_partkey, l_shipdate)",
    "o_custkey_orderdate": "CREATE INDEX IF NOT EXISTS idx_o_custkey_orderdate ON orders(o_custkey, o_orderdate)",
    "o_orderdate_custkey": "CREATE INDEX IF NOT EXISTS idx_o_orderdate_custkey ON orders(o_orderdate, o_custkey)",
    "c_mktsegment_custkey": "CREATE INDEX IF NOT EXISTS idx_c_mktsegment_custkey ON customer(c_mktsegment, c_custkey)",
    "c_nationkey_custkey": "CREATE INDEX IF NOT EXISTS idx_c_nationkey_custkey ON customer(c_nationkey, c_custkey)",
    "s_nationkey_suppkey": "CREATE INDEX IF NOT EXISTS idx_s_nationkey_suppkey ON supplier(s_nationkey, s_suppkey)",
    "n_regionkey_nationkey": "CREATE INDEX IF NOT EXISTS idx_n_regionkey_nationkey ON nation(n_regionkey, n_nationkey)",
    "p_type_partkey": "CREATE INDEX IF NOT EXISTS idx_p_type_partkey ON part(p_type, p_partkey)",
}


def templates() -> list[QueryTemplate]:
    return [
        QueryTemplate(
            name="q6_discount_revenue",
            introduction_round=1,
            sql=(
                "SELECT SUM(l_extendedprice * l_discount) FROM lineitem "
                "WHERE l_shipdate >= ? AND l_shipdate < ? "
                "AND l_discount BETWEEN ? AND ? AND l_quantity < ?"
            ),
            param_fn=lambda r: (
                *date_window(r, 1_825, 365),
                r.choice([0.02, 0.04, 0.05]),
                r.choice([0.06, 0.08, 0.10]),
                r.randint(12, 32),
            ),
            candidates=(IDX["l_shipdate_discount_quantity"], IDX["l_discount_shipdate_quantity"]),
            weight=3,
        ),
        QueryTemplate(
            name="q3_shipping_priority",
            introduction_round=3,
            sql=(
                "SELECT l.l_orderkey, SUM(l.l_extendedprice * (1 - l.l_discount)) AS revenue "
                "FROM customer c JOIN orders o ON c.c_custkey = o.o_custkey "
                "JOIN lineitem l ON l.l_orderkey = o.o_orderkey "
                "WHERE c.c_mktsegment = ? AND o.o_orderdate < ? AND l.l_shipdate > ? "
                "GROUP BY l.l_orderkey ORDER BY revenue DESC LIMIT 10"
            ),
            param_fn=lambda r: (
                r.choice(["AUTOMOBILE", "BUILDING", "FURNITURE", "MACHINERY", "HOUSEHOLD"]),
                r.randint(400, 1_700),
                r.randint(401, 2_190),
            ),
            candidates=(
                IDX["c_mktsegment_custkey"],
                IDX["o_custkey_orderdate"],
                IDX["o_orderdate_custkey"],
                IDX["l_orderkey_shipdate"],
            ),
            weight=2,
        ),
        QueryTemplate(
            name="q5_regional_revenue",
            introduction_round=5,
            sql=(
                "SELECT n.n_name, SUM(l.l_extendedprice * (1 - l.l_discount)) AS revenue "
                "FROM customer c JOIN orders o ON c.c_custkey = o.o_custkey "
                "JOIN lineitem l ON l.l_orderkey = o.o_orderkey "
                "JOIN supplier s ON s.s_suppkey = l.l_suppkey "
                "JOIN nation n ON n.n_nationkey = c.c_nationkey AND n.n_nationkey = s.s_nationkey "
                "JOIN region r ON r.r_regionkey = n.n_regionkey "
                "WHERE r.r_name = ? AND o.o_orderdate >= ? AND o.o_orderdate < ? "
                "GROUP BY n.n_name ORDER BY revenue DESC"
            ),
            param_fn=lambda r: (r.choice(["AFRICA", "AMERICA", "ASIA", "EUROPE", "MIDDLE EAST"]), *date_window(r, 1_825, 365)),
            candidates=(
                IDX["n_regionkey_nationkey"],
                IDX["c_nationkey_custkey"],
                IDX["s_nationkey_suppkey"],
                IDX["o_custkey_orderdate"],
                IDX["l_suppkey_orderkey"],
            ),
            weight=2,
        ),
        QueryTemplate(
            name="q10_returned_customers",
            introduction_round=7,
            sql=(
                "SELECT c.c_custkey, c.c_name, SUM(l.l_extendedprice * (1 - l.l_discount)) AS revenue "
                "FROM customer c JOIN orders o ON c.c_custkey = o.o_custkey "
                "JOIN lineitem l ON l.l_orderkey = o.o_orderkey "
                "WHERE o.o_orderdate >= ? AND o.o_orderdate < ? AND l.l_returnflag = 'R' "
                "GROUP BY c.c_custkey, c.c_name ORDER BY revenue DESC LIMIT 20"
            ),
            param_fn=lambda r: date_window(r, 2_070, 120),
            candidates=(IDX["o_orderdate_custkey"], IDX["o_custkey_orderdate"], IDX["l_returnflag_orderkey"], IDX["l_orderkey_shipdate"]),
            weight=2,
        ),
        QueryTemplate(
            name="q12_shipmode_priority",
            introduction_round=9,
            sql=(
                "SELECT l.l_shipmode, "
                "SUM(CASE WHEN o.o_orderstatus IN ('O', 'P') THEN 1 ELSE 0 END) AS high_line_count, "
                "SUM(CASE WHEN o.o_orderstatus = 'F' THEN 1 ELSE 0 END) AS low_line_count "
                "FROM orders o JOIN lineitem l ON o.o_orderkey = l.l_orderkey "
                "WHERE l.l_shipmode IN (?, ?) AND l.l_commitdate < l.l_receiptdate "
                "AND l.l_shipdate < l.l_commitdate AND l.l_receiptdate >= ? AND l.l_receiptdate < ? "
                "GROUP BY l.l_shipmode"
            ),
            param_fn=lambda r: (
                r.choice(["AIR", "RAIL", "SHIP", "TRUCK", "MAIL"]),
                r.choice(["AIR", "RAIL", "SHIP", "TRUCK", "MAIL"]),
                *date_window(r, 1_865, 365),
            ),
            candidates=(IDX["l_shipmode_receipt_commit"], IDX["l_orderkey_shipdate"]),
            weight=1,
        ),
        QueryTemplate(
            name="q14_promo_revenue",
            introduction_round=11,
            sql=(
                "SELECT 100.0 * SUM(CASE WHEN p.p_type LIKE 'PROMO%' "
                "THEN l.l_extendedprice * (1 - l.l_discount) ELSE 0 END) "
                "/ SUM(l.l_extendedprice * (1 - l.l_discount)) "
                "FROM lineitem l JOIN part p ON p.p_partkey = l.l_partkey "
                "WHERE l.l_shipdate >= ? AND l.l_shipdate < ?"
            ),
            param_fn=lambda r: date_window(r, 2_160, 30),
            candidates=(IDX["l_partkey_shipdate"], IDX["p_type_partkey"]),
            weight=1,
        ),
    ]


def active_templates(round_id: int) -> list[QueryTemplate]:
    return [t for t in templates() if t.introduction_round <= round_id]


def build_suite(
    seed: int,
    per_template: int,
    offset: int,
    reserved: set[tuple[str, tuple]] | None = None,
) -> list[tuple[str, tuple]]:
    suite: list[tuple[str, tuple]] = []
    reserved = reserved or set()
    used = set(reserved)
    rng = random.Random(seed + offset)
    for tmpl in templates():
        added = 0
        attempts = 0
        while added < per_template:
            item = (tmpl.name, tmpl.param_fn(rng))
            attempts += 1
            if item not in used:
                suite.append(item)
                used.add(item)
                added += 1
            if attempts > per_template * 100:
                raise RuntimeError(f"could not build disjoint suite for {tmpl.name}")
    return suite


def suite_keys(suite: list[tuple[str, tuple]]) -> set[tuple[str, tuple]]:
    return {(name, params) for name, params in suite}


def active_suite(round_id: int, suite: list[tuple[str, tuple]]) -> list[tuple[QueryTemplate, tuple]]:
    by_name = {t.name: t for t in templates()}
    out = []
    for name, params in suite:
        tmpl = by_name[name]
        if tmpl.introduction_round <= round_id:
            out.append((tmpl, params))
    return out


def build_online_trace(
    seed: int,
    rounds: int,
    reserved: set[tuple[str, tuple]],
    samples_per_weight: int = 2,
) -> dict[int, list[tuple[str, tuple]]]:
    """Build one disjoint online observation trace shared by all maintainers."""
    trace: dict[int, list[tuple[str, tuple]]] = {}
    used = set(reserved)
    for round_id in range(1, rounds + 1):
        rng = random.Random(seed + 120_000 + round_id * 997)
        weighted: list[QueryTemplate] = []
        for tmpl in active_templates(round_id):
            weighted.extend([tmpl] * tmpl.weight)
        target = max(4, len(weighted) * samples_per_weight)
        round_items: list[tuple[str, tuple]] = []
        attempts = 0
        while len(round_items) < target:
            tmpl = rng.choice(weighted)
            item = (tmpl.name, tmpl.param_fn(rng))
            attempts += 1
            if item not in used:
                round_items.append(item)
                used.add(item)
            if attempts > target * 200:
                raise RuntimeError(f"could not build disjoint online trace for round {round_id}")
        trace[round_id] = round_items
    return trace


def trace_keys(trace: dict[int, list[tuple[str, tuple]]]) -> set[tuple[str, tuple]]:
    out: set[tuple[str, tuple]] = set()
    for items in trace.values():
        out.update(items)
    return out


def evaluate_suite(
    conn: sqlite3.Connection,
    round_id: int,
    suite: list[tuple[str, tuple]],
    threshold_ms: float,
) -> dict:
    latencies = [timed_query(conn, tmpl.sql, params) for tmpl, params in active_suite(round_id, suite)]
    return {
        "test_queries": len(latencies),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_mean_ms": statistics.mean(latencies) if latencies else 0.0,
        "slow_violations": sum(1 for ms in latencies if ms > threshold_ms),
        "index_count": len(list_indexes(conn)),
        "db_size_kib": db_size_kib(conn),
    }


class Maintainer:
    name = "base"

    def __init__(
        self,
        conn: sqlite3.Connection,
        seed: int,
        budget: int,
        threshold_ms: float,
        validation_suite: list[tuple[str, tuple]],
        test_suite: list[tuple[str, tuple]],
        max_replay_checks: int,
        memory_dir: Path | None = None,
        online_trace: dict[int, list[tuple[str, tuple]]] | None = None,
    ) -> None:
        self.conn = conn
        self.seed = seed
        self.budget = budget
        self.threshold_ms = threshold_ms
        self.validation_suite = validation_suite
        self.test_suite = test_suite
        self.max_replay_checks = max_replay_checks
        self.memory_dir = memory_dir
        self.online_trace = online_trace or {}
        self.replay_memory: list[tuple[str, tuple]] = []
        self.applied_order: list[str] = []
        self.memory_log: list[dict] = []
        self.counters = RoundCounters()

    def observe_round(self, round_id: int) -> RoundCounters:
        self.counters = RoundCounters()
        start = time.perf_counter()
        self._observe_round(round_id)
        self.counters.maintenance_ms += (time.perf_counter() - start) * 1000.0
        return self.counters

    def _observe_round(self, round_id: int) -> None:
        raise NotImplementedError

    def remember_index(self, idx: str) -> None:
        if idx not in self.applied_order:
            self.applied_order.append(idx)

    def replay_subset(self) -> list[tuple[QueryTemplate, tuple]]:
        by_name = {t.name: t for t in templates()}
        chosen: list[tuple[str, tuple]] = []
        seen_templates = set()
        for item in reversed(self.replay_memory):
            name, _ = item
            if name not in seen_templates:
                chosen.append(item)
                seen_templates.add(name)
            if len(chosen) >= self.max_replay_checks:
                break
        chosen_keys = {(name, params) for name, params in chosen}
        for item in reversed(self.replay_memory):
            if len(chosen) >= self.max_replay_checks:
                break
            name, params = item
            key = (name, params)
            if key not in chosen_keys:
                chosen.append(item)
                chosen_keys.add(key)
        chosen.reverse()
        return [(by_name[name], params) for name, params in chosen]

    def replay_score(self, conn: sqlite3.Connection) -> tuple[float, int]:
        latencies = []
        for tmpl, params in self.replay_subset():
            latencies.append(timed_query(conn, tmpl.sql, params))
            self.counters.replay_checks += 1
        return (sum(latencies), sum(1 for ms in latencies if ms > self.threshold_ms))

    def online_observations(self, round_id: int) -> list[tuple[QueryTemplate, tuple]]:
        by_name = {t.name: t for t in templates()}
        if self.online_trace:
            return [(by_name[name], params) for name, params in self.online_trace[round_id]]
        rng = random.Random(self.seed + 120_000 + round_id * 997)
        return [(tmpl, tmpl.param_fn(rng)) for tmpl in active_templates(round_id)]


class NoMaintenance(Maintainer):
    name = "none"

    def _observe_round(self, round_id: int) -> None:
        return


class AllIndexes(Maintainer):
    name = "all_indexes"

    def _observe_round(self, round_id: int) -> None:
        for tmpl in active_templates(round_id):
            for sql in tmpl.candidates:
                idx = index_name(sql)
                if idx not in list_indexes(self.conn):
                    apply_index(self.conn, sql)
                    self.counters.patches_applied += 1
                    self.memory_log.append({"round": round_id, "event": "apply_all", "index": idx, "template": tmpl.name})


class ReactiveRecentBudget(Maintainer):
    name = "reactive_recent_budget"

    def _observe_round(self, round_id: int) -> None:
        for tmpl, params in self.online_observations(round_id):
            observed = timed_query(self.conn, tmpl.sql, params)
            if observed <= self.threshold_ms:
                continue
            best_sql = None
            best_ms = observed
            for sql in tmpl.candidates:
                idx = index_name(sql)
                if idx in list_indexes(self.conn):
                    continue
                tmp = clone_connection(self.conn)
                apply_index(tmp, sql)
                candidate_ms = timed_query(tmp, tmpl.sql, params)
                tmp.close()
                self.counters.candidate_trials += 1
                if candidate_ms < best_ms:
                    best_ms = candidate_ms
                    best_sql = sql
            if best_sql:
                idx = index_name(best_sql)
                apply_index(self.conn, best_sql)
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.memory_log.append({"round": round_id, "event": "reactive_apply", "index": idx, "template": tmpl.name, "before_ms": observed, "after_ms": best_ms})
                while len(list_indexes(self.conn)) > self.budget and self.applied_order:
                    evicted = self.applied_order.pop(0)
                    if evicted in list_indexes(self.conn):
                        drop_index(self.conn, evicted)
                        self.counters.patches_dropped += 1
                        self.memory_log.append({"round": round_id, "event": "fifo_drop", "index": evicted})


class CostAwareRecentBudget(Maintainer):
    name = "cost_aware_recent_budget"

    def _observe_round(self, round_id: int) -> None:
        recent_probe: list[tuple[QueryTemplate, tuple]] = []
        for tmpl, params in self.online_observations(round_id):
            recent_probe.append((tmpl, params))
            observed = timed_query(self.conn, tmpl.sql, params)
            if observed <= self.threshold_ms:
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
                candidate_ms = timed_query(tmp, tmpl.sql, params)
                tmp.close()
                self.counters.candidate_trials += 1
                score = observed - candidate_ms
                if score > best_score:
                    best_score = score
                    best_sql = sql
                    best_ms = candidate_ms
            if best_sql:
                idx = index_name(best_sql)
                apply_index(self.conn, best_sql)
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.memory_log.append({"round": round_id, "event": "cost_apply", "index": idx, "template": tmpl.name, "before_ms": observed, "after_ms": best_ms})
                self.prune_with_recent(round_id, recent_probe, protected_idx=idx)

    def recent_latency_sum(self, conn: sqlite3.Connection, probe: list[tuple[QueryTemplate, tuple]]) -> float:
        return sum(timed_query(conn, tmpl.sql, params) for tmpl, params in probe)

    def prune_with_recent(self, round_id: int, probe: list[tuple[QueryTemplate, tuple]], protected_idx: str) -> None:
        while len(list_indexes(self.conn)) > self.budget:
            before = self.recent_latency_sum(self.conn, probe)
            best_idx = None
            best_harm = None
            candidates = [idx for idx in list_indexes(self.conn) if idx != protected_idx]
            if not candidates:
                candidates = list_indexes(self.conn)
            for idx in candidates:
                tmp = clone_connection(self.conn)
                drop_index(tmp, idx)
                harm = self.recent_latency_sum(tmp, probe) - before
                tmp.close()
                self.counters.candidate_trials += 1
                if best_harm is None or harm < best_harm:
                    best_harm = harm
                    best_idx = idx
            if best_idx is None:
                return
            drop_index(self.conn, best_idx)
            if best_idx in self.applied_order:
                self.applied_order.remove(best_idx)
            self.counters.patches_dropped += 1
            self.memory_log.append({"round": round_id, "event": "recent_min_harm_drop", "index": best_idx, "estimated_harm": best_harm})


class QLearningIndexOptimizer(Maintainer):
    name = "q_learning_optimizer"

    def __init__(self, *args, epsilon: float = 0.25, alpha: float = 0.45, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.epsilon = epsilon
        self.alpha = alpha
        self.q_values: dict[str, float] = {}
        self.counts: dict[str, int] = {}

    def _observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 401)
        for tmpl, params in self.online_observations(round_id):
            observed = timed_query(self.conn, tmpl.sql, params)
            available = [sql for sql in tmpl.candidates if index_name(sql) not in list_indexes(self.conn)]
            if not available:
                continue
            if observed <= self.threshold_ms and rng.random() > 0.30:
                continue
            chosen = self.choose_action(tmpl.name, available, rng)
            idx = index_name(chosen)
            tmp = clone_connection(self.conn)
            apply_index(tmp, chosen)
            evicted = self.evict_in_tmp(tmp, protected_idx=idx)
            after = timed_query(tmp, tmpl.sql, params)
            tmp.close()
            reward = observed - after
            if evicted:
                reward -= max(0.0, self.q_values.get(evicted, 0.0)) * 0.30
            self.update_q(tmpl.name, idx, reward)
            self.counters.candidate_trials += 1
            if reward > 0.0:
                apply_index(self.conn, chosen)
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.memory_log.append({"round": round_id, "event": "q_apply", "index": idx, "template": tmpl.name, "reward": reward})
                self.evict_in_real(round_id, protected_idx=idx)

    def key(self, template_name: str, idx: str) -> str:
        return f"{template_name}:{idx}"

    def choose_action(self, template_name: str, candidates: list[str], rng: random.Random) -> str:
        if rng.random() < self.epsilon:
            return rng.choice(candidates)
        return max(candidates, key=lambda sql: self.q_values.get(self.key(template_name, index_name(sql)), 0.0))

    def update_q(self, template_name: str, idx: str, reward: float) -> None:
        key = self.key(template_name, idx)
        old = self.q_values.get(key, 0.0)
        self.q_values[key] = old + self.alpha * (reward - old)
        self.counts[key] = self.counts.get(key, 0) + 1

    def index_value(self, idx: str) -> float:
        vals = [value for key, value in self.q_values.items() if key.endswith(f":{idx}")]
        return statistics.mean(vals) if vals else 0.0

    def evict_in_tmp(self, conn: sqlite3.Connection, protected_idx: str) -> str | None:
        evicted = None
        while len(list_indexes(conn)) > self.budget:
            candidates = [idx for idx in list_indexes(conn) if idx != protected_idx]
            if not candidates:
                candidates = list_indexes(conn)
            evicted = min(candidates, key=self.index_value)
            drop_index(conn, evicted)
        return evicted

    def evict_in_real(self, round_id: int, protected_idx: str) -> None:
        while len(list_indexes(self.conn)) > self.budget:
            candidates = [idx for idx in list_indexes(self.conn) if idx != protected_idx]
            if not candidates:
                candidates = list_indexes(self.conn)
            evicted = min(candidates, key=self.index_value)
            drop_index(self.conn, evicted)
            if evicted in self.applied_order:
                self.applied_order.remove(evicted)
            self.counters.patches_dropped += 1
            self.memory_log.append({"round": round_id, "event": "q_drop", "index": evicted, "estimated_value": self.index_value(evicted)})


class UCBIndexOptimizer(QLearningIndexOptimizer):
    name = "ucb_bandit_optimizer"

    def __init__(self, *args, exploration: float = 1.2, **kwargs) -> None:
        super().__init__(*args, epsilon=0.0, alpha=1.0, **kwargs)
        self.exploration = exploration
        self.total_updates = 0

    def choose_action(self, template_name: str, candidates: list[str], rng: random.Random) -> str:
        def score(sql: str) -> float:
            idx = index_name(sql)
            key = self.key(template_name, idx)
            q = self.q_values.get(key, 0.0)
            count = self.counts.get(key, 0)
            bonus = self.exploration * ((max(1.0, self.total_updates) ** 0.5) / (count + 1))
            return q + bonus

        return max(candidates, key=score)

    def update_q(self, template_name: str, idx: str, reward: float) -> None:
        key = self.key(template_name, idx)
        count = self.counts.get(key, 0)
        old = self.q_values.get(key, 0.0)
        self.q_values[key] = (old * count + reward) / (count + 1)
        self.counts[key] = count + 1
        self.total_updates += 1


class ProbeBanditOptimizer(UCBIndexOptimizer):
    name = "probe_bandit_optimizer"

    def _observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 503)
        for tmpl, params in self.online_observations(round_id):
            observed = timed_query(self.conn, tmpl.sql, params)
            available = [sql for sql in tmpl.candidates if index_name(sql) not in list_indexes(self.conn)]
            if not available:
                continue
            if observed <= self.threshold_ms and rng.random() > 0.30:
                continue
            scored: list[tuple[float, float, str]] = []
            for sql in available:
                idx = index_name(sql)
                tmp = clone_connection(self.conn)
                apply_index(tmp, sql)
                evicted = self.evict_in_tmp(tmp, protected_idx=idx)
                after = timed_query(tmp, tmpl.sql, params)
                tmp.close()
                reward = observed - after
                if evicted:
                    reward -= max(0.0, self.index_value(evicted)) * 0.30
                self.update_q(tmpl.name, idx, reward)
                self.counters.candidate_trials += 1
                learned_score = self.q_values.get(self.key(tmpl.name, idx), 0.0)
                scored.append((reward, learned_score, sql))
            best_reward, best_learned, chosen = max(scored, key=lambda item: (item[0], item[1]))
            if best_reward > 0.0:
                idx = index_name(chosen)
                apply_index(self.conn, chosen)
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.memory_log.append(
                    {
                        "round": round_id,
                        "event": "probe_bandit_apply",
                        "index": idx,
                        "template": tmpl.name,
                        "reward": best_reward,
                        "learned_score": best_learned,
                        "probed": len(scored),
                    }
                )
                self.evict_in_real(round_id, protected_idx=idx)


class ExecutableMemory(Maintainer):
    name = "exec_memory"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.index_scores: dict[str, float] = {}

    def _observe_round(self, round_id: int) -> None:
        self.current_probe: list[tuple[QueryTemplate, tuple]] = []
        prior_code_memory = self.load_code_memory()
        for tmpl, params in self.online_observations(round_id):
            self.current_probe.append((tmpl, params))
            self.replay_memory.append((tmpl.name, params))
            observed = timed_query(self.conn, tmpl.sql, params)
            if observed <= self.threshold_ms:
                continue
            best_sql = None
            best_score = 0.0
            best_ms = observed
            _, current_violations = self.memory_score(self.conn)
            for sql in tmpl.candidates:
                idx = index_name(sql)
                if idx in list_indexes(self.conn):
                    continue
                tmp = clone_connection(self.conn)
                apply_index(tmp, sql)
                candidate_ms = timed_query(tmp, tmpl.sql, params)
                replay_latency, replay_violations = self.memory_score(tmp)
                tmp.close()
                self.counters.candidate_trials += 1
                speedup = observed - candidate_ms
                violation_gain = current_violations - replay_violations
                score = self.candidate_score(prior_code_memory, idx, speedup, violation_gain, replay_latency)
                if score > best_score:
                    best_score = score
                    best_sql = sql
                    best_ms = candidate_ms
            if best_sql:
                idx = index_name(best_sql)
                apply_index(self.conn, best_sql)
                self.remember_index(idx)
                self.update_index_score(idx, observed - best_ms)
                self.counters.patches_applied += 1
                self.memory_log.append({"round": round_id, "event": "memory_apply", "index": idx, "template": tmpl.name, "before_ms": observed, "after_ms": best_ms, "replay_items": len(self.replay_memory)})
                self.prune_with_memory(round_id, protected_idx=idx)
        self.write_and_reload_code_memory(round_id)

    def prune_with_memory(self, round_id: int, protected_idx: str) -> None:
        while len(list_indexes(self.conn)) > self.budget:
            before_latency, before_violations = self.memory_score(self.conn)
            best_idx = None
            best_harm = None
            candidates = [idx for idx in list_indexes(self.conn) if idx != protected_idx]
            if not candidates:
                candidates = list_indexes(self.conn)
            for idx in candidates:
                tmp = clone_connection(self.conn)
                drop_index(tmp, idx)
                after_latency, after_violations = self.memory_score(tmp)
                tmp.close()
                self.counters.candidate_trials += 1
                harm = self.eviction_harm(
                    self.load_code_memory(),
                    idx,
                    after_latency - before_latency,
                    after_violations - before_violations,
                    protected_idx == idx,
                )
                if best_harm is None or harm < best_harm:
                    best_harm = harm
                    best_idx = idx
            if best_idx is None:
                return
            drop_index(self.conn, best_idx)
            if best_idx in self.applied_order:
                self.applied_order.remove(best_idx)
            self.counters.patches_dropped += 1
            self.memory_log.append({"round": round_id, "event": "memory_min_harm_drop", "index": best_idx, "estimated_harm": best_harm, "replay_items": len(self.replay_memory)})

    def memory_score(self, conn: sqlite3.Connection) -> tuple[float, int]:
        weighted_items: list[tuple[QueryTemplate, tuple, float]] = [
            (tmpl, params, 0.12) for tmpl, params in self.replay_subset()
        ]
        existing = {(tmpl.name, params) for tmpl, params, _ in weighted_items}
        for tmpl, params in getattr(self, "current_probe", []):
            key = (tmpl.name, params)
            if key not in existing:
                weighted_items.append((tmpl, params, 3.0))
                existing.add(key)
        weighted_latency = 0.0
        weighted_violations = 0.0
        for tmpl, params, weight in weighted_items:
            ms = timed_query(conn, tmpl.sql, params)
            weighted_latency += ms * weight
            if ms > self.threshold_ms:
                weighted_violations += weight
            self.counters.replay_checks += 1
        return (weighted_latency, weighted_violations)

    def load_code_memory(self):
        if self.memory_dir is None:
            return None
        module_path = self.memory_dir / "executable_memory.py"
        if not module_path.exists():
            return None
        spec = importlib.util.spec_from_file_location(f"executable_memory_prior_{id(self)}", module_path)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.memory_log.append(
            {
                "round": getattr(module, "ROUND", None),
                "event": "code_memory_loaded_before_decision",
                "module": str(module_path),
                "active_indexes": list(getattr(module, "ACTIVE_INDEXES", [])),
                "replay_items": len(getattr(module, "REPLAY_MEMORY", [])),
            }
        )
        return module

    def prior_should_keep(self, module, idx: str) -> bool:
        return bool(module is not None and hasattr(module, "should_keep_index") and module.should_keep_index(idx))

    def candidate_score(self, module, idx: str, speedup: float, violation_gain: float, replay_latency: float) -> float:
        live_bonus = 0.08 * self.index_scores.get(idx, 0.0)
        if module is not None and hasattr(module, "candidate_score"):
            return float(module.candidate_score(idx, speedup, violation_gain, replay_latency)) + live_bonus
        prior_bonus = 0.25 if self.prior_should_keep(module, idx) else 0.0
        return speedup + 15.0 * violation_gain - 0.001 * replay_latency + prior_bonus + live_bonus

    def eviction_harm(
        self,
        module,
        idx: str,
        latency_delta: float,
        violation_delta: float,
        protected: bool,
    ) -> float:
        live_penalty = 0.05 * self.index_scores.get(idx, 0.0)
        if module is not None and hasattr(module, "eviction_harm"):
            return float(module.eviction_harm(idx, latency_delta, violation_delta, protected)) + live_penalty
        protected_penalty = 1_000.0 if protected else 0.0
        return latency_delta + 50.0 * violation_delta + live_penalty + protected_penalty

    def update_index_score(self, idx: str, speedup: float) -> None:
        old = self.index_scores.get(idx, 0.0)
        self.index_scores[idx] = 0.7 * old + 0.3 * max(0.0, speedup)

    def write_and_reload_code_memory(self, round_id: int) -> None:
        if self.memory_dir is None:
            return
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        module_path = self.memory_dir / "executable_memory.py"
        active_indexes = list_indexes(self.conn)
        replay = [(name, list(params)) for name, params in self.replay_memory]
        index_scores = {idx: round(score, 6) for idx, score in sorted(self.index_scores.items())}
        module_path.write_text(
            "\n".join(
                [
                    '"""Generated executable memory for the lifelong optimizer."""',
                    f"ROUND = {round_id}",
                    f"INDEX_BUDGET = {self.budget}",
                    f"ACTIVE_INDEXES = {active_indexes!r}",
                    f"INDEX_SCORES = {index_scores!r}",
                    f"REPLAY_MEMORY = {replay!r}",
                    "",
                    "def should_keep_index(index_name):",
                    "    return index_name in ACTIVE_INDEXES",
                    "",
                    "def candidate_score(index_name, speedup, violation_gain, replay_latency):",
                    "    keep_bonus = 0.25 if should_keep_index(index_name) else 0.0",
                    "    learned_bonus = 0.08 * INDEX_SCORES.get(index_name, 0.0)",
                    "    return speedup + 15.0 * violation_gain - 0.001 * replay_latency + keep_bonus + learned_bonus",
                    "",
                    "def eviction_harm(index_name, latency_delta, violation_delta, protected=False):",
                    "    protected_penalty = 1000.0 if protected else 0.0",
                    "    learned_penalty = 0.05 * INDEX_SCORES.get(index_name, 0.0)",
                    "    return latency_delta + 50.0 * violation_delta + learned_penalty + protected_penalty",
                    "",
                    "def replay_count():",
                    "    return len(REPLAY_MEMORY)",
                    "",
                ]
            )
        )
        spec = importlib.util.spec_from_file_location(f"executable_memory_{id(self)}", module_path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load generated code memory: {module_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        loaded_indexes = list(getattr(module, "ACTIVE_INDEXES"))
        if loaded_indexes != active_indexes:
            raise RuntimeError("generated code memory failed round-trip validation")
        probe_score = module.candidate_score("__probe__", 1.0, 0.0, 0.0)
        if not isinstance(probe_score, (int, float)):
            raise RuntimeError("generated candidate_score did not return a number")
        self.memory_log.append(
            {
                "round": round_id,
                "event": "code_memory_roundtrip",
                "module": str(module_path),
                "active_indexes": active_indexes,
                "replay_items": module.replay_count(),
            }
        )


class ExecutableMemoryNoReplay(ExecutableMemory):
    name = "exec_memory_no_replay"

    def replay_subset(self) -> list[tuple[QueryTemplate, tuple]]:
        return []


class JsonStateMemoryNoReplay(ExecutableMemoryNoReplay):
    name = "json_state_memory"

    def load_code_memory(self):
        if self.memory_dir is None:
            return None
        state_path = self.memory_dir / "state_memory.json"
        if not state_path.exists():
            return None
        state = json.loads(state_path.read_text())
        self.memory_log.append(
            {
                "round": state.get("round"),
                "event": "json_state_loaded_before_decision",
                "state": str(state_path),
                "active_indexes": state.get("active_indexes", []),
                "replay_items": len(state.get("replay_memory", [])),
            }
        )
        return None

    def write_and_reload_code_memory(self, round_id: int) -> None:
        if self.memory_dir is None:
            return
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        state_path = self.memory_dir / "state_memory.json"
        state = {
            "round": round_id,
            "index_budget": self.budget,
            "active_indexes": list_indexes(self.conn),
            "index_scores": self.index_scores,
            "replay_memory": [(name, list(params)) for name, params in self.replay_memory],
        }
        state_path.write_text(json.dumps(state, indent=2) + "\n")
        loaded = json.loads(state_path.read_text())
        if loaded["active_indexes"] != state["active_indexes"]:
            raise RuntimeError("JSON state memory failed round-trip validation")
        self.memory_log.append(
            {
                "round": round_id,
                "event": "json_state_roundtrip",
                "state": str(state_path),
                "active_indexes": state["active_indexes"],
                "replay_items": len(state["replay_memory"]),
            }
        )


class ValidationGreedyBudget(Maintainer):
    name = "validation_greedy_budget"

    def _observe_round(self, round_id: int) -> None:
        selected_indexes = self.select_round_indexes(round_id)
        for idx in list_indexes(self.conn):
            if idx not in selected_indexes:
                drop_index(self.conn, idx)
                self.counters.patches_dropped += 1
                self.memory_log.append({"round": round_id, "event": "validation_greedy_drop", "index": idx})
        for sql in all_candidate_indexes():
            idx = index_name(sql)
            if idx in selected_indexes and idx not in list_indexes(self.conn):
                apply_index(self.conn, sql)
                self.counters.patches_applied += 1
                self.memory_log.append({"round": round_id, "event": "validation_greedy_apply", "index": idx})

    def select_round_indexes(self, round_id: int) -> list[str]:
        selected: list[str] = []
        remaining = list(candidate_indexes_for_round(round_id))
        for _ in range(self.budget):
            best_sql = None
            best_score = None
            for sql in remaining:
                tmp = clone_connection(self.conn)
                clear_indexes(tmp)
                for chosen in selected:
                    apply_index(tmp, sql_by_index(chosen))
                apply_index(tmp, sql)
                score = self.round_score(tmp, round_id)
                tmp.close()
                self.counters.candidate_trials += 1
                if best_score is None or score < best_score:
                    best_score = score
                    best_sql = sql
            if best_sql is None:
                break
            selected.append(index_name(best_sql))
            remaining = [sql for sql in remaining if index_name(sql) != index_name(best_sql)]
        return selected

    def round_score(self, conn: sqlite3.Connection, round_id: int) -> float:
        latencies = []
        for tmpl, params in active_suite(round_id, self.validation_suite):
            latencies.append(timed_query(conn, tmpl.sql, params))
        violations = sum(1 for ms in latencies if ms > self.threshold_ms)
        return violations * 1_000.0 + sum(latencies)


class ExecutableTraceGreedyMemory(ExecutableMemory):
    name = "exec_trace_greedy_memory"

    def _observe_round(self, round_id: int) -> None:
        self.current_probe = self.online_observations(round_id)
        for tmpl, params in self.current_probe:
            self.replay_memory.append((tmpl.name, params))
        selected_indexes = self.select_round_indexes(round_id)
        for idx in list_indexes(self.conn):
            if idx not in selected_indexes:
                drop_index(self.conn, idx)
                self.counters.patches_dropped += 1
                self.memory_log.append({"round": round_id, "event": "trace_greedy_drop", "index": idx})
        for idx in selected_indexes:
            if idx not in list_indexes(self.conn):
                apply_index(self.conn, sql_by_index(idx))
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.memory_log.append({"round": round_id, "event": "trace_greedy_apply", "index": idx})
        for idx in selected_indexes:
            self.update_index_score(idx, max(0.0, 1.0 / (1.0 + selected_indexes.index(idx))))
        self.write_and_reload_code_memory(round_id)

    def select_round_indexes(self, round_id: int) -> list[str]:
        selected: list[str] = []
        remaining = list(candidate_indexes_for_round(round_id))
        for _ in range(self.budget):
            best_sql = None
            best_score = None
            for sql in remaining:
                idx = index_name(sql)
                tmp = clone_connection(self.conn)
                clear_indexes(tmp)
                for chosen in selected:
                    apply_index(tmp, sql_by_index(chosen))
                apply_index(tmp, sql)
                score = self.trace_score(tmp, round_id)
                tmp.close()
                self.counters.candidate_trials += 1
                if best_score is None or score < best_score:
                    best_score = score
                    best_sql = sql
            if best_sql is None:
                break
            selected.append(index_name(best_sql))
            remaining = [sql for sql in remaining if index_name(sql) != index_name(best_sql)]
        return selected

    def trace_score(self, conn: sqlite3.Connection, round_id: int) -> float:
        weighted_latencies: list[tuple[float, float]] = []
        for tmpl, params in getattr(self, "current_probe", []):
            weighted_latencies.append((timed_query(conn, tmpl.sql, params), 3.0))
        for tmpl, params in active_suite(round_id, self.validation_suite):
            weighted_latencies.append((timed_query(conn, tmpl.sql, params), 1.0))
        for tmpl, params in self.replay_subset():
            weighted_latencies.append((timed_query(conn, tmpl.sql, params), 0.15))
            self.counters.replay_checks += 1
        if not weighted_latencies:
            return 0.0
        expanded: list[float] = []
        for latency, weight in weighted_latencies:
            expanded.extend([latency] * max(1, int(round(weight * 4))))
        violations = sum(weight for latency, weight in weighted_latencies if latency > self.threshold_ms)
        return violations * 1_000.0 + percentile(expanded, 0.95) * 20.0 + sum(latency * weight for latency, weight in weighted_latencies)


def all_candidate_indexes() -> list[str]:
    seen = set()
    out = []
    for tmpl in templates():
        for sql in tmpl.candidates:
            idx = index_name(sql)
            if idx not in seen:
                seen.add(idx)
                out.append(sql)
    return out


def candidate_indexes_for_round(round_id: int) -> list[str]:
    seen = set()
    out = []
    for tmpl in active_templates(round_id):
        for sql in tmpl.candidates:
            idx = index_name(sql)
            if idx not in seen:
                seen.add(idx)
                out.append(sql)
    return out


def sql_by_index(idx: str) -> str:
    for sql in all_candidate_indexes():
        if index_name(sql) == idx:
            return sql
    raise KeyError(idx)


def run_maintainer(
    cls: type[Maintainer],
    base_db: Path,
    out_db: Path,
    seed: int,
    rounds: int,
    budget: int,
    threshold_ms: float,
    validation_suite: list[tuple[str, tuple]],
    test_suite: list[tuple[str, tuple]],
    max_replay_checks: int,
    online_trace: dict[int, list[tuple[str, tuple]]],
) -> tuple[list[dict], list[dict]]:
    if out_db.exists():
        out_db.unlink()
    shutil.copyfile(base_db, out_db)
    conn = sqlite3.connect(out_db)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    memory_dir = out_db.parent / f"{cls.name}_memory"
    maintainer = cls(
        conn,
        seed,
        budget,
        threshold_ms,
        validation_suite,
        test_suite,
        max_replay_checks,
        memory_dir,
        online_trace,
    )
    rows = []
    for round_id in range(1, rounds + 1):
        counters = maintainer.observe_round(round_id)
        metrics = evaluate_suite(conn, round_id, test_suite, threshold_ms)
        rows.append(
            {
                "maintainer": maintainer.name,
                "round": round_id,
                "budget": budget,
                "test_queries": metrics["test_queries"],
                "latency_p50_ms": metrics["latency_p50_ms"],
                "latency_p95_ms": metrics["latency_p95_ms"],
                "latency_mean_ms": metrics["latency_mean_ms"],
                "slow_violations": metrics["slow_violations"],
                "index_count": metrics["index_count"],
                "db_size_kib": metrics["db_size_kib"],
                "maintenance_ms": counters.maintenance_ms,
                "candidate_trials": counters.candidate_trials,
                "replay_checks": counters.replay_checks,
                "patches_applied": counters.patches_applied,
                "patches_dropped": counters.patches_dropped,
            }
        )
    log = maintainer.memory_log
    conn.close()
    return rows, log


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    by_name: dict[str, list[dict]] = {}
    for row in rows:
        by_name.setdefault(str(row["maintainer"]), []).append(row)
    summary = []
    for name, group in sorted(by_name.items()):
        final = max(group, key=lambda r: int(r["round"]))
        summary.append(
            {
                "maintainer": name,
                "avg_latency_p95_ms": statistics.mean(float(r["latency_p95_ms"]) for r in group),
                "avg_latency_mean_ms": statistics.mean(float(r["latency_mean_ms"]) for r in group),
                "total_slow_violations": sum(int(r["slow_violations"]) for r in group),
                "final_latency_p95_ms": float(final["latency_p95_ms"]),
                "final_index_count": int(final["index_count"]),
                "final_db_size_kib": float(final["db_size_kib"]),
                "total_maintenance_ms": sum(float(r["maintenance_ms"]) for r in group),
                "total_candidate_trials": sum(int(r["candidate_trials"]) for r in group),
                "total_replay_checks": sum(int(r["replay_checks"]) for r in group),
                "total_patches_applied": sum(int(r["patches_applied"]) for r in group),
                "total_patches_dropped": sum(int(r["patches_dropped"]) for r in group),
            }
        )
    return summary


def update_manifest(paths: list[Path], command: str, seed: int) -> None:
    if os.environ.get("SKIP_MANIFEST") == "1":
        return
    manifest_path = ROOT / "artifact_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest.setdefault("artifacts", [])
    known = {a["path"] for a in manifest["artifacts"]}
    for path in paths:
        rel = str(path.relative_to(ROOT))
        if rel in known:
            continue
        manifest["artifacts"].append(
            {
                "path": rel,
                "type": "generated",
                "description": "Generated by tpch_lifelong_memory.py",
                "command": command,
                "seed": seed,
            }
        )
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--scale", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--budget", type=int, default=4)
    parser.add_argument("--threshold-ms", type=float, default=6.0)
    parser.add_argument("--validation-per-template", type=int, default=4)
    parser.add_argument("--test-per-template", type=int, default=8)
    parser.add_argument("--max-replay-checks", type=int, default=10)
    parser.add_argument(
        "--maintainers",
        default="",
        help="Optional comma-separated maintainer names to run.",
    )
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "tpch_lifelong")
    args = parser.parse_args()
    if not args.out_dir.is_absolute():
        args.out_dir = ROOT / args.out_dir
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(exist_ok=True)

    base_db = ROOT / "data" / f"tpch_style_seed{args.seed}_scale{args.scale}.db"
    create_base_db(base_db, args.seed, args.scale)
    validation_suite = build_suite(args.seed, args.validation_per_template, offset=50_000)
    test_suite = build_suite(args.seed, args.test_per_template, offset=80_000, reserved=suite_keys(validation_suite))
    online_trace = build_online_trace(args.seed, args.rounds, reserved=suite_keys(validation_suite) | suite_keys(test_suite))
    validation_test_overlap = suite_keys(validation_suite) & suite_keys(test_suite)
    online_validation_overlap = trace_keys(online_trace) & suite_keys(validation_suite)
    online_test_overlap = trace_keys(online_trace) & suite_keys(test_suite)
    if validation_test_overlap:
        raise RuntimeError(f"validation/test overlap detected: {len(validation_test_overlap)}")
    if online_validation_overlap:
        raise RuntimeError(f"online/validation overlap detected: {len(online_validation_overlap)}")
    if online_test_overlap:
        raise RuntimeError(f"online/test overlap detected: {len(online_test_overlap)}")

    maintainers: list[type[Maintainer]] = [
        NoMaintenance,
        AllIndexes,
        ReactiveRecentBudget,
        CostAwareRecentBudget,
        QLearningIndexOptimizer,
        UCBIndexOptimizer,
        ProbeBanditOptimizer,
        JsonStateMemoryNoReplay,
        ExecutableMemoryNoReplay,
        ExecutableMemory,
        ValidationGreedyBudget,
        ExecutableTraceGreedyMemory,
    ]
    if args.maintainers:
        wanted = {name.strip() for name in args.maintainers.split(",") if name.strip()}
        known = {cls.name for cls in maintainers}
        unknown = wanted - known
        if unknown:
            raise SystemExit(f"unknown maintainers: {sorted(unknown)}; known: {sorted(known)}")
        maintainers = [cls for cls in maintainers if cls.name in wanted]
    all_rows = []
    all_logs = {}
    for cls in maintainers:
        rows, logs = run_maintainer(
            cls,
            base_db,
            args.out_dir / f"{cls.name}.db",
            args.seed,
            args.rounds,
            args.budget,
            args.threshold_ms,
            validation_suite,
            test_suite,
            args.max_replay_checks,
            online_trace,
        )
        all_rows.extend(rows)
        all_logs[cls.name] = logs

    metrics_path = args.out_dir / "metrics_by_round.csv"
    summary_path = args.out_dir / "summary.csv"
    logs_path = args.out_dir / "memory_logs.json"
    online_path = args.out_dir / "online_trace.json"
    validation_path = args.out_dir / "validation_suite.json"
    test_path = args.out_dir / "test_suite.json"
    write_csv(metrics_path, all_rows)
    write_csv(summary_path, summarize(all_rows))
    logs_path.write_text(json.dumps(all_logs, indent=2) + "\n")
    online_path.write_text(json.dumps(online_trace, indent=2) + "\n")
    validation_path.write_text(json.dumps(validation_suite, indent=2) + "\n")
    test_path.write_text(json.dumps(test_suite, indent=2) + "\n")
    split_path = args.out_dir / "split_audit.json"
    split_path.write_text(
        json.dumps(
            {
                "validation_items": len(validation_suite),
                "test_items": len(test_suite),
                "online_items": sum(len(items) for items in online_trace.values()),
                "validation_test_overlap": 0,
                "online_validation_overlap": 0,
                "online_test_overlap": 0,
            },
            indent=2,
        )
        + "\n"
    )

    command = (
        f"python3 scripts/tpch_lifelong_memory.py --seed {args.seed} --scale {args.scale} "
        f"--rounds {args.rounds} --budget {args.budget} --threshold-ms {args.threshold_ms} "
        f"--validation-per-template {args.validation_per_template} --test-per-template {args.test_per_template} "
        f"--max-replay-checks {args.max_replay_checks}"
    )
    update_manifest([base_db, metrics_path, summary_path, logs_path, online_path, validation_path, test_path, split_path], command, args.seed)
    print(f"Wrote {metrics_path}")
    print(f"Wrote {summary_path}")
    print(f"Wrote {logs_path}")
    print(f"Wrote {online_path}")
    print(f"Wrote {validation_path}")
    print(f"Wrote {test_path}")
    print(f"Wrote {split_path}")


if __name__ == "__main__":
    main()
