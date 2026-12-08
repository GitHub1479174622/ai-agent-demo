"""PostgreSQL read-only pool with transaction-local tenant RLS context."""

from __future__ import annotations

import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
from psycopg_pool import ConnectionPool

from data_agent.observability.audit import AuditEvent, AuditSink
from data_agent.security.identity import TenantContext
from data_agent.security.query import QueryExecutionError, QueryResult
from data_agent.security.sql_policy import SqlPolicy, SqlPolicyError, SqlPolicyValidator


@dataclass(frozen=True, slots=True)
class PostgresExecutorConfig:
    role: str = "data_agent_reader"
    schema: str = "public"
    timeout_ms: int = 2_000
    pool_timeout_ms: int = 2_000
    max_pool_size: int = 4

    def __post_init__(self) -> None:
        identifier = re.compile(r"^[a-z_][a-z0-9_]*$")
        if not identifier.fullmatch(self.role) or not identifier.fullmatch(self.schema):
            raise ValueError("PostgreSQL role and schema must be lowercase simple identifiers")
        if self.timeout_ms < 1 or self.pool_timeout_ms < 1 or self.max_pool_size < 1:
            raise ValueError("timeout and pool size settings must be positive")


class PostgresReadOnlyExecutor:
    """Execute only AST-approved PostgreSQL SELECTs under a non-owner reader role.

    The connection login should be a non-superuser that is explicitly allowed to
    SET ROLE to the configured NOLOGIN reader role. That role must have SELECT only
    and must not have BYPASSRLS. Database RLS is defense in depth for AST rewriting.
    """

    _SUPPORTED_PARAMETER_TYPES = (
        str,
        int,
        float,
        bool,
        bytes,
        Decimal,
        date,
        datetime,
        UUID,
    )

    def __init__(
        self,
        conninfo: str,
        policy: SqlPolicy,
        *,
        config: PostgresExecutorConfig = PostgresExecutorConfig(),
        audit_sink: AuditSink | None = None,
    ) -> None:
        if policy.dialect.casefold() != "postgres":
            raise ValueError("PostgreSQL execution requires a postgres SQLGlot policy")
        self.policy = policy
        self.config = config
        self.audit_sink = audit_sink
        self._validator = SqlPolicyValidator(policy)
        self._pool = ConnectionPool(
            conninfo,
            min_size=1,
            max_size=config.max_pool_size,
            timeout=config.pool_timeout_ms / 1000,
            open=True,
        )

    def execute(
        self,
        candidate_sql: str,
        parameters: Mapping[str, Any],
        identity: TenantContext,
    ) -> QueryResult:
        started = time.monotonic()
        status = "error"
        error_code = "QUERY_EXECUTION_FAILED"
        row_count = 0
        query_fingerprint = ""
        try:
            validated = self._validator.validate(candidate_sql, identity)
            query_fingerprint = validated.query_fingerprint
            supplied = dict(parameters)
            reserved = self.policy.tenant_parameter
            if any(name.casefold() == reserved.casefold() for name in supplied):
                raise QueryExecutionError(
                    "tenant scope is server-controlled", "TENANT_SCOPE_OVERRIDE"
                )
            if set(supplied) != set(validated.parameter_names):
                raise QueryExecutionError(
                    "SQL parameter names do not match the query", "SQL_PARAMETER_MISMATCH"
                )
            if any(type(value) not in self._SUPPORTED_PARAMETER_TYPES and value is not None
                   for value in supplied.values()):
                raise QueryExecutionError(
                    "unsupported SQL parameter type", "SQL_PARAMETER_TYPE"
                )
            supplied[reserved] = identity.tenant_ref
            search_path = f"{self.config.schema},pg_catalog"
            timeout = f"{self.config.timeout_ms}ms"

            with self._pool.connection() as connection:
                with connection.transaction():
                    connection.execute("SET TRANSACTION READ ONLY")
                    connection.execute(
                        "SELECT set_config('role', %(role)s, true)",
                        {"role": self.config.role},
                    )
                    connection.execute(
                        "SELECT set_config('search_path', %(search_path)s, true)",
                        {"search_path": search_path},
                    )
                    connection.execute(
                        "SELECT set_config('app.tenant_id', %(tenant)s, true)",
                        {"tenant": identity.tenant_ref},
                    )
                    connection.execute(
                        "SELECT set_config('statement_timeout', %(timeout)s, true)",
                        {"timeout": timeout},
                    )
                    connection.execute(
                        "SELECT set_config('lock_timeout', %(timeout)s, true)",
                        {"timeout": timeout},
                    )
                    cursor = connection.execute(validated.sql, supplied)
                    columns = tuple(item.name for item in (cursor.description or ()))
                    rows = cursor.fetchmany(validated.max_rows + 1)
                    if len(rows) > validated.max_rows:
                        raise QueryExecutionError(
                            "result exceeded the configured row limit", "QUERY_ROW_LIMIT"
                        )
                    row_count = len(rows)
                    result_rows = tuple(tuple(row) for row in rows)

            status = "success"
            error_code = ""
            return QueryResult(
                columns=columns,
                rows=result_rows,
                elapsed_ms=int((time.monotonic() - started) * 1000),
            )
        except SqlPolicyError as exc:
            error_code = SqlPolicyError.code
            raise QueryExecutionError("SQL rejected by policy", error_code) from exc
        except QueryExecutionError as exc:
            error_code = exc.code
            raise
        except psycopg.Error as exc:
            error_code = "QUERY_TIMEOUT" if exc.sqlstate == "57014" else "QUERY_EXECUTION_FAILED"
            raise QueryExecutionError("query execution failed", error_code) from exc
        finally:
            if self.audit_sink is not None:
                self.audit_sink.emit(
                    AuditEvent(
                        subject_ref=identity.subject_ref,
                        tenant_ref=identity.tenant_ref,
                        action="sql.execute",
                        policy_version=self.policy.version,
                        query_fingerprint=query_fingerprint,
                        elapsed_ms=int((time.monotonic() - started) * 1000),
                        row_count=row_count,
                        status=status,
                        error_code=error_code,
                    )
                )

    def close(self) -> None:
        self._pool.close()
