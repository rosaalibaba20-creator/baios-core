from threading import RLock

from domains.contracts.events.contract_created import ContractCreated


class OutboxProcessor:
    def __init__(self, repository, dispatcher, dead_letter_repository=None):
        self.repository = repository
        self.dispatcher = dispatcher
        self.dead_letter_repository = dead_letter_repository
        self._lock = RLock()

    def process_pending(self):
        return sum(
            self.process_message(message.message_id)
            for message in self.repository.get_unprocessed()
        )

    def process_message(self, message_id):
        with self._lock:
            message = self.repository.get_by_id(message_id)
            if message is None or not message.can_retry():
                return False

            message.record_attempt()
            try:
                event = self._build_event(message)
                self.dispatcher.dispatch(event)
            except Exception as error:
                message.record_failure(error)
            else:
                message.mark_as_processed()

            self.repository.save(message)
            if message.is_dead_letter() and self.dead_letter_repository is not None:
                self.dead_letter_repository.save(message)

            return message.is_processed()

    def _build_event(self, message):
        if message.event_type == "ContractCreated":
            return ContractCreated(
                contract_id=message.payload["contract_id"],
                event_id=message.message_id,
                occurred_at=message.created_at,
            )

        raise ValueError(f"Unknown event type: {message.event_type}")
