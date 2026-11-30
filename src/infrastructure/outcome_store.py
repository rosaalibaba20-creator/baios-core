"""Opt-in IN-05 sandbox persistence. Trusted server context only; no HTTP or sending."""
from uuid import UUID
from datetime import datetime
from infrastructure.outcome_experiment_bridge import OutcomeExperimentBridge, ReconciledPurchase


class OutcomeStore:
    def __init__(self, projection, actor, role):
        self.p = projection
        self.s = projection.session
        self.tenant = projection.tenant_id
        self.actor = UUID(str(actor))
        self.role = role

    def gate(self, *roles):
        if not self.s.is_active():
            raise RuntimeError("Active unit of work required")
        if self.role not in roles:
            raise PermissionError("Denied")

    def init(self):
        self.gate("owner")
        self.p.initialize_sandbox()
        with self.s.cursor() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS in05_experiment (
              tenant uuid NOT NULL, id uuid NOT NULL, starts timestamptz NOT NULL,
              ends timestamptz NOT NULL, protocol text NOT NULL, actor uuid NOT NULL,
              PRIMARY KEY(tenant,id), CHECK(starts<ends))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_assignment (
              tenant uuid NOT NULL, experiment uuid NOT NULL, member uuid NOT NULL,
              arm text NOT NULL CHECK(arm IN ('T','C')),
              PRIMARY KEY(tenant,experiment,member),
              FOREIGN KEY(tenant,experiment) REFERENCES in05_experiment(tenant,id))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_consent (
              tenant uuid NOT NULL, member uuid NOT NULL, allowed boolean NOT NULL,
              PRIMARY KEY(tenant,member))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_consent_audit (
              tenant uuid NOT NULL, member uuid NOT NULL, allowed boolean NOT NULL,
              actor uuid NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp())""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_purchase (
              tenant uuid NOT NULL, activity uuid NOT NULL, source uuid NOT NULL,
              sales bigint NOT NULL CHECK(sales>=0), cogs bigint NOT NULL CHECK(cogs>=0),
              PRIMARY KEY(tenant,activity), UNIQUE(tenant,source),
              FOREIGN KEY(tenant,activity) REFERENCES in05_activity(tenant_id,activity_id))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_refund (
              tenant uuid NOT NULL, activity uuid NOT NULL, id uuid NOT NULL,
              sales bigint NOT NULL CHECK(sales>=0), cogs bigint NOT NULL CHECK(cogs>=0),
              PRIMARY KEY(tenant,id),
              FOREIGN KEY(tenant,activity) REFERENCES in05_purchase(tenant,activity))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_cost (
              tenant uuid NOT NULL, experiment uuid NOT NULL, id uuid NOT NULL,
              amount bigint NOT NULL CHECK(amount>=0), PRIMARY KEY(tenant,id),
              FOREIGN KEY(tenant,experiment) REFERENCES in05_experiment(tenant,id))""")

    @staticmethod
    def money(*values):
        if not all(type(v) is int and 0 <= v <= 2**63-1 for v in values):
            raise ValueError("Invalid integer TOMAN amount")

    def create(self, exp, start, end, protocol):
        self.gate("owner")
        if not all(isinstance(x, datetime) and x.utcoffset() is not None for x in (start,end)) or start>=end or not protocol.strip():
            raise ValueError("Invalid protocol")
        with self.s.cursor() as c:
            c.execute("INSERT INTO in05_experiment VALUES (%s,%s,%s,%s,%s,%s)",
                      (self.tenant,exp,start,end,protocol,self.actor))

    def consent(self, member, allowed):
        self.gate("owner","seller")
        if type(allowed) is not bool:
            raise ValueError("Boolean consent required")
        with self.s.cursor() as c:
            c.execute("""INSERT INTO in05_consent VALUES (%s,%s,%s)
              ON CONFLICT(tenant,member) DO UPDATE SET allowed=excluded.allowed""",
              (self.tenant,member,allowed))
            c.execute("INSERT INTO in05_consent_audit(tenant,member,allowed,actor) VALUES (%s,%s,%s,%s)",
                      (self.tenant,member,allowed,self.actor))

    def assign(self, exp, member, arm):
        self.gate("owner")
        if arm not in ("T","C"):
            raise ValueError("Invalid arm")
        with self.s.cursor() as c:
            c.execute("SELECT allowed FROM in05_consent WHERE tenant=%s AND member=%s FOR UPDATE",(self.tenant,member))
            row=c.fetchone()
            if not row or not row["allowed"]:
                raise PermissionError("Consent required")
            c.execute("""INSERT INTO in05_assignment VALUES (%s,%s,%s,%s)
              ON CONFLICT DO NOTHING RETURNING arm""",(self.tenant,exp,member,arm))
            if c.fetchone():
                return True
            c.execute("SELECT arm FROM in05_assignment WHERE tenant=%s AND experiment=%s AND member=%s",(self.tenant,exp,member))
            if c.fetchone()["arm"]!=arm:
                raise ValueError("Immutable assignment")
            return False

    def may_propose(self, exp, member):
        self.gate("owner","agent")
        with self.s.cursor() as c:
            c.execute("""SELECT a.arm,c.allowed FROM in05_assignment a JOIN in05_consent c
              USING(tenant,member) WHERE a.tenant=%s AND a.experiment=%s AND a.member=%s
              FOR UPDATE OF c""",(self.tenant,exp,member))
            r=c.fetchone()
            return bool(r and r["arm"]=="T" and r["allowed"])

    def purchase(self, activity, source, sales, cogs):
        self.gate("owner","seller")
        self.money(sales,cogs)
        with self.s.cursor() as c:
            c.execute("SELECT kind FROM in05_activity WHERE tenant_id=%s AND activity_id=%s",(self.tenant,activity))
            r=c.fetchone()
            if not r or r["kind"]!="purchase":
                raise ValueError("Unknown purchase activity")
            c.execute("INSERT INTO in05_purchase VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING activity",
                      (self.tenant,activity,source,sales,cogs))
            if c.fetchone():
                return True
            c.execute("SELECT source,sales,cogs FROM in05_purchase WHERE tenant=%s AND activity=%s",(self.tenant,activity))
            r=c.fetchone()
            if not r or tuple(r[k] for k in ("source","sales","cogs"))!=(source,sales,cogs):
                raise ValueError("Conflicting purchase")
            return False

    def refund(self, activity, refund_id, sales, cogs):
        self.gate("owner","seller")
        self.money(sales,cogs)
        if sales==cogs==0:
            raise ValueError("Empty refund")
        with self.s.cursor() as c:
            c.execute("SELECT sales,cogs FROM in05_purchase WHERE tenant=%s AND activity=%s FOR UPDATE",(self.tenant,activity))
            p=c.fetchone()
            if not p:
                raise ValueError("Unknown purchase")
            c.execute("SELECT activity,sales,cogs FROM in05_refund WHERE tenant=%s AND id=%s",(self.tenant,refund_id))
            r=c.fetchone()
            if r:
                if tuple(r[k] for k in ("activity","sales","cogs"))!=(activity,sales,cogs):
                    raise ValueError("Conflicting refund")
                return False
            c.execute("SELECT coalesce(sum(sales),0) s,coalesce(sum(cogs),0) g FROM in05_refund WHERE tenant=%s AND activity=%s",(self.tenant,activity))
            r=c.fetchone()
            if r["s"]+sales>p["sales"] or r["g"]+cogs>p["cogs"]:
                raise ValueError("Refund exceeds purchase")
            c.execute("INSERT INTO in05_refund VALUES (%s,%s,%s,%s,%s)",(self.tenant,activity,refund_id,sales,cogs))
            return True

    def cost(self, exp, cost_id, amount):
        self.gate("owner")
        self.money(amount)
        with self.s.cursor() as c:
            c.execute("INSERT INTO in05_cost VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",(self.tenant,exp,cost_id,amount))
            if c.fetchone():
                return True
            c.execute("SELECT experiment,amount FROM in05_cost WHERE tenant=%s AND id=%s",(self.tenant,cost_id))
            r=c.fetchone()
            if not r or (r["experiment"],r["amount"])!=(exp,amount):
                raise ValueError("Conflicting cost")
            return False

    def evaluate(self, exp, *, coverage_ref, costs_complete=False):
        self.gate("owner","reviewer")
        # Consistent snapshot across projection, ledger, assignments and costs.
        with self.s.cursor() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            c.execute("SELECT starts,ends FROM in05_experiment WHERE tenant=%s AND id=%s",(self.tenant,exp))
            e=c.fetchone()
            if not e:
                raise LookupError("Unknown experiment")
            c.execute("SELECT member,arm FROM in05_assignment WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            assignments=[(r["member"],r["arm"]) for r in c.fetchall()]
            c.execute("""SELECT p.activity,p.source,p.sales-coalesce(sum(r.sales),0) AS sales,
              p.cogs-coalesce(sum(r.cogs),0) AS cogs FROM in05_purchase p
              JOIN in05_activity a ON a.tenant_id=p.tenant AND a.activity_id=p.activity
              JOIN in05_assignment x ON x.tenant=p.tenant AND x.member=a.member_id
              LEFT JOIN in05_refund r ON r.tenant=p.tenant AND r.activity=p.activity
              WHERE p.tenant=%s AND x.experiment=%s AND a.occurred_at>=%s AND a.occurred_at<%s
              GROUP BY p.activity,p.source,p.sales,p.cogs""",(self.tenant,exp,e["starts"],e["ends"]))
            facts=[ReconciledPurchase(r["activity"],r["source"],int(r["sales"]),int(r["cogs"])) for r in c.fetchall()]
            c.execute("SELECT coalesce(sum(amount),0) AS total FROM in05_cost WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            cost=int(c.fetchone()["total"]) if costs_complete is True else None
        return OutcomeExperimentBridge(self.p).evaluate(assignments,facts,cost,e["starts"],e["ends"],coverage_ref=coverage_ref)
