from datetime import date

from shared.entities.base_entity import BaseEntity
from shared.value_objects.date_range import DateRange


class ContractValidationError(ValueError):
    """Invalid details for a new contract."""


class Contract(BaseEntity):
    id: str

    def __init__(self, title, start_date, end_date, customer):
        if not isinstance(title, str) or not title.strip():
            raise ContractValidationError("Contract title must contain non-whitespace text.")
        if not isinstance(customer, str) or not customer.strip():
            raise ContractValidationError("Contract customer must contain non-whitespace text.")

        start = _parse_date(start_date, "start_date")
        end = _parse_date(end_date, "end_date")
        try:
            DateRange(start, end)
        except ValueError as error:
            raise ContractValidationError(str(error)) from error

        super().__init__()
        self._set_details(title, start_date, end_date, customer)

    @classmethod
    def from_storage(
        cls, *, contract_id, title, start_date, end_date, customer, created_at, updated_at
    ):
        """Rehydrate the stored record, including records created under older rules."""
        contract = cls.__new__(cls)
        contract._set_details(title, start_date, end_date, customer)
        contract.id = contract_id
        contract.created_at = created_at
        contract.updated_at = updated_at
        return contract

    def _set_details(self, title, start_date, end_date, customer):
        self.title = title
        self.start_date = start_date
        self.end_date = end_date
        self.customer = customer


def _parse_date(value, field) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            pass
        else:
            if parsed.isoformat() == value:
                return parsed

    raise ContractValidationError(f"{field} must be a valid date in YYYY-MM-DD format.")
