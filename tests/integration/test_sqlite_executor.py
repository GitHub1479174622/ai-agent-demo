from __future__ import annotations

import sqlite3
import unittest

try:
    import sqlglot  # noqa: F401
except ModuleNotFoundError:
    SQLGLOT_AVAILABLE = False
else:
    SQLGLOT_AVAILABLE = True

if SQLGLOT_AVAILABLE:
    from data_agent.security.identity import TenantContext
    from data_agent.security.sql_policy import SqlPolicy, SqlTablePolicy
    from data_agent.security.sqlite_executor import SqliteReadOnlyExecutor


@unittest.skipUnless(SQLGLOT_AVAILABLE, "sqlglot is installed by the project/CI dependencies")
class SqliteExecutorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.identity = TenantContext("subject-a", "tenant-a", frozenset({"data:read"}))
        self.policy = SqlPolicy(
            tables={
                "customers": SqlTablePolicy(
                    columns=frozenset({"customer_name", "tenant_id"})
                )
            },
            max_rows=2,
        )
        connection = sqlite3.connect(":memory:")
        connection.execute(
            "CREATE TABLE customers (customer_name TEXT NOT NULL, tenant_id TEXT NOT NULL)"
        )
        connection.executemany(
            "INSERT INTO customers VALUES (?, ?)",
            [("Alice", "tenant-a"), ("Bob", "tenant-b"), ("Carol", "tenant-a")],
        )
        self.executor = SqliteReadOnlyExecutor(connection, self.policy)

    def tearDown(self) -> None:
        self.executor.close()

    def test_filters_by_trusted_tenant_context(self) -> None:
        result = self.executor.execute(
            "SELECT customer_name FROM customers ORDER BY customer_name", {}, self.identity
        )
        self.assertEqual(result.rows, (("Alice",), ("Carol",)))

    def test_authorizer_blocks_writes_even_if_sql_policy_is_bypassed(self) -> None:
        with self.assertRaises(sqlite3.DatabaseError):
            self.executor._connection.execute("DELETE FROM customers")

    def test_each_execution_uses_the_current_trusted_tenant(self) -> None:
        other_identity = TenantContext("subject-b", "tenant-b", frozenset({"data:read"}))
        result = self.executor.execute(
            "SELECT customer_name FROM customers", {}, other_identity
        )
        self.assertEqual(result.rows, (("Bob",),))


if __name__ == "__main__":
    unittest.main()
