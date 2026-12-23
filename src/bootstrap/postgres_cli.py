import argparse
import json
from datetime import UTC, datetime
from uuid import UUID

from psycopg import Error, OperationalError
from psycopg.errors import QueryCanceled

from bootstrap.container import Container
from bootstrap.database import DatabaseProvider
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema


def main():
    parser = argparse.ArgumentParser(
        description="Manage BAIOS PostgreSQL storage",
        allow_abbrev=False,
    )
    parser.add_argument(
        "command",
        choices=(
            "init-db", "db-readiness", "process-outbox",
            "outbox-status", "outbox-requeue", "outbox-dead-letters", "outbox-trace",
            "audit-trace",
        ),
    )
    parser.add_argument("--message-id")
    parser.add_argument("--request-id", type=UUID)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offset", type=int)
    parser.add_argument("--batch-size", type=int)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--include-oldest", action="store_true")
    parser.add_argument("--warn-pending-age-seconds", type=int)
    parser.add_argument("--warn-dead-letter-count", type=int)
    parser.add_argument("--warn-stalled-count", type=int)
    args = parser.parse_args()
    if args.include_oldest and args.command != "outbox-status":
        parser.error("--include-oldest is only accepted by outbox-status")
    for flag, threshold in (
        ("--warn-pending-age-seconds", args.warn_pending_age_seconds),
        ("--warn-dead-letter-count", args.warn_dead_letter_count),
        ("--warn-stalled-count", args.warn_stalled_count),
    ):
        if threshold is None:
            continue
        if args.command != "outbox-status":
            parser.error(f"{flag} is only accepted by outbox-status")
        if threshold < 1:
            parser.error(f"{flag} must be positive")
    if args.command == "outbox-requeue":
        if not args.message_id or not args.message_id.strip():
            parser.error("outbox-requeue requires a non-empty --message-id")
    elif args.message_id is not None:
        parser.error("--message-id is only accepted by outbox-requeue")

    if args.command in ("outbox-trace", "audit-trace"):
        if args.request_id is None:
            parser.error(f"{args.command} requires --request-id")
        if args.request_id.int == 0:
            parser.error("--request-id must be a non-zero UUID")
    elif args.request_id is not None:
        parser.error("--request-id is only accepted by outbox-trace and audit-trace")

    if args.command == "outbox-dead-letters":
        args.limit = 20 if args.limit is None else args.limit
        args.offset = 0 if args.offset is None else args.offset
        if not 1 <= args.limit <= 100 or not 0 <= args.offset <= 2147483647:
            parser.error("use --limit between 1 and 100 and --offset between 0 and 2147483647")
    elif args.limit is not None or args.offset is not None:
        parser.error("--limit and --offset are only accepted by outbox-dead-letters")

    if args.batch_size is not None:
        if args.command != "process-outbox":
            parser.error("--batch-size is only accepted by process-outbox")
        if not 1 <= args.batch_size <= 1000:
            parser.error("--batch-size must be between 1 and 1000")
    if args.json and args.command != "process-outbox":
        parser.error("--json is only accepted by process-outbox")

    if args.command == "db-readiness":
        database = DatabaseProvider()
        ready = database.backend == "postgresql" and database.is_ready()
        print(json.dumps({"status": "ready" if ready else "not_ready"}))
        if not ready:
            raise SystemExit(1)
        return

    try:
        container = Container(backend="postgresql")
    except ValueError:
        parser.exit(1, json.dumps({"error": "database_not_configured"}) + "\n")

    try:
        _run_operation(container, args)
    except Error as error:
        if args.command == "process-outbox":
            parser.exit(1, "Outbox processing failed: PostgreSQL unavailable or the operation failed.\n")
        code = "database_unavailable" if isinstance(error, OperationalError) else "database_operation_failed"
        if args.command in (
            "outbox-status", "outbox-trace", "audit-trace", "outbox-dead-letters",
        ) and isinstance(error, QueryCanceled):
            code = "database_operation_failed"
        parser.exit(1, json.dumps({"error": code}) + "\n")


def _run_operation(container: Container, args: argparse.Namespace) -> None:
    if args.command == "init-db":
        session = container.database_provider.session
        container.unit_of_work.run(lambda: initialize_postgres_schema(session))
        print("BAIOS tables are ready.")
    elif args.command == "outbox-status":
        counts, oldest = container.outbox_repository.get_status_summary()
        result = dict(counts)
        threshold = args.warn_pending_age_seconds
        if args.include_oldest or threshold is not None:
            result["oldest_pending_at"] = oldest.astimezone(UTC).isoformat() if oldest else None
        if threshold is not None:
            age = None if oldest is None else max(0, int((datetime.now(UTC) - oldest).total_seconds()))
            result["oldest_pending_age_seconds"] = age
            result["pending_age_warning"] = age is not None and age >= threshold
        if args.warn_dead_letter_count is not None:
            result["dead_letter_warning"] = counts["dead_letter"] >= args.warn_dead_letter_count
        if args.warn_stalled_count is not None:
            result["stalled_warning"] = counts["stalled"] >= args.warn_stalled_count
        print(json.dumps(result))
        if any(result.get(key) for key in ("pending_age_warning", "dead_letter_warning", "stalled_warning")):
            raise SystemExit(3)
    elif args.command == "outbox-trace":
        print(json.dumps(container.outbox_repository.trace_request(args.request_id)))
    elif args.command == "audit-trace":
        audit = container.repository_provider.access_audit_repository
        record = audit.get_by_request_id(args.request_id)
        summary = None if record is None else {
            "action": record.action,
            "decision": record.decision,
            "http_status": record.http_status,
        }
        print(json.dumps(summary))
    elif args.command == "outbox-requeue":
        requeued = container.outbox_repository.requeue_dead_letter(args.message_id)
        print(json.dumps({"requeued": requeued}))
        if not requeued:
            raise SystemExit(1)
    elif args.command == "outbox-dead-letters":
        summaries = container.dead_letter_repository.list_summaries(
            limit=args.limit, offset=args.offset
        )
        for summary in summaries:
            summary["created_at"] = summary["created_at"].astimezone(UTC).isoformat()
        print(json.dumps(summaries))
    elif args.json:
        batch = container.outbox_processor.process_batch(limit=args.batch_size)
        print(json.dumps({
            "selected": batch.selected,
            "delivered": batch.delivered,
            "not_delivered": batch.not_delivered,
        }))
    else:
        count = container.outbox_processor.process_pending(limit=args.batch_size)
        print(f"Processed outbox messages: {count}")


if __name__ == "__main__":
    main()
