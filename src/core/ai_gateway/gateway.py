"""Governed Product AI Gateway with deterministic rule-based fallback and audit provenance."""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import perf_counter
from typing import Generic, Literal, Protocol, TypeVar
from uuid import UUID

from core.ai_gateway.policy import AIGatewayPolicy
from core.ai_gateway.sanitizer import contains_sensitive_content, sanitize_ai_context


T = TypeVar("T")
AISource = Literal["rule_based", "model_assisted"]


@dataclass(frozen=True)
class AIModelSuggestion:
    """Bounded natural-language explanation returned by an external or local model adapter."""

    summary: str
    model_id: str
    provider: str = "custom"


class AIModelProvider(Protocol):
    """Port for optional model adapters behind the AI Gateway."""

    def suggest(
        self, task: str, context: Mapping[str, object], *, timeout_seconds: float
    ) -> AIModelSuggestion:
        """Produce a bounded explanation for a sanitized A1 task context."""


@dataclass(frozen=True)
class AIRequest(Generic[T]):
    """Request routed through the Product AI Gateway."""

    task: str
    request_id: UUID
    actor_id: str | None
    context: Mapping[str, object]
    fallback: Callable[[], T]
    tenant_id: UUID | None = None
    deterministic_explanation: str | None = None


@dataclass(frozen=True)
class AIGatewayAuditEvent:
    """Sanitized provenance record for an AI Gateway invocation (never stores prompts or PII)."""

    request_id: UUID
    task: str
    actor_id: str | None
    tenant_id: UUID | None
    source: AISource
    fallback_reason: str | None
    model_id: str | None
    provider: str | None
    redacted_count: int
    latency_ms: float
    occurred_at: datetime


@dataclass(frozen=True)
class AIGatewayResult(Generic[T]):
    """Outcome of a governed AI Gateway execution."""

    value: T
    source: AISource
    fallback_reason: str | None
    model_id: str | None
    explanation: str | None
    audit_event: AIGatewayAuditEvent


class AIGateway:
    """Fail-closed gateway orchestrating policy, PII redaction, budget, fallback, and audit."""

    def __init__(
        self,
        policy: AIGatewayPolicy | None = None,
        provider: AIModelProvider | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
        audit_sink: Callable[[AIGatewayAuditEvent], None] | None = None,
        max_audit_records: int = 256,
    ) -> None:
        if max_audit_records <= 0:
            raise ValueError("max_audit_records must be positive")
        self.policy = policy if policy is not None else AIGatewayPolicy()
        self._provider = provider
        self._clock = clock if clock is not None else (lambda: datetime.now(UTC))
        self._audit_sink = audit_sink
        self._lock = Lock()
        self._call_timestamps: deque[datetime] = deque()
        self._audit_events: deque[AIGatewayAuditEvent] = deque(maxlen=max_audit_records)

    def execute(self, request: AIRequest[T]) -> AIGatewayResult[T]:
        """Authorize, compute deterministic baseline, optionally invoke model, and audit."""
        if request.task not in self.policy.allowed_tasks:
            raise PermissionError(f"AI task not permitted: {request.task}")
        if self.policy.require_actor and (not request.actor_id or not request.actor_id.strip()):
            raise PermissionError("AI request requires an authenticated actor")

        started = perf_counter()
        # Deterministic domain result is always authoritative for read-only A1 decisions.
        value = request.fallback()

        sanitized_context, redacted_count, context_too_large = self._prepare_context(request.context)
        source, fallback_reason, model_id, provider_name, explanation = self._resolve_suggestion(
            request=request,
            sanitized_context=sanitized_context,
            context_too_large=context_too_large,
        )

        latency_ms = round((perf_counter() - started) * 1000, 3)
        audit_event = AIGatewayAuditEvent(
            request_id=request.request_id,
            task=request.task,
            actor_id=request.actor_id,
            tenant_id=request.tenant_id,
            source=source,
            fallback_reason=fallback_reason,
            model_id=model_id,
            provider=provider_name,
            redacted_count=redacted_count,
            latency_ms=latency_ms,
            occurred_at=self._clock(),
        )
        self._record_audit(audit_event)
        return AIGatewayResult(
            value=value,
            source=source,
            fallback_reason=fallback_reason,
            model_id=model_id,
            explanation=explanation,
            audit_event=audit_event,
        )

    def recent_audit_events(self) -> tuple[AIGatewayAuditEvent, ...]:
        """Return a snapshot of recent sanitized AI Gateway audit events."""
        with self._lock:
            return tuple(self._audit_events)

    def _prepare_context(
        self, context: Mapping[str, object]
    ) -> tuple[dict[str, object] | None, int, bool]:
        try:
            sanitized, redacted_count = sanitize_ai_context(
                context, max_chars=self.policy.max_context_chars
            )
            return sanitized, redacted_count, False
        except ValueError:
            return None, 0, True

    def _resolve_suggestion(
        self,
        *,
        request: AIRequest[T],
        sanitized_context: dict[str, object] | None,
        context_too_large: bool,
    ) -> tuple[AISource, str | None, str | None, str | None, str | None]:
        fallback_text = request.deterministic_explanation
        if context_too_large or sanitized_context is None:
            return "rule_based", "context_too_large", None, None, fallback_text
        if not self.policy.live_model_enabled:
            return "rule_based", "live_model_disabled", None, None, fallback_text
        if self._provider is None:
            return "rule_based", "provider_unconfigured", None, None, fallback_text
        if not self._consume_budget():
            return "rule_based", "budget_exhausted", None, None, fallback_text

        try:
            suggestion = self._provider.suggest(
                request.task,
                sanitized_context,
                timeout_seconds=self.policy.timeout_seconds,
            )
        except TimeoutError:
            return "rule_based", "provider_timeout", None, None, fallback_text
        except Exception:
            return "rule_based", "provider_error", None, None, fallback_text

        invalid_reason = self._validate_suggestion(suggestion)
        if invalid_reason is not None:
            return "rule_based", invalid_reason, None, None, fallback_text

        return (
            "model_assisted",
            None,
            suggestion.model_id.strip(),
            suggestion.provider.strip(),
            suggestion.summary.strip(),
        )

    def _validate_suggestion(self, suggestion: object) -> str | None:
        if not isinstance(suggestion, AIModelSuggestion):
            return "invalid_model_output"
        summary = suggestion.summary.strip() if isinstance(suggestion.summary, str) else ""
        model_id = suggestion.model_id.strip() if isinstance(suggestion.model_id, str) else ""
        provider = suggestion.provider.strip() if isinstance(suggestion.provider, str) else ""
        if not summary or not model_id or not provider:
            return "invalid_model_output"
        if len(summary) > self.policy.max_output_chars:
            return "model_output_too_long"
        if contains_sensitive_content(summary):
            return "unsafe_model_output"
        return None

    def _consume_budget(self) -> bool:
        if self.policy.max_calls_per_window == 0:
            return False
        now = self._clock()
        cutoff = now - timedelta(seconds=self.policy.window_seconds)
        with self._lock:
            while self._call_timestamps and self._call_timestamps[0] <= cutoff:
                self._call_timestamps.popleft()
            if len(self._call_timestamps) >= self.policy.max_calls_per_window:
                return False
            self._call_timestamps.append(now)
            return True

    def _record_audit(self, event: AIGatewayAuditEvent) -> None:
        with self._lock:
            self._audit_events.append(event)
        if self._audit_sink is not None:
            self._audit_sink(event)
