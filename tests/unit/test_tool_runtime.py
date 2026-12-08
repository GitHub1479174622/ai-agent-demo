from __future__ import annotations

import unittest
from collections.abc import Collection, Mapping

from data_agent.application.tool_runtime import AuthenticatedAgentToolRuntime
from data_agent.auth.authorization import AuthenticatedContextResolver, AuthorizationError
from data_agent.auth.tokens import VerifiedPrincipal
from data_agent.observability.audit import AuditEvent
from data_agent.tools.gateway import AgentToolGateway
from data_agent.tools.policy import ToolDefinition, ToolPolicy


class FakeAuthenticator:
    def authenticate(self, authorization_header: str | None) -> VerifiedPrincipal:
        if authorization_header != "Bearer test-token":
            raise PermissionError("not authenticated")
        return VerifiedPrincipal("subject-a", "https://issuer.example/")


class FakeMembershipDirectory:
    def scopes_for(self, subject_ref: str, tenant_ref: str) -> Collection[str] | None:
        if (subject_ref, tenant_ref) == ("subject-a", "tenant-a"):
            return {"data:read"}
        return None


class RecordingAuditSink:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def emit(self, event: AuditEvent) -> None:
        self.events.append(event)


class AuthenticatedToolRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[tuple[Mapping[str, object], str]] = []
        self.sink = RecordingAuditSink()
        policy = ToolPolicy(
            (
                ToolDefinition(
                    name="query_summary",
                    required_scopes=frozenset({"data:read"}),
                    required_arguments=frozenset({"metric"}),
                    argument_types={"metric": str},
                ),
            )
        )

        def executor(
            arguments: Mapping[str, object],
            identity: object,
        ) -> object:
            self.calls.append((arguments, identity.tenant_ref))
            return {"metric": arguments["metric"], "tenant": identity.tenant_ref}

        gateway = AgentToolGateway(
            policy,
            {"query_summary": executor},
            audit_sink=self.sink,
        )
        resolver = AuthenticatedContextResolver(
            FakeAuthenticator(),  # type: ignore[arg-type]
            FakeMembershipDirectory(),
        )
        self.runtime = AuthenticatedAgentToolRuntime(resolver, gateway)

    def test_request_flows_from_verified_bearer_to_authorized_tool(self) -> None:
        result = self.runtime.invoke(
            "Bearer test-token",
            "tenant-a",
            "query_summary",
            {"metric": "active_users"},
        )
        self.assertEqual(result, {"metric": "active_users", "tenant": "tenant-a"})
        self.assertEqual(self.calls[0][1], "tenant-a")
        self.assertEqual([event.status for event in self.sink.events], ["started", "success"])

    def test_unapproved_tenant_is_rejected_before_tool_execution(self) -> None:
        with self.assertRaises(AuthorizationError):
            self.runtime.invoke(
                "Bearer test-token",
                "tenant-b",
                "query_summary",
                {"metric": "active_users"},
            )
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
