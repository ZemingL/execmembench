# Shared-Trace Strict-Split Results

Date: 2026-05-11

## Current Main Result

Main table:

```text
results/common_trace_multiseed_scale1_budget3/aggregate_summary.csv
```

This run uses one shared online trace per seed for all maintainers. Each seed
also writes `online_trace.json`, `validation_suite.json`, `test_suite.json`,
and `split_audit.json`. The audit checks zero online/validation, online/test,
and validation/test overlap.

| Maintainer | Seeds | Speedup vs none | p95 ms | Slow violations | Indexes | KiB |
|---|---:|---:|---:|---:|---:|---:|
| none | 10 | 1.00 | 15.68 | 209.4 | 0 | 2829.6 |
| q_learning_optimizer | 10 | 1.12 | 14.67 | 139.8 | 3 | 5249.6 |
| probe_bandit_optimizer | 10 | 1.70 | 9.42 | 75.7 | 3 | 5352.8 |
| cost_aware_recent_budget | 10 | 1.60 | 9.86 | 84.1 | 3 | 4833.6 |
| json_state_memory | 10 | 1.63 | 9.74 | 79.9 | 3 | 4840.8 |
| exec_memory | 10 | 1.59 | 9.97 | 83.6 | 3 | 4834.0 |
| validation_greedy_budget | 10 | 1.36 | 11.68 | 86.8 | 3 | 4803.2 |
| all_indexes | 10 | 2.24 | 7.09 | 42.6 | 14 | 8178.8 |

Paired bootstrap:

- exec memory vs Q-learning: 4.70 ms p95 improvement, 95% CI [2.81, 6.62];
  56.2 fewer slow violations, 95% CI [34.2, 74.6].
- exec memory vs cost-aware: statistically tied on p95 and slow violations.
- exec memory vs probe-bandit: probe-bandit has better p95 at budget 3, while
  exec memory uses 9.6% less footprint.
- exec memory vs JSON state: JSON state is slightly faster; the paper states
  this directly and frames the contribution as a resource/benchmark rather
  than a Python-specific performance win.

## Budget-Four Sensitivity

```text
results/common_trace_budget_sweep/budget4/aggregate_summary.csv
```

| Maintainer | Seeds | p95 ms | Slow violations | Indexes | KiB |
|---|---:|---:|---:|---:|---:|
| none | 5 | 15.58 | 208.6 | 0 | 2829.6 |
| q_learning_optimizer | 5 | 9.79 | 83.6 | 4 | 5465.6 |
| probe_bandit_optimizer | 5 | 8.17 | 66.4 | 4 | 5606.4 |
| cost_aware_recent_budget | 5 | 7.83 | 51.4 | 4 | 4823.2 |
| json_state_memory | 5 | 7.37 | 42.6 | 4 | 4931.2 |
| exec_memory | 5 | 7.66 | 46.2 | 4 | 4989.6 |
| all_indexes | 5 | 6.77 | 34.6 | 14 | 8178.4 |

Paired bootstrap:

- exec memory vs Q-learning: 2.13 ms p95 improvement, 95% CI [1.00, 3.34];
  37.4 fewer slow violations, 95% CI [22.8, 56.6].
- exec memory vs probe-bandit: 20.2 fewer slow violations, 95% CI [6.4, 33.4],
  and 10.7% lower footprint; p95 difference CI crosses zero.

## Rule Transfer

The fair rule-transfer run remains:

```text
results/rule_transfer_fair_multiseed/aggregate_summary.csv
```

Exact JSON and exact Q-table memories do not transfer to unseen signatures.
Python, JSON-rule, and feature-rule memories all transfer and eliminate slow
violations. This supports the representation-class claim, not a
Python-specific latency win.

## Remaining Weaknesses

- Main engine is SQLite; MySQL is a smaller ordering check.
- Workload is TPC-H-style, not official TPC-H.
- Candidate patches are indexes only.
- The main shared-trace maintainer is deterministic; the external coding-agent
  edit is reported separately as a focused patch case study.
