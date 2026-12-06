"""Product AI Gateway package for governed A1 suggestions and deterministic fallback."""

from core.ai_gateway.evaluation import (
    A1EvaluationCase,
    A1EvaluationCaseResult,
    A1EvaluationReport,
    default_a1_synthetic_cases,
    evaluate_a1_gateway,
)
from core.ai_gateway.gateway import (
    AIGateway,
    AIGatewayAuditEvent,
    AIGatewayMetrics,
    AIGatewayResult,
    AIModelProvider,
    AIModelSuggestion,
    AIRequest,
    AISource,
    CircuitState,
)
from core.ai_gateway.policy import AIGatewayPolicy, DEFAULT_ALLOWED_TASKS
from core.ai_gateway.sanitizer import contains_sensitive_content, sanitize_ai_context

__all__ = [
    "A1EvaluationCase",
    "A1EvaluationCaseResult",
    "A1EvaluationReport",
    "AIGateway",
    "AIGatewayAuditEvent",
    "AIGatewayMetrics",
    "AIGatewayPolicy",
    "AIGatewayResult",
    "AIModelProvider",
    "AIModelSuggestion",
    "AIRequest",
    "AISource",
    "CircuitState",
    "DEFAULT_ALLOWED_TASKS",
    "contains_sensitive_content",
    "default_a1_synthetic_cases",
    "evaluate_a1_gateway",
    "sanitize_ai_context",
]
