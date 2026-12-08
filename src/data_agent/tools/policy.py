"""Fail-closed allowlist for Agent tools and their arguments/scopes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from data_agent.security.identity import TenantContext


class ToolPolicyError(PermissionError):
    code = "TOOL_POLICY_REJECTED"


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    required_scopes: frozenset[str]
    required_arguments: frozenset[str] = frozenset()
    optional_arguments: frozenset[str] = frozenset()
    argument_types: Mapping[str, type] | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.replace("_", "").isalnum():
            raise ValueError("tool names must be simple identifiers")
        object.__setattr__(self, "required_scopes", frozenset(self.required_scopes))
        object.__setattr__(self, "required_arguments", frozenset(self.required_arguments))
        object.__setattr__(self, "optional_arguments", frozenset(self.optional_arguments))
        if self.required_arguments & self.optional_arguments:
            raise ValueError("required and optional tool arguments must not overlap")
        object.__setattr__(
            self, "argument_types", MappingProxyType(dict(self.argument_types or {}))
        )


@dataclass(frozen=True, slots=True)
class AuthorizedToolCall:
    name: str
    arguments: Mapping[str, object]
    subject_ref: str
    tenant_ref: str


class ToolPolicy:
    """Only explicitly registered tools can be invoked by an Agent runtime."""

    TRUSTED_CONTEXT_FIELDS = frozenset(
        {"tenant_id", "tenant_ref", "subject_id", "subject_ref", "role", "scopes"}
    )

    def __init__(self, definitions: tuple[ToolDefinition, ...]) -> None:
        self._definitions = {definition.name: definition for definition in definitions}
        if len(self._definitions) != len(definitions):
            raise ValueError("tool names must be unique")

    @property
    def registered_names(self) -> frozenset[str]:
        return frozenset(self._definitions)

    def authorize(
        self,
        tool_name: str,
        arguments: Mapping[str, object],
        identity: TenantContext,
    ) -> AuthorizedToolCall:
        definition = self._definitions.get(tool_name)
        if definition is None:
            raise ToolPolicyError("tool is not registered")
        if not definition.required_scopes.issubset(identity.scopes):
            raise ToolPolicyError("request identity lacks required tool scopes")
        arguments = dict(arguments)
        keys = frozenset(arguments)
        if keys & self.TRUSTED_CONTEXT_FIELDS:
            raise ToolPolicyError("trusted identity fields cannot be supplied by a tool call")
        if not definition.required_arguments.issubset(keys):
            raise ToolPolicyError("tool call is missing required arguments")
        if not keys.issubset(definition.required_arguments | definition.optional_arguments):
            raise ToolPolicyError("tool call contains an unknown argument")
        for key, expected_type in (definition.argument_types or {}).items():
            if key in arguments and (type(arguments[key]) is not expected_type):
                raise ToolPolicyError("tool argument has an invalid type")
        return AuthorizedToolCall(
            name=tool_name,
            arguments=MappingProxyType(dict(arguments)),
            subject_ref=identity.subject_ref,
            tenant_ref=identity.tenant_ref,
        )
