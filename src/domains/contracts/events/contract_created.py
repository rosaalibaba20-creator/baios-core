from datetime import datetime


class ContractCreated:

    def __init__(self, contract_id):

        self.contract_id = contract_id

        self.occurred_at = datetime.utcnow()