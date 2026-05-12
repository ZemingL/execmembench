# ExecMemBench Artifact Card

## Purpose

ExecMemBench is a reproducible benchmark for studying persisted policy-state
representations in lifelong query maintenance. It compares executable Python
memory, JSON state, learned online optimizers, and heuristic budget policies
under workload drift and hard index budgets. It also includes a focused
external coding-agent patch case that turns one validation failure into a
reusable Python memory module and evaluates it on hidden transfer families.

## Included Resources

- A TPC-H-style SQLite workload generator with six query families.
- Shared online traces and disjoint validation/test suites.
- Split audits for online/validation/test overlap.
- Generated executable Python memory modules.
- JSON-state, Q-learning, UCB, probe-bandit, cost-aware, validation-greedy, and
  all-index baselines.
- A five-seed MySQL companion endpoint used as a stress and ordering check.
- Rule-transfer ablation for exact-state versus rule-level memories.
- External coding-agent patch transcript, generated module, validation log,
  and hidden-transfer results.
- Paired bootstrap statistics and plotting scripts.

## Main Entry Points

- `make smoke`: short deterministic smoke test.
- `make core`: ten-seed shared-trace SQLite benchmark.
- `make rule-transfer`: rule-transfer ablation.
- `make agent-rule-patch-infer`: infer-style external coding-agent patch case.
- `make check`: manifest and Python syntax checks.
- `make paper`: rebuild the ACM PDF.

## Expected Runtime and Storage

The smoke test runs in minutes. The full ten-seed SQLite benchmark can take
tens of minutes to hours depending on disk and CPU, and the `results/` tree can
exceed 6 GB because each maintainer gets isolated database copies. The
agent-patch case calls `claude -p` by default; set `AGENT_CMD` or pass
`--agent-command` for another local coding-agent CLI. Use `--reuse-module` to
rerun the hidden-transfer evaluation without another model call. MySQL runs
require a local MySQL container or service.

## License and Citation

The code and documentation are under the MIT License. Citation metadata is in
`CITATION.cff`. For archival release, create a versioned public repository
snapshot and deposit it in Zenodo or a comparable artifact archive, then replace
the placeholder repository URL in `CITATION.cff` with the final DOI-backed URL.

## Known Limits

The main workload is TPC-H-style, not official TPC-H. The main engine is SQLite,
and the MySQL endpoint is a stress check rather than a full replication. Actions
are indexes only. The headline shared-trace maintainers use deterministic
generated Python policy state; the external coding-agent result is reported as
a separate case study with its transcript and generated module.
