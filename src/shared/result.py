"""Typed outcomes for application operations with expected failures."""

from dataclasses import dataclass
from typing import Generic, TypeAlias, TypeVar


Value = TypeVar("Value")
Problem = TypeVar("Problem")


@dataclass(frozen=True)
class Success(Generic[Value]):
    value: Value


@dataclass(frozen=True)
class Failure(Generic[Problem]):
    error: Problem


Result: TypeAlias = Success[Value] | Failure[Problem]
