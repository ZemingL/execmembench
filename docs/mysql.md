# MySQL Companion Endpoint

The MySQL endpoint is a second-engine stress and ordering check. It is not a
full replication of the SQLite TPC-H-style benchmark.

## Requirements

- A local MySQL-compatible server reachable at `127.0.0.1:3306`, or a Docker
  container named `mysql`.
- Root credentials supplied through `MYSQL_ROOT_PASSWORD`.
- Optional Python dependency: `pymysql`, installed by `pip install -r requirements.txt`.

## Smoke Test

```bash
export MYSQL_ROOT_PASSWORD='<local password>'
SKIP_MANIFEST=1 .venv/bin/python scripts/mysql_lifelong_memory.py \
  --seed 91 --rows 3000 --rounds 4 --budget 3 --threshold-ms 1.5 \
  --test-per-template 1 --max-replay-checks 1 \
  --maintainers none,q_learning_optimizer,probe_bandit_optimizer,cost_aware_recent_budget,json_state_memory,exec_memory_no_replay,exec_memory,validation_greedy_budget,all_indexes \
  --out-dir results/mysql_fullset_smoke/seed91
```

## Full-Set Ordering Check

```bash
export MYSQL_ROOT_PASSWORD='<local password>'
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
