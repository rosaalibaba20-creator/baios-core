"""Explicit offline sandbox projection wiring and bounded recovery.

Never dispatch external handlers, reset Core Outbox status, or auto-start.
Disable/enable is an operator action on a quiesced worker.
"""
from os import environ
from domains.customer_club.events import ClubActivityRecorded


class SandboxProjectionRuntime:
    def __init__(self, core, store):
        if core.database_provider.backend!="postgresql" or core.database_provider.session is not store.s:
            raise ValueError("Same sandbox PostgreSQL session required")
        self.core=core
        self.store=store
        self.enabled=False
        self._subscribed=False

    def enable(self):
        self.core.unit_of_work.run(lambda:self.store.gate("owner"))
        if not self._subscribed:
            self.core.bus.subscribe(ClubActivityRecorded,self.consume)
            self._subscribed=True
        self.enabled=True

    def disable(self):
        self.enabled=False

    def consume(self,event):
        if not self.enabled or environ.get("BAIOS_IN05_SYNTHETIC_ONLY")!="1":
            return False
        return self.store.p.consume(event)

    def replay_processed(self, message_ids):
        ids=list(message_ids)
        if not self.enabled or not 1<=len(ids)<=100 or len(set(ids))!=len(ids):
            raise ValueError("Enable sandbox and supply 1–100 distinct message IDs")
        def replay():
            self.store.gate("owner")
            total=0
            for message_id in ids:
                message=self.core.outbox_repository.get_by_id(message_id)
                if (not message or not message.processed or message.dead_letter
                    or message.event_type!="ClubActivityRecorded"):
                    raise ValueError("Processed club activity required")
                event=ClubActivityRecorded.from_payload(message.payload,
                    event_id=message.message_id,occurred_at=message.created_at)
                self.store._require_fixture(event.member_id)
                total+=self.store.p.consume(event)
            return total
        return self.core.unit_of_work.run(replay)
