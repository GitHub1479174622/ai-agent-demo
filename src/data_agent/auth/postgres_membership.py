"""PostgreSQL-backed tenant membership and scope lookup."""

from __future__ import annotations

import re
from collections.abc import Collection

from psycopg_pool import ConnectionPool


class PostgresTenantMembershipDirectory:
    """Read memberships through a dedicated, narrowly granted database role."""

    _ROLE_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*$")

    def __init__(
        self,
        conninfo: str,
        *,
        reader_role: str = "data_agent_authz_reader",
        min_pool_size: int = 1,
        max_pool_size: int = 4,
        pool_timeout_seconds: float = 2.0,
    ) -> None:
        if not self._ROLE_PATTERN.fullmatch(reader_role):
            raise ValueError("reader_role must be a simple lowercase SQL identifier")
        if (
            min_pool_size < 0
            or max_pool_size < max(1, min_pool_size)
            or pool_timeout_seconds <= 0
        ):
            raise ValueError("invalid connection pool configuration")
        self._reader_role = reader_role
        self._pool = ConnectionPool(
            conninfo,
            min_size=min_pool_size,
            max_size=max_pool_size,
            timeout=pool_timeout_seconds,
            open=True,
        )

    def scopes_for(self, subject_ref: str, tenant_ref: str) -> Collection[str] | None:
        if not subject_ref or not tenant_ref:
            return None
        try:
            with self._pool.connection() as connection:
                with connection.transaction():
                    connection.execute("SET TRANSACTION READ ONLY")
                    connection.execute(
                        "SELECT set_config('role', %(role)s, true)",
                        {"role": self._reader_role},
                    )
                    connection.execute(
                        "SELECT set_config('app.subject_ref', %(subject)s, true)",
                        {"subject": subject_ref},
                    )
                    cursor = connection.execute(
                        """
                        SELECT scope
                        FROM authz.tenant_memberships
                        WHERE subject_ref = %(subject)s
                          AND tenant_ref = %(tenant)s
                          AND is_active = TRUE
                          AND (valid_until IS NULL OR valid_until > now())
                        ORDER BY scope
                        """,
                        {"subject": subject_ref, "tenant": tenant_ref},
                    )
                    scopes = frozenset(row[0] for row in cursor.fetchall())
        except Exception as exc:
            # Authorization infrastructure failures must never become anonymous access.
            raise RuntimeError("tenant membership lookup failed") from exc
        return scopes or None

    def close(self) -> None:
        self._pool.close()
