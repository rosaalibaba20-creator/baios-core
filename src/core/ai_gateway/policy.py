"""Fail-closed policy configuration for the BAIOS Product AI Gateway."""

import math
from dataclasses import dataclass


DEFAULT_ALLOWED_TASKS = frozenset({
    "club_follow_up",
    "contract_follow_up",
    "insurance_renewal_follow_up",
})


def _require_strict_int(value: object, name: str, *, minimum: int) -> None:
    if type(value) is not int or value < minimum:
        requirement = "non-negative" if minimum == 0 else "positive"
        raise ValueError(f"{name} must be a {requirement} integer")


@dataclass(frozen=True)
class AIGatewayPolicy:
    """Policy invariants governing model invocation, budgets, and fallback."""

    live_model_enabled: bool = False
    allowed_tasks: frozenset[str] = DEFAULT_ALLOWED_TASKS
    max_calls_per_window: int = 10
    window_seconds: int = 3600
    max_context_chars: int = 2000
    max_output_chars: int = 500
    timeout_seconds: float = 2.0
    require_actor: bool = True
    circuit_failure_threshold: int = 3
    circuit_cooldown_seconds: int = 60

    def __post_init__(self) -> None:
        if type(self.live_model_enabled) is not bool:
            raise ValueError("live_model_enabled must be a bool")
        if type(self.require_actor) is not bool:
            raise ValueError("require_actor must be a bool")
        if not isinstance(self.allowed_tasks, frozenset) or any(
            not isinstance(task, str) or not task.strip() for task in self.allowed_tasks
        ):
            raise ValueError("allowed_tasks must be a frozenset of non-empty task names")
        _require_strict_int(self.max_calls_per_window, "max_calls_per_window", minimum=0)
        _require_strict_int(self.window_seconds, "window_seconds", minimum=1)
        _require_strict_int(self.max_context_chars, "max_context_chars", minimum=1)
        _require_strict_int(self.max_output_chars, "max_output_chars", minimum=1)
        _require_strict_int(self.circuit_failure_threshold, "circuit_failure_threshold", minimum=1)
        _require_strict_int(self.circuit_cooldown_seconds, "circuit_cooldown_seconds", minimum=1)
        if (
            type(self.timeout_seconds) not in (int, float)
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a finite positive number")
