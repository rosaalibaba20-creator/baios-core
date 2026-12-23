"""Opt-in IN-05 sandbox persistence. Trusted server context only; no HTTP or sending."""
from uuid import UUID
from datetime import datetime, UTC
from infrastructure.outcome_experiment_bridge import OutcomeExperimentBridge, ReconciledPurchase
from infrastructure.outcome_migrations import apply_migrations, require_governed_schema


class OutcomeStore:
    def __init__(self, projection, actor, role):
        self.p = projection
        self.s = projection.session
        tenant = UUID(str(projection.tenant_id))
        actor_uuid = UUID(str(actor))
        if tenant.int == 0:
            raise ValueError("tenant_id must be a non-zero UUID")
        if actor_uuid.int == 0:
            raise ValueError("actor must be a non-zero UUID")
        self.tenant = projection.tenant_id
        self.actor = actor_uuid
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

        apply_migrations(self.s, target=1)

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
            c.execute("""INSERT INTO in05_refund(tenant,activity,id,sales,cogs,recorded_at)
                VALUES (%s,%s,%s,%s,%s,clock_timestamp())""",(self.tenant,activity,refund_id,sales,cogs))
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

    def evaluate(self, exp, *, coverage_ref, costs_complete=False, _snapshot_started=False):
        self.gate("owner","reviewer")
        # Consistent snapshot across projection, ledger, assignments and costs.
        with self.s.cursor() as c:
            if not _snapshot_started:
                c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            c.execute("SELECT starts,ends FROM in05_experiment WHERE tenant=%s AND id=%s",(self.tenant,exp))
            e=c.fetchone()
            if not e:
                raise LookupError("Unknown experiment")
            c.execute("SELECT member,arm FROM in05_assignment WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            assignments=[(r["member"],r["arm"]) for r in c.fetchall()]
            c.execute("""SELECT 1 FROM in05_refund r JOIN in05_activity a
                ON a.tenant_id=r.tenant AND a.activity_id=r.activity
                JOIN in05_assignment x ON x.tenant=r.tenant AND x.member=a.member_id
                WHERE r.tenant=%s AND x.experiment=%s AND a.occurred_at>=%s AND a.occurred_at<%s
                  AND r.recorded_at IS NULL LIMIT 1""",(self.tenant,exp,e["starts"],e["ends"]))
            if c.fetchone():
                return {"status":"INCONCLUSIVE","reason":"legacy_refund_timestamp_unknown","incremental_net":None}
            c.execute("""SELECT p.activity,p.source,p.sales-coalesce(sum(r.sales),0) AS sales,
              p.cogs-coalesce(sum(r.cogs),0) AS cogs FROM in05_purchase p
              JOIN in05_activity a ON a.tenant_id=p.tenant AND a.activity_id=p.activity
              JOIN in05_assignment x ON x.tenant=p.tenant AND x.member=a.member_id
              LEFT JOIN in05_refund r ON r.tenant=p.tenant AND r.activity=p.activity
                AND r.recorded_at < %s
              WHERE p.tenant=%s AND x.experiment=%s AND a.occurred_at>=%s AND a.occurred_at<%s
              GROUP BY p.activity,p.source,p.sales,p.cogs""",(e["ends"],self.tenant,exp,e["starts"],e["ends"]))
            facts=[ReconciledPurchase(r["activity"],r["source"],int(r["sales"]),int(r["cogs"])) for r in c.fetchall()]
            c.execute("SELECT coalesce(sum(amount),0) AS total FROM in05_cost WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            cost=int(c.fetchone()["total"]) if costs_complete is True else None
        return OutcomeExperimentBridge(self.p).evaluate(assignments,facts,cost,e["starts"],e["ends"],coverage_ref=coverage_ref)


class GovernedOutcomeStore(OutcomeStore):
    """Opt-in single-organization sandbox. Call only via authenticated gateway."""

    def __init__(self, projection, actor, role):
        super().__init__(projection,actor,role)
        self.p.require_registered_fixture=True

    def _scope_mode(self):
        return "tenant_club" if getattr(self, "_outcome_scope", None) is not None else "legacy"

    def init(self):
        self._initializing=True
        try:
            super().init()
        finally:
            self._initializing=False
        with self.s.cursor() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS in05_single_organization (
                singleton boolean PRIMARY KEY CHECK(singleton), tenant uuid NOT NULL)""")
            c.execute("""ALTER TABLE in05_single_organization ADD COLUMN IF NOT EXISTS
                scope_mode text NOT NULL DEFAULT 'legacy' CHECK (scope_mode IN ('legacy','tenant_club'))""")
            c.execute("""INSERT INTO in05_single_organization (singleton,tenant,scope_mode)
                VALUES (true,%s,%s) ON CONFLICT DO NOTHING""",(self.tenant,self._scope_mode()))
            c.execute("SELECT tenant,scope_mode FROM in05_single_organization WHERE singleton=true")
            organization=c.fetchone()
            if organization["tenant"]!=self.tenant:
                raise PermissionError("Sandbox organization mismatch")
            if organization["scope_mode"]!=self._scope_mode():
                raise PermissionError("Sandbox Outcome scope mode mismatch")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_fixture_member (
                tenant uuid NOT NULL, member uuid NOT NULL, fixture_ref uuid NOT NULL,
                actor uuid NOT NULL, registered timestamptz NOT NULL DEFAULT clock_timestamp(),
                PRIMARY KEY(tenant,member), UNIQUE(tenant,fixture_ref))""")
            c.execute("ALTER TABLE in05_experiment ADD COLUMN IF NOT EXISTS locked boolean NOT NULL DEFAULT false")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_sandbox_evidence (
                tenant uuid NOT NULL, experiment uuid NOT NULL, reference uuid NOT NULL,
                digest text NOT NULL, actor uuid NOT NULL, costs_complete boolean NOT NULL,
                PRIMARY KEY(tenant,experiment,reference))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_consent_proof (
                tenant uuid NOT NULL, member uuid NOT NULL, proof uuid NOT NULL,
                actor uuid NOT NULL, purpose text NOT NULL, version text NOT NULL,
                source text NOT NULL, allowed boolean NOT NULL,
                recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
                PRIMARY KEY(tenant,proof))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_http_receipt (
                tenant uuid NOT NULL, request_id uuid NOT NULL, actor uuid NOT NULL,
                operation text NOT NULL, resource uuid NOT NULL,
                recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
                PRIMARY KEY(tenant,request_id))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_operation_audit (
                tenant uuid NOT NULL, actor uuid NOT NULL, role text NOT NULL,
                operation text NOT NULL, resource uuid NOT NULL,
                detail text NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp())""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_action (
                tenant uuid NOT NULL, experiment uuid NOT NULL, member uuid NOT NULL,
                id uuid NOT NULL, state text NOT NULL CHECK(state IN ('queued','cancelled','simulated')),
                PRIMARY KEY(tenant,id), FOREIGN KEY(tenant,experiment,member)
                REFERENCES in05_assignment(tenant,experiment,member))""")
            c.execute("""CREATE TABLE IF NOT EXISTS in05_evidence (
                tenant uuid NOT NULL, experiment uuid NOT NULL, reviewer uuid NOT NULL,
                digest text NOT NULL, reference uuid NOT NULL,
                PRIMARY KEY(tenant,experiment), FOREIGN KEY(tenant,experiment)
                REFERENCES in05_experiment(tenant,id))""")

        apply_migrations(self.s,target=2)

    def gate(self, *roles):
        from os import environ
        super().gate(*roles)
        if environ.get("BAIOS_IN05_SYNTHETIC_ONLY")!="1":
            raise PermissionError("Explicit synthetic sandbox mode required")
        if getattr(self,"_initializing",False):
            return
        with self.s.cursor() as c:
            c.execute("""SELECT tenant, COALESCE(to_jsonb(o)->>'scope_mode','legacy') AS scope_mode
                FROM in05_single_organization o WHERE singleton=true""")
            row=c.fetchone()
        if not row or row["tenant"]!=self.tenant:
            raise PermissionError("Sandbox organization mismatch")
        if row["scope_mode"]!=self._scope_mode():
            raise PermissionError("Sandbox Outcome scope mode mismatch")
        require_governed_schema(self.s)

    def _require_core_port(self, core):
        if core.database_provider.session is not self.s:
            raise ValueError("Same Core session required")
        if getattr(core, "outcome_scope", None) != getattr(self, "_outcome_scope", None):
            raise PermissionError("Scoped Outcome port required")

    def register_synthetic_member(self, core, member, fixture_ref):
        """Trusted offline fixture provisioning only; never exposed through HTTP."""
        self.gate("owner")
        self._require_core_port(core)
        if not core.customer_club.repository.member_exists(member):
            raise LookupError("Unknown fixture member")
        if core.customer_club.repository.list_activities(member,limit=1,offset=0):
            raise PermissionError("Fixture must be registered before activity")
        with self.s.cursor() as c:
            c.execute("INSERT INTO in05_fixture_member(tenant,member,fixture_ref,actor) VALUES (%s,%s,%s,%s)",
                (self.tenant,member,UUID(str(fixture_ref)),self.actor))
        self._audit("register_fixture",member,"synthetic-fixture:"+str(fixture_ref))

    def _require_fixture(self, member):
        with self.s.cursor() as c:
            c.execute("SELECT 1 FROM in05_fixture_member WHERE tenant=%s AND member=%s",(self.tenant,member))
            if not c.fetchone():
                raise PermissionError("Registered synthetic fixture required")

    def _has_scoped_consent(self, member):
        with self.s.cursor() as c:
            c.execute("""SELECT c.allowed AS current_allowed,p.allowed,p.purpose,p.version,p.source
                FROM in05_consent c JOIN LATERAL (
                    SELECT allowed,purpose,version,source FROM in05_consent_proof
                    WHERE tenant=c.tenant AND member=c.member ORDER BY recorded DESC,proof DESC LIMIT 1
                ) p ON true JOIN in05_fixture_member f ON f.tenant=c.tenant AND f.member=c.member
                WHERE c.tenant=%s AND c.member=%s""",(self.tenant,member))
            row=c.fetchone()
        return bool(row and row["current_allowed"] and row["allowed"]
            and (row["purpose"],row["version"],row["source"])==("outcome-evaluation","v1","synthetic-fixture"))

    def _experiment_consent_valid(self, exp):
        with self.s.cursor() as c:
            c.execute("SELECT member FROM in05_assignment WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            members=[r["member"] for r in c.fetchall()]
        return all(self._has_scoped_consent(member) for member in members)

    def create(self, exp, start, end, protocol):
        self.gate("owner")
        if not all(isinstance(x,datetime) and x.utcoffset() is not None for x in (start,end)) or start>=end or not protocol.strip():
            raise ValueError("Invalid protocol")
        with self.s.cursor() as c:
            c.execute("INSERT INTO in05_experiment(tenant,id,starts,ends,protocol,actor) VALUES (%s,%s,%s,%s,%s,%s)",
                      (self.tenant,exp,start,end,protocol,self.actor))

    def lock(self, exp):
        self.gate("owner")
        with self.s.cursor() as c:
            c.execute("SELECT locked, starts FROM in05_experiment WHERE tenant=%s AND id=%s FOR UPDATE",(self.tenant,exp))
            row=c.fetchone()
            if not row:
                raise LookupError("Unknown experiment")
            if row["locked"]:
                return
            if datetime.now(UTC) >= row["starts"]:
                raise ValueError("Experiment already started")
            c.execute("SELECT arm,count(*) n FROM in05_assignment WHERE tenant=%s AND experiment=%s GROUP BY arm",(self.tenant,exp))
            counts={r["arm"]:r["n"] for r in c.fetchall()}
            if min(counts.get("T",0),counts.get("C",0))<2:
                raise ValueError("Insufficient cohorts")
            c.execute("UPDATE in05_experiment SET locked=true WHERE tenant=%s AND id=%s",(self.tenant,exp))
        self._audit("lock",exp,"locked")

    def assign(self, exp, member, arm):
        self.gate("owner")
        with self.s.cursor() as c:
            c.execute("SELECT locked, starts FROM in05_experiment WHERE tenant=%s AND id=%s FOR UPDATE",(self.tenant,exp))
            row=c.fetchone()
            if not row or row["locked"] or datetime.now(UTC) >= row["starts"]:
                raise ValueError("Experiment closed to assignment")
        self._require_fixture(member)
        result=super().assign(exp,member,arm)
        if not self._has_scoped_consent(member):
            raise PermissionError("Scoped synthetic consent required")
        return result

    def may_propose(self, exp, member):
        if not super().may_propose(exp,member):
            return False
        return self._has_scoped_consent(member)

    def _audit(self, operation, resource, detail):
        with self.s.cursor() as c:
            c.execute("""INSERT INTO in05_operation_audit(tenant,actor,role,operation,resource,detail)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                (self.tenant,self.actor,self.role,operation,resource,detail))

    def consent(self, member, allowed, *, proof=None, purpose="outcome-evaluation", version="v1", source="synthetic-fixture"):
        from uuid import uuid4
        self.gate("owner","seller")
        self._require_fixture(member)
        if purpose!="outcome-evaluation" or version!="v1" or source!="synthetic-fixture":
            raise ValueError("Invalid sandbox consent scope")
        proof=uuid4() if proof is None else UUID(str(proof))
        with self.s.cursor() as c:
            c.execute("SELECT proof FROM in05_consent_proof WHERE tenant=%s AND proof=%s",(self.tenant,proof))
            if c.fetchone():
                raise ValueError("Consent proof already used")
        super().consent(member,allowed)
        with self.s.cursor() as c:
            c.execute("""INSERT INTO in05_consent_proof(tenant,member,proof,actor,purpose,version,source,allowed)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (self.tenant,member,proof,self.actor,purpose,version,source,allowed))
        self._audit("consent",member,"synthetic-purpose:outcome-evaluation:v1:" + str(allowed).lower())
        if not allowed:
            with self.s.cursor() as c:
                c.execute("UPDATE in05_action SET state='cancelled' WHERE tenant=%s AND member=%s AND state='queued'",(self.tenant,member))

    def queue(self, exp, member, action):
        self.gate("owner")
        if not self.may_propose(exp,member):
            raise PermissionError("Consent or treatment required")
        with self.s.cursor() as c:
            c.execute("SELECT locked, starts, ends FROM in05_experiment WHERE tenant=%s AND id=%s",(self.tenant,exp))
            row=c.fetchone()
            if not row or not row["locked"]:
                raise ValueError("Lock experiment first")
            if not row["starts"] <= datetime.now(UTC) < row["ends"]:
                raise ValueError("Outside observation window")
            c.execute("INSERT INTO in05_action VALUES (%s,%s,%s,%s,'queued')",(self.tenant,exp,member,action))
        self._audit("queue",action,"queued")

    def simulate(self, action):
        self.gate("owner")
        with self.s.cursor() as c:
            c.execute("SELECT experiment,member FROM in05_action WHERE tenant=%s AND id=%s",(self.tenant,action))
            r=c.fetchone()
            if not r:
                raise LookupError("Unknown action")
        # Same consent row lock order as revocation; no external message.
        allowed=self.may_propose(r["experiment"],r["member"])
        with self.s.cursor() as c:
            c.execute("SELECT starts,ends,locked FROM in05_experiment WHERE tenant=%s AND id=%s",(self.tenant,r["experiment"]))
            window=c.fetchone()
            allowed=bool(allowed and window and window["locked"] and window["starts"] <= datetime.now(UTC) < window["ends"])
            c.execute("UPDATE in05_action SET state=%s WHERE tenant=%s AND id=%s AND state='queued' RETURNING state",
                      ("simulated" if allowed else "cancelled",self.tenant,action))
            r=c.fetchone()
            changed=bool(r and r["state"]=="simulated")
        if r:
            self._audit("simulate",action,r["state"])
        return changed

    def digest(self, exp):
        from hashlib import sha256
        import json
        self.gate("owner","reviewer")
        with self.s.cursor() as c:
            c.execute("SELECT * FROM in05_experiment WHERE tenant=%s AND id=%s",(self.tenant,exp))
            e=c.fetchone()
            if not e or not e["locked"]:
                raise ValueError("Locked experiment required")
            data=[e]
            # Only evidence belonging to this experiment and observation window.
            c.execute("SELECT * FROM in05_assignment WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in c.fetchall()))
            c.execute("""SELECT a.* FROM in05_activity a JOIN in05_assignment x
                ON x.tenant=a.tenant_id AND x.member=a.member_id
                WHERE x.tenant=%s AND x.experiment=%s AND a.occurred_at>=%s AND a.occurred_at<%s""",
                (self.tenant,exp,e["starts"],e["ends"]))
            activities=c.fetchall()
            c.execute("""SELECT DISTINCT a.member_id FROM in05_activity a JOIN in05_assignment x
                ON x.tenant=a.tenant_id AND x.member=a.member_id
                WHERE x.tenant=%s AND x.experiment=%s AND a.occurred_at<%s""",(self.tenant,exp,e["starts"]))
            data.append(sorted(str(r["member_id"]) for r in c.fetchall()))
            data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in activities))
            ids=[r["activity_id"] for r in activities]
            c.execute("SELECT * FROM in05_purchase WHERE tenant=%s AND activity=ANY(%s::uuid[])",(self.tenant,ids))
            data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in c.fetchall()))
            # The evidence cutoff matches the financial calculation. Unknown legacy
            # timestamps are retained as evidence, never assigned a fabricated date.
            c.execute("""SELECT * FROM in05_refund WHERE tenant=%s AND activity=ANY(%s::uuid[])
                AND (recorded_at IS NULL OR recorded_at < %s)""",(self.tenant,ids,e["ends"]))
            data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in c.fetchall()))
            c.execute("SELECT * FROM in05_cost WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in c.fetchall()))
            for table in ("in05_consent","in05_consent_proof","in05_fixture_member"):
                c.execute(f"""SELECT t.* FROM {table} t JOIN in05_assignment x
                    ON t.tenant=x.tenant AND t.member=x.member
                    WHERE x.tenant=%s AND x.experiment=%s""",(self.tenant,exp))
                data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in c.fetchall()))
            c.execute("SELECT * FROM in05_action WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            data.append(sorted(json.dumps(r,sort_keys=True,default=str) for r in c.fetchall()))
        return sha256(json.dumps(data,sort_keys=True,default=str).encode()).hexdigest()

    def register_synthetic_evidence(self, exp, reference, *, costs_complete):
        """Owner declaration for synthetic fixtures only; not POS authentication."""
        OutcomeStore.gate(self,"owner")
        if type(costs_complete) is not bool:
            raise ValueError("Explicit cost coverage required")
        reference=UUID(str(reference))
        with self.s.cursor() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        if not self._experiment_consent_valid(exp):
            raise PermissionError("Scoped synthetic consent required")
        digest=self.digest(exp)
        with self.s.cursor() as c:
            c.execute("INSERT INTO in05_sandbox_evidence VALUES (%s,%s,%s,%s,%s,%s)",
                (self.tenant,exp,reference,digest,self.actor,costs_complete))
        self._audit("register_synthetic_evidence",exp,"complete" if costs_complete else "incomplete")

    def attest(self, exp, reference):
        OutcomeStore.gate(self,"reviewer")
        with self.s.cursor() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        if not self._experiment_consent_valid(exp):
            raise PermissionError("Scoped synthetic consent required")
        d=self.digest(exp)
        with self.s.cursor() as c:
            c.execute("SELECT digest,actor,costs_complete FROM in05_sandbox_evidence WHERE tenant=%s AND experiment=%s AND reference=%s",(self.tenant,exp,reference))
            evidence=c.fetchone()
            if not evidence or evidence["digest"]!=d or not evidence["costs_complete"]:
                raise ValueError("Missing, stale or incomplete synthetic evidence")
            if evidence["actor"]==self.actor:
                raise PermissionError("Independent reviewer required")
            c.execute("SELECT actor FROM in05_experiment WHERE tenant=%s AND id=%s",(self.tenant,exp))
            if c.fetchone()["actor"]==self.actor:
                raise PermissionError("Independent reviewer required")
            c.execute("""INSERT INTO in05_evidence VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT(tenant,experiment) DO UPDATE SET reviewer=excluded.reviewer,
                digest=excluded.digest,reference=excluded.reference""",(self.tenant,exp,self.actor,d,reference))

    def evaluate(self, exp, **claims):
        """Governed entrypoint cannot accept caller-declared financial evidence."""
        if claims:
            raise PermissionError("Use verified evidence only")
        return self.evaluate_verified(exp)

    def evaluate_verified(self, exp):
        OutcomeStore.gate(self,"owner","reviewer")
        with self.s.cursor() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        self.gate("owner","reviewer")
        with self.s.cursor() as c:
            c.execute("SELECT digest,reference FROM in05_evidence WHERE tenant=%s AND experiment=%s",(self.tenant,exp))
            r=c.fetchone()
        if not self._experiment_consent_valid(exp):
            return {"status":"INCONCLUSIVE","reason":"scoped_consent_missing","incremental_net":None}
        if not r or r["digest"]!=self.digest(exp):
            return {"status":"INCONCLUSIVE","reason":"missing_or_stale_attestation","incremental_net":None}
        with self.s.cursor() as c:
            c.execute("SELECT digest,costs_complete FROM in05_sandbox_evidence WHERE tenant=%s AND experiment=%s AND reference=%s",(self.tenant,exp,r["reference"]))
            evidence=c.fetchone()
        if not evidence or evidence["digest"]!=r["digest"] or not evidence["costs_complete"]:
            return {"status":"INCONCLUSIVE","reason":"missing_or_incomplete_evidence","incremental_net":None}
        return super().evaluate(exp,coverage_ref=r["reference"],costs_complete=True,_snapshot_started=True)

    def record_http_receipt(self, request_id, operation, resource, result):
        """Bind the committed result to the authenticated actor and route decision."""
        from uuid import uuid5, NAMESPACE_URL
        from psycopg.types.json import Jsonb
        self.gate("owner","seller","reviewer")
        permitted={"consent":{"owner","seller"},"lock":{"owner"},
                   "simulate":{"owner"},"evaluate":{"owner","reviewer"}}
        if self.role not in permitted.get(operation,set()) or not isinstance(result,dict):
            raise PermissionError("Receipt operation denied")
        core_role={"owner":"owner","seller":"writer","reviewer":"reader"}[self.role]
        with self.s.cursor() as c:
            c.execute("""SELECT actor_id,actor_kind,actor_role,action,decision
                FROM baios_access_audit WHERE request_id=%s""",(request_id,))
            access=c.fetchone()
            if (not access or access["decision"]!="allowed" or access["actor_kind"]!="user"
                or access["actor_role"]!=core_role or access["action"]!="outcome_"+operation
                or not access["actor_id"]
                or uuid5(NAMESPACE_URL,"baios-in05:"+access["actor_id"])!=self.actor):
                raise PermissionError("Receipt access mismatch")
            c.execute("""INSERT INTO in05_http_receipt(tenant,request_id,actor,operation,resource,result)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                (self.tenant,request_id,self.actor,operation,resource,Jsonb(result)))

    def recover_http_receipt(self, request_id):
        """Operator-only reconciliation, without replay or fabrication of HTTP status."""
        self.gate("owner")
        with self.s.cursor() as c:
            c.execute("""SELECT r.operation,r.resource,r.result,a.http_status
                FROM in05_http_receipt r JOIN baios_access_audit a USING(request_id)
                WHERE r.tenant=%s AND r.request_id=%s AND a.decision='allowed'""",
                (self.tenant,request_id))
            row=c.fetchone()
        if not row:
            return {"status":"UNKNOWN"}
        return {"status":"COMMITTED","operation":row["operation"],
                "resource":str(row["resource"]),"http_status":row["http_status"],"result":row["result"]}

    def verify_financial_trace(self, core, activity):
        """Independently reconcile immutable purchase, projection, Audit and Outbox."""
        self.gate("owner","reviewer")
        self._require_core_port(core)
        with self.s.cursor() as c:
            c.execute("""SELECT p.activity,p.source,p.sales,p.cogs,a.member_id,a.event_id
                FROM in05_purchase p JOIN in05_activity a
                ON a.tenant_id=p.tenant AND a.activity_id=p.activity
                WHERE p.tenant=%s AND p.activity=%s AND a.kind='purchase'""",
                (self.tenant,activity))
            row=c.fetchone()
            c.execute("""SELECT detail FROM in05_operation_audit
                WHERE tenant=%s AND resource=%s AND operation='financial_purchase'""",
                (self.tenant,activity))
            audit=c.fetchall()
        if not row or len(audit)!=1:
            return False
        import json
        try:
            evidence=json.loads(audit[0]["detail"])
            request_id=UUID(evidence["request_id"])
            event_id=UUID(evidence["event_id"])
        except (ValueError,TypeError,KeyError,AttributeError):
            return False
        if (str(row["event_id"])!=str(event_id)
            or evidence!={"request_id":str(request_id),"event_id":str(event_id),
                          "source":str(row["source"]),"sales":row["sales"],"cogs":row["cogs"]}):
            return False
        message=core.outbox_repository.get_by_id(str(event_id))
        return bool(message and message.request_id==request_id
            and message.event_type=="ClubActivityRecorded"
            and message.payload=={"member_id":str(row["member_id"]),
                "activity_id":str(activity),"kind":"purchase"})

    def record_financial_purchase(self, core, member, activity, source, sales, cogs, request_id):
        self.gate("owner","seller")
        self._require_core_port(core)
        self._require_fixture(member)
        self.money(sales,cogs)
        stored,event=core.customer_club.record_activity_in_transaction(
            member,activity,"purchase",request_id=request_id)
        if event is not None:
            self.p.consume(event)
            self.purchase(activity,source,sales,cogs)
            import json
            self._audit("financial_purchase",activity,json.dumps({
                "request_id":str(request_id),"event_id":str(event.event_id),
                "source":str(source),"sales":sales,"cogs":cogs},sort_keys=True))
            return True
        # Existing activity must already have a matching financial record.
        with self.s.cursor() as c:
            c.execute("SELECT source,sales,cogs FROM in05_purchase WHERE tenant=%s AND activity=%s",(self.tenant,activity))
            row=c.fetchone()
        if not row or (row["source"],row["sales"],row["cogs"])!=(source,sales,cogs):
            raise ValueError("Conflicting financial replay")
        return False
