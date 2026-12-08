.PHONY: check test lint harness-check compile eval-policy

check: lint compile test harness-check eval-policy

test:
	python -m unittest discover -s tests -v

lint:
	ruff check .

compile:
	python -m compileall -q src scripts tests

harness-check:
	python scripts/check_harness.py

eval-policy:
	python scripts/run_policy_eval.py
