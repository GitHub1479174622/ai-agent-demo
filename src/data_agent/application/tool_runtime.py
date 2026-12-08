"""Authenticated application facade for all Agent tool invocations."""

from __future__ import annotations

from collections.abc import Mapping

from data_agent.auth.authorization import AuthenticatedContextResolver
from data_agent.tools.gateway import AgentToolGateway


class AuthenticatedAgentToolRuntime:
    """Compose authentication, tenant authorization and the sole tool gateway.

    HTTP/API adapters should call this facade rather than independently creating
    TenantContext objects or calling tool executors.
    """

    def __init__(
        self,
        context_resolver: AuthenticatedContextResolver,
        tool_gateway: AgentToolGateway,
    ) -> None:
        self._context_resolver = context_resolver
        self._tool_gateway = tool_gateway

    def invoke(
        self,
        authorization_header: str | None,
        requested_tenant_ref: str,
        tool_name: str,
        arguments: Mapping[str, object],
    ) -> object:
        identity = self._context_resolver.resolve(
            authorization_header,
            requested_tenant_ref,
        )
        return self._tool_gateway.execute(tool_name, arguments, identity)
