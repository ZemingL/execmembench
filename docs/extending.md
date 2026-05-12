# Extending ExecMemBench

## Add a Maintainer

1. Subclass `Maintainer` in `scripts/tpch_lifelong_memory.py`.
2. Set a unique `name`.
3. Implement `_observe_round(self, round_id)`.
4. Use `self.online_observations(round_id)` for shared online observations.
5. Keep index changes inside `apply_index`, `drop_index`, and `list_indexes`.
6. Add the class to the `maintainers` list in `main()`.
7. Run `make smoke`, then add the maintainer to `scripts/reproduce_core.sh`.

The held-out evaluator is separate from maintainers. Do not read
`self.test_suite` during maintenance.

## Add a Query Family

1. Add candidate index SQL to `IDX`.
2. Add a `QueryTemplate` in `templates()`.
3. Choose an `introduction_round`, SQL text, parameter generator, candidates,
   and workload weight.
4. Run `make smoke` and inspect the generated split audit.

## Add a New Engine

Use `scripts/mysql_lifelong_memory.py` as the template. Keep the same maintainer
names where possible so `aggregate_tpch_summaries.py` and
`paired_tpch_stats.py` remain reusable.

## Common Pitfalls

- Do not tune hyperparameters on held-out test metrics.
- Do not let maintainers read `test_suite.json`.
- Keep online, validation, and test parameter draws disjoint.
- Record new generated results in `artifact_manifest.json` or run without
  `SKIP_MANIFEST`.
