"""Trusted request identity passed from an authentication boundary."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Server-verified identity; never construct this from model output or request JSON."""

    subject_ref: str
    tenant_ref: str
    scopes: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not isinstance(self.subject_ref, str) or not self.subject_ref.strip():
            raise ValueError("subject_ref is required")
        if not isinstance(self.tenant_ref, str) or not self.tenant_ref.strip():
            raise ValueError("tenant_ref is required")
        scopes = frozenset(self.scopes)
        if any(not isinstance(scope, str) or not scope.strip() for scope in scopes):
            raise ValueError("scopes must contain non-empty strings")
        object.__setattr__(self, "scopes", scopes)
