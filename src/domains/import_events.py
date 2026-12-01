"""Experimental data import event; no customer action or campaign."""
from uuid import UUID
from shared.events.domain_event import DomainEvent

class SyntheticImportRecorded(DomainEvent):
    event_type = "SyntheticImportRecordedV1"

    def __init__(self, tenant, batch, digest, *, event_id, occurred_at=None):
        super().__init__(event_id=event_id, occurred_at=occurred_at)
        self.tenant = UUID(str(tenant))
        self.batch = UUID(str(batch))
        self.digest = digest

    def to_payload(self):
        return {"tenant":str(self.tenant),"batch":str(self.batch),"digest":self.digest}

    @classmethod
    def from_payload(cls,payload,*,event_id,occurred_at):
        return cls(payload["tenant"],payload["batch"],payload["digest"],
                   event_id=event_id,occurred_at=occurred_at)
