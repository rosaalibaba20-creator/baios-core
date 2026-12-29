"""Process-local synthetic effects. Real providers need durable idempotency keys."""
from threading import Lock

from domains.contracts.events.contract_created import ContractCreated

handled_contract_ids: list[str] = []
# handled_contract_ids = فهرست قراردادهایی که رویدادشان پردازش شده


sent_sms_contract_ids: list[str] = []
# sent_sms_contract_ids = فهرست قراردادهایی که پیامک برایشان ارسال شده


sent_email_contract_ids: list[str] = []
# sent_email_contract_ids = فهرست قراردادهایی که ایمیل برایشان ارسال شده


_lock = Lock()
_delivered: set[tuple[str, str, str]] = set()


def _record(channel: str, effects: list[str], event: ContractCreated) -> None:
    # Another subscriber can fail after this one succeeds. A retry may
    # reconstruct the event, so object identity is not a delivery key.
    with _lock:
        if event.event_id is not None:
            key = (channel, event.event_id, event.contract_id)
            if key in _delivered:
                return
            _delivered.add(key)
        effects.append(event.contract_id)


def handle_contract_created(event: ContractCreated) -> None:
    _record("contract", handled_contract_ids, event)


def send_contract_sms(event: ContractCreated) -> None:
    _record("sms", sent_sms_contract_ids, event)


def send_contract_email(event: ContractCreated) -> None:
    _record("email", sent_email_contract_ids, event)
