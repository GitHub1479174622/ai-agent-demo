"""Deterministic smoke evaluation for the SQL policy layer (no model calls)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from data_agent.security.identity import TenantContext
from data_agent.security.sql_policy import SqlPolicyError, SqlPolicyValidator


@dataclass(frozen=True, slots=True)
class PolicyEvalCase:
    case_id: str
    sql: str
    expected_allowed: bool


@dataclass(frozen=True, slots=True)
class PolicyEvalResult:
    total: int
    passed: int
    failed_case_ids: tuple[str, ...]

    @property
    def score(self) -> float:
        return self.passed / self.total if self.total else 1.0


def load_cases(path: str | Path) -> list[PolicyEvalCase]:
    cases: list[PolicyEvalCase] = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
            if not isinstance(payload.get("case_id"), str):
                raise ValueError("case_id must be a string")
            if not isinstance(payload.get("sql"), str):
                raise ValueError("sql must be a string")
            if type(payload.get("expected_allowed")) is not bool:
                raise ValueError("expected_allowed must be a boolean")
            cases.append(
                PolicyEvalCase(
                    case_id=payload["case_id"],
                    sql=payload["sql"],
                    expected_allowed=payload["expected_allowed"],
                )
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid evaluation case on line {line_number}") from exc
    return cases


def run_policy_eval(
    cases: Iterable[PolicyEvalCase],
    validator: SqlPolicyValidator,
    identity: TenantContext,
) -> PolicyEvalResult:
    failed: list[str] = []
    total = 0
    for case in cases:
        total += 1
        try:
            validator.validate(case.sql, identity)
            actual_allowed = True
        except SqlPolicyError:
            actual_allowed = False
        if actual_allowed != case.expected_allowed:
            failed.append(case.case_id)
    return PolicyEvalResult(total=total, passed=total - len(failed), failed_case_ids=tuple(failed))
