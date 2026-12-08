#!/usr/bin/env python3
"""Run the deterministic SQL-policy evaluation suite using synthetic inputs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data_agent.evaluation.policy_eval import load_cases, run_policy_eval  # noqa: E402
from data_agent.security.identity import TenantContext  # noqa: E402
from data_agent.security.sql_policy import (  # noqa: E402
    SqlPolicy,
    SqlPolicyValidator,
    SqlTablePolicy,
)


def main() -> int:
    policy = SqlPolicy(
        tables={
            "customers": SqlTablePolicy(
                columns=frozenset({"customer_name", "segment", "tenant_id"})
            )
        },
        max_rows=100,
    )
    cases = load_cases(ROOT / "evals" / "sql_policy_smoke.jsonl")
    result = run_policy_eval(
        cases,
        SqlPolicyValidator(policy),
        TenantContext("synthetic-evaluator", "synthetic-tenant", frozenset({"data:read"})),
    )
    print(
        json.dumps(
            {
                "total": result.total,
                "passed": result.passed,
                "score": result.score,
                "failed_case_ids": result.failed_case_ids,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if result.passed == result.total else 1


if __name__ == "__main__":
    raise SystemExit(main())
