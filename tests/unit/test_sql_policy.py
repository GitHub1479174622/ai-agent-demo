from __future__ import annotations

import unittest

try:
    import sqlglot  # noqa: F401
except ModuleNotFoundError:
    SQLGLOT_AVAILABLE = False
else:
    SQLGLOT_AVAILABLE = True

if SQLGLOT_AVAILABLE:
    from data_agent.security.identity import TenantContext
    from data_agent.security.sql_policy import (
        SqlPolicy,
        SqlPolicyError,
        SqlPolicyValidator,
        SqlTablePolicy,
    )


@unittest.skipUnless(SQLGLOT_AVAILABLE, "sqlglot is installed by the project/CI dependencies")
class SqlPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.identity = TenantContext("user-1", "tenant-a", frozenset({"data:read"}))
        self.validator = SqlPolicyValidator(
            SqlPolicy(
                tables={
                    "customers": SqlTablePolicy(
                        columns=frozenset({"customer_name", "segment", "tenant_id"})
                    ),
                    "accounts": SqlTablePolicy(
                        columns=frozenset({"account_type", "customer_id", "tenant_id"})
                    ),
                },
                max_rows=100,
            )
        )

    def test_injects_tenant_filter_and_clamps_limit(self) -> None:
        query = self.validator.validate(
            "SELECT customer_name FROM customers WHERE segment = :segment LIMIT 999", self.identity
        )
        self.assertIn(":__tenant_scope", query.sql)
        self.assertIn("LIMIT 100", query.sql.upper())
        self.assertEqual(query.parameter_names, frozenset({"segment"}))

    def test_adds_tenant_filter_for_each_joined_table(self) -> None:
        query = self.validator.validate(
            "SELECT c.customer_name, a.account_type FROM customers c "
            "JOIN accounts a ON c.customer_name = a.account_type",
            self.identity,
        )
        self.assertGreaterEqual(query.sql.count(":__tenant_scope"), 2)

    def test_rejects_unsafe_candidates(self) -> None:
        invalid = (
            "DELETE FROM customers",
            "SELECT * FROM customers",
            "SELECT phone_number FROM customers",
            "SELECT tenant_id FROM customers",
            "SELECT customer_name FROM secrets",
            "SELECT customer_name FROM customers; SELECT customer_name FROM customers",
            "SELECT customer_name FROM customers LIMIT :n",
            "SELECT customer_name FROM customers WHERE segment = ?",
            "SELECT customer_name FROM customers WHERE segment = :__TENANT_SCOPE",
            "SELECT customer_name FROM customers WHERE customer_name IN "
            "(SELECT customer_name FROM customers)",
            "SELECT load_extension('x') FROM customers",
            "SELECT c.customer_name FROM customers c LEFT JOIN accounts a "
            "ON c.customer_name = a.account_type",
            "SELECT customer_name FROM customers JOIN accounts",
        )
        for sql in invalid:
            with self.subTest(sql=sql), self.assertRaises(SqlPolicyError):
                self.validator.validate(sql, self.identity)

    def test_rejects_schema_qualified_objects_and_unknown_aliases(self) -> None:
        invalid = (
            "SELECT c.customer_name FROM customers",
            "SELECT customer_name FROM main.customers",
            "SELECT main.customers.customer_name FROM customers",
        )
        for sql in invalid:
            with self.subTest(sql=sql), self.assertRaises(SqlPolicyError):
                self.validator.validate(sql, self.identity)


if __name__ == "__main__":
    unittest.main()
