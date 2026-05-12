# CCF-B Gap Review

Date: 2026-05-10

## Current Verdict

**Reject if submitted now. Promising direction, insufficient evidence.**

The artifact is useful as a first research run: it defines a reproducible
lifelong query-maintenance benchmark, implements four maintainers, and shows
non-trivial tradeoffs under index budgets. It is not yet a CCF-B-ready paper.

## Major Weaknesses

1. **The "agent" is still algorithmic, not an LLM/coding agent.**
   The current maintainers are deterministic baselines. This is acceptable for
   bootstrapping a benchmark, but the paper title/claims must not imply that an
   LLM agent was evaluated.

2. **Regression oracle is not publishable yet.**
   The original replay-regression metric depends on what each maintainer chose
   to remember. The current paper uses independent slow-read violations instead,
   but a real paper needs a shared golden replay suite and explicit performance
   regression thresholds.

3. **Synthetic workload only.**
   SQLite synthetic tables are useful for reproducibility, but reviewers will
   ask whether the phenomenon holds for real or benchmark workloads. Add at
   least one of: Join Order Benchmark subset, TPC-H-style generated workload, or
   real anonymized slow-query traces if available.

4. **Baselines are incomplete.**
   `reactive_recent_budget` is intentionally simple. Add:
   - oracle budget selector with future workload access;
   - cost-aware greedy selector without replay memory;
   - least-benefit eviction baseline;
   - no-compression executable memory ablation.

5. **The method does not dominate.**
   In five-seed scale-1 runs, `exec_memory` reduces slow-read violations but is
   slightly worse on average p95 latency than reactive. This is a valid result
   only if framed as a tradeoff, not as a win.

6. **Maintenance overhead is not measured.**
   The scale-3 budgeted run became too slow and was killed. The paper must
   report candidate trials, replay checks, wall-clock maintenance time, and
   overhead/benefit curves.

7. **Related work is too thin.**
   Need a real related-work pass over learned query optimization, self-driving
   databases, index advisors, software maintenance benchmarks, and agent
   memory/evaluation.

## Path to CCF-B Bar

1. Redesign evaluation around shared golden replay traces.
2. Add the oracle and stronger non-memory baselines.
3. Add TPC-H/Join Order Benchmark or another recognized workload.
4. Run at least 10 seeds or bootstrap confidence intervals.
5. Add overhead metrics and scale curves.
6. Only then decide whether the contribution is:
   - a benchmark paper: lifelong executable-memory benchmark for query tuning;
   - a method paper: replay-aware pruning/compression beats strong baselines;
   - a systems paper: agentic DBA prototype with real workload traces.

## Strongest Current Claim

The current evidence supports this scoped claim:

> A single-machine lifelong query-maintenance benchmark can expose measurable
> tradeoffs between latency, index footprint, and preservation of past slow-query
> experience; initial replay-backed executable memory reduces slow-query
> violations under fixed index budgets but does not yet dominate latency.

This is not enough for acceptance, but it is a credible starting point.

