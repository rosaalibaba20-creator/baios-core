from datetime import UTC, datetime


class ContractCreated:
    def __init__(self, contract_id, *, event_id=None, occurred_at=None):
        self.contract_id = contract_id
        self.event_id = event_id
        self.occurred_at = occurred_at if occurred_at is not None else datetime.now(UTC)
