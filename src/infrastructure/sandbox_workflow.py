"""A durable workflow for one fixed, internal synthetic action. No external tools."""

from uuid import UUID

from domains.workflow_lifecycle import WorkflowState as State, transition

ACTION = "record_synthetic_receipt"

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS baios_sandbox_workflow (
        tenant uuid NOT NULL, id uuid NOT NULL, requester uuid NOT NULL,
        approver uuid, source_ref uuid NOT NULL, action text NOT NULL,
        state text NOT NULL CHECK (state IN
            ('draft','awaiting_approval','approved','running','succeeded','failed','cancelled')),
        CHECK (action = 'record_synthetic_receipt'),
        CHECK (approver IS NULL OR requester <> approver),
        CHECK (state NOT IN ('approved','running','succeeded','failed') OR approver IS NOT NULL),
        PRIMARY KEY (tenant, id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS baios_sandbox_workflow_audit (
        tenant uuid NOT NULL, workflow uuid NOT NULL, actor uuid NOT NULL,
        state text NOT NULL, occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY (tenant, workflow, state),
        FOREIGN KEY (tenant, workflow) REFERENCES baios_sandbox_workflow (tenant, id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS baios_sandbox_workflow_receipt (
        tenant uuid NOT NULL, workflow uuid NOT NULL, source_ref uuid NOT NULL,
        PRIMARY KEY (tenant, workflow),
        FOREIGN KEY (tenant, workflow) REFERENCES baios_sandbox_workflow (tenant, id)
    )
    """,
)


def _id(value):
    parsed = UUID(str(value))
    if not parsed.int:
        raise ValueError("Nonzero workflow identifier required")
    return parsed


class SandboxWorkflow:
    def __init__(self, gateway):
        self.gateway = gateway

    def _operate(self, token, roles, work):
        identity = self.gateway.resolve(token)
        def transaction():
            identity.gate(*roles)
            with identity.s.cursor() as cursor:
                return work(identity, cursor)
        return self.gateway.core.unit_of_work.run(transaction)

    def initialize(self, token):
        def setup(actor, cursor):
            for statement in _SCHEMA:
                cursor.execute(statement)
        self._operate(token, ("owner",), setup)

    @staticmethod
    def _read(actor, cursor, workflow):
        cursor.execute("""
            SELECT id, requester, approver, source_ref, action, state FROM baios_sandbox_workflow
            WHERE tenant = %s AND id = %s FOR UPDATE
        """, (actor.tenant, workflow))
        row = cursor.fetchone()
        if row is None:
            raise LookupError("Workflow not found")
        return row

    @staticmethod
    def _audit(actor, cursor, workflow, state):
        cursor.execute("""
            INSERT INTO baios_sandbox_workflow_audit (tenant, workflow, actor, state)
            VALUES (%s, %s, %s, %s)
        """, (actor.tenant, workflow, actor.actor, state.value))

    def _move(self, actor, cursor, row, target, *, approver=None):
        state = transition(State(row["state"]), target)
        cursor.execute("""
            UPDATE baios_sandbox_workflow
            SET state = %s, approver = COALESCE(%s, approver)
            WHERE tenant = %s AND id = %s
        """, (state.value, approver, actor.tenant, row["id"]))
        self._audit(actor, cursor, row["id"], state)
        return state

    def create(self, token, workflow, source_ref, *, action=ACTION):
        workflow, source_ref = _id(workflow), _id(source_ref)
        if action != ACTION:
            raise ValueError("Workflow action denied")
        def create(actor, cursor):
            cursor.execute("""
                INSERT INTO baios_sandbox_workflow (tenant,id,requester,source_ref,action,state)
                VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
            """, (actor.tenant, workflow, actor.actor, source_ref, ACTION, State.DRAFT.value))
            if cursor.rowcount:
                self._audit(actor, cursor, workflow, State.DRAFT)
                return State.DRAFT
            row = self._read(actor, cursor, workflow)
            if (row["requester"], row["source_ref"], row["action"]) != (actor.actor, source_ref, ACTION):
                raise ValueError("Conflicting workflow identity")
            return State(row["state"])
        return self._operate(token, ("seller", "owner"), create)

    def submit(self, token, workflow):
        def submit(actor, cursor):
            row = self._read(actor, cursor, _id(workflow))
            if actor.actor != row["requester"]:
                raise PermissionError("Only requester may submit")
            return self._move(actor, cursor, row, State.AWAITING_APPROVAL)
        return self._operate(token, ("seller", "owner"), submit)

    def approve(self, token, workflow):
        def approve(actor, cursor):
            row = self._read(actor, cursor, _id(workflow))
            if actor.actor == row["requester"]:
                raise PermissionError("Independent approver required")
            return self._move(actor, cursor, row, State.APPROVED, approver=actor.actor)
        return self._operate(token, ("owner",), approve)

    def claim(self, token, workflow):
        def claim(actor, cursor):
            row = self._read(actor, cursor, _id(workflow))
            state = State(row["state"])
            if state in (State.RUNNING, State.SUCCEEDED):
                return state
            return self._move(actor, cursor, row, State.RUNNING)
        return self._operate(token, ("owner",), claim)

    @staticmethod
    def _write_receipt(actor, cursor, row):
        if row["action"] != ACTION:
            raise ValueError("Workflow action denied")
        cursor.execute("""
            INSERT INTO baios_sandbox_workflow_receipt (tenant, workflow, source_ref)
            VALUES (%s, %s, %s)
        """, (actor.tenant, row["id"], row["source_ref"]))

    def complete(self, token, workflow):
        def complete(actor, cursor):
            row = self._read(actor, cursor, _id(workflow))
            state = State(row["state"])
            if state is State.SUCCEEDED:
                return state
            transition(state, State.SUCCEEDED)  # Check before any effect.
            self._write_receipt(actor, cursor, row)
            return self._move(actor, cursor, row, State.SUCCEEDED)
        return self._operate(token, ("owner",), complete)

    def execute(self, token, workflow):
        claimed = self.claim(token, workflow)
        return claimed if claimed is State.SUCCEEDED else self.complete(token, workflow)

    def stop(self, token, workflow):
        def stop(actor, cursor):
            row = self._read(actor, cursor, _id(workflow))
            state = State(row["state"])
            # A pre-execution cancellation and a failed started run are explicit terminal decisions.
            target = State.FAILED if state is State.RUNNING else State.CANCELLED
            return self._move(actor, cursor, row, target)
        return self._operate(token, ("owner",), stop)
