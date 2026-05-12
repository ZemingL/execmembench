#!/usr/bin/env python3
"""External coding-agent patch case study for executable rule memory.

This experiment complements ``rule_transfer_memory.py``.  It starts from an
exact-key memory module that cannot handle a newly observed validation
signature, gives that failure to an external coding agent, and asks the agent to
return a patched Python policy module.  The patched module is then frozen and
evaluated on hidden transfer signatures that were not included in the prompt.

The script records the prompt, response, extracted module, validation logs, and
held-out metrics so the agent call is auditable rather than an implicit part of
the benchmark.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import textwrap
import time
from pathlib import Path

from rule_transfer_memory import (
    ROOT,
    apply_code_memory,
    apply_exact_q_table,
    apply_feature_rule_learner,
    apply_index,
    apply_json_exact_memory,
    apply_json_rule_interpreter,
    apply_transfer_probe_greedy,
    build_suite,
    create_base_db,
    eq_range_index_sql,
    evaluate,
    learn_training_winners,
    run_variant,
    specs,
    write_executable_memory,
    write_feature_rule_model,
    write_json_memory,
    write_json_rule_memory,
)


DEFAULT_AGENT_COMMAND = "claude -p --dangerously-skip-permissions --max-budget-usd 1.00"


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def import_module(path: Path):
    spec = importlib.util.spec_from_file_location("agent_rule_memory", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import generated agent module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def exact_memory_stub(observations: list[dict]) -> str:
    exact = {}
    for item in observations:
        sig = item["signature"]
        key = f"{sig['table']}:{sig['eq_col']}:{sig['range_col']}:{sig['shape']}"
        exact[key] = (
            f"CREATE INDEX IF NOT EXISTS idx_exact_{sig['eq_col']}_{sig['range_col']} "
            f"ON fact({sig['eq_col']}, {sig['range_col']})"
        )
    return "\n".join(
        [
            '"""Exact-key executable memory before agent repair."""',
            f"EXACT_INDEXES = {exact!r}",
            "",
            "def _key(signature):",
            "    return f\"{signature.get('table')}:{signature.get('eq_col')}:{signature.get('range_col')}:{signature.get('shape')}\"",
            "",
            "def can_handle(signature):",
            "    return _key(signature) in EXACT_INDEXES",
            "",
            "def propose_index_sql(signature):",
            "    return EXACT_INDEXES.get(_key(signature))",
            "",
            "def priority(signature):",
            "    return 0.0",
            "",
        ]
    )


def build_agent_prompt(observations: list[dict], validation_signature: dict, prompt_style: str = "guided") -> str:
    stub = exact_memory_stub(observations)
    if prompt_style not in {"guided", "infer"}:
        raise ValueError(f"unknown prompt style: {prompt_style}")
    if prompt_style == "guided":
        rule_hint = textwrap.dedent(
            """
            - A useful patch for this shape is a composite SQLite index on
              (eq_col, range_col).
            - Make the rule reusable for future columns with the same shape rather
              than enumerating only the observed columns.
            """
        ).strip()
        task_hint = "patch the memory module into a reusable executable memory"
    else:
        rule_hint = textwrap.dedent(
            """
            - Infer a reusable rule from the training observations, the current
              exact-key module, and the validation failure.
            - Prefer a compact generalization over enumerating observed columns.
            """
        ).strip()
        task_hint = "infer and patch a reusable executable memory"
    rule_hint = textwrap.indent(rule_hint, "        ")
    return textwrap.dedent(
        f"""
        You are maintaining executable policy state for a database index-tuning
        benchmark.  The current memory module is valid Python, but it stores
        only exact query signatures and fails to handle a newly observed
        validation signature.

        Your task is to {task_hint}. Return one complete Python file only.
        It must define:

        - can_handle(signature) -> bool
        - propose_index_sql(signature) -> str | None
        - priority(signature) -> float

        Interface and safety constraints:

        - Do not import libraries.
        - Use only the signature dictionary.
        - Target table is fact.
        - Query shape is single_table_eq_range_aggregate.
        - Signatures contain eq_col, range_col, estimated_cardinality.
        - Return SQL using CREATE INDEX IF NOT EXISTS.
{rule_hint}

        Training observations:

        {json.dumps(observations, indent=2)}

        Current exact-key module:

        ```python
        {stub}
        ```

        Validation failure available to the agent:

        ```json
        {json.dumps({"signature": validation_signature, "observed_failure": "propose_index_sql returned None"}, indent=2)}
        ```

        Return the patched code between these exact markers:

        BEGIN_AGENT_MEMORY
        <python code>
        END_AGENT_MEMORY
        """
    ).strip() + "\n"


def extract_code(response: str) -> str:
    def strip_fence(text: str) -> str:
        text = text.strip()
        if not text.startswith("```"):
            return text + "\n"
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip() + "\n"

    marker_match = re.search(
        r"BEGIN_AGENT_MEMORY\s*(.*?)\s*END_AGENT_MEMORY",
        response,
        flags=re.DOTALL,
    )
    if marker_match:
        return strip_fence(marker_match.group(1))
    fence_match = re.search(r"```(?:python)?\s*(.*?)```", response, flags=re.DOTALL)
    if fence_match:
        return strip_fence(fence_match.group(1))
    if "def propose_index_sql" in response and "def can_handle" in response:
        return response.strip() + "\n"
    raise RuntimeError("agent response did not contain a Python memory module")


def render_command(command: str, prompt: str, prompt_path: Path) -> list[str]:
    if "{prompt_file}" in command:
        return [part.replace("{prompt_file}", str(prompt_path)) for part in shlex.split(command)]
    if "{prompt}" in command:
        return [part.replace("{prompt}", prompt) for part in shlex.split(command)]
    return [*shlex.split(command), prompt]


def run_agent(command: str, prompt: str, prompt_path: Path, timeout_s: int) -> subprocess.CompletedProcess[str]:
    cmd = render_command(command, prompt, prompt_path)
    return subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=timeout_s,
        check=False,
    )


def validate_agent_module(
    module_path: Path,
    base_db: Path,
    train_signatures: list[dict],
    validation_signature: dict,
) -> list[dict]:
    module = import_module(module_path)
    for fn in ("can_handle", "propose_index_sql", "priority"):
        if not hasattr(module, fn):
            raise RuntimeError(f"module missing required function: {fn}")

    logs = []
    conn = sqlite3.connect(base_db)
    try:
        for split, signatures in (
            ("train", train_signatures),
            ("validation", [validation_signature]),
        ):
            for signature in signatures:
                can_handle = bool(module.can_handle(signature))
                sql = module.propose_index_sql(signature)
                priority = float(module.priority(signature))
                if not can_handle or not sql:
                    raise RuntimeError(f"module failed {split} signature: {signature}")
                if "CREATE INDEX IF NOT EXISTS" not in sql.upper():
                    raise RuntimeError(f"module returned unsafe SQL for {split}: {sql}")
                if " ON fact(" not in sql:
                    raise RuntimeError(f"module returned SQL for wrong table: {sql}")
                apply_index(conn, sql)
                logs.append(
                    {
                        "split": split,
                        "eq_col": signature["eq_col"],
                        "sql": sql,
                        "priority": priority,
                    }
                )
    finally:
        conn.close()
    return logs


def build_or_load_agent_module(
    out_dir: Path,
    observations: list[dict],
    validation_signature: dict,
    base_db: Path,
    command: str,
    timeout_s: int,
    max_repairs: int,
    reuse_module: Path | None,
    prompt_style: str,
) -> tuple[Path, list[dict]]:
    agent_dir = out_dir / "agent_rule_memory"
    agent_dir.mkdir(parents=True, exist_ok=True)
    module_path = agent_dir / "agent_rule_memory.py"

    train_signatures = [item["signature"] for item in observations]
    if reuse_module is not None:
        shutil.copyfile(reuse_module, module_path)
        logs = validate_agent_module(module_path, base_db, train_signatures, validation_signature)
        (agent_dir / "validation_log.json").write_text(json.dumps(logs, indent=2) + "\n")
        return module_path, logs

    prompt = build_agent_prompt(observations, validation_signature, prompt_style)
    current_error = ""
    transcripts: list[dict] = []
    for attempt in range(max_repairs + 1):
        attempt_prompt = prompt
        if current_error:
            attempt_prompt += (
                "\nThe previous patch failed local validation with this error. "
                "Return a corrected complete file between the same markers:\n\n"
                f"{current_error}\n"
            )
        prompt_path = agent_dir / f"prompt_attempt{attempt + 1}.md"
        response_path = agent_dir / f"response_attempt{attempt + 1}.txt"
        prompt_path.write_text(attempt_prompt)
        result = run_agent(command, attempt_prompt, prompt_path, timeout_s)
        response_path.write_text(result.stdout + ("\nSTDERR:\n" + result.stderr if result.stderr else ""))
        transcripts.append(
            {
                "attempt": attempt + 1,
                "returncode": result.returncode,
                "prompt": str(prompt_path.relative_to(ROOT)),
                "response": str(response_path.relative_to(ROOT)),
            }
        )
        if result.returncode != 0:
            current_error = f"agent command exited {result.returncode}: {result.stderr[-2000:]}"
            continue
        try:
            code = extract_code(result.stdout)
            module_path.write_text(code)
            logs = validate_agent_module(module_path, base_db, train_signatures, validation_signature)
            (agent_dir / "validation_log.json").write_text(json.dumps(logs, indent=2) + "\n")
            (agent_dir / "transcripts.json").write_text(json.dumps(transcripts, indent=2) + "\n")
            return module_path, logs
        except Exception as exc:  # noqa: BLE001 - written into repair prompt
            current_error = f"{type(exc).__name__}: {exc}"

    (agent_dir / "transcripts.json").write_text(json.dumps(transcripts, indent=2) + "\n")
    raise RuntimeError(f"agent did not produce a valid module: {current_error}")


def run_agent_variant(
    base_db: Path,
    out_db: Path,
    agent_module: Path,
    hidden_specs,
    hidden_test_suite,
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
    try:
        start = time.perf_counter()
        applied, module_ms = apply_code_memory(conn, agent_module, hidden_specs, budget)
        maintenance_ms = module_ms + (time.perf_counter() - start) * 0.0
        metrics = evaluate(conn, hidden_specs, hidden_test_suite, threshold_ms)
    finally:
        conn.close()
    return {
        "maintainer": "agent_rule_memory",
        "avg_latency_p95_ms": metrics["latency_p95_ms"],
        "avg_latency_mean_ms": metrics["latency_mean_ms"],
        "total_slow_violations": metrics["slow_violations"],
        "final_latency_p95_ms": metrics["latency_p95_ms"],
        "final_index_count": metrics["index_count"],
        "final_db_size_kib": metrics["db_size_kib"],
        "total_maintenance_ms": maintenance_ms,
        "total_candidate_trials": 0,
        "total_replay_checks": 0,
        "total_patches_applied": applied,
        "total_patches_dropped": 0,
    }


def run_seed(seed: int, rows: int, budget: int, threshold_ms: float, out_dir: Path, agent_module: Path) -> list[dict]:
    train_specs, transfer_specs = specs()
    validation_specs = [transfer_specs[0]]
    hidden_specs = transfer_specs[1:]
    base_db = ROOT / "data" / f"agent_rule_patch_seed{seed}_rows{rows}.db"
    create_base_db(base_db, seed, rows)

    train_suite = build_suite(seed, train_specs, per_spec=4, offset=10_000)
    hidden_probe_suite = build_suite(seed, hidden_specs, per_spec=1, offset=50_000)
    hidden_test_suite = build_suite(seed, hidden_specs, per_spec=12, offset=80_000)

    learn_conn = sqlite3.connect(base_db)
    observations, training_trials = learn_training_winners(learn_conn, train_specs, train_suite)
    learn_conn.close()

    seed_dir = out_dir / f"seed{seed}"
    seed_dir.mkdir(parents=True, exist_ok=True)
    code_path = write_executable_memory(seed_dir / "executable_rule_memory", observations)
    json_path = write_json_memory(seed_dir / "json_exact_state", observations)
    json_rule_path = write_json_rule_memory(seed_dir / "json_rule_interpreter", observations)
    feature_model_path = write_feature_rule_model(seed_dir / "feature_rule_learner", observations)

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
    rows_out = []
    for name in variants:
        row = run_variant(
            name,
            base_db,
            seed_dir / f"{name}.db",
            train_specs,
            hidden_specs,
            train_suite,
            hidden_probe_suite,
            hidden_test_suite,
            observations,
            code_path,
            json_path,
            json_rule_path,
            feature_model_path,
            budget,
            threshold_ms,
        )
        if name in {
            "json_exact_state",
            "json_rule_interpreter",
            "q_exact_table",
            "feature_rule_learner",
            "executable_rule_memory",
        }:
            row["total_candidate_trials"] += training_trials
        rows_out.append(row)

    rows_out.append(
        run_agent_variant(
            base_db,
            seed_dir / "agent_rule_memory.db",
            agent_module,
            hidden_specs,
            hidden_test_suite,
            budget,
            threshold_ms,
        )
    )
    write_csv(seed_dir / "summary.csv", rows_out)
    (seed_dir / "hidden_test_suite.json").write_text(json.dumps(hidden_test_suite, indent=2) + "\n")
    return rows_out


def aggregate(out_dir: Path, seed_rows: list[list[dict]]) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for rows in seed_rows:
        none_p95 = next(row["avg_latency_p95_ms"] for row in rows if row["maintainer"] == "none")
        none_viol = next(row["total_slow_violations"] for row in rows if row["maintainer"] == "none")
        for row in rows:
            enriched = dict(row)
            enriched["speedup_vs_none_p95"] = none_p95 / max(row["avg_latency_p95_ms"], 1e-9)
            enriched["violation_reduction_vs_none"] = (
                (none_viol - row["total_slow_violations"]) / none_viol if none_viol else 0.0
            )
            grouped.setdefault(row["maintainer"], []).append(enriched)

    aggregate_rows = []
    for maintainer, rows in sorted(grouped.items()):
        aggregate_rows.append(
            {
                "maintainer": maintainer,
                "seeds": len(rows),
                "mean_speedup_vs_none_p95": sum(row["speedup_vs_none_p95"] for row in rows) / len(rows),
                "mean_violation_reduction_vs_none": sum(row["violation_reduction_vs_none"] for row in rows) / len(rows),
                "mean_avg_latency_p95_ms": sum(row["avg_latency_p95_ms"] for row in rows) / len(rows),
                "mean_total_slow_violations": sum(row["total_slow_violations"] for row in rows) / len(rows),
                "mean_final_index_count": sum(row["final_index_count"] for row in rows) / len(rows),
                "mean_final_db_size_kib": sum(row["final_db_size_kib"] for row in rows) / len(rows),
                "mean_total_maintenance_ms": sum(row["total_maintenance_ms"] for row in rows) / len(rows),
                "mean_total_candidate_trials": sum(row["total_candidate_trials"] for row in rows) / len(rows),
                "mean_total_replay_checks": sum(row["total_replay_checks"] for row in rows) / len(rows),
            }
        )
    write_csv(out_dir / "aggregate_summary.csv", aggregate_rows)
    return aggregate_rows


def parse_seeds(raw: str) -> list[int]:
    seeds: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            seeds.extend(range(int(start), int(end) + 1))
        else:
            seeds.append(int(part))
    return seeds


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-10")
    parser.add_argument("--rows", type=int, default=220_000)
    parser.add_argument("--budget", type=int, default=3)
    parser.add_argument("--threshold-ms", type=float, default=3.0)
    parser.add_argument("--agent-seed", type=int, default=1)
    parser.add_argument(
        "--agent-command",
        default=os.environ.get("AGENT_CMD", os.environ.get("AGENT_COMMAND", DEFAULT_AGENT_COMMAND)),
    )
    parser.add_argument("--agent-timeout-s", type=int, default=180)
    parser.add_argument("--max-agent-repairs", type=int, default=1)
    parser.add_argument("--reuse-module", type=Path)
    parser.add_argument("--prompt-style", choices=["guided", "infer"], default="guided")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "agent_rule_patch_seed10")
    args = parser.parse_args()

    if not args.out_dir.is_absolute():
        args.out_dir = ROOT / args.out_dir
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(exist_ok=True)

    train_specs, transfer_specs = specs()
    validation_signature = transfer_specs[0].signature()
    hidden_signatures = [spec.signature() for spec in transfer_specs[1:]]
    agent_base_db = ROOT / "data" / f"agent_rule_patch_seed{args.agent_seed}_rows{args.rows}.db"
    create_base_db(agent_base_db, args.agent_seed, args.rows)
    agent_train_suite = build_suite(args.agent_seed, train_specs, per_spec=4, offset=10_000)
    learn_conn = sqlite3.connect(agent_base_db)
    agent_observations, _ = learn_training_winners(learn_conn, train_specs, agent_train_suite)
    learn_conn.close()

    agent_module, validation_log = build_or_load_agent_module(
        args.out_dir,
        agent_observations,
        validation_signature,
        agent_base_db,
        args.agent_command,
        args.agent_timeout_s,
        args.max_agent_repairs,
        args.reuse_module,
        args.prompt_style,
    )

    split_audit = {
        "prompt_training_eq_cols": [item["signature"]["eq_col"] for item in agent_observations],
        "prompt_validation_eq_cols": [validation_signature["eq_col"]],
        "hidden_test_eq_cols": [sig["eq_col"] for sig in hidden_signatures],
        "prompt_hidden_overlap": sorted(
            (
                {item["signature"]["eq_col"] for item in agent_observations}
                | {validation_signature["eq_col"]}
            )
            & {sig["eq_col"] for sig in hidden_signatures}
        ),
        "validation_log": validation_log,
    }
    (args.out_dir / "agent_split_audit.json").write_text(json.dumps(split_audit, indent=2) + "\n")

    seed_rows = []
    for seed in parse_seeds(args.seeds):
        seed_rows.append(run_seed(seed, args.rows, args.budget, args.threshold_ms, args.out_dir, agent_module))
    aggregate_rows = aggregate(args.out_dir, seed_rows)

    metadata = {
        "agent_command": args.agent_command,
        "prompt_style": args.prompt_style,
        "agent_seed": args.agent_seed,
        "seeds": parse_seeds(args.seeds),
        "rows": args.rows,
        "budget": args.budget,
        "threshold_ms": args.threshold_ms,
        "agent_module": str(agent_module.relative_to(ROOT)),
        "aggregate_summary": str((args.out_dir / "aggregate_summary.csv").relative_to(ROOT)),
        "split_audit": str((args.out_dir / "agent_split_audit.json").relative_to(ROOT)),
        "aggregate_rows": aggregate_rows,
    }
    (args.out_dir / "agent_result.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Wrote {args.out_dir / 'aggregate_summary.csv'}")
    print(f"Wrote {args.out_dir / 'agent_rule_memory' / 'agent_rule_memory.py'}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.TimeoutExpired as exc:
        print(f"agent command timed out: {exc}", file=sys.stderr)
        raise
