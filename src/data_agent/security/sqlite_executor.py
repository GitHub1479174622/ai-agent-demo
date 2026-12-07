"""SQLite read-only execution boundary with authorizer and time/row limits."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from collections.abc import Mapping

from data_agent.observability.audit import AuditEvent
from data_agent.security.identity import TenantContext
from data_agent.security.sql_policy import SqlPolicy, SqlPolicyError, SqlPolicyValidator


class AuditSink(Protocol):
    def emit(self, event: AuditEvent) -> None: ...


class QueryExecutionError(RuntimeError):
    """A read-only query could not be executed within its safety limits."""

    def __init__(self, message: str, code: str = "QUERY_EXECUTION_FAILED") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...]
    elapsed_ms: int


class SqliteReadOnlyExecutor:
    """Validate and execute candidate SQL against an SQLite connection.

    For file-backed databases, use open_read_only so SQLite itself opens the
    file with mode=ro. An external/injected connection still receives query_only
    and authorizer protections, but cannot retroactively become OS-level read-only.
    """

    _ALLOWED_ACTIONS = frozenset(
        value
        for value in (
            getattr(sqlite3, "SQLITE_SELECT", None),
            getattr(sqlite3, "SQLITE_READ", None),
            getattr(sqlite3, "SQLITE_FUNCTION", None),
            getattr(sqlite3, "SQLITE_RECURSIVE", None),
        )
        if value is not None
    )

    def __init__(
        self,
        connection: sqlite3.Connection,
        policy: SqlPolicy,
        *,
        timeout_ms: int = 2_000,
        audit_sink: AuditSink | None = None,
    ) -> None:
        if timeout_ms < 1:
            raise ValueError("timeout_ms must be positive")
        self._connection = connection
        self.policy = policy
        self.timeout_ms = timeout_ms
        self.audit_sink = audit_sink
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA query_only = ON")
        self._connection.set_authorizer(self._authorize)

    @classmethod
    def open_read_only(
        cls,
        database_path: str | Path,
        policy: SqlPolicy,
        **kwargs: Any,
    ) -> "SqliteReadOnlyExecutor":
        uri = f"{Path(database_path).resolve().as_uri()}?mode=ro"
        connection = sqlite3.connect(
            uri,
            uri=True,
            timeout=kwargs.get("timeout_ms", 2_000) / 1000,
        )
        return cls(connection, policy, **kwargs)

    def _authorize(
        self,
        action: int,
        arg1: str | None,
        arg2: str | None,
        database: str | None,
        _source: str | None,
    ) -> int:
        if action not in self._ALLOWED_ACTIONS:
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ:
            if (database or "").lower() != "main":
                return sqlite3.SQLITE_DENY
            table_policy = self.policy.tables.get((arg1 or "").lower())
            if table_policy is None:
                return sqlite3.SQLITE_DENY
            column = (arg2 or "").lower()
            if column and column not in table_policy.columns:
                return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            function_name = (arg2 or arg1 or "").upper()
            if function_name not in self.policy.allowed_functions:
                return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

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
        policy_version = self.policy.version
        progress_handler_installed = False
        try:
            validated = SqlPolicyValidator(self.policy).validate(candidate_sql, identity)
            query_fingerprint = validated.query_fingerprint
            policy_version = validated.policy_version
            supplied = dict(parameters)
            reserved = self.policy.tenant_parameter
            if reserved in supplied:
                raise QueryExecutionError(
                    "tenant scope is server-controlled", "TENANT_SCOPE_OVERRIDE"
                )
            if set(supplied) != set(validated.parameter_names):
                raise QueryExecutionError(
                    "SQL parameter names do not match the query", "SQL_PARAMETER_MISMATCH"
                )
            if any(
                not isinstance(value, (str, int, float, bytes, type(None)))
                for value in supplied.values()
            ):
                raise QueryExecutionError("unsupported SQL parameter type", "SQL_PARAMETER_TYPE")
            supplied[reserved] = identity.tenant_ref

            deadline = started + self.timeout_ms / 1000
            self._connection.set_progress_handler(
                lambda: 1 if time.monotonic() >= deadline else 0,
                1_000,
            )
            progress_handler_installed = True
            cursor = self._connection.execute(validated.sql, supplied)
            column_names = tuple(item[0] for item in (cursor.description or ()))
            fetched = cursor.fetchmany(validated.max_rows + 1)
            if len(fetched) > validated.max_rows:
                raise QueryExecutionError(
                    "result exceeded the configured row limit", "QUERY_ROW_LIMIT"
                )
            rows = tuple(tuple(row) for row in fetched)
            row_count = len(rows)
            status = "success"
            error_code = ""
            return QueryResult(
                columns=column_names,
                rows=rows,
                elapsed_ms=int((time.monotonic() - started) * 1000),
            )
        except SqlPolicyError as exc:
            error_code = SqlPolicyError.code
            raise QueryExecutionError("SQL rejected by policy", error_code) from exc
        except QueryExecutionError as exc:
            error_code = exc.code
            raise
        except sqlite3.Error as exc:
            if isinstance(exc, sqlite3.OperationalError) and "interrupt" in str(exc).lower():
                error_code = "QUERY_TIMEOUT"
            else:
                error_code = "QUERY_EXECUTION_FAILED"
            raise QueryExecutionError("query execution failed", error_code) from exc
        finally:
            elapsed_ms = int((time.monotonic() - started) * 1000)
            if progress_handler_installed:
                self._connection.set_progress_handler(None, 0)
            if self.audit_sink is not None:
                self.audit_sink.emit(
                    AuditEvent(
                        subject_ref=identity.subject_ref,
                        tenant_ref=identity.tenant_ref,
                        action="sql.execute",
                        policy_version=policy_version,
                        query_fingerprint=query_fingerprint,
                        elapsed_ms=elapsed_ms,
                        row_count=row_count,
                        status=status,
                        error_code=error_code,
                    )
                )

    def close(self) -> None:
        self._connection.close()
