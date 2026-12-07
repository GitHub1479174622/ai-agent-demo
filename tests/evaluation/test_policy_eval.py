from __future__ import annotations

import unittest
from pathlib import Path

try:
    import sqlglot  # noqa: F401
except ModuleNotFoundError:
    SQLGLOT_AVAILABLE = False
else:
    SQLGLOT_AVAILABLE = True

if SQLGLOT_AVAILABLE:
    from data_agent.evaluation.policy_eval import load_cases, run_policy_eval
    from data_agent.security.identity import TenantContext
    from data_agent.security.sql_policy import SqlPolicy, SqlPolicyValidator, SqlTablePolicy


@unittest.skipUnless(SQLGLOT_AVAILABLE, "sqlglot is installed by the project/CI dependencies")
class PolicyEvalTests(unittest.TestCase):
    def test_synthetic_policy_smoke_dataset(self) -> None:
        root = Path(__file__).resolve().parents[2]
        cases = load_cases(root / "evals" / "sql_policy_smoke.jsonl")
        policy = SqlPolicy(
            tables={
                "customers": SqlTablePolicy(
                    columns=frozenset({"customer_name", "segment", "tenant_id"})
                )
            },
            max_rows=100,
        )
        result = run_policy_eval(
            cases,
            SqlPolicyValidator(policy),
            TenantContext("synthetic-user", "synthetic-tenant"),
        )
        self.assertEqual(result.passed, result.total, result.failed_case_ids)
        self.assertGreaterEqual(result.score, 0.99)


if __name__ == "__main__":
    unittest.main()
