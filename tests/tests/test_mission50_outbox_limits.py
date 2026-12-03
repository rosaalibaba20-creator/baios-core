from unittest.mock import Mock
import pytest
from infrastructure.outbox.outbox_processor import OutboxProcessor


@pytest.mark.parametrize('limit', [True, False, 0, -1, 1.5, '2'])
@pytest.mark.parametrize('transactional', [False, True])
def test_invalid_limit_fails_before_repository_access(limit, transactional):
    repository, dispatcher = Mock(), Mock()
    processor = OutboxProcessor(repository, dispatcher, unit_of_work=Mock() if transactional else None)
    with pytest.raises(ValueError, match='batch size'):
        processor.process_batch(limit=limit)
    assert repository.mock_calls == []
    assert dispatcher.mock_calls == []
