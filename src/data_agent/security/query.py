"""Database query result and execution errors shared by backend adapters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class QueryExecutionError(RuntimeError):
    """A database query failed a policy or execution-time safety control."""

    def __init__(self, message: str, code: str = "QUERY_EXECUTION_FAILED") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...]
    elapsed_ms: int
