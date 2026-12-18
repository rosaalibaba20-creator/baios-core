"""Governed Product AI Gateway with deterministic fallback, circuit breaker, and audit provenance."""

import logging
from collections import Counter, deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from time import perf_counter
from typing import Generic, Literal, Protocol, TypeVar
from uuid import UUID

from core.ai_gateway.policy import AIGatewayPolicy
from core.ai_gateway.sanitizer import contains_sensitive_content, sanitize_ai_context


logger = logging.getLogger(__name__)
T = TypeVar("T")
AISource = Literal["rule_based", "model_assisted"]
CircuitState = Literal["closed", "open", "half_open"]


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


@dataclass(frozen=True)
class AIGatewayMetrics:
    """Aggregated telemetry snapshot across AI Gateway executions (no PII or prompts)."""

    live_model_enabled: bool
    total_requests: int
    model_assisted_count: int
    rule_based_count: int
    total_redactions: int
    circuit_state: CircuitState
    consecutive_failures: int
    fallback_reasons: dict[str, int]


class AIGateway:
    """Fail-closed gateway orchestrating policy, PII redaction, budget, circuit breaker, fallback, and audit."""

    def __init__(
        self,
        policy: AIGatewayPolicy | None = None,
        provider: AIModelProvider | None = None,
        *,
        clock: Callable[[], datetime] | None = None,
        audit_sink: Callable[[AIGatewayAuditEvent], None] | None = None,
        model_call_guard: Callable[[UUID | None, UUID, int, int], str | None] | None = None,
        max_audit_records: int = 256,
    ) -> None:
        if type(max_audit_records) is not int or max_audit_records <= 0:
            raise ValueError("max_audit_records must be positive")
        self.policy = policy if policy is not None else AIGatewayPolicy()
        self._provider = provider
        self._clock = clock if clock is not None else (lambda: datetime.now(UTC))
        self._audit_sink = audit_sink
        self._model_call_guard = model_call_guard
        self._lock = Lock()
        self._call_timestamps: deque[datetime] = deque()
        self._audit_events: deque[AIGatewayAuditEvent] = deque(maxlen=max_audit_records)
        self._total_requests = 0
        self._model_assisted_count = 0
        self._rule_based_count = 0
        self._total_redactions = 0
        self._fallback_reasons: Counter[str] = Counter()
        self._consecutive_failures = 0
        self._circuit_opened_at: datetime | None = None
        self._half_open_probe_in_flight = False

    def execute(self, request: AIRequest[T]) -> AIGatewayResult[T]:
        """Authorize, compute deterministic baseline, optionally invoke model, and audit."""
        if request.task not in self.policy.allowed_tasks:
            raise PermissionError(f"AI task not permitted: {request.task}")
        if self.policy.require_actor and (not request.actor_id or not request.actor_id.strip()):
            raise PermissionError("AI request requires an authenticated actor")

        started = perf_counter()
        # Deterministic domain result is always authoritative for read-only A1 decisions.
        value = request.fallback()

        sanitized_context, redacted_count, context_error = self._prepare_context(request.context)
        source, fallback_reason, model_id, provider_name, explanation = self._resolve_suggestion(
            request=request,
            sanitized_context=sanitized_context,
            context_error=context_error,
        )

        latency_ms = round((perf_counter() - started) * 1000, 3)
        with self._lock:
            occurred_at = self._clock()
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
            occurred_at=occurred_at,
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

    def metrics(self) -> AIGatewayMetrics:
        """Return aggregated non-PII gateway counters and current circuit state."""
        with self._lock:
            now = self._clock()
            circuit_state = self._current_circuit_state_locked(now)
            return AIGatewayMetrics(
                live_model_enabled=self.policy.live_model_enabled,
                total_requests=self._total_requests,
                model_assisted_count=self._model_assisted_count,
                rule_based_count=self._rule_based_count,
                total_redactions=self._total_redactions,
                circuit_state=circuit_state,
                consecutive_failures=self._consecutive_failures,
                fallback_reasons=dict(sorted(self._fallback_reasons.items())),
            )

    def _prepare_context(
        self, context: Mapping[str, object]
    ) -> tuple[dict[str, object] | None, int, str | None]:
        try:
            sanitized, redacted_count = sanitize_ai_context(
                context, max_chars=self.policy.max_context_chars
            )
            return sanitized, redacted_count, None
        except RecursionError:
            return None, 0, "invalid_context"
        except ValueError as exc:
            reason = "context_too_large" if "maximum allowed size" in str(exc) else "invalid_context"
            return None, 0, reason

    def _resolve_suggestion(
        self,
        *,
        request: AIRequest[T],
        sanitized_context: dict[str, object] | None,
        context_error: str | None,
    ) -> tuple[AISource, str | None, str | None, str | None, str | None]:
        fallback_text = request.deterministic_explanation
        if context_error is not None or sanitized_context is None:
            return "rule_based", context_error or "invalid_context", None, None, fallback_text
        if not self.policy.live_model_enabled:
            return "rule_based", "live_model_disabled", None, None, fallback_text
        if self._provider is None:
            return "rule_based", "provider_unconfigured", None, None, fallback_text

        rejection_reason = self._acquire_provider_slot(request)
        if rejection_reason is not None:
            return "rule_based", rejection_reason, None, None, fallback_text

        try:
            suggestion = self._provider.suggest(
                request.task,
                sanitized_context,
                timeout_seconds=self.policy.timeout_seconds,
            )
        except TimeoutError:
            self._record_provider_failure()
            return "rule_based", "provider_timeout", None, None, fallback_text
        except Exception:
            self._record_provider_failure()
            return "rule_based", "provider_error", None, None, fallback_text

        invalid_reason = self._validate_suggestion(suggestion)
        if invalid_reason is not None:
            self._record_provider_failure()
            return "rule_based", invalid_reason, None, None, fallback_text

        self._record_provider_success()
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
        if (
            contains_sensitive_content(summary)
            or contains_sensitive_content(model_id)
            or contains_sensitive_content(provider)
        ):
            return "unsafe_model_output"
        return None

    def _current_circuit_state_locked(self, now: datetime) -> CircuitState:
        if self._circuit_opened_at is None:
            return "closed"
        cooldown = timedelta(seconds=self.policy.circuit_cooldown_seconds)
        if now - self._circuit_opened_at < cooldown:
            return "open"
        return "half_open"

    def _acquire_provider_slot(self, request: AIRequest[T]) -> str | None:
        with self._lock:
            now = self._clock()
            state = self._current_circuit_state_locked(now)
            if state == "open":
                return "circuit_open"
            if state == "half_open" and self._half_open_probe_in_flight:
                return "circuit_open"
            if not self._consume_budget_locked(now):
                return "budget_exhausted"
            # Keep the existing process-local cap as a conservative second
            # limit. Admit the half-open probe only after the durable guard
            # has committed its slot, preventing races on the probe flag.
            if self._model_call_guard is not None:
                try:
                    reason = self._model_call_guard(
                        request.tenant_id, request.request_id,
                        self.policy.max_calls_per_window, self.policy.window_seconds,
                    )
                    if reason is not None:
                        if reason in ("budget_exhausted", "budget_tenant_required", "budget_unavailable"):
                            return reason
                        return "budget_unavailable"
                except Exception:
                    return "budget_unavailable"
            if state == "half_open":
                self._half_open_probe_in_flight = True
            return None

    def _consume_budget_locked(self, now: datetime) -> bool:
        if self.policy.max_calls_per_window == 0:
            return False
        cutoff = now - timedelta(seconds=self.policy.window_seconds)
        while self._call_timestamps and self._call_timestamps[0] <= cutoff:
            self._call_timestamps.popleft()
        if len(self._call_timestamps) >= self.policy.max_calls_per_window:
            return False
        self._call_timestamps.append(now)
        return True

    def _record_provider_failure(self) -> None:
        with self._lock:
            now = self._clock()
            self._half_open_probe_in_flight = False
            self._consecutive_failures += 1
            if self._consecutive_failures >= self.policy.circuit_failure_threshold:
                self._circuit_opened_at = now

    def _record_provider_success(self) -> None:
        with self._lock:
            self._half_open_probe_in_flight = False
            self._consecutive_failures = 0
            self._circuit_opened_at = None

    def _record_audit(self, event: AIGatewayAuditEvent) -> None:
        with self._lock:
            self._audit_events.append(event)
            self._total_requests += 1
            self._total_redactions += event.redacted_count
            if event.source == "model_assisted":
                self._model_assisted_count += 1
            else:
                self._rule_based_count += 1
                if event.fallback_reason:
                    self._fallback_reasons[event.fallback_reason] += 1
        if self._audit_sink is not None:
            try:
                self._audit_sink(event)
            except Exception:
                logger.warning("AI Gateway audit sink failed request_id=%s", event.request_id)
