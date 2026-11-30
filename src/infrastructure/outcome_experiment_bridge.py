"""Opt-in sandbox bridge from Core PostgreSQL activity projection to IN-05 v0.3.

No HTTP endpoint, authentication, production migration or external POS connector.
Assignments and reconciled purchase facts must come from a trusted synthetic
test harness. A coverage reference is a supplied assertion, not verification.
"""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from domains.outcome_calculation import calculate, require


@dataclass(frozen=True)
class ReconciledPurchase:
    activity_id: UUID
    source_id: UUID
    net_sales: int
    net_cogs: int
    currency: str = "TOMAN"


class OutcomeExperimentBridge:
    def __init__(self, projection):
        self.projection = projection

    @staticmethod
    def _inconclusive(reason, **details):
        return {"status": "INCONCLUSIVE", "reason": reason,
                "incremental_net": None, "metrics": None, **details}

    def evaluate(self, assignments, facts, cost, start, end, *, coverage_ref):
        session = self.projection.session
        if not session.is_active():
            raise RuntimeError("Use an active Core PostgreSQL transaction")
        require(all(isinstance(x, datetime) and x.tzinfo is not None
                    and x.utcoffset() is not None for x in (start, end))
                and start < end, "invalid observation window")
        cohorts = {}
        for member_id, group in assignments:
            member = UUID(str(member_id))
            require(member not in cohorts and group in ("T", "C"), "invalid assignment")
            cohorts[member] = group
        require(all(sum(g == arm for g in cohorts.values()) >= 2
                    for arm in ("T", "C")), "insufficient sample")
        if coverage_ref is None:
            return self._inconclusive("coverage_unverified")
        coverage = UUID(str(coverage_ref))
        if cost is None:
            return self._inconclusive("cost_unverified")
        require(type(cost) is int and cost >= 0, "invalid cost")
        by_activity, source_ids = {}, set()
        for fact in facts:
            require(isinstance(fact, ReconciledPurchase), "invalid financial fact")
            activity, source = UUID(str(fact.activity_id)), UUID(str(fact.source_id))
            require(activity not in by_activity and source not in source_ids,
                    "duplicate financial fact")
            require(fact.currency == "TOMAN" and all(type(x) is int and 0 <= x <= 2**63-1
                    for x in (fact.net_sales, fact.net_cogs)), "invalid financial fact")
            by_activity[activity] = fact
            source_ids.add(source)
        with session.cursor() as cur:
            cur.execute("""
                SELECT activity_id,member_id,kind FROM in05_activity
                WHERE tenant_id=%s AND member_id=ANY(%s::uuid[])
                  AND occurred_at >= %s AND occurred_at < %s
            """, (self.projection.tenant_id, list(cohorts), start, end))
            observed = cur.fetchall()
            cur.execute("""SELECT DISTINCT member_id FROM in05_activity
                WHERE tenant_id=%s AND member_id=ANY(%s::uuid[]) AND occurred_at < %s""",
                (self.projection.tenant_id,list(cohorts),start))
            prior={r["member_id"] for r in cur.fetchall()}
        purchases = {r["activity_id"] for r in observed if r["kind"] == "purchase"}
        require(set(by_activity) <= purchases, "financial fact outside scoped purchases")
        missing = purchases - set(by_activity)
        if missing:
            return self._inconclusive("missing_financial_facts", missing_count=len(missing))
        totals = {member: [0, 0, 0] for member in cohorts}
        for row in observed:
            total = totals[row["member_id"]]
            total[0] = 1
            if row["kind"] == "purchase":
                fact = by_activity[row["activity_id"]]
                total[1] += fact.net_sales
                total[2] += fact.net_cogs
        rows = []
        for index, member in enumerate(sorted(cohorts), 1):
            returned, sales, cogs = totals[member]
            rows.append([f"SYN-{index:04d}", cohorts[member], 1, returned,
                         sales, cogs, sales-cogs])
        metrics = calculate(rows, cost)
        active={r["member_id"] for r in observed}
        metrics["active_t"]=metrics["returns_t"]
        metrics["active_c"]=metrics["returns_c"]
        metrics["returns_t"]=sum(cohorts[m]=="T" for m in active & prior)
        metrics["returns_c"]=sum(cohorts[m]=="C" for m in active & prior)
        metrics["commercial_approval"]=False
        metrics["statistical_status"]="EXPLORATORY_SYNTHETIC_ONLY"
        return {"status": "SYNTHETIC_ONLY", "coverage_ref": str(coverage),
                "source_fact_count": len(source_ids), "activity_count": len(observed),
                "incremental_net": metrics["incremental_net"], "metrics": metrics}
