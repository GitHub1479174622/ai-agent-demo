"""Resolve verified identities into server-authorized tenant contexts."""

from __future__ import annotations

from collections.abc import Collection
from typing import Protocol

from data_agent.auth.tokens import AuthenticationError, BearerTokenAuthenticator
from data_agent.security.identity import TenantContext


class AuthorizationError(PermissionError):
    """A verified principal has no access to the requested tenant or scope."""

    code = "AUTHORIZATION_DENIED"


class TenantMembershipDirectory(Protocol):
    def scopes_for(self, subject_ref: str, tenant_ref: str) -> Collection[str] | None: ...


class AuthenticatedContextResolver:
    """The only HTTP-boundary adapter that should create request TenantContext objects.

    The caller may select a tenant, but the membership directory must independently
    confirm that the verified subject belongs to that tenant and return its scopes.
    """

    def __init__(
        self,
        authenticator: BearerTokenAuthenticator,
        membership_directory: TenantMembershipDirectory,
    ) -> None:
        self._authenticator = authenticator
        self._membership_directory = membership_directory

    def resolve(
        self,
        authorization_header: str | None,
        requested_tenant_ref: str,
    ) -> TenantContext:
        if not isinstance(requested_tenant_ref, str) or not requested_tenant_ref.strip():
            raise AuthorizationError("a tenant selection is required")
        try:
            principal = self._authenticator.authenticate(authorization_header)
        except AuthenticationError:
            raise
        scopes = self._membership_directory.scopes_for(
            principal.subject_ref,
            requested_tenant_ref,
        )
        if scopes is None:
            raise AuthorizationError("principal has no membership in the requested tenant")
        if isinstance(scopes, (str, bytes)):
            raise AuthorizationError("tenant membership scopes must be a collection of scope names")
        normalized_scopes = frozenset(scopes)
        if not normalized_scopes or any(
            not isinstance(scope, str) or not scope.strip() for scope in normalized_scopes
        ):
            raise AuthorizationError("tenant membership has no valid permissions")
        return TenantContext(
            subject_ref=principal.subject_ref,
            tenant_ref=requested_tenant_ref,
            scopes=normalized_scopes,
        )
