"""Opt-in, synthetic-only handoff from a delivered IN-08 batch to governed IN-05."""

from hashlib import sha256
import json
from uuid import NAMESPACE_URL, UUID, uuid5

from infrastructure import outcome_store
from infrastructure.in08_outcome_contract import export_batch
from infrastructure.outcome_experiment_bridge import ReconciledPurchase


def initialize_handoff(ledger):
    ledger.active()
    with ledger.session.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS in08_outcome_handoff (
                tenant uuid NOT NULL,
                batch uuid NOT NULL,
                experiment uuid NOT NULL,
                fingerprint text NOT NULL,
                PRIMARY KEY (tenant, batch),
                FOREIGN KEY (tenant, batch) REFERENCES in08_synthetic_batch (tenant, batch),
                FOREIGN KEY (tenant, experiment) REFERENCES in05_experiment (tenant, id)
            )
        """)


def _uuid(value):
    parsed = UUID(str(value))
    if not parsed.int:
        raise ValueError("Nonzero synthetic identifier required")
    return parsed


def integrate_synthetic_batch(gateway, token, ledger, batch, experiment, identity_map):
    """Use a trusted offline fixture map; never create consent, coverage or approval.

    The application records a synthetic purchase now, not at an imported POS
    timestamp. Only date-level imported rows inside the experiment are supported.
    """
    if gateway.core is not ledger.core or gateway.tenant != ledger.tenant:
        raise PermissionError("Ledger and outcome scope must match")
    core = gateway.core
    store = gateway.resolve(token)
    if store.s is not ledger.session:
        raise PermissionError("Ledger and outcome session must match")
    batch, experiment = _uuid(batch), _uuid(experiment)
    binding = {sale: (_uuid(member), _uuid(activity)) for sale, (member, activity) in identity_map.items()}

    def run():
        store.gate("owner")
        with store.s.cursor() as cursor:
            cursor.execute("""
                SELECT starts, ends, locked FROM in05_experiment
                WHERE tenant = %s AND id = %s FOR SHARE
            """, (store.tenant, experiment))
            window = cursor.fetchone()
        if not window or not window["locked"]:
            raise PermissionError("Locked experiment required")
        now = outcome_store.datetime.now(outcome_store.UTC)
        if not window["starts"] <= now < window["ends"]:
            raise ValueError("Outside observation window")

        exported = export_batch(
            ledger, batch, start=window["starts"], end=window["ends"],
            identity_map=binding, fact_factory=ReconciledPurchase,
        )
        members = sorted({member for member, _ in binding.values()})
        with store.s.cursor() as cursor:
            cursor.execute("""
                SELECT a.member, c.allowed FROM in05_assignment a
                JOIN in05_consent c USING (tenant, member)
                WHERE a.tenant = %s AND a.experiment = %s AND a.member = ANY(%s::uuid[])
                ORDER BY a.member FOR UPDATE OF c
            """, (store.tenant, experiment, members))
            eligible = cursor.fetchall()
        if (len(eligible) != len(members) or any(not row["allowed"] for row in eligible)
                or not all(store._has_scoped_consent(member) for member in members)):
            raise PermissionError("Registered, assigned synthetic members with scoped consent required")

        fingerprint = sha256(json.dumps(
            [exported["batch_digest"], str(experiment),
             sorted((sale, str(member), str(activity)) for sale, (member, activity) in binding.items())],
            separators=(",", ":"), ensure_ascii=True,
        ).encode()).hexdigest()
        with store.s.cursor() as cursor:
            cursor.execute("""
                INSERT INTO in08_outcome_handoff (tenant, batch, experiment, fingerprint)
                VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING
            """, (store.tenant, batch, experiment, fingerprint))
            cursor.execute("""
                SELECT fingerprint FROM in08_outcome_handoff
                WHERE tenant = %s AND batch = %s FOR UPDATE
            """, (store.tenant, batch))
            if cursor.fetchone()["fingerprint"] != fingerprint:
                raise ValueError("Conflicting batch handoff")

        by_activity = {activity: member for member, activity in binding.values()}
        inserted = 0
        for fact in exported["facts"]:
            request = uuid5(NAMESPACE_URL, f"baios:in08-handoff:{store.tenant}:{batch}:{fact.activity_id}")
            inserted += store.record_financial_purchase(
                core, by_activity[fact.activity_id], fact.activity_id, fact.source_id,
                fact.net_sales, fact.net_cogs, request,
            )
            if not store.verify_financial_trace(core, fact.activity_id):
                raise ValueError("Unverifiable purchase trace")
            trace = core.outbox_repository.trace_request(request)
            if len(trace) != 1:
                raise ValueError("Unexpected handoff request trace")
            with store.s.cursor() as cursor:
                cursor.execute("""
                    SELECT occurred_at FROM in05_activity
                    WHERE tenant_id = %s AND activity_id = %s AND event_id = %s
                """, (store.tenant, fact.activity_id, trace[0]["message_id"]))
                event = cursor.fetchone()
            if not event or not window["starts"] <= event["occurred_at"] < window["ends"]:
                raise ValueError("Purchase outside the verified observation window")
        return {
            "inserted": inserted,
            "replayed": len(exported["facts"]) - inserted,
            "batch_digest": exported["batch_digest"],
            "coverage_ref": None,
            "commercial_approval": False,
        }

    return core.unit_of_work.run(run)
