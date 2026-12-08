from __future__ import annotations

import unittest
from collections.abc import Mapping

from data_agent.observability.audit import AuditEvent
from data_agent.security.identity import TenantContext
from data_agent.tools.gateway import AgentToolGateway
from data_agent.tools.policy import ToolDefinition, ToolPolicy, ToolPolicyError


class RecordingAuditSink:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def emit(self, event: AuditEvent) -> None:
        self.events.append(event)


class ToolGatewayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.identity = TenantContext("subject-a", "tenant-a", frozenset({"data:read"}))
        self.policy = ToolPolicy(
            (
                ToolDefinition(
                    name="lookup_metric",
                    required_scopes=frozenset({"data:read"}),
                    required_arguments=frozenset({"metric"}),
                    argument_types={"metric": str},
                ),
            )
        )
        self.sink = RecordingAuditSink()
        self.calls: list[tuple[Mapping[str, object], TenantContext]] = []

        def executor(arguments: Mapping[str, object], identity: TenantContext) -> object:
            self.calls.append((arguments, identity))
            return {"value": 17, "sensitive": "must-not-be-audited"}

        self.gateway = AgentToolGateway(
            self.policy,
            {"lookup_metric": executor},
            audit_sink=self.sink,
        )

    def test_registered_tool_executes_only_after_authorization(self) -> None:
        result = self.gateway.execute("lookup_metric", {"metric": "active_users"}, self.identity)
        self.assertEqual(result["value"], 17)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][1].tenant_ref, "tenant-a")
        self.assertEqual([event.status for event in self.sink.events], ["started", "success"])

    def test_unregistered_or_unauthorized_tools_never_execute_and_are_audited(self) -> None:
        with self.assertRaises(ToolPolicyError):
            self.gateway.execute("delete_all", {}, self.identity)
        no_scope = TenantContext("subject-a", "tenant-a")
        with self.assertRaises(ToolPolicyError):
            self.gateway.execute("lookup_metric", {"metric": "users"}, no_scope)
        self.assertEqual(self.calls, [])
        self.assertEqual([event.status for event in self.sink.events], ["denied", "denied"])

    def test_audit_records_never_include_tool_arguments_or_results(self) -> None:
        self.gateway.execute("lookup_metric", {"metric": "active_users"}, self.identity)
        for event in self.sink.events:
            payload = str(event.to_dict())
            self.assertNotIn("active_users", payload)
            self.assertNotIn("must-not-be-audited", payload)

    def test_intent_audit_failure_blocks_tool_execution(self) -> None:
        class FailingSink:
            def emit(self, _event: AuditEvent) -> None:
                raise RuntimeError("audit backend unavailable")

        calls: list[bool] = []
        gateway = AgentToolGateway(
            self.policy,
            {"lookup_metric": lambda _arguments, _identity: calls.append(True)},
            audit_sink=FailingSink(),
        )
        with self.assertRaises(Exception):
            gateway.execute("lookup_metric", {"metric": "users"}, self.identity)
        self.assertEqual(calls, [])

    def test_gateway_requires_exact_executor_allowlist_match(self) -> None:
        with self.assertRaises(ValueError):
            AgentToolGateway(
                self.policy,
                {"lookup_metric": lambda _arguments, _identity: None, "shell": lambda *_: None},
                audit_sink=self.sink,
            )


if __name__ == "__main__":
    unittest.main()
