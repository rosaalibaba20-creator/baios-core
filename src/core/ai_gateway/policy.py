"""Fail-closed policy configuration for the BAIOS Product AI Gateway."""

from dataclasses import dataclass


DEFAULT_ALLOWED_TASKS = frozenset({"club_follow_up", "contract_follow_up"})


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

    def __post_init__(self) -> None:
        if not isinstance(self.live_model_enabled, bool):
            raise ValueError("live_model_enabled must be a bool")
        if not isinstance(self.require_actor, bool):
            raise ValueError("require_actor must be a bool")
        if not isinstance(self.allowed_tasks, frozenset) or any(
            not isinstance(task, str) or not task.strip() for task in self.allowed_tasks
        ):
            raise ValueError("allowed_tasks must be a frozenset of non-empty task names")
        if self.max_calls_per_window < 0:
            raise ValueError("max_calls_per_window must be non-negative")
        if self.window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        if self.max_context_chars <= 0:
            raise ValueError("max_context_chars must be positive")
        if self.max_output_chars <= 0:
            raise ValueError("max_output_chars must be positive")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
