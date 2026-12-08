"""Single execution gateway that enforces Agent tool authorization."""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Protocol

from data_agent.observability.audit import AuditEvent, AuditSink
from data_agent.security.identity import TenantContext
from data_agent.tools.policy import ToolPolicy, ToolPolicyError


class ToolExecutor(Protocol):
    def __call__(
        self,
        arguments: Mapping[str, object],
        identity: TenantContext,
    ) -> object: ...


class ToolExecutionError(RuntimeError):
    code = "TOOL_EXECUTION_FAILED"


class AgentToolGateway:
    """The only tool invocation surface that should be exposed to an Agent runtime."""

    def __init__(
        self,
        policy: ToolPolicy,
        executors: Mapping[str, ToolExecutor],
        *,
        audit_sink: AuditSink,
        policy_version: str = "tool-policy-v1",
    ) -> None:
        self._policy = policy
        self._executors = dict(executors)
        self._audit_sink = audit_sink
        self._policy_version = policy_version
        if set(self._executors) != set(policy.registered_names):
            raise ValueError("executor names must exactly match the registered tool allowlist")

    def _audit(
        self,
        identity: TenantContext,
        *,
        started: float,
        status: str,
        error_code: str = "",
    ) -> None:
        self._audit_sink.emit(
            AuditEvent(
                subject_ref=identity.subject_ref,
                tenant_ref=identity.tenant_ref,
                action="tool.invoke",
                policy_version=self._policy_version,
                elapsed_ms=int((time.monotonic() - started) * 1000),
                status=status,
                error_code=error_code,
            )
        )

    def execute(
        self,
        tool_name: str,
        arguments: Mapping[str, object],
        identity: TenantContext,
    ) -> object:
        started = time.monotonic()
        authorized = None
        intent_recorded = False
        status = "denied"
        error_code = ToolPolicyError.code
        try:
            authorized = self._policy.authorize(tool_name, arguments, identity)
            try:
                # Audit intent is durable before a registered tool is allowed to run.
                self._audit_sink.emit(
                    AuditEvent(
                        subject_ref=identity.subject_ref,
                        tenant_ref=identity.tenant_ref,
                        action="tool.invoke",
                        policy_version=self._policy_version,
                        status="started",
                    )
                )
            except Exception as exc:
                status = "error"
                error_code = "TOOL_AUDIT_UNAVAILABLE"
                raise ToolExecutionError("tool audit is unavailable") from exc
            intent_recorded = True
            try:
                result = self._executors[authorized.name](authorized.arguments, identity)
            except Exception as exc:
                status = "error"
                error_code = ToolExecutionError.code
                raise ToolExecutionError("tool execution failed") from exc
            status = "success"
            error_code = ""
            return result
        finally:
            # A failed intent write must not trigger a second audit attempt after no tool ran.
            if authorized is None or intent_recorded:
                self._audit(
                    identity,
                    started=started,
                    status=status,
                    error_code=error_code,
                )
