"""CLI entrypoint for inspecting Mission Engine status and running a single bounded worker tick."""

import argparse
import json
from dataclasses import asdict
from uuid import UUID

from psycopg import Error, OperationalError

from application.use_cases.mission_engine import MissionEngineService
from application.use_cases.mission_runner import GovernedMissionRunner
from bootstrap.container import Container
from domains.missions.schedule import MissionExecutionBudget
from infrastructure.budget_ledger_postgres import PostgresBudgetLedger
from infrastructure.database.postgres import PostgresSession
from infrastructure.tenancy.mission_store import PostgresTenantMissionRepository
from shared.tenant_context import TenantContext


def _serialize_report(report) -> dict[str, object]:
    data = asdict(report)
    if data.get("outbox_error_code") is None:
        data.pop("outbox_error_code", None)
    data["mission_id"] = str(report.mission_id) if report.mission_id is not None else None
    data["recovered_mission_ids"] = [str(item) for item in report.recovered_mission_ids]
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
        if args.command == "status":
            missions = service.list_missions(context, actor_kind="user", role="reader")
            payload = {
                "tenant_id": str(context.tenant_id),
                "total_missions": len(missions),
                "ai_gateway_live_model_enabled": container.ai_gateway.policy.live_model_enabled,
            }
            print(json.dumps(payload, ensure_ascii=False))
            return 0

        runner = GovernedMissionRunner(
            service,
            handlers={},
            outbox_processor=container.outbox_processor,
            ai_gateway=container.ai_gateway,
            budget_policy=budget,
            # Use a dedicated session: reservation must commit before any handler.
            budget_ledger=PostgresBudgetLedger(PostgresSession(container.database_provider.connection)),
        )
        report = runner.run_once(context, actor_kind="user", role="owner")
        print(json.dumps(_serialize_report(report), ensure_ascii=False))
        return 1 if report.status == "budget_unavailable" else 0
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
