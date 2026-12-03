"""Pure transformations of existing shared Result contracts."""
from typing import Callable, TypeVar
from shared.result import Failure, Result, Success

T = TypeVar('T')
U = TypeVar('U')
E = TypeVar('E')


def map_success(result: Result[T, E], transform: Callable[[T], U]) -> Result[U, E]:
    if isinstance(result, Failure):
        return result
    if isinstance(result, Success):
        return Success(transform(result.value))
    raise TypeError('Expected Success or Failure')


def bind_success(result: Result[T, E], transform: Callable[[T], Result[U, E]]) -> Result[U, E]:
    if isinstance(result, Failure):
        return result
    if not isinstance(result, Success):
        raise TypeError('Expected Success or Failure')
    outcome = transform(result.value)
    if not isinstance(outcome, (Success, Failure)):
        raise TypeError('Expected Success or Failure from transform')
    return outcome
