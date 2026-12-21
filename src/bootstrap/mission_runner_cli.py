"""CLI entrypoint for inspecting Mission Engine status and running a single bounded worker tick."""

import argparse
import json
from dataclasses import asdict
from uuid import UUID

from psycopg import Error, OperationalError

from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner, MissionHandler
from bootstrap.container import Container
from domains.missions.schedule import MissionExecutionBudget
from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
from infrastructure.database.postgres import PostgresSession
from infrastructure.tenancy.mission_store import PostgresTenantMissionRepository
from shared.tenant_context import TenantContext


def build_mission_handlers() -> dict[str, MissionHandler]:
    """Return the production mission-handler registry for the CLI runner.

    This is the single registration seam for executable mission handlers,
    keyed by exact mission key or mission-key prefix (see
    ``GovernedMissionRunner._resolve_handler``).

    It is intentionally empty today: the system defines no production
    mission types (``mission_key`` is a free-form validated string and a
    ``Mission`` carries no execution payload), and no existing domain use
    case can run from a mission alone without inventing a key/payload
    convention and tenant semantics. Registering a placeholder that marks
    missions succeeded without doing the work would be worse than none.

    Until a real handler is registered here, ``run-once`` still recovers
    expired leases and flushes the outbox, but reports approved waiting
    work explicitly as ``status="no_handler"`` /
    ``error_code="no_handler_registered"`` and exits non-zero, instead of
    reporting a misleading ``idle``.
    """
    return {}


def _serialize_report(report) -> dict[str, object]:
    data = asdict(report)
    if data.get("outbox_error_code") is None:
        data.pop("outbox_error_code", None)
    data["mission_id"] = str(report.mission_id) if report.mission_id is not None else None
    data["recovered_mission_ids"] = [str(item) for item in report.recovered_mission_ids]
    data["unhandled_mission_ids"] = [
        str(item) for item in getattr(report, "unhandled_mission_ids", ())
    ]
    # asdict leaves the UUID raw; serialize it (None when no reservation was
    # attempted) so run-once JSON stays encodable and traceable.
    execution_id = getattr(report, "execution_id", None)
    data["execution_id"] = str(execution_id) if execution_id is not None else None
    return data


def main(argv: list[str] | None = None) -> int:
    """Run a bounded Mission Runner status check or single governed execution tick."""
    parser = argparse.ArgumentParser(description="Manage governed BAIOS Mission Runner")
    parser.add_argument("command", choices=("status", "run-once"))
    parser.add_argument("--tenant-id", type=UUID, required=True)
    parser.add_argument("--actor-id", type=UUID, required=True)
    parser.add_argument("--max-executions", type=int, default=10)
    parser.add_argument("--max-ai-calls", type=int, default=4)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        budget = MissionExecutionBudget(
            max_executions_per_window=args.max_executions,
            max_ai_calls_per_mission=args.max_ai_calls,
        )
    except (TypeError, ValueError) as exc:
        parser.error(str(exc))

    try:
        container = Container(backend="postgresql")
    except ValueError:
        print(json.dumps({"error": "database_not_configured"}))
        return 1

    try:
        context = TenantContext(args.tenant_id, args.actor_id)
        repo = PostgresTenantMissionRepository(container.database_provider.session, context)
        service = MissionEngineService(repo, container.unit_of_work, container.outbox_repository)
        handlers = build_mission_handlers()
        if args.command == "status":
            missions = service.list_missions(context, actor_kind="user", role="reader")
            # Surface the handler gap in status too: how much approved work
            # is waiting, and whether any registered handler could run it.
            probe = GovernedMissionRunner(service, handlers=handlers)
            approved = [m for m in missions if m.status.value == "approved"]
            payload = {
                "tenant_id": str(context.tenant_id),
                "total_missions": len(missions),
                "approved_missions": len(approved),
                "registered_handler_keys": list(probe.registered_handler_keys),
                "unhandled_approved_missions": sum(
                    1 for m in approved if not probe.resolves_handler(m.mission_key)
                ),
                "ai_gateway_live_model_enabled": container.ai_gateway.policy.live_model_enabled,
            }
            print(json.dumps(payload, ensure_ascii=False))
            return 0

        runner = GovernedMissionRunner(
            service,
            handlers=handlers,
            outbox_processor=container.outbox_processor,
            ai_gateway=container.ai_gateway,
            budget_policy=budget,
            # Use a dedicated session: reservation must commit before any handler.
            budget_ledger=PostgresBudgetLedger(PostgresSession(container.database_provider.connection)),
        )
        report = runner.run_once(context, actor_kind="user", role="owner")
        print(json.dumps(_serialize_report(report), ensure_ascii=False))
        # Fail closed for schedulers/operators: waiting work that no
        # registered handler can execute is an error, not a quiet success.
        return 1 if report.status in ("budget_unavailable", "no_handler") else 0
    except Error as error:
        code = (
            "database_unavailable"
            if isinstance(error, OperationalError)
            else "database_operation_failed"
        )
        print(json.dumps({"error": code}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
