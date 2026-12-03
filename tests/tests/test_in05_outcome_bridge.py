"""Real PostgreSQL/Outbox tests for the synthetic v0.3 financial bridge."""
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from dataclasses import replace
from uuid import uuid4

import pytest
from bootstrap.container import Container
from domains.customer_club.events import ClubActivityRecorded
from infrastructure.outcome_projection import OutcomeProjection
from infrastructure.outcome_experiment_bridge import OutcomeExperimentBridge, ReconciledPurchase

pytestmark = pytest.mark.postgres


@pytest.fixture
def trial(postgres_url):
    core = Container(postgres_url)
    p = OutcomeProjection(core.database_provider.session, uuid4())
    core.unit_of_work.run(p.initialize_sandbox)
    core.bus.subscribe(ClubActivityRecorded, p.consume)
    start = datetime.now(UTC) - timedelta(seconds=1)
    members = [core.customer_club.enroll(f"091200000{i:02d}", None,
               consent=True, request_id=uuid4()).member_id for i in range(5)]
    t_purchase, c_purchase = uuid4(), uuid4()
    for member, activity, kind in (
        (members[0], t_purchase, "purchase"),
        (members[1], uuid4(), "visit"),
        (members[2], c_purchase, "purchase"),
    ):
        core.customer_club.record_activity(member, activity, kind, request_id=uuid4())
    core.outbox_processor.process_pending()
    end = datetime.now(UTC) + timedelta(seconds=1)
    assignments = list(zip(members, ("T", "T", "C", "C", "C")))
    facts = [ReconciledPurchase(t_purchase, uuid4(), 1000, 600),
             ReconciledPurchase(c_purchase, uuid4(), 500, 300)]
    return core, p, assignments, facts, start, end, uuid4()


def evaluate(trial, **changes):
    core, p, assignments, facts, start, end, coverage = trial
    inputs = dict(assignments=assignments, facts=facts, cost=50,
                  start=start, end=end, coverage_ref=coverage)
    inputs.update(changes)
    return core.unit_of_work.run(lambda: OutcomeExperimentBridge(p).evaluate(**inputs))


def test_v03_exact_profit_through_real_core_outbox(trial):
    result = evaluate(trial)
    m = result["metrics"]
    assert result["status"] == "SYNTHETIC_ONLY"
    assert (m["n_t"], m["n_c"], m["active_t"], m["active_c"]) == (2,3,2,1)
    assert (m["returns_t"],m["returns_c"])==(0,0)
    assert m["commercial_approval"] is False
    assert m["incremental_gross"] == Fraction(800,3)
    assert m["incremental_net"] == Fraction(650,3)
    assert m["roi_percent"] == Fraction(1300,3)


def test_purchase_is_not_money_missing_fact(trial):
    result = evaluate(trial, facts=trial[3][:1])
    assert result["reason"] == "missing_financial_facts"
    assert result["incremental_net"] is None
    assert result["missing_count"] == 1


def test_unverified_coverage_and_cost_fail_closed(trial):
    assert evaluate(trial, coverage_ref=None)["reason"] == "coverage_unverified"
    assert evaluate(trial, cost=None)["reason"] == "cost_unverified"


def test_duplicate_source_and_activity_rejected(trial):
    a, b = trial[3]
    for facts in ([a, replace(b, source_id=a.source_id)], [a, a]):
        with pytest.raises(ValueError):
            evaluate(trial, facts=facts)


def test_foreign_fact_rejected(trial):
    a, b = trial[3]
    with pytest.raises(ValueError):
        evaluate(trial, facts=[a, replace(b, activity_id=uuid4())])


def test_cross_tenant_financial_facts_rejected(trial):
    core, _, assignments, facts, start, end, coverage = trial
    other = OutcomeProjection(core.database_provider.session, uuid4())
    with pytest.raises(ValueError):
        core.unit_of_work.run(lambda: OutcomeExperimentBridge(other).evaluate(
            assignments, facts, 50, start, end, coverage_ref=coverage))


def test_reconciled_full_refund_and_zero_cost(trial):
    a, b = trial[3]
    m = evaluate(trial, facts=[replace(a, net_sales=0, net_cogs=0), b], cost=0)["metrics"]
    assert m["incremental_net"] == Fraction(-400,3)
    assert m["roi_percent"] is None
    assert m["active_t"] == 2
    assert m["returns_t"] == 0


def test_mixed_currency_and_float_rejected(trial):
    a, b = trial[3]
    for invalid in (replace(a, currency="IRR"), replace(a, net_sales=1.5)):
        with pytest.raises(ValueError):
            evaluate(trial, facts=[invalid, b])


def test_duplicate_assignment_rejected(trial):
    with pytest.raises(ValueError):
        evaluate(trial, assignments=trial[2] + [trial[2][0]])


def test_observation_window_excludes_purchases(trial):
    start = trial[5] + timedelta(seconds=1)
    with pytest.raises(ValueError):
        evaluate(trial, start=start, end=start + timedelta(days=1))


def test_requires_active_transaction(trial):
    _, p, assignments, facts, start, end, coverage = trial
    with pytest.raises(RuntimeError):
        OutcomeExperimentBridge(p).evaluate(assignments, facts, 50,
                                           start, end, coverage_ref=coverage)


def test_prior_activity_required_for_return(trial):
    core,p,assignments,facts,start,end,coverage=trial
    member=assignments[0][0]
    event=ClubActivityRecorded(member,uuid4(),"visit",event_id=str(uuid4()),occurred_at=start-timedelta(days=1))
    core.unit_of_work.run(lambda:p.consume(event))
    m=evaluate(trial)["metrics"]
    assert m["returns_t"]==1
    assert m["returns_c"]==0
    assert m["commercial_approval"] is False
