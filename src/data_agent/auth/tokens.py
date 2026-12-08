"""Strict JWT verification against a trusted OIDC/JWKS issuer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import jwt
from jwt import PyJWKClient


class AuthenticationError(PermissionError):
    """A bearer token is missing, invalid, expired, or not trusted."""

    code = "AUTHENTICATION_FAILED"


class SigningKeyResolver(Protocol):
    def resolve(self, token: str) -> str | bytes: ...


class PyJwksSigningKeyResolver:
    """Resolve a JWT signing key from a pinned HTTPS JWKS endpoint."""

    def __init__(
        self,
        jwks_url: str,
        *,
        cache_keys: bool = True,
        cache_lifespan_seconds: int = 300,
        timeout_seconds: float = 3.0,
    ) -> None:
        if not jwks_url.startswith("https://"):
            raise ValueError("JWKS endpoint must use HTTPS")
        if cache_lifespan_seconds < 1 or timeout_seconds <= 0:
            raise ValueError("JWKS cache lifespan and timeout must be positive")
        self._client = PyJWKClient(
            jwks_url,
            cache_keys=cache_keys,
            lifespan=cache_lifespan_seconds,
            timeout=timeout_seconds,
        )

    def resolve(self, token: str) -> str | bytes:
        return self._client.get_signing_key_from_jwt(token).key


@dataclass(frozen=True, slots=True)
class VerifiedPrincipal:
    """Claims emitted only after signature, issuer, audience and time validation."""

    subject_ref: str
    issuer: str
    token_id: str | None = None


class BearerTokenAuthenticator:
    """Verify RS256 bearer tokens; never accept unsigned or algorithm-selected JWTs."""

    REQUIRED_CLAIMS = ("exp", "iat", "sub", "iss", "aud")

    def __init__(
        self,
        key_resolver: SigningKeyResolver,
        *,
        issuer: str,
        audience: str,
        leeway_seconds: int = 30,
    ) -> None:
        if not issuer.strip() or not audience.strip():
            raise ValueError("issuer and audience are required")
        if leeway_seconds < 0 or leeway_seconds > 120:
            raise ValueError("leeway_seconds must be between 0 and 120")
        self._key_resolver = key_resolver
        self.issuer = issuer
        self.audience = audience
        self.leeway_seconds = leeway_seconds

    def authenticate(self, authorization_header: str | None) -> VerifiedPrincipal:
        if not isinstance(authorization_header, str):
            raise AuthenticationError("a bearer token is required")
        scheme, separator, token = authorization_header.partition(" ")
        if not separator or scheme.casefold() != "bearer" or not token.strip():
            raise AuthenticationError("a bearer token is required")
        token = token.strip()
        if any(character.isspace() for character in token):
            raise AuthenticationError("bearer token format is invalid")

        try:
            signing_key = self._key_resolver.resolve(token)
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
                leeway=self.leeway_seconds,
                options={"require": list(self.REQUIRED_CLAIMS)},
            )
        except Exception as exc:
            # Do not expose signature, key lookup, issuer, or claim details to callers.
            raise AuthenticationError("bearer token could not be verified") from exc

        subject = claims.get("sub")
        issuer = claims.get("iss")
        token_id = claims.get("jti")
        if not isinstance(subject, str) or not subject.strip():
            raise AuthenticationError("verified token has no valid subject")
        if not isinstance(issuer, str) or issuer != self.issuer:
            raise AuthenticationError("verified token has an invalid issuer")
        if token_id is not None and not isinstance(token_id, str):
            raise AuthenticationError("verified token has an invalid token id")
        return VerifiedPrincipal(
            subject_ref=subject,
            issuer=issuer,
            token_id=token_id,
        )
