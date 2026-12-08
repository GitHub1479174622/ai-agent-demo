from __future__ import annotations

import unittest

from data_agent.security.identity import TenantContext
from data_agent.tools.policy import ToolDefinition, ToolPolicy, ToolPolicyError


class ToolPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = ToolPolicy(
            (
                ToolDefinition(
                    name="query_database",
                    required_scopes=frozenset({"data:read"}),
                    required_arguments=frozenset({"sql"}),
                    optional_arguments=frozenset({"parameters"}),
                    argument_types={"sql": str, "parameters": dict},
                ),
            )
        )
        self.identity = TenantContext("subject-1", "tenant-a", frozenset({"data:read"}))

    def test_authorizes_registered_tool_and_binds_context(self) -> None:
        call = self.policy.authorize(
            "query_database", {"sql": "SELECT 1", "parameters": {}}, self.identity
        )
        self.assertEqual(call.tenant_ref, "tenant-a")
        self.assertEqual(call.subject_ref, "subject-1")
        with self.assertRaises(TypeError):
            call.arguments["sql"] = "DELETE FROM customers"

    def test_rejects_unknown_tool_or_missing_scope(self) -> None:
        with self.assertRaises(ToolPolicyError):
            self.policy.authorize("arbitrary_shell", {}, self.identity)
        no_scope = TenantContext("subject-1", "tenant-a")
        with self.assertRaises(ToolPolicyError):
            self.policy.authorize("query_database", {"sql": "SELECT 1"}, no_scope)

    def test_rejects_identity_override_and_unexpected_arguments(self) -> None:
        with self.assertRaises(ToolPolicyError):
            self.policy.authorize(
                "query_database", {"sql": "SELECT 1", "tenant_ref": "tenant-b"}, self.identity
            )
        with self.assertRaises(ToolPolicyError):
            self.policy.authorize(
                "query_database", {"sql": "SELECT 1", "shell": "id"}, self.identity
            )

    def test_rejects_invalid_argument_types(self) -> None:
        with self.assertRaises(ToolPolicyError):
            self.policy.authorize("query_database", {"sql": 123}, self.identity)


    def test_nested_mutable_arguments_are_snapshotted_and_frozen(self) -> None:
        policy = ToolPolicy(
            (
                ToolDefinition(
                    name="query_report",
                    required_scopes=frozenset({"data:read"}),
                    required_arguments=frozenset({"filters"}),
                    argument_types={"filters": dict},
                ),
            )
        )
        filters = {"segments": ["retail"]}
        authorized = policy.authorize("query_report", {"filters": filters}, self.identity)
        filters["segments"].append("injected")
        frozen_filters = authorized.arguments["filters"]
        self.assertEqual(frozen_filters["segments"], ("retail",))
        with self.assertRaises(TypeError):
            frozen_filters["new_key"] = "override"


if __name__ == "__main__":
    unittest.main()
