# ExecMemBench

Created: 2026-05-10 21:33:39 UTC

This workspace tests a CIKM Resource/CCF-B-oriented research direction:

> Agent-maintained executable memory for low-sample query maintenance.

The first concrete domain is query workload optimization, because slow queries,
schema changes, indexes, regression tests, and replayable traces give a hard
feedback loop that can run on one machine.

## Layout

- `data/`: generated replay inputs. Large SQLite database files are regenerated
  by the scripts and are omitted from the GitHub artifact package.
- `scripts/`: reproducible experiment and plotting scripts.
- `results/`: CSV/JSON result tables.
- `figures/`: generated SVG figures.
- `papers/agentic-executable-memory/`: paper skeleton and notes.
- `logs/`: command logs and research notes.
- `docs/`: artifact card, benchmark definition, extension guide, and MySQL notes.
- `LICENSE`, `CITATION.cff`, `Dockerfile`, `Makefile`: resource packaging files.

## First Hypothesis

We hypothesize that a maintainer which stores optimization experience as
executable patches plus replay tests can reduce query latency while keeping
regression and index-footprint cost lower than purely reactive or one-shot
heuristic baselines under a lifelong workload.

## Reproducibility

Environment used in this run:

- Python 3.11.
- SQLite from the Python standard library.
- Optional MySQL endpoint: local Docker container named `mysql`, reachable on
  `127.0.0.1:3306`.
- Optional Python dependency for the MySQL endpoint: `pymysql==1.1.2`.

Install the optional MySQL dependency in a virtual environment:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Quick checks:

```bash
make check
make smoke
```

Reproduce the current main SQLite table with shared online traces and the
current executable-memory implementation:

```bash
PYTHON_BIN=python3 scripts/reproduce_core.sh
```

This writes `results/common_trace_multiseed_scale1_budget3/`. On this machine,
the full 10-seed SQLite run takes tens of minutes and several GB of disk because
each maintainer gets an isolated database copy.

Reproduce the 60-round Q-learning catch-up check:

```bash
for s in 1 2 3 4 5; do
  python3 scripts/tpch_lifelong_memory.py \
    --seed "$s" --scale 1 --rounds 60 --budget 3 --threshold-ms 6.0 \
    --validation-per-template 4 --test-per-template 4 --max-replay-checks 6 \
    --maintainers none,q_learning_optimizer,exec_memory \
    --out-dir "results/qlearning_catchup_round60_replay_seed5/seed$s"
done
python3 scripts/aggregate_tpch_summaries.py \
  results/qlearning_catchup_round60_replay_seed5 \
  --out results/qlearning_catchup_round60_replay_seed5/aggregate_summary.csv
```

Reproduce the rule-transfer ablation:

```bash
for s in 1 2 3 4 5 6 7 8 9 10; do
  python3 scripts/rule_transfer_memory.py \
    --seed "$s" --rows 220000 --budget 4 --threshold-ms 3.0 \
    --out-dir "results/rule_transfer_fair_multiseed/seed$s"
done
python3 scripts/aggregate_tpch_summaries.py \
  results/rule_transfer_fair_multiseed \
  --out results/rule_transfer_fair_multiseed/aggregate_summary.csv
```

Reproduce the external coding-agent patch case:

```bash
python3 scripts/agent_rule_patch_eval.py \
  --seeds 1-10 --rows 220000 --budget 3 --threshold-ms 3.0 \
  --prompt-style infer --out-dir results/agent_rule_patch_infer_seed10
```

By default this calls `claude -p`; set `AGENT_CMD` or pass `--agent-command`
for a different local coding-agent CLI. The script records the prompt,
response, generated module, validation log, and hidden-transfer metrics. To
rerun only the evaluation with an existing module, pass
`--reuse-module results/agent_rule_patch_infer_seed10/agent_rule_memory/agent_rule_memory.py`.

Reproduce the full-set MySQL ordering check:

```bash
export MYSQL_ROOT_PASSWORD='<local mysql root password>'
for s in 1 2 3 4 5; do
  SKIP_MANIFEST=1 .venv/bin/python scripts/mysql_lifelong_memory.py \
    --seed "$s" --rows 120000 --rounds 12 --budget 3 --threshold-ms 1.0 \
    --test-per-template 4 --max-replay-checks 6 \
    --maintainers none,q_learning_optimizer,probe_bandit_optimizer,cost_aware_recent_budget,json_state_memory,exec_memory,validation_greedy_budget,all_indexes \
    --out-dir "results/mysql_fullset_seed10_rows120k/seed$s"
done
python3 scripts/aggregate_tpch_summaries.py \
  results/mysql_fullset_seed10_rows120k \
  --out results/mysql_fullset_seed10_rows120k/aggregate_summary.csv
```

The full local `results/` tree can exceed 6 GB when generated SQLite database
copies are retained. This GitHub artifact package omits those `.db` files and
keeps the CSV/JSON summaries, split audits, prompts, responses, generated
modules, logs, and paper files. The omitted generated database paths are listed
in `omitted_generated_databases.txt`; rerunning the corresponding scripts
regenerates them. For a clean rerun, remove only the specific result directory
you are regenerating rather than deleting all artifacts.

## Current Result Snapshot

- Main shared-trace benchmark: `results/common_trace_multiseed_scale1_budget3/`
  shows replay-guarded executable memory reducing p95 latency by 29.2% and
  slow-query violations by 36.8% relative to Q-learning under a three-index
  budget. It ties cost-aware, uses less footprint but higher p95 than
  probe-bandit, and is slightly slower than JSON state.
- Budget-four sensitivity: `results/common_trace_budget_sweep/budget4/` shows
  executable memory reducing p95 latency by 20.5% and slow-query violations by
  42.5% relative to Q-learning over five seeds. It also reduces slow violations
  and footprint relative to probe-bandit, while p95 is statistically tied.
- Longer-horizon catch-up: `results/qlearning_catchup_round60_replay_seed5/`
  shows replay-guarded code memory still ahead of Q-learning over 60 rounds and
  5 seeds: p95 9.94 ms vs 13.21 ms and slow-query violations 349.4 vs 505.6.
- Longer-horizon all-baseline audit: `results/round60_all_baselines_seed3/`
  shows that strong heuristic/JSON/probe baselines catch up over 60 rounds.
  This result scopes the catch-up claim to parameter-only Q-learning rather
  than all baselines.
- MySQL stress check: `results/mysql_fullset_seed10_rows120k/` runs the full
  maintainer set over 5 seeds on a 120k-row MySQL workload. Replay-guarded
  executable memory is p95-tied with Q-learning and stronger heuristic/JSON
  baselines, reduces slow violations relative to Q-learning by 11.2, and uses
  less footprint than probe-bandit, cost-aware, JSON, and validation-greedy.
- JSON-state comparison: in the main shared-trace benchmark, JSON state is
  slightly faster than replay-guarded executable memory. The paper presents this
  as a resource finding, not as a Python-specific win.
- Executable-rule transfer: `results/rule_transfer_fair_multiseed/` isolates
  the representation effect. The generated Python module synthesizes indexes
  for unseen query families, reducing p95 from about 18 ms for exact
  JSON/Q-table memories to 0.149 ms with zero slow-query violations. Fair
  JSON-rule and feature-rule baselines also transfer, supporting the narrower
  claim that executable transformation memory is the key mechanism and Python
  code is a self-contained implementation format.
- External coding-agent patch: `results/agent_rule_patch_infer_seed10/` gives
  an exact-key Python memory module plus one revealed validation failure to a
  coding agent, without stating the target composite-index rule. The hidden
  equality columns have zero prompt overlap. The patched module reduces p95
  from 18.97 ms for an exact Q-table to 0.124 ms and eliminates all slow
  violations over 10 seeds, statistically matching probe-greedy while using no
  hidden-family probes.

## Documentation

- `docs/artifact_card.md`: resource purpose, entry points, runtime, license, and limits.
- `docs/benchmark.md`: task, schema, split, metric, and baseline definitions.
- `docs/extending.md`: how to add maintainers, query families, and engines.
- `docs/mysql.md`: MySQL setup and reproduction commands.
