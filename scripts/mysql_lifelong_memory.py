#!/usr/bin/env python3
"""MySQL lifelong query-maintenance benchmark.

This is a second-engine companion to the SQLite TPC-H-style benchmark. It keeps
the experiment intentionally smaller because it talks to a local MySQL Docker
container through the command-line client, but it exercises the complete
maintenance loop: online observations, generated executable memory, learned
online baselines, a hard index budget, and held-out test evaluation.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import random
import statistics
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONN = None


@dataclass(frozen=True)
class QueryTemplate:
    name: str
    introduction_round: int
    sql: str
    param_fn: object
    candidates: tuple[str, ...]
    weight: int


@dataclass
class Counters:
    maintenance_ms: float = 0.0
    candidate_trials: int = 0
    replay_checks: int = 0
    patches_applied: int = 0
    patches_dropped: int = 0


IDX = {
    "tenant_day": "CREATE INDEX idx_tenant_day ON events(tenant_id, event_day)",
    "campaign_day": "CREATE INDEX idx_campaign_day ON events(campaign_id, event_day)",
    "product_day_quantity": "CREATE INDEX idx_product_day_quantity ON events(product_id, event_day, quantity)",
    "region_status_day": "CREATE INDEX idx_region_status_day ON events(region_id, status_id, event_day)",
    "device_day": "CREATE INDEX idx_device_day ON events(device_id, event_day)",
    "status_day_amount": "CREATE INDEX idx_status_day_amount ON events(status_id, event_day, amount_cents)",
    "day_tenant": "CREATE INDEX idx_day_tenant ON events(event_day, tenant_id)",
    "day_campaign": "CREATE INDEX idx_day_campaign ON events(event_day, campaign_id)",
}


def mysql(sql: str) -> str:
    global CONN
    try:
        import pymysql
        from pymysql.constants import CLIENT

        statements = [part.strip() for part in sql.split(";\n") if part.strip()]
        if CONN is None:
            password = os.environ.get("MYSQL_ROOT_PASSWORD", "")
            CONN = pymysql.connect(
                host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
                port=int(os.environ.get("MYSQL_PORT", "3306")),
                user=os.environ.get("MYSQL_USER", "root"),
                password=password,
                autocommit=True,
                client_flag=CLIENT.MULTI_STATEMENTS,
            )
        rows_out = []
        with CONN.cursor() as cur:
            # Large database-initialization scripts can exceed connection packet
            # limits if sent as one multi-statement string. Execute the script
            # statement-by-statement while keeping normal single-result queries
            # on the compact path.
            if len(statements) > 1:
                for statement in statements:
                    cur.execute(statement)
                    while True:
                        if cur.description:
                            for row in cur.fetchall():
                                rows_out.append("\t".join(str(x) for x in row))
                        if not cur.nextset():
                            break
            else:
                cur.execute(sql)
                while True:
                    if cur.description:
                        for row in cur.fetchall():
                            rows_out.append("\t".join(str(x) for x in row))
                    if not cur.nextset():
                        break
        return "\n".join(rows_out) + ("\n" if rows_out else "")
    except ImportError:
        pass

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
        raise RuntimeError(proc.stderr + "\nSQL:\n" + sql[:1000])
    return proc.stdout


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


def index_name(create_sql: str) -> str:
    tokens = create_sql.split()
    return tokens[tokens.index("INDEX") + 1]


def sql_by_index(idx: str) -> str:
    for sql in all_candidate_indexes():
        if index_name(sql) == idx:
            return sql
    raise KeyError(idx)


def date_window(rng: random.Random, max_start: int, width: int) -> tuple[int, int]:
    start = rng.randint(0, max_start)
    return start, start + width


def templates() -> list[QueryTemplate]:
    return [
        QueryTemplate(
            "tenant_revenue",
            1,
            "SELECT SQL_NO_CACHE SUM(amount_cents) FROM events WHERE tenant_id = %s AND event_day >= %s AND event_day < %s",
            lambda r: (r.randint(1, 1200), *date_window(r, 1400, 45)),
            (IDX["tenant_day"], IDX["day_tenant"]),
            3,
        ),
        QueryTemplate(
            "campaign_revenue",
            3,
            "SELECT SQL_NO_CACHE SUM(amount_cents) FROM events WHERE campaign_id = %s AND event_day >= %s AND event_day < %s",
            lambda r: (r.randint(1, 2200), *date_window(r, 1400, 45)),
            (IDX["campaign_day"], IDX["day_campaign"]),
            3,
        ),
        QueryTemplate(
            "product_quantity",
            5,
            "SELECT SQL_NO_CACHE COUNT(*) FROM events WHERE product_id = %s AND event_day >= %s AND event_day < %s AND quantity < %s",
            lambda r: (r.randint(1, 5000), *date_window(r, 1400, 60), r.randint(5, 25)),
            (IDX["product_day_quantity"],),
            2,
        ),
        QueryTemplate(
            "regional_status",
            7,
            "SELECT SQL_NO_CACHE SUM(amount_cents) FROM events WHERE region_id = %s AND status_id = %s AND event_day >= %s AND event_day < %s",
            lambda r: (r.randint(1, 35), r.randint(1, 6), *date_window(r, 1400, 60)),
            (IDX["region_status_day"], IDX["status_day_amount"]),
            2,
        ),
        QueryTemplate(
            "device_activity",
            9,
            "SELECT SQL_NO_CACHE COUNT(*) FROM events WHERE device_id = %s AND event_day >= %s AND event_day < %s",
            lambda r: (r.randint(1, 260), *date_window(r, 1400, 30)),
            (IDX["device_day"],),
            1,
        ),
        QueryTemplate(
            "status_amount",
            11,
            "SELECT SQL_NO_CACHE AVG(amount_cents) FROM events WHERE status_id = %s AND event_day >= %s AND event_day < %s AND amount_cents >= %s",
            lambda r: (r.randint(1, 6), *date_window(r, 1400, 30), r.randint(10_000, 70_000)),
            (IDX["status_day_amount"],),
            1,
        ),
    ]


def active_templates(round_id: int) -> list[QueryTemplate]:
    return [t for t in templates() if t.introduction_round <= round_id]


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


def render(sql: str, params: tuple[int, ...]) -> str:
    out = sql
    for value in params:
        out = out.replace("%s", str(int(value)), 1)
    return out


def timed_query(db: str, sql: str, params: tuple[int, ...]) -> float:
    query = render(sql, params)
    global CONN
    if CONN is not None:
        with CONN.cursor() as cur:
            cur.execute(f"USE {db}")
            start = time.perf_counter()
            cur.execute(query)
            cur.fetchall()
            return (time.perf_counter() - start) * 1000.0
    profile_sql = f"USE {db}; SET profiling = 1; {query}; SHOW PROFILES;"
    output = mysql(profile_sql)
    durations = []
    for line in output.strip().splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].isdigit() and "SELECT SQL_NO_CACHE" in parts[2]:
            durations.append(float(parts[1]) * 1000.0)
    if not durations:
        raise RuntimeError("could not parse MySQL profiling output")
    return durations[-1]


def list_indexes(db: str) -> list[str]:
    out = mysql(
        f"SELECT INDEX_NAME FROM information_schema.statistics "
        f"WHERE TABLE_SCHEMA='{db}' AND TABLE_NAME='events' AND INDEX_NAME <> 'PRIMARY' "
        f"GROUP BY INDEX_NAME ORDER BY INDEX_NAME;"
    )
    return [line.strip() for line in out.splitlines() if line.strip()]


def apply_index(db: str, create_sql: str) -> None:
    idx = index_name(create_sql)
    if idx in list_indexes(db):
        return
    mysql(f"USE {db}; {create_sql};")


def drop_index(db: str, idx: str) -> None:
    if idx not in list_indexes(db):
        return
    mysql(f"USE {db}; DROP INDEX {idx} ON events;")


def db_size_kib(db: str) -> float:
    out = mysql(
        "SELECT COALESCE(SUM(data_length + index_length), 0) / 1024 "
        f"FROM information_schema.tables WHERE table_schema='{db}';"
    ).strip()
    return float(out) if out else 0.0


def create_database(db: str, seed: int, rows: int) -> None:
    rng = random.Random(seed)
    statements = [
        f"DROP DATABASE IF EXISTS {db}",
        f"CREATE DATABASE {db}",
        f"USE {db}",
        """
        CREATE TABLE events (
          id INT PRIMARY KEY,
          event_day INT NOT NULL,
          tenant_id INT NOT NULL,
          campaign_id INT NOT NULL,
          product_id INT NOT NULL,
          region_id INT NOT NULL,
          device_id INT NOT NULL,
          status_id INT NOT NULL,
          quantity INT NOT NULL,
          amount_cents INT NOT NULL
        ) ENGINE=InnoDB
        """,
    ]
    batch = []
    for i in range(1, rows + 1):
        batch.append(
            "("
            + ",".join(
                str(x)
                for x in (
                    i,
                    rng.randint(0, 1459),
                    rng.randint(1, 1200),
                    rng.randint(1, 2200),
                    rng.randint(1, 5000),
                    rng.randint(1, 35),
                    rng.randint(1, 260),
                    rng.randint(1, 6),
                    rng.randint(1, 50),
                    rng.randint(200, 200_000),
                )
            )
            + ")"
        )
        if len(batch) >= 1000:
            statements.append("INSERT INTO events VALUES " + ",".join(batch))
            batch.clear()
    if batch:
        statements.append("INSERT INTO events VALUES " + ",".join(batch))
    mysql(";\n".join(statements) + ";\n")


def clone_database(src: str, dst: str) -> None:
    create = mysql(f"SHOW CREATE TABLE {src}.events;").split("\t", 1)[1]
    statements = [
        f"DROP DATABASE IF EXISTS {dst}",
        f"CREATE DATABASE {dst}",
        f"USE {dst}",
        create,
        f"INSERT INTO {dst}.events SELECT * FROM {src}.events",
    ]
    mysql(";\n".join(statements) + ";\n")


def build_suite(seed: int, per_template: int, offset: int, reserved: set[tuple[str, tuple[int, ...]]] | None = None) -> list[tuple[str, tuple[int, ...]]]:
    rng = random.Random(seed + offset)
    used = set(reserved or set())
    out = []
    for tmpl in templates():
        added = 0
        while added < per_template:
            item = (tmpl.name, tuple(tmpl.param_fn(rng)))
            if item not in used:
                used.add(item)
                out.append(item)
                added += 1
    return out


def suite_keys(suite: list[tuple[str, tuple[int, ...]]]) -> set[tuple[str, tuple[int, ...]]]:
    return set(suite)


def active_suite(round_id: int, suite: list[tuple[str, tuple[int, ...]]]) -> list[tuple[QueryTemplate, tuple[int, ...]]]:
    by_name = {tmpl.name: tmpl for tmpl in templates()}
    out = []
    for name, params in suite:
        tmpl = by_name[name]
        if tmpl.introduction_round <= round_id:
            out.append((tmpl, params))
    return out


def evaluate(db: str, round_id: int, suite: list[tuple[str, tuple[int, ...]]], threshold_ms: float) -> dict:
    latencies = [timed_query(db, tmpl.sql, params) for tmpl, params in active_suite(round_id, suite)]
    return {
        "test_queries": len(latencies),
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_mean_ms": statistics.mean(latencies) if latencies else 0.0,
        "slow_violations": sum(1 for ms in latencies if ms > threshold_ms),
        "index_count": len(list_indexes(db)),
        "db_size_kib": db_size_kib(db),
    }


class Maintainer:
    name = "base"

    def __init__(self, db: str, seed: int, budget: int, threshold_ms: float, max_replay_checks: int, memory_dir: Path) -> None:
        self.db = db
        self.seed = seed
        self.budget = budget
        self.threshold_ms = threshold_ms
        self.max_replay_checks = max_replay_checks
        self.memory_dir = memory_dir
        self.replay_memory: list[tuple[str, tuple[int, ...]]] = []
        self.applied_order: list[str] = []
        self.index_scores: dict[str, float] = {}
        self.logs: list[dict] = []
        self.counters = Counters()

    def observe_round(self, round_id: int) -> Counters:
        self.counters = Counters()
        start = time.perf_counter()
        self._observe_round(round_id)
        self.counters.maintenance_ms += (time.perf_counter() - start) * 1000.0
        return self.counters

    def _observe_round(self, round_id: int) -> None:
        raise NotImplementedError

    def remember_index(self, idx: str) -> None:
        if idx not in self.applied_order:
            self.applied_order.append(idx)

    def replay_subset(self) -> list[tuple[QueryTemplate, tuple[int, ...]]]:
        by_name = {tmpl.name: tmpl for tmpl in templates()}
        chosen = list(reversed(self.replay_memory))[: self.max_replay_checks]
        chosen.reverse()
        return [(by_name[name], params) for name, params in chosen]


class NoMaintenance(Maintainer):
    name = "none"

    def _observe_round(self, round_id: int) -> None:
        return


class AllIndexes(Maintainer):
    name = "all_indexes"

    def _observe_round(self, round_id: int) -> None:
        for tmpl in active_templates(round_id):
            for sql in tmpl.candidates:
                if index_name(sql) not in list_indexes(self.db):
                    apply_index(self.db, sql)
                    self.counters.patches_applied += 1


class CostAwareRecentBudget(Maintainer):
    name = "cost_aware_recent_budget"

    def _observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 211)
        recent_probe: list[tuple[QueryTemplate, tuple[int, ...]]] = []
        for tmpl in active_templates(round_id):
            params = tuple(tmpl.param_fn(rng))
            recent_probe.append((tmpl, params))
            observed = timed_query(self.db, tmpl.sql, params)
            if observed <= self.threshold_ms:
                continue
            best_sql = None
            best_gain = 0.0
            best_ms = observed
            for sql in tmpl.candidates:
                idx = index_name(sql)
                if idx in list_indexes(self.db):
                    continue
                apply_index(self.db, sql)
                candidate_ms = timed_query(self.db, tmpl.sql, params)
                drop_index(self.db, idx)
                self.counters.candidate_trials += 1
                gain = observed - candidate_ms
                if gain > best_gain:
                    best_gain = gain
                    best_sql = sql
                    best_ms = candidate_ms
            if best_sql:
                idx = index_name(best_sql)
                apply_index(self.db, best_sql)
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.logs.append({"round": round_id, "event": "cost_apply", "index": idx, "before_ms": observed, "after_ms": best_ms})
                self.prune(round_id, recent_probe, protected=idx)

    def score_probe(self, probe: list[tuple[QueryTemplate, tuple[int, ...]]]) -> float:
        return sum(timed_query(self.db, tmpl.sql, params) for tmpl, params in probe)

    def prune(self, round_id: int, probe: list[tuple[QueryTemplate, tuple[int, ...]]], protected: str) -> None:
        while len(list_indexes(self.db)) > self.budget:
            before = self.score_probe(probe)
            best_idx = None
            best_harm = None
            candidates = [idx for idx in list_indexes(self.db) if idx != protected] or list_indexes(self.db)
            for idx in candidates:
                create_sql = sql_by_index(idx)
                drop_index(self.db, idx)
                harm = self.score_probe(probe) - before
                apply_index(self.db, create_sql)
                self.counters.candidate_trials += 1
                if best_harm is None or harm < best_harm:
                    best_harm = harm
                    best_idx = idx
            if best_idx is None:
                return
            drop_index(self.db, best_idx)
            if best_idx in self.applied_order:
                self.applied_order.remove(best_idx)
            self.counters.patches_dropped += 1
            self.logs.append({"round": round_id, "event": "cost_drop", "index": best_idx, "estimated_harm": best_harm})


class QLearningIndexOptimizer(Maintainer):
    name = "q_learning_optimizer"

    def __init__(self, *args, epsilon: float = 0.25, alpha: float = 0.45, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.epsilon = epsilon
        self.alpha = alpha
        self.q_values: dict[str, float] = {}
        self.counts: dict[str, int] = {}

    def key(self, template_name: str, idx: str) -> str:
        return f"{template_name}:{idx}"

    def index_value(self, idx: str) -> float:
        values = [v for key, v in self.q_values.items() if key.endswith(f":{idx}")]
        return statistics.mean(values) if values else 0.0

    def choose(self, tmpl: QueryTemplate, rng: random.Random) -> str:
        available = [sql for sql in tmpl.candidates if index_name(sql) not in list_indexes(self.db)]
        if rng.random() < self.epsilon:
            return rng.choice(available)
        return max(available, key=lambda sql: self.q_values.get(self.key(tmpl.name, index_name(sql)), 0.0))

    def update_q(self, tmpl: QueryTemplate, idx: str, reward: float) -> None:
        key = self.key(tmpl.name, idx)
        old = self.q_values.get(key, 0.0)
        self.q_values[key] = old + self.alpha * (reward - old)
        self.counts[key] = self.counts.get(key, 0) + 1

    def _observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 401)
        weighted: list[QueryTemplate] = []
        for tmpl in active_templates(round_id):
            weighted.extend([tmpl] * tmpl.weight)
        for _ in range(max(4, len(weighted) * 2)):
            tmpl = rng.choice(weighted)
            params = tuple(tmpl.param_fn(rng))
            observed = timed_query(self.db, tmpl.sql, params)
            if not [sql for sql in tmpl.candidates if index_name(sql) not in list_indexes(self.db)]:
                continue
            if observed <= self.threshold_ms and rng.random() > 0.30:
                continue
            chosen = self.choose(tmpl, rng)
            idx = index_name(chosen)
            apply_index(self.db, chosen)
            evicted = self.evict_tmp(protected=idx)
            after = timed_query(self.db, tmpl.sql, params)
            reward = observed - after
            if evicted:
                reward -= max(0.0, self.q_values.get(evicted, 0.0)) * 0.30
            self.update_q(tmpl, idx, reward)
            self.counters.candidate_trials += 1
            if reward > 0.0:
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.logs.append({"round": round_id, "event": "q_apply", "index": idx, "reward": reward})
            else:
                drop_index(self.db, idx)
            self.evict_real(round_id, protected=idx if reward > 0.0 else "")

    def evict_tmp(self, protected: str) -> str | None:
        evicted = None
        while len(list_indexes(self.db)) > self.budget:
            candidates = [idx for idx in list_indexes(self.db) if idx != protected] or list_indexes(self.db)
            evicted = min(candidates, key=self.index_value)
            drop_index(self.db, evicted)
        return evicted

    def evict_real(self, round_id: int, protected: str) -> None:
        while len(list_indexes(self.db)) > self.budget:
            candidates = [idx for idx in list_indexes(self.db) if idx != protected] or list_indexes(self.db)
            evicted = min(candidates, key=self.index_value)
            drop_index(self.db, evicted)
            if evicted in self.applied_order:
                self.applied_order.remove(evicted)
            self.counters.patches_dropped += 1
            self.logs.append({"round": round_id, "event": "q_drop", "index": evicted})


class ProbeBanditOptimizer(QLearningIndexOptimizer):
    name = "probe_bandit_optimizer"

    def _observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 503)
        weighted: list[QueryTemplate] = []
        for tmpl in active_templates(round_id):
            weighted.extend([tmpl] * tmpl.weight)
        for _ in range(max(4, len(weighted) * 2)):
            tmpl = rng.choice(weighted)
            params = tuple(tmpl.param_fn(rng))
            observed = timed_query(self.db, tmpl.sql, params)
            available = [sql for sql in tmpl.candidates if index_name(sql) not in list_indexes(self.db)]
            if not available:
                continue
            if observed <= self.threshold_ms and rng.random() > 0.30:
                continue
            scored: list[tuple[float, float, str]] = []
            for sql in available:
                idx = index_name(sql)
                apply_index(self.db, sql)
                evicted = self.evict_tmp(protected=idx)
                after = timed_query(self.db, tmpl.sql, params)
                reward = observed - after
                if evicted:
                    reward -= max(0.0, self.index_value(evicted)) * 0.30
                    apply_index(self.db, sql_by_index(evicted))
                drop_index(self.db, idx)
                self.update_q(tmpl, idx, reward)
                self.counters.candidate_trials += 1
                scored.append((reward, self.q_values.get(self.key(tmpl.name, idx), 0.0), sql))
            best_reward, best_value, chosen = max(scored, key=lambda item: (item[0], item[1]))
            if best_reward > 0.0:
                idx = index_name(chosen)
                apply_index(self.db, chosen)
                self.remember_index(idx)
                self.counters.patches_applied += 1
                self.logs.append({"round": round_id, "event": "probe_bandit_apply", "index": idx, "reward": best_reward, "value": best_value})
                self.evict_real(round_id, protected=idx)


class ExecutableMemory(Maintainer):
    name = "exec_memory_no_replay"

    def load_code_memory(self):
        path = self.memory_dir / "executable_memory.py"
        if not path.exists():
            return None
        spec = importlib.util.spec_from_file_location(f"mysql_executable_memory_{id(self)}", path)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def candidate_score(self, module, idx: str, speedup: float, violation_gain: float, replay_latency: float) -> float:
        if module is not None and hasattr(module, "candidate_score"):
            return float(module.candidate_score(idx, speedup, violation_gain, replay_latency))
        return speedup + 15.0 * violation_gain + 0.08 * self.index_scores.get(idx, 0.0)

    def eviction_harm(self, module, idx: str, latency_delta: float, violation_delta: float, protected: bool) -> float:
        if module is not None and hasattr(module, "eviction_harm"):
            return float(module.eviction_harm(idx, latency_delta, violation_delta, protected))
        return latency_delta + 50.0 * violation_delta + 0.05 * self.index_scores.get(idx, 0.0) + (1000.0 if protected else 0.0)

    def memory_score(self, probe: list[tuple[QueryTemplate, tuple[int, ...]]]) -> tuple[float, int]:
        latency = 0.0
        violations = 0
        for tmpl, params in probe:
            ms = timed_query(self.db, tmpl.sql, params)
            latency += ms
            violations += int(ms > self.threshold_ms)
            self.counters.replay_checks += 1
        return latency, violations

    def memory_probe(self, current_probe: list[tuple[QueryTemplate, tuple[int, ...]]]) -> list[tuple[QueryTemplate, tuple[int, ...]]]:
        return current_probe

    def _observe_round(self, round_id: int) -> None:
        rng = random.Random(self.seed + round_id * 307)
        prior = self.load_code_memory()
        current_probe = []
        for tmpl in active_templates(round_id):
            params = tuple(tmpl.param_fn(rng))
            current_probe.append((tmpl, params))
            self.replay_memory.append((tmpl.name, params))
            observed = timed_query(self.db, tmpl.sql, params)
            if observed <= self.threshold_ms:
                continue
            best_sql = None
            best_score = 0.0
            best_ms = observed
            _, before_violations = self.memory_score(current_probe)
            for sql in tmpl.candidates:
                idx = index_name(sql)
                if idx in list_indexes(self.db):
                    continue
                apply_index(self.db, sql)
                candidate_ms = timed_query(self.db, tmpl.sql, params)
                replay_latency, replay_violations = self.memory_score(self.memory_probe(current_probe))
                drop_index(self.db, idx)
                self.counters.candidate_trials += 1
                score = self.candidate_score(prior, idx, observed - candidate_ms, before_violations - replay_violations, replay_latency)
                if score > best_score:
                    best_score = score
                    best_sql = sql
                    best_ms = candidate_ms
            if best_sql:
                idx = index_name(best_sql)
                apply_index(self.db, best_sql)
                self.remember_index(idx)
                old = self.index_scores.get(idx, 0.0)
                self.index_scores[idx] = 0.7 * old + 0.3 * max(0.0, observed - best_ms)
                self.counters.patches_applied += 1
                self.logs.append({"round": round_id, "event": "memory_apply", "index": idx, "before_ms": observed, "after_ms": best_ms})
                self.prune(round_id, current_probe, protected=idx)
        self.write_memory(round_id)

    def prune(self, round_id: int, probe: list[tuple[QueryTemplate, tuple[int, ...]]], protected: str) -> None:
        prior = self.load_code_memory()
        while len(list_indexes(self.db)) > self.budget:
            before_latency, before_violations = self.memory_score(self.memory_probe(probe))
            best_idx = None
            best_harm = None
            candidates = [idx for idx in list_indexes(self.db) if idx != protected] or list_indexes(self.db)
            for idx in candidates:
                create_sql = sql_by_index(idx)
                drop_index(self.db, idx)
                after_latency, after_violations = self.memory_score(self.memory_probe(probe))
                apply_index(self.db, create_sql)
                self.counters.candidate_trials += 1
                harm = self.eviction_harm(prior, idx, after_latency - before_latency, after_violations - before_violations, protected == idx)
                if best_harm is None or harm < best_harm:
                    best_harm = harm
                    best_idx = idx
            if best_idx is None:
                return
            drop_index(self.db, best_idx)
            if best_idx in self.applied_order:
                self.applied_order.remove(best_idx)
            self.counters.patches_dropped += 1
            self.logs.append({"round": round_id, "event": "memory_drop", "index": best_idx, "estimated_harm": best_harm})

    def write_memory(self, round_id: int) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        path = self.memory_dir / "executable_memory.py"
        active = list_indexes(self.db)
        scores = {idx: round(score, 6) for idx, score in sorted(self.index_scores.items())}
        path.write_text(
            "\n".join(
                [
                    '"""Generated MySQL executable memory."""',
                    f"ROUND = {round_id}",
                    f"ACTIVE_INDEXES = {active!r}",
                    f"INDEX_SCORES = {scores!r}",
                    "",
                    "def candidate_score(index_name, speedup, violation_gain, replay_latency):",
                    "    learned_bonus = 0.08 * INDEX_SCORES.get(index_name, 0.0)",
                    "    return speedup + 15.0 * violation_gain - 0.001 * replay_latency + learned_bonus",
                    "",
                    "def eviction_harm(index_name, latency_delta, violation_delta, protected=False):",
                    "    return latency_delta + 50.0 * violation_delta + 0.05 * INDEX_SCORES.get(index_name, 0.0) + (1000.0 if protected else 0.0)",
                    "",
                ]
            )
            + "\n"
        )
        module = self.load_code_memory()
        if module is None or not isinstance(module.candidate_score("__probe__", 1.0, 0.0, 0.0), (int, float)):
            raise RuntimeError("generated MySQL executable memory failed round-trip validation")


class ReplayGuardedExecutableMemory(ExecutableMemory):
    name = "exec_memory"

    def memory_probe(self, current_probe: list[tuple[QueryTemplate, tuple[int, ...]]]) -> list[tuple[QueryTemplate, tuple[int, ...]]]:
        seen = {(tmpl.name, params) for tmpl, params in current_probe}
        out = list(current_probe)
        for tmpl, params in self.replay_subset():
            key = (tmpl.name, params)
            if key not in seen:
                out.append((tmpl, params))
                seen.add(key)
        return out


class JsonStateMemory(ExecutableMemory):
    name = "json_state_memory"

    def load_code_memory(self):
        path = self.memory_dir / "state_memory.json"
        if path.exists():
            json.loads(path.read_text())
        return None

    def write_memory(self, round_id: int) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        path = self.memory_dir / "state_memory.json"
        state = {
            "round": round_id,
            "active_indexes": list_indexes(self.db),
            "index_scores": self.index_scores,
            "replay_memory": [(name, list(params)) for name, params in self.replay_memory],
        }
        path.write_text(json.dumps(state, indent=2) + "\n")
        loaded = json.loads(path.read_text())
        if loaded["active_indexes"] != state["active_indexes"]:
            raise RuntimeError("MySQL JSON state failed round-trip validation")


class ValidationGreedyBudget(Maintainer):
    name = "validation_greedy_budget"

    def _observe_round(self, round_id: int) -> None:
        selected = self.select_round_indexes(round_id)
        for idx in list_indexes(self.db):
            if idx not in selected:
                drop_index(self.db, idx)
                self.counters.patches_dropped += 1
        for idx in selected:
            if idx not in list_indexes(self.db):
                apply_index(self.db, sql_by_index(idx))
                self.counters.patches_applied += 1

    def select_round_indexes(self, round_id: int) -> list[str]:
        selected: list[str] = []
        remaining = [sql for sql in all_candidate_indexes() if any(index_name(sql) == index_name(c) for t in active_templates(round_id) for c in t.candidates)]
        for _ in range(self.budget):
            best_sql = None
            best_score = None
            for sql in remaining:
                idx = index_name(sql)
                apply_index(self.db, sql)
                score = self.round_score(round_id)
                drop_index(self.db, idx)
                self.counters.candidate_trials += 1
                if best_score is None or score < best_score:
                    best_score = score
                    best_sql = sql
            if best_sql is None:
                break
            selected.append(index_name(best_sql))
            apply_index(self.db, best_sql)
            remaining = [sql for sql in remaining if index_name(sql) != index_name(best_sql)]
        for idx in list(selected):
            drop_index(self.db, idx)
        return selected

    def round_score(self, round_id: int) -> float:
        rng = random.Random(self.seed + 90_000 + round_id)
        latencies = []
        for tmpl in active_templates(round_id):
            for _ in range(2):
                params = tuple(tmpl.param_fn(rng))
                latencies.append(timed_query(self.db, tmpl.sql, params))
        violations = sum(1 for ms in latencies if ms > self.threshold_ms)
        return violations * 1_000.0 + sum(latencies)


def run_maintainer(cls, base_db: str, db: str, seed: int, rounds: int, budget: int, threshold_ms: float, test_suite, max_replay_checks: int, out_dir: Path) -> tuple[list[dict], list[dict]]:
    clone_database(base_db, db)
    maintainer = cls(db, seed, budget, threshold_ms, max_replay_checks, out_dir / f"{cls.name}_memory")
    rows = []
    for round_id in range(1, rounds + 1):
        counters = maintainer.observe_round(round_id)
        metrics = evaluate(db, round_id, test_suite, threshold_ms)
        rows.append(
            {
                "maintainer": cls.name,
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
    return rows, maintainer.logs


def summarize(rows: list[dict]) -> list[dict]:
    by_name: dict[str, list[dict]] = {}
    for row in rows:
        by_name.setdefault(row["maintainer"], []).append(row)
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


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def update_manifest(paths: list[Path], command: str, seed: int) -> None:
    if os.environ.get("SKIP_MANIFEST") == "1":
        return
    manifest_path = ROOT / "artifact_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    known = {item["path"] for item in manifest["artifacts"]}
    for path in paths:
        rel = str(path.relative_to(ROOT))
        if rel not in known:
            manifest["artifacts"].append({"path": rel, "type": "generated", "description": "Generated by mysql_lifelong_memory.py", "command": command, "seed": seed})
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--rows", type=int, default=70_000)
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--budget", type=int, default=3)
    parser.add_argument("--threshold-ms", type=float, default=1.0)
    parser.add_argument("--test-per-template", type=int, default=4)
    parser.add_argument("--max-replay-checks", type=int, default=6)
    parser.add_argument("--maintainers", default="", help="Optional comma-separated maintainer names to run.")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "mysql_lifelong")
    args = parser.parse_args()
    if not args.out_dir.is_absolute():
        args.out_dir = ROOT / args.out_dir
    args.out_dir.mkdir(parents=True, exist_ok=True)

    base_db = f"cam_mysql_base_s{args.seed}_r{args.rows}"
    create_database(base_db, args.seed, args.rows)
    test_suite = build_suite(args.seed, args.test_per_template, offset=80_000)

    maintainers = [
        NoMaintenance,
        QLearningIndexOptimizer,
        ProbeBanditOptimizer,
        CostAwareRecentBudget,
        JsonStateMemory,
        ExecutableMemory,
        ReplayGuardedExecutableMemory,
        ValidationGreedyBudget,
        AllIndexes,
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
        db = f"{base_db}_{cls.name}"
        rows, logs = run_maintainer(cls, base_db, db, args.seed, args.rounds, args.budget, args.threshold_ms, test_suite, args.max_replay_checks, args.out_dir)
        all_rows.extend(rows)
        all_logs[cls.name] = logs

    metrics_path = args.out_dir / "metrics_by_round.csv"
    summary_path = args.out_dir / "summary.csv"
    logs_path = args.out_dir / "memory_logs.json"
    test_path = args.out_dir / "test_suite.json"
    write_csv(metrics_path, all_rows)
    write_csv(summary_path, summarize(all_rows))
    logs_path.write_text(json.dumps(all_logs, indent=2) + "\n")
    test_path.write_text(json.dumps(test_suite, indent=2) + "\n")
    command = (
        f"python3 scripts/mysql_lifelong_memory.py --seed {args.seed} --rows {args.rows} "
        f"--rounds {args.rounds} --budget {args.budget} --threshold-ms {args.threshold_ms} "
        f"--test-per-template {args.test_per_template} --max-replay-checks {args.max_replay_checks}"
    )
    update_manifest([metrics_path, summary_path, logs_path, test_path], command, args.seed)
    print(f"Wrote {metrics_path}")
    print(f"Wrote {summary_path}")
    print(f"Wrote {logs_path}")
    print(f"Wrote {test_path}")


if __name__ == "__main__":
    main()
