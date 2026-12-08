from __future__ import annotations

import time
import unittest
from collections.abc import Collection

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from data_agent.auth.authorization import (
    AuthenticatedContextResolver,
    AuthorizationError,
)
from data_agent.auth.tokens import (
    AuthenticationError,
    BearerTokenAuthenticator,
)
from data_agent.security.identity import TenantContext


class StaticKeyResolver:
    def __init__(self, key: object) -> None:
        self.key = key

    def resolve(self, _token: str) -> object:
        return self.key


class FakeMembershipDirectory:
    def __init__(self, memberships: dict[tuple[str, str], Collection[str]]) -> None:
        self.memberships = memberships

    def scopes_for(self, subject_ref: str, tenant_ref: str) -> Collection[str] | None:
        return self.memberships.get((subject_ref, tenant_ref))


class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.public_key = cls.private_key.public_key()
        cls.issuer = "https://identity.example.test/"
        cls.audience = "data-agent-api"

    def authenticator(self) -> BearerTokenAuthenticator:
        return BearerTokenAuthenticator(
            StaticKeyResolver(self.public_key),
            issuer=self.issuer,
            audience=self.audience,
        )

    def issue_token(self, **overrides: object) -> str:
        now = int(time.time())
        claims: dict[str, object] = {
            "iss": self.issuer,
            "aud": self.audience,
            "sub": "user-123",
            "iat": now,
            "exp": now + 300,
            "jti": "token-123",
        }
        claims.update(overrides)
        return jwt.encode(claims, self.private_key, algorithm="RS256")

    def test_verifies_signature_issuer_audience_and_time_claims(self) -> None:
        token = self.issue_token()
        principal = self.authenticator().authenticate(f"Bearer {token}")
        self.assertEqual(principal.subject_ref, "user-123")
        self.assertEqual(principal.issuer, self.issuer)
        self.assertEqual(principal.token_id, "token-123")

    def test_rejects_missing_malformed_expired_or_wrong_scheme_tokens(self) -> None:
        authenticator = self.authenticator()
        for header in (None, "", "Basic abc", "Bearer ", "Bearer a b"):
            with self.subTest(header=header), self.assertRaises(AuthenticationError):
                authenticator.authenticate(header)
        expired = self.issue_token(exp=int(time.time()) - 60)
        with self.assertRaises(AuthenticationError):
            authenticator.authenticate(f"Bearer {expired}")

    def test_rejects_untrusted_issuer_audience_and_signature(self) -> None:
        authenticator = self.authenticator()
        for claims in (
            {"iss": "https://evil.example/"},
            {"aud": "other-api"},
        ):
            token = self.issue_token(**claims)
            with self.subTest(claims=claims), self.assertRaises(AuthenticationError):
                authenticator.authenticate(f"Bearer {token}")
        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        token = jwt.encode(
            {
                "iss": self.issuer,
                "aud": self.audience,
                "sub": "user-123",
                "iat": int(time.time()),
                "exp": int(time.time()) + 300,
            },
            other_key,
            algorithm="RS256",
        )
        with self.assertRaises(AuthenticationError):
            authenticator.authenticate(f"Bearer {token}")

    def test_server_membership_directory_builds_trusted_tenant_context(self) -> None:
        directory = FakeMembershipDirectory(
            {("user-123", "tenant-a"): {"data:read", "campaign:read"}}
        )
        resolver = AuthenticatedContextResolver(self.authenticator(), directory)
        token = self.issue_token()
        context = resolver.resolve(f"Bearer {token}", "tenant-a")
        self.assertIsInstance(context, TenantContext)
        self.assertEqual(context.subject_ref, "user-123")
        self.assertEqual(context.tenant_ref, "tenant-a")
        self.assertEqual(context.scopes, frozenset({"data:read", "campaign:read"}))

    def test_unapproved_tenant_selection_is_denied(self) -> None:
        resolver = AuthenticatedContextResolver(
            self.authenticator(),
            FakeMembershipDirectory({("user-123", "tenant-a"): {"data:read"}}),
        )
        token = self.issue_token()
        with self.assertRaises(AuthorizationError):
            resolver.resolve(f"Bearer {token}", "tenant-b")


if __name__ == "__main__":
    unittest.main()
