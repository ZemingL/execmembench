PYTHON ?= python3

.PHONY: smoke core rule-transfer agent-rule-patch agent-rule-patch-infer check paper full-paper

smoke:
	SKIP_MANIFEST=1 $(PYTHON) scripts/tpch_lifelong_memory.py \
		--seed 101 --scale 1 --rounds 3 --budget 3 --threshold-ms 6.0 \
		--validation-per-template 1 --test-per-template 1 --max-replay-checks 3 \
		--maintainers none,q_learning_optimizer,probe_bandit_optimizer,cost_aware_recent_budget,json_state_memory,exec_memory,all_indexes \
		--out-dir results/smoke_shared_trace

core:
	PYTHON_BIN=$(PYTHON) scripts/reproduce_core.sh

rule-transfer:
	for s in 1 2 3 4 5 6 7 8 9 10; do \
		$(PYTHON) scripts/rule_transfer_memory.py \
			--seed "$$s" --rows 220000 --budget 4 --threshold-ms 3.0 \
			--out-dir "results/rule_transfer_fair_multiseed/seed$$s"; \
	done
	$(PYTHON) scripts/aggregate_tpch_summaries.py \
		results/rule_transfer_fair_multiseed \
		--out results/rule_transfer_fair_multiseed/aggregate_summary.csv

agent-rule-patch:
	$(PYTHON) scripts/agent_rule_patch_eval.py \
		--seeds 1-10 --rows 220000 --budget 3 --threshold-ms 3.0 \
		--out-dir results/agent_rule_patch_seed10

agent-rule-patch-infer:
	$(PYTHON) scripts/agent_rule_patch_eval.py \
		--seeds 1-10 --rows 220000 --budget 3 --threshold-ms 3.0 \
		--prompt-style infer --out-dir results/agent_rule_patch_infer_seed10

check:
	$(PYTHON) -m json.tool artifact_manifest.json >/tmp/execmembench_manifest.json
	$(PYTHON) -m py_compile scripts/tpch_lifelong_memory.py scripts/rule_transfer_memory.py \
		scripts/agent_rule_patch_eval.py \
		scripts/mysql_lifelong_memory.py scripts/aggregate_tpch_summaries.py \
		scripts/paired_tpch_stats.py scripts/plot_tpch_aggregate.py scripts/mysql_engine_smoke.py \
		scripts/make_fullpaper_assets.py

paper:
	cd papers/agentic-executable-memory && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex

full-paper:
	$(PYTHON) scripts/make_fullpaper_assets.py
	cd papers/agentic-executable-memory-full && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex
