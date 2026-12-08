from __future__ import annotations

import os
import unittest

import psycopg

from data_agent.auth.postgres_membership import PostgresTenantMembershipDirectory
from data_agent.security.identity import TenantContext
from data_agent.security.postgres_executor import (
    PostgresReadOnlyExecutor,
)
from data_agent.security.sql_policy import SqlPolicy, SqlTablePolicy


POSTGRES_DSN = os.getenv("TEST_POSTGRES_DSN")


@unittest.skipUnless(POSTGRES_DSN, "TEST_POSTGRES_DSN is only configured in CI")
class PostgresBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        assert POSTGRES_DSN
        with psycopg.connect(POSTGRES_DSN, autocommit=True) as connection:
            connection.execute(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'data_agent_reader') THEN
                        CREATE ROLE data_agent_reader
                            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
                    END IF;
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_roles WHERE rolname = 'data_agent_authz_reader'
                    ) THEN
                        CREATE ROLE data_agent_authz_reader
                            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
                    END IF;
                END
                $$
                """
            )
            connection.execute("GRANT data_agent_reader TO CURRENT_USER")
            connection.execute("GRANT data_agent_authz_reader TO CURRENT_USER")
            connection.execute("CREATE SCHEMA IF NOT EXISTS authz")
            connection.execute("DROP TABLE IF EXISTS public.agent_test_customers")
            connection.execute("DROP TABLE IF EXISTS authz.tenant_memberships")
            connection.execute(
                """
                CREATE TABLE public.agent_test_customers (
                    customer_name TEXT NOT NULL,
                    tenant_id TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT INTO public.agent_test_customers (customer_name, tenant_id)
                VALUES ('Alice', 'tenant-a'), ('Bob', 'tenant-b'), ('Carol', 'tenant-a')
                """
            )
            connection.execute(
                "ALTER TABLE public.agent_test_customers ENABLE ROW LEVEL SECURITY"
            )
            connection.execute(
                "ALTER TABLE public.agent_test_customers FORCE ROW LEVEL SECURITY"
            )
            connection.execute(
                """
                CREATE POLICY agent_test_tenant_policy
                ON public.agent_test_customers
                FOR SELECT TO data_agent_reader
                USING (tenant_id = current_setting('app.tenant_id', TRUE))
                """
            )
            connection.execute(
                "GRANT USAGE ON SCHEMA public TO data_agent_reader"
            )
            connection.execute(
                "GRANT SELECT ON public.agent_test_customers TO data_agent_reader"
            )

            connection.execute(
                """
                CREATE TABLE authz.tenant_memberships (
                    subject_ref TEXT NOT NULL,
                    tenant_ref TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    valid_until TIMESTAMPTZ NULL,
                    PRIMARY KEY (subject_ref, tenant_ref, scope)
                )
                """
            )
            connection.execute(
                """
                INSERT INTO authz.tenant_memberships
                    (subject_ref, tenant_ref, scope)
                VALUES
                    ('user-a', 'tenant-a', 'data:read'),
                    ('user-a', 'tenant-a', 'campaign:read'),
                    ('user-a', 'tenant-b', 'data:write'),
                    ('user-b', 'tenant-a', 'data:write')
                """
            )
            connection.execute(
                "ALTER TABLE authz.tenant_memberships ENABLE ROW LEVEL SECURITY"
            )
            connection.execute(
                "ALTER TABLE authz.tenant_memberships FORCE ROW LEVEL SECURITY"
            )
            connection.execute(
                """
                CREATE POLICY agent_test_membership_self_policy
                ON authz.tenant_memberships
                FOR SELECT TO data_agent_authz_reader
                USING (subject_ref = current_setting('app.subject_ref', TRUE))
                """
            )
            connection.execute("GRANT USAGE ON SCHEMA authz TO data_agent_authz_reader")
            connection.execute(
                "GRANT SELECT ON authz.tenant_memberships TO data_agent_authz_reader"
            )

    @classmethod
    def tearDownClass(cls) -> None:
        assert POSTGRES_DSN
        with psycopg.connect(POSTGRES_DSN, autocommit=True) as connection:
            connection.execute("DROP TABLE IF EXISTS public.agent_test_customers")
            connection.execute("DROP TABLE IF EXISTS authz.tenant_memberships")

    def test_postgres_executor_applies_tenant_filter_and_rls(self) -> None:
        policy = SqlPolicy(
            tables={
                "agent_test_customers": SqlTablePolicy(
                    columns=frozenset({"customer_name", "tenant_id"})
                )
            },
            max_rows=10,
            dialect="postgres",
            version="postgres-test-v1",
        )
        executor = PostgresReadOnlyExecutor(
            POSTGRES_DSN,
            policy,
            audit_sink=None,
        )
        try:
            result = executor.execute(
                "SELECT customer_name FROM agent_test_customers ORDER BY customer_name",
                {},
                TenantContext("user-a", "tenant-a", frozenset({"data:read"})),
            )
        finally:
            executor.close()
        self.assertEqual(result.rows, (("Alice",), ("Carol",)))

    def test_postgres_rls_is_independent_of_query_predicate_rewriting(self) -> None:
        with psycopg.connect(POSTGRES_DSN) as connection:
            with connection.transaction():
                connection.execute("SET TRANSACTION READ ONLY")
                connection.execute(
                    "SELECT set_config('role', %(role)s, TRUE)",
                    {"role": "data_agent_reader"},
                )
                connection.execute(
                    "SELECT set_config('app.tenant_id', %(tenant)s, TRUE)",
                    {"tenant": "tenant-b"},
                )
                rows = connection.execute(
                    "SELECT customer_name FROM public.agent_test_customers ORDER BY customer_name"
                ).fetchall()
        self.assertEqual(rows, [("Bob",)])

    def test_database_reader_role_cannot_write(self) -> None:
        with psycopg.connect(POSTGRES_DSN) as connection:
            with self.assertRaises(psycopg.Error):
                with connection.transaction():
                    connection.execute(
                        "SELECT set_config('role', %(role)s, TRUE)",
                        {"role": "data_agent_reader"},
                    )
                    connection.execute(
                        "INSERT INTO public.agent_test_customers VALUES ('Mallory', 'tenant-a')"
                    )

    def test_membership_directory_scopes_lookup_by_verified_subject_and_tenant(self) -> None:
        directory = PostgresTenantMembershipDirectory(POSTGRES_DSN)
        try:
            self.assertEqual(
                directory.scopes_for("user-a", "tenant-a"),
                frozenset({"data:read", "campaign:read"}),
            )
            self.assertEqual(directory.scopes_for("user-a", "tenant-c"), None)
            self.assertEqual(directory.scopes_for("user-b", "tenant-a"), frozenset({"data:write"}))
        finally:
            directory.close()


if __name__ == "__main__":
    unittest.main()
