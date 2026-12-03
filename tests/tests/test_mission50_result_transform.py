import pytest
from shared.result import Failure, Success
from shared.result_transform import bind_success, map_success


def test_map_success():
    assert map_success(Success(2), str) == Success('2')


@pytest.mark.parametrize('operation', [map_success, bind_success])
def test_failure_short_circuit(operation):
    failure = Failure('denied')
    def forbidden(value):
        pytest.fail('Failure must not invoke callback')
    assert operation(failure, forbidden) is failure


def test_bind_success():
    assert bind_success(Success(2), lambda n: Success(n + 1)) == Success(3)


def test_bind_failure():
    assert bind_success(Success(2), lambda n: Failure('invalid')) == Failure('invalid')


def test_bind_rejects_invalid_outcome():
    with pytest.raises(TypeError):
        bind_success(Success(2), str)


@pytest.mark.parametrize('operation', [map_success, bind_success])
def test_invalid_input(operation):
    with pytest.raises(TypeError):
        operation(None, str)
