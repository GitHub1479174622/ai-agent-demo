"""Structured audit records that deliberately exclude prompts, SQL and row data."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Protocol
from typing import Protocol


class AuditSink(Protocol):
    def emit(self, event: AuditEvent) -> None: ...


@dataclass(frozen=True, slots=True)
class AuditEvent:
    subject_ref: str
    tenant_ref: str
    action: str
    policy_version: str
    query_fingerprint: str = ""
    elapsed_ms: int = 0
    row_count: int = 0
    status: str = "success"
    error_code: str = ""
    event_id: str = ""
    occurred_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        if not payload["event_id"]:
            payload.pop("event_id")
        return payload


class AuditSink(Protocol):
    def emit(self, event: AuditEvent) -> None: ...


class JsonAuditLogger:
    """Emit one JSON object per event; never pass raw query or model content here."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self.logger = logger or logging.getLogger("data_agent.audit")

    def emit(self, event: AuditEvent) -> None:
        self.logger.info(
            json.dumps(
                event.to_dict(),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        )
