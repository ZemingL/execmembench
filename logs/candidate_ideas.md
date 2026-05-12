# Candidate Ideas

Scoring scale: 1-5. Higher is better.

| Idea | Novelty | Feasibility | Reviewer Fit | Measurability | Defensibility | Total |
|---|---:|---:|---:|---:|---:|---:|
| Lifelong query optimization with executable memory | 4 | 5 | 5 | 5 | 4 | 23 |
| Long-horizon gridworld/game heuristic maintenance benchmark | 4 | 5 | 3 | 4 | 3 | 19 |
| Agent-maintained incident/runbook memory | 4 | 3 | 4 | 3 | 4 | 18 |
| Learning-by-refactoring benchmark for heuristic systems | 5 | 3 | 4 | 4 | 3 | 19 |
| LLM app prompt/router executable memory | 4 | 3 | 4 | 4 | 3 | 18 |

## Selected Direction

**Lifelong query optimization with executable memory** is the first run.

Rationale:

- It has a clear feedback signal: query latency, write latency, storage/index
  footprint, and regression over previous workload traces.
- It is replayable on a single machine with SQLite.
- It connects agentic software maintenance to a mature systems problem.
- It can start as a benchmark/baseline paper and later incorporate LLM/Codex
  maintainers once the harness is stable.

## One-Sentence Contribution Candidate

We introduce a lifelong query-workload maintenance benchmark in which an agent
must convert slow-query failures into executable optimization memory
(index/rewrite patches plus replay tests), and show that explicit memory and
compression reduce latency under tighter regression and footprint constraints
than reactive baselines.

## Kill-Test

Before writing claims, run a minimal simulated workload with evolving query
templates and compare:

- `none`: no indexes.
- `all_indexes`: adds every candidate index as soon as a template is known.
- `reactive_recent_budget`: patches only the current slow query under a fixed
  index budget and drops the oldest patch without validating old traces.
- `exec_memory`: patches slow queries, validates against remembered replay
  tests, and periodically compresses redundant indexes.

The idea is weak if `exec_memory` cannot beat `none` on latency or cannot reduce
index count relative to `all_indexes` without severe latency loss.
