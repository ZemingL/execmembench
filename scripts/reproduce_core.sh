#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"

for s in 1 2 3 4 5 6 7 8 9 10; do
  "$PYTHON_BIN" scripts/tpch_lifelong_memory.py \
    --seed "$s" --scale 1 --rounds 12 --budget 3 --threshold-ms 6.0 \
    --validation-per-template 4 --test-per-template 8 --max-replay-checks 10 \
    --maintainers none,q_learning_optimizer,probe_bandit_optimizer,cost_aware_recent_budget,json_state_memory,exec_memory,validation_greedy_budget,all_indexes \
    --out-dir "results/common_trace_multiseed_scale1_budget3/seed$s"
done

"$PYTHON_BIN" scripts/aggregate_tpch_summaries.py \
  results/common_trace_multiseed_scale1_budget3 \
  --out results/common_trace_multiseed_scale1_budget3/aggregate_summary.csv

"$PYTHON_BIN" scripts/paired_tpch_stats.py \
  results/common_trace_multiseed_scale1_budget3 \
  --better exec_memory --worse q_learning_optimizer \
  --out results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_qlearning.json

"$PYTHON_BIN" scripts/paired_tpch_stats.py \
  results/common_trace_multiseed_scale1_budget3 \
  --better exec_memory --worse probe_bandit_optimizer \
  --out results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_probe_bandit.json

"$PYTHON_BIN" scripts/paired_tpch_stats.py \
  results/common_trace_multiseed_scale1_budget3 \
  --better exec_memory --worse cost_aware_recent_budget \
  --out results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_costaware.json

"$PYTHON_BIN" scripts/paired_tpch_stats.py \
  results/common_trace_multiseed_scale1_budget3 \
  --better exec_memory --worse json_state_memory \
  --out results/common_trace_multiseed_scale1_budget3/paired_replayguard_vs_json.json

echo "Core SQLite results written under results/common_trace_multiseed_scale1_budget3"
