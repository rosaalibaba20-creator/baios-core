"""CLI entrypoint for inspecting Mission Engine status and running a single bounded worker tick."""

import argparse
import json
from dataclasses import asdict
from uuid import UUID

from psycopg import Error, OperationalError

from application.use_cases.club_follow_up_mission import (
    CLUB_FOLLOW_UP_MISSION_KEY_PREFIX,
    make_club_follow_up_handler,
)
from application.use_cases.customer_club import CustomerClub
from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner, MissionHandler
from bootstrap.container import Container
from domains.missions.schedule import MissionExecutionBudget
from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
from infrastructure.database.postgres import PostgresSession
from infrastructure.tenancy.customer_club import PostgresTenantClubRepository, TenantClubOutbox
from infrastructure.tenancy.mission_store import PostgresTenantMissionRepository
from shared.tenant_context import TenantContext


def build_mission_handlers(club_factory) -> dict[str, MissionHandler]:
    """Return the production mission-handler registry for the CLI runner.

    This is the single registration seam for executable mission handlers,
    keyed by exact mission key or mission-key prefix (see
    ``GovernedMissionRunner._resolve_handler``).

    One production mission type is registered: the read-only club
    follow-up recommendation (``CLUB-FOLLOW-UP-YYYYMMDD-YYYYMMDD``,
    see ``application.use_cases.club_follow_up_mission``). It runs the
    existing deterministic rule over tenant-scoped aggregate counts,
    requires an independent human approval, makes no AI Gateway call,
    sends nothing and writes no customer data; its only output is the
    mission checkpoint, which requires owner action. ``club_factory``
    must build a ``CustomerClub`` scoped to the runner tenant context;
    it is required so the registry can never silently fall back to an
    unscoped club.

    Approved work whose key resolves to no handler is still reported
    explicitly as ``status="no_handler"`` /
    ``error_code="no_handler_registered"`` and exits non-zero, instead
    of reporting a misleading ``idle``.
    """
    return {
        CLUB_FOLLOW_UP_MISSION_KEY_PREFIX: make_club_follow_up_handler(club_factory)
    }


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
    parser = argparse.ArgumentParser(
        description="Manage governed BAIOS Mission Runner",
        allow_abbrev=False,
    )
    parser.add_argument("command", choices=("status", "run-once"))
    parser.add_argument("--tenant-id", type=UUID, required=True)
    parser.add_argument("--actor-id", type=UUID, required=True)
    parser.add_argument("--max-executions", type=int, default=10)
    parser.add_argument("--max-ai-calls", type=int, default=4)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.tenant_id.int == 0:
        parser.error("--tenant-id must be a non-zero UUID")
    if args.actor_id.int == 0:
        parser.error("--actor-id must be a non-zero UUID")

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

        def club_factory(tenant_context: TenantContext) -> CustomerClub:
            # Same tenant-scoped wiring as the tenant-club API routes;
            # never the container's unscoped single-shop club.
            repository = PostgresTenantClubRepository(
                container.database_provider.session, tenant_context
            )
            return CustomerClub(
                repository,
                container.unit_of_work,
                TenantClubOutbox(repository.scope, tenant_context.tenant_id),
            )

        handlers = build_mission_handlers(club_factory)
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
