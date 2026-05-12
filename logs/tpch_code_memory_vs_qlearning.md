# TPC-H-Style Code Memory vs Q-Learning Results

Date: 2026-05-10

## Research Claim Under Test

Code-as-memory optimizers should outperform parameter-only online learning
optimizers when:

- the workload is non-stationary;
- only a small number of optimization patches can be retained;
- feedback is sparse and expensive;
- old failures must remain replayable.

## Main Experiment

Command pattern:

```bash
python3 scripts/tpch_lifelong_memory.py \
  --seed <1..5> \
  --scale 1 \
  --rounds 12 \
  --budget 3 \
  --threshold-ms 6.0 \
  --golden-per-template 4 \
  --max-replay-checks 10 \
  --out-dir results/tpch_memory_combined_multiseed_scale1_budget3/seed<seed>
```

Aggregate:

```bash
python3 scripts/aggregate_tpch_summaries.py \
  results/tpch_memory_combined_multiseed_scale1_budget3 \
  --out results/tpch_memory_combined_multiseed_scale1_budget3/aggregate_summary.csv
```

Figure:

```bash
python3 scripts/plot_tpch_aggregate.py \
  results/tpch_memory_combined_multiseed_scale1_budget3/aggregate_summary.csv \
  --out figures/tpch_code_memory_vs_qlearning.svg
```

## Five-Seed Aggregate

| Maintainer | Mean p95 latency | Slow violations | Indexes | Footprint KiB | Speedup vs none |
|---|---:|---:|---:|---:|---:|
| none | 15.22 | 104.6 | 0 | 2829.6 | 1.00 |
| q_learning_optimizer | 13.87 | 65.6 | 3 | 5276.0 | 1.13 |
| reactive_recent_budget | 20.54 | 61.6 | 3 | 5003.2 | 0.76 |
| cost_aware_recent_budget | 9.43 | 34.6 | 3 | 5000.0 | 1.63 |
| exec_memory | 9.76 | 34.2 | 3 | 4492.0 | 1.59 |
| greedy_oracle_budget | 9.88 | 44.8 | 3 | 4680.8 | 1.58 |
| all_indexes | 7.10 | 22.6 | 14 | 8178.4 | 2.17 |

## Supported Positive Findings

1. Against the Q-learning optimizer, executable code memory reduces mean p95
   latency by **29.6%** and slow-query violations by **47.9%** under the same
   three-index budget.

2. Against Q-learning, executable code memory also uses **14.9%** less final
   database footprint.

3. Against no maintenance, executable code memory reduces p95 latency by
   **35.9%** and slow-query violations by **67.4%**.

4. Compared with a cost-aware recent heuristic, executable code memory achieves
   similar p95 latency while slightly reducing slow-query violations and using
   **10.2%** less final database footprint.

## Scope

This is a tight-budget, low-sample, non-stationary workload result. It does not
claim that code memory dominates learned optimizers when unlimited training data
or large patch budgets are available.

