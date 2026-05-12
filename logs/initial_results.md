# Initial Results

Date: 2026-05-10

## Experiment

Script:

```bash
python3 scripts/lifelong_query_memory.py \
  --seed <1..5> \
  --scale 1 \
  --rounds 14 \
  --samples-per-round 20 \
  --slow-threshold-ms 1.0 \
  --max-indexes <2 or 3> \
  --max-replay-checks 8 \
  --out-dir results/multiseed_scale1_budget{2,3}_v*/seed<seed>
```

Aggregate:

```bash
python3 scripts/aggregate_summaries.py \
  results/multiseed_scale1_budget3_v2 \
  --out results/multiseed_scale1_budget3_v2/aggregate_summary.csv
```

## Key Tables

Budget 3, five seeds:

| Maintainer | Speedup vs none | Avg total p95 ms | Final indexes | Final DB KiB | Slow read violations |
|---|---:|---:|---:|---:|---:|
| none | 1.00 | 12.21 | 0 | 5048.8 | 280.0 |
| all_indexes | 2.45 +/- 0.48 | 5.12 | 13 | 22868.0 | 105.0 |
| reactive_recent_budget | 1.91 +/- 0.26 | 6.49 | 3 | 12276.0 | 141.6 |
| exec_memory | 1.86 +/- 0.23 | 6.64 | 3 | 12324.0 | 119.8 |

Budget 2, five seeds:

| Maintainer | Speedup vs none | Avg total p95 ms | Final indexes | Final DB KiB | Slow read violations |
|---|---:|---:|---:|---:|---:|
| none | 1.00 | 12.26 | 0 | 5048.8 | 280.0 |
| all_indexes | 2.49 +/- 0.48 | 5.07 | 13 | 22868.0 | 105.6 |
| reactive_recent_budget | 1.59 +/- 0.08 | 7.71 | 2 | 11136.0 | 176.8 |
| exec_memory | 1.46 +/- 0.13 | 8.45 | 2 | 10078.4 | 145.6 |

Stress run, scale 2, budget 5, seed 7:

| Maintainer | Avg total p95 ms | Final total p95 ms | Final indexes | Final DB KiB | Slow read violations |
|---|---:|---:|---:|---:|---:|
| none | 25.75 | 41.09 | 0 | 10108.0 | 323 |
| all_indexes | 14.54 | 29.74 | 13 | 45896.0 | 192 |
| reactive_recent_budget | 515.46 | 32.59 | 5 | 29696.0 | 238 |
| exec_memory | 14.72 | 30.87 | 5 | 29640.0 | 211 |

## Honest Interpretation

The first result is not a clean domination result.

- `all_indexes` is the expected speed upper bound but uses roughly 4.5x the
  database footprint of no indexing in the scale-1 setting.
- Under equal budgets, `exec_memory` reduces slow-read violations relative to
  `reactive_recent_budget`, but its average total p95 is slightly worse.
- The scale-2 stress run suggests replay-aware pruning may prevent catastrophic
  FIFO forgetting, but this is a single-seed result and should not be a headline
  claim yet.
- The original `regressions` column is not yet publishable because the replay
  baseline is maintainer-dependent. Use independent slow-read violations until
  the regression oracle is redesigned.

## Next Experimental Fixes

1. Add an independent golden replay suite shared by all maintainers.
2. Add an oracle budget baseline that chooses the best index subset with access
   to all future templates.
3. Replace FIFO reactive with a stronger cost-aware non-memory baseline.
4. Add confidence intervals for latency and violation metrics.
5. Measure maintainer overhead directly: candidate trials, replay checks, and
   wall-clock maintenance time per round.

