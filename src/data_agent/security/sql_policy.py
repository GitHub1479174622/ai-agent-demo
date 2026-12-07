"""Fail-closed SQL AST validation and tenant-scope rewriting."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import reduce
from operator import and_
from types import MappingProxyType
from collections.abc import Mapping

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from data_agent.security.identity import TenantContext


class SqlPolicyError(ValueError):
    """A candidate query failed deterministic policy validation."""

    code = "SQL_POLICY_REJECTED"


@dataclass(frozen=True, slots=True)
class SqlTablePolicy:
    """Allow-listed columns for one tenant-scoped physical table."""

    columns: frozenset[str]
    tenant_column: str = "tenant_id"

    def __post_init__(self) -> None:
        normalized = frozenset(column.lower() for column in self.columns)
        tenant_column = self.tenant_column.lower()
        if tenant_column not in normalized:
            raise ValueError("the DB read allowlist must include the tenant column")
        if any(not re.fullmatch(r"[a-z_][a-z0-9_]*", name) for name in normalized):
            raise ValueError("table column names must be simple SQL identifiers")
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", tenant_column):
            raise ValueError("tenant column name must be a simple SQL identifier")
        object.__setattr__(self, "columns", normalized)
        object.__setattr__(self, "tenant_column", tenant_column)


@dataclass(frozen=True, slots=True)
class SqlPolicy:
    tables: Mapping[str, SqlTablePolicy]
    max_rows: int = 500
    dialect: str = "sqlite"
    version: str = "sql-policy-v1"
    tenant_parameter: str = "__tenant_scope"
    allowed_functions: frozenset[str] = frozenset(
        {
            "ABS",
            "AVG",
            "CAST",
            "COALESCE",
            "COUNT",
            "DATE",
            "DATETIME",
            "LENGTH",
            "LOWER",
            "MAX",
            "MIN",
            "NULLIF",
            "ROUND",
            "STRFTIME",
            "SUBSTR",
            "SUM",
            "UPPER",
        }
    )

    def __post_init__(self) -> None:
        normalized = {name.lower(): policy for name, policy in self.tables.items()}
        if any(not re.fullmatch(r"[a-z_][a-z0-9_]*", name) for name in normalized):
            raise ValueError("table names must be simple SQL identifiers")
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", self.tenant_parameter):
            raise ValueError("tenant parameter name must be a simple identifier")
        object.__setattr__(self, "tables", MappingProxyType(normalized))
        functions = frozenset(name.upper() for name in self.allowed_functions)
        if any(not re.fullmatch(r"[A-Z_][A-Z0-9_]*", name) for name in functions):
            raise ValueError("function names must be simple SQL identifiers")
        object.__setattr__(self, "allowed_functions", functions)
        if not self.tables:
            raise ValueError("at least one table must be allow-listed")
        if self.max_rows < 1:
            raise ValueError("max_rows must be positive")


@dataclass(frozen=True, slots=True)
class ValidatedQuery:
    sql: str
    subject_ref: str
    tenant_ref: str
    parameter_names: frozenset[str]
    query_fingerprint: str
    policy_version: str
    max_rows: int


class SqlPolicyValidator:
    """Validate a deliberately small SQL subset and inject a trusted tenant predicate.

    This validator is a policy boundary, not a general-purpose SQL sanitizer. It
    rejects syntax outside the supported subset rather than attempting to repair it.
    """

    def __init__(self, policy: SqlPolicy) -> None:
        self.policy = policy

    def validate(self, candidate_sql: str, identity: TenantContext) -> ValidatedQuery:
        if not isinstance(candidate_sql, str) or not candidate_sql.strip():
            raise SqlPolicyError("SQL must be a non-empty string")

        try:
            statements = sqlglot.parse(candidate_sql, read=self.policy.dialect)
        except ParseError as exc:
            raise SqlPolicyError("SQL could not be parsed") from exc

        if len(statements) != 1 or statements[0] is None:
            raise SqlPolicyError("exactly one SQL statement is allowed")

        query = statements[0]
        if not isinstance(query, exp.Select):
            raise SqlPolicyError("only SELECT statements are allowed")
        if len(list(query.find_all(exp.Select))) != 1:
            raise SqlPolicyError("nested SELECT statements are not allowed")
        forbidden_nodes = (exp.Subquery, exp.Union, exp.Intersect, exp.Except)
        if any(list(query.find_all(node_type)) for node_type in forbidden_nodes):
            raise SqlPolicyError("subqueries and set operations are not allowed")
        if any(query.args.get(key) for key in ("with", "with_", "into", "locks", "qualify")):
            raise SqlPolicyError("unsupported SELECT construct")

        tables = list(query.find_all(exp.Table))
        if not tables:
            raise SqlPolicyError("queries must read at least one allow-listed table")

        alias_to_table: dict[str, str] = {}
        scoped_tables: list[tuple[str, str, SqlTablePolicy]] = []
        for table in tables:
            if table.db or table.catalog:
                raise SqlPolicyError("schema-qualified table names are not allowed")
            table_name = table.name.lower()
            table_policy = self.policy.tables.get(table_name)
            if table_policy is None:
                raise SqlPolicyError("query references a table outside the allowlist")
            alias = table.alias_or_name.lower()
            if alias in alias_to_table:
                raise SqlPolicyError("duplicate table aliases are not allowed")
            alias_to_table[alias] = table_name
            scoped_tables.append((table_name, alias, table_policy))

        for star in query.find_all(exp.Star):
            if not isinstance(star.parent, exp.Count):
                raise SqlPolicyError("wildcard column access is not allowed")

        for join in query.args.get("joins") or ():
            join_kind = (join.args.get("kind") or "").upper()
            if (
                join.args.get("side")
                or join.args.get("method")
                or join.args.get("using")
                or join_kind not in {"", "INNER", "CROSS"}
                or (join_kind != "CROSS" and join.args.get("on") is None)
            ):
                raise SqlPolicyError("only explicit inner joins and cross joins are supported")

        for column in query.find_all(exp.Column):
            if column.db or column.catalog:
                raise SqlPolicyError("schema-qualified columns are not allowed")
            if isinstance(column.this, exp.Star):
                if not isinstance(column.parent, exp.Count):
                    raise SqlPolicyError("wildcard column access is not allowed")
                continue
            column_name = column.name.lower()
            qualifier = column.table.lower()
            if qualifier:
                table_name = alias_to_table.get(qualifier)
                if table_name is None:
                    raise SqlPolicyError("column qualifier is not a known table alias")
                table_policy = self.policy.tables[table_name]
                if (
                    column_name == table_policy.tenant_column
                    or column_name not in table_policy.columns
                ):
                    raise SqlPolicyError("query references a column outside the allowlist")
            else:
                if len(scoped_tables) != 1:
                    raise SqlPolicyError("columns must be qualified when querying multiple tables")
                table_policy = scoped_tables[0][2]
                if (
                    column_name == table_policy.tenant_column
                    or column_name not in table_policy.columns
                ):
                    raise SqlPolicyError("query references a column outside the allowlist")

        for function in query.find_all(exp.Func):
            function_name = (
                function.name.upper()
                if isinstance(function, exp.Anonymous)
                else function.sql_name().upper()
            )
            if function_name not in self.policy.allowed_functions:
                raise SqlPolicyError("query uses a function outside the allowlist")

        for placeholder in query.find_all(exp.Placeholder):
            parameter_name = placeholder.name
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", parameter_name):
                raise SqlPolicyError("only named SQL parameters are allowed")
            if parameter_name.casefold() == self.policy.tenant_parameter.casefold():
                raise SqlPolicyError("tenant scope parameter is reserved")

        limit = query.args.get("limit")
        if limit is None:
            query.set(
                "limit",
                exp.Limit(expression=exp.Literal.number(self.policy.max_rows)),
            )
        else:
            limit_expression = limit.expression
            if not isinstance(limit_expression, exp.Literal) or limit_expression.is_string:
                raise SqlPolicyError("LIMIT must be a positive integer literal")
            try:
                requested_limit = int(limit_expression.this)
            except (TypeError, ValueError) as exc:
                raise SqlPolicyError("LIMIT must be a positive integer literal") from exc
            if requested_limit < 1:
                raise SqlPolicyError("LIMIT must be positive")
            if requested_limit > self.policy.max_rows:
                limit.set("expression", exp.Literal.number(self.policy.max_rows))

        predicates = [
            exp.EQ(
                this=exp.column(table_policy.tenant_column, table=alias),
                expression=exp.Placeholder(this=self.policy.tenant_parameter),
            )
            for _, alias, table_policy in scoped_tables
        ]
        tenant_predicate = reduce(and_, predicates)
        existing_where = query.args.get("where")
        if existing_where is None:
            query.set("where", exp.Where(this=tenant_predicate))
        else:
            query.set("where", exp.Where(this=exp.and_(existing_where.this, tenant_predicate)))

        rewritten_sql = query.sql(dialect=self.policy.dialect, pretty=False)
        parameter_names = frozenset(
            placeholder.name
            for placeholder in query.find_all(exp.Placeholder)
            if placeholder.name.casefold() != self.policy.tenant_parameter.casefold()
        )
        fingerprint = hashlib.sha256(rewritten_sql.encode("utf-8")).hexdigest()
        return ValidatedQuery(
            sql=rewritten_sql,
            subject_ref=identity.subject_ref,
            tenant_ref=identity.tenant_ref,
            parameter_names=parameter_names,
            query_fingerprint=fingerprint,
            policy_version=self.policy.version,
            max_rows=self.policy.max_rows,
        )
