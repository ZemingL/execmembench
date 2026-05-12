# Full-Paper Review Loop, 2026-05-11

Target: CIKM 2026 Full Research Track.

## New Experiments

- Replaced the 60-round catch-up row with replay-guarded `exec_memory`:
  `results/qlearning_catchup_round60_replay_seed5/`.
- Added infer-style agent patch case without stating the composite-index rule:
  `results/agent_rule_patch_infer_seed10/`.
- Added a five-seed MySQL 120k-row stress check:
  `results/mysql_fullset_seed10_rows120k/`.
- Added a three-seed 60-round all-baseline audit:
  `results/round60_all_baselines_seed3/`.

## Review Outcomes

- Codex-style reviewer after the first full revision: borderline.
- Claude-style reviewer after the first full revision: weak reject.
- After reframing the paper around transformation-level memory, adding
  rule-level paired intervals, reporting the 60-round all-baseline audit, and
  strengthening limitation text:
  - Codex-style reviewer: weak accept.
  - Claude-style reviewer: conditional accept / minor revision.

## Final Minor Fixes Applied

- Added in-body disclosure of the scaffold present in the agent prompt.
- Clarified that MySQL footprint values are relative-ordering evidence.
- Clarified that the budget-four p95 percentage is a paired-seed reduction.
- Copied the bibliography into the full-paper directory and updated the
  `\bibliography{}` path.

## Current Risk

The paper now passes the requested reviewer gate at weak-accept/conditional-
accept level. Remaining risk is Full Research strength: the contribution is an
empirical representation study with a strong artifact, not a new optimizer that
dominates all strong baselines.
