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


    def reconcile(self):
        """Read-only full comparison for all registered fixtures in one snapshot.

        Includes Core activity rows, their Outbox messages, and every tenant
        projection row. A pending event is a gap until projected, not coverage.
        No identifiers or customer payloads are returned in the report.
        """
        def check():
            with self.store.s.cursor() as c:
                c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            self.store.gate("owner","reviewer")
            with self.store.s.cursor() as c:
                c.execute("""SELECT a.activity_id,a.member_id,a.kind,a.recorded_at
                    FROM baios_club_activities a JOIN in05_fixture_member f
                    ON f.member=a.member_id WHERE f.tenant=%s""",(self.store.tenant,))
                core={str(x["activity_id"]):x for x in c.fetchall()}
                c.execute("""SELECT message_id,payload,created_at,processed,dead_letter
                    FROM baios_outbox o WHERE event_type='ClubActivityRecorded'
                    AND (EXISTS (SELECT 1 FROM in05_fixture_member f
                        WHERE f.tenant=%s AND f.member::text=o.payload->>'member_id')
                        OR o.payload->>'activity_id'=ANY(%s::text[]))""",
                    (self.store.tenant,list(core)))
                events=c.fetchall()
                c.execute("""SELECT activity_id,event_id,member_id,kind,occurred_at
                    FROM in05_activity WHERE tenant_id=%s""",(self.store.tenant,))
                projection={str(x["activity_id"]):x for x in c.fetchall()}
            grouped={}
            for event in events:
                grouped.setdefault(event["payload"].get("activity_id"),[]).append(event)
            missing=set(core)-set(projection)
            extra=set(projection)-set(core)
            unmatched=set(grouped)-set(core)
            invalid=0
            pending=0
            for key, activity in core.items():
                matches=grouped.get(key,[])
                if len(matches)!=1:
                    invalid+=1
                    continue
                event=matches[0]
                expected={"activity_id":key,"member_id":str(activity["member_id"]),"kind":activity["kind"]}
                if event["payload"]!=expected or event["created_at"]!=activity["recorded_at"]:
                    invalid+=1
                    continue
                if not event["processed"] or event["dead_letter"]:
                    pending+=1
                row=projection.get(key)
                if row and (row["event_id"]!=event["message_id"] or
                    row["member_id"]!=activity["member_id"] or row["kind"]!=activity["kind"] or
                    row["occurred_at"]!=activity["recorded_at"]):
                    invalid+=1
            complete=not (missing or extra or unmatched or invalid or pending)
            return {"status":"MATCHED" if complete else "INCONCLUSIVE",
                "core":len(core),"outbox":len(events),"projection":len(projection),
                "missing":len(missing),"extra":len(extra),"unmatched_events":len(unmatched),
                "invalid":invalid,"pending_or_dead_letter":pending}
        return self.core.unit_of_work.run(check)
