# Subagent Reviews, 2026-05-11

Target: CIKM 2026 Resource Papers Track.

## Codex Reviewer

Recommendation: accept.

Key rationale:

- Resource packaging is credible: MIT license, citation metadata, Dockerfile,
  Makefile, README, docs, manifest, and passing `make check`.
- Main shared-trace claims match result CSV/JSON files.
- Split protocol and benchmark metrics are documented.
- External coding-agent patch case is auditable through prompt, response,
  generated module, validation log, split audit, paired stats, and ten-seed
  hidden-transfer metrics.
- Scope is appropriate for a resource paper because limitations are explicit.

Remaining polish:

- Replace placeholder public archive URL before release.
- Keep Table 4 framed as a patchability case study rather than broad evidence
  of autonomous discovery.
- Add checksums/versioned release manifest for large artifacts.
- Keep MySQL framed as a small ordering check.

## Claude Reviewer

Recommendation: weak accept.

Key rationale:

- Reproducibility scaffolding is strong for a short resource paper.
- Main 29.2% p95 improvement vs Q-learning is supported by aggregate and
  paired-bootstrap result files.
- Rule-transfer ablation cleanly separates exact-state memory from rule-level
  transfer.
- The resource fits the CIKM Resource Papers track, but the workload and
  second-engine evidence are modest.

Main critiques addressed after review:

- Added paired stats for agent-patched memory vs deterministic generated Python
  rule memory.
- Removed the machine-specific default agent command from
  `scripts/agent_rule_patch_eval.py`; users can set `AGENT_CMD`.
- Clarified Table 4 as an auditable coding-agent patch case whose prompt
  includes the intended composite-index rule shape.
- Explained MySQL under-utilized index budget as a replay-guard footprint tradeoff.
- Removed an unused bibliography entry and documented split-audit semantics.

Gate status: passed. Both independent reviewers recommended weak accept or
better after the resource-track framing and artifact fixes.
