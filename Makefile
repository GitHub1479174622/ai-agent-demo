.PHONY: check test lint harness-check compile

check: lint compile test harness-check

test:
	python -m unittest discover -s tests -v

lint:
	ruff check .

compile:
	python -m compileall -q scripts tests

harness-check:
	python scripts/check_harness.py
