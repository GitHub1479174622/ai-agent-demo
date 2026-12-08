"""Fail-closed allowlist for Agent tools and their arguments/scopes."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from types import MappingProxyType
from uuid import UUID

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
        if not re.fullmatch(r"[a-z][a-z0-9_]*", self.name):
            raise ValueError("tool names must be lowercase identifiers")
        object.__setattr__(self, "required_scopes", frozenset(self.required_scopes))
        object.__setattr__(self, "required_arguments", frozenset(self.required_arguments))
        object.__setattr__(self, "optional_arguments", frozenset(self.optional_arguments))
        all_arguments = self.required_arguments | self.optional_arguments
        if self.required_arguments & self.optional_arguments:
            raise ValueError("required and optional tool arguments must not overlap")
        if any(not isinstance(name, str) or not name for name in all_arguments):
            raise ValueError("tool argument names must be non-empty strings")
        argument_types = dict(self.argument_types or {})
        if not set(argument_types).issubset(all_arguments):
            raise ValueError("argument_types may only declare known tool arguments")
        object.__setattr__(self, "argument_types", MappingProxyType(argument_types))


@dataclass(frozen=True, slots=True)
class AuthorizedToolCall:
    name: str
    arguments: Mapping[str, object]
    subject_ref: str
    tenant_ref: str


class ToolPolicy:
    """Only explicitly registered tools can be invoked by an Agent runtime."""

    MAX_ARGUMENT_DEPTH = 16
    MAX_ARGUMENT_NODES = 1_000

    @classmethod
    def _freeze_arguments(cls, arguments: Mapping[str, object]) -> Mapping[str, object]:
        node_count = 0
        active_containers: set[int] = set()

        def freeze(value: object, depth: int) -> object:
            nonlocal node_count
            node_count += 1
            if node_count > cls.MAX_ARGUMENT_NODES or depth > cls.MAX_ARGUMENT_DEPTH:
                raise ToolPolicyError("tool arguments exceed structural limits")
            if value is None or type(value) in {str, int, float, bool, bytes}:
                return value
            if type(value) in {Decimal, date, datetime, UUID}:
                return value
            if isinstance(value, Mapping):
                identity = id(value)
                if identity in active_containers:
                    raise ToolPolicyError("cyclic tool arguments are not allowed")
                active_containers.add(identity)
                try:
                    if any(not isinstance(key, str) for key in value):
                        raise ToolPolicyError("tool argument object keys must be strings")
                    return MappingProxyType({
                        key: freeze(item, depth + 1) for key, item in value.items()
                    })
                finally:
                    active_containers.remove(identity)
            if isinstance(value, (list, tuple)):
                identity = id(value)
                if identity in active_containers:
                    raise ToolPolicyError("cyclic tool arguments are not allowed")
                active_containers.add(identity)
                try:
                    return tuple(freeze(item, depth + 1) for item in value)
                finally:
                    active_containers.remove(identity)
            if isinstance(value, (set, frozenset)):
                identity = id(value)
                if identity in active_containers:
                    raise ToolPolicyError("cyclic tool arguments are not allowed")
                active_containers.add(identity)
                try:
                    return frozenset(freeze(item, depth + 1) for item in value)
                finally:
                    active_containers.remove(identity)
            raise ToolPolicyError("tool argument contains an unsupported value type")

        frozen = freeze(dict(arguments), 0)
        assert isinstance(frozen, Mapping)
        return frozen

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
            arguments=self._freeze_arguments(arguments),
            subject_ref=identity.subject_ref,
            tenant_ref=identity.tenant_ref,
        )
