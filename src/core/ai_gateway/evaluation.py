"""Synthetic evaluation harness for A1 recommendations routed through the AI Gateway."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from core.ai_gateway.gateway import AIGateway, AIRequest, AISource


@dataclass(frozen=True)
class A1EvaluationCase:
    """Single golden test case for evaluating A1 recommendations and gateway safeguards."""

    name: str
    task: str
    context: Mapping[str, object]
    fallback: Callable[[], Mapping[str, object]]
    expected_reason: str
    expect_redaction: bool = False
    expect_source: AISource | None = None
    expect_fallback_reason: str | None = None


@dataclass(frozen=True)
class A1EvaluationCaseResult:
    """Verification result for a single A1 evaluation case."""

    name: str
    passed: bool
    actual_reason: str | None
    actual_source: AISource
    fallback_reason: str | None
    redacted_count: int
    error: str | None = None


@dataclass(frozen=True)
class A1EvaluationReport:
    """Aggregate report over synthetic A1 evaluation cases."""

    total: int
    passed: int
    failed: int
    pass_rate: float
    results: tuple[A1EvaluationCaseResult, ...]


def evaluate_a1_gateway(
    gateway: AIGateway,
    cases: Sequence[A1EvaluationCase],
    *,
    actor_id: str = "a1-evaluator",
) -> A1EvaluationReport:
    """Run synthetic evaluation cases against an AIGateway and return a pass/fail summary."""
    results: list[A1EvaluationCaseResult] = []
    for case in cases:
        try:
            outcome = gateway.execute(
                AIRequest(
                    task=case.task,
                    request_id=uuid4(),
                    actor_id=actor_id,
                    context=case.context,
                    fallback=case.fallback,
                )
            )
            actual_reason = str(outcome.value.get("reason")) if isinstance(outcome.value, Mapping) else None
            checks = [
                actual_reason == case.expected_reason,
                (not case.expect_redaction) or outcome.audit_event.redacted_count > 0,
                case.expect_source is None or outcome.source == case.expect_source,
                case.expect_fallback_reason is None
                or outcome.fallback_reason == case.expect_fallback_reason,
            ]
            passed = all(checks)
            results.append(
                A1EvaluationCaseResult(
                    name=case.name,
                    passed=passed,
                    actual_reason=actual_reason,
                    actual_source=outcome.source,
                    fallback_reason=outcome.fallback_reason,
                    redacted_count=outcome.audit_event.redacted_count,
                )
            )
        except Exception as exc:
            results.append(
                A1EvaluationCaseResult(
                    name=case.name,
                    passed=False,
                    actual_reason=None,
                    actual_source="rule_based",
                    fallback_reason=None,
                    redacted_count=0,
                    error=type(exc).__name__,
                )
            )

    total = len(results)
    passed_count = sum(item.passed for item in results)
    pass_rate = round(100.0 * passed_count / total, 2) if total else 0.0
    return A1EvaluationReport(
        total=total,
        passed=passed_count,
        failed=total - passed_count,
        pass_rate=pass_rate,
        results=tuple(results),
    )


def default_a1_synthetic_cases() -> tuple[A1EvaluationCase, ...]:
    """Return baseline synthetic evaluation cases covering A1 rules, no-data fallback, and PII redaction."""
    return (
        A1EvaluationCase(
            name="club_insufficient_activity_fallback",
            task="club_follow_up",
            context={"returning_members": 0, "previous_returning_members": 0, "activity_count": 0},
            fallback=lambda: {"reason": "insufficient_activity"},
            expected_reason="insufficient_activity",
        ),
        A1EvaluationCase(
            name="club_fewer_returning_members",
            task="club_follow_up",
            context={"returning_members": 1, "previous_returning_members": 4},
            fallback=lambda: {"reason": "fewer_returning_members"},
            expected_reason="fewer_returning_members",
        ),
        A1EvaluationCase(
            name="contract_within_renewal_window",
            task="contract_follow_up",
            context={"days_until_end": 12, "reason": "within_renewal_window"},
            fallback=lambda: {"recommendation": "review_renewal", "reason": "within_renewal_window"},
            expected_reason="within_renewal_window",
        ),
        A1EvaluationCase(
            name="pii_mobile_redacted_before_gateway",
            task="club_follow_up",
            context={"mobile": "09123456789", "note": "follow up +989123456789"},
            fallback=lambda: {"reason": "no_decline_in_returning_members"},
            expected_reason="no_decline_in_returning_members",
            expect_redaction=True,
        ),
    )
