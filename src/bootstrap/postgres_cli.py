import argparse
import json
from datetime import UTC

from psycopg import Error

from bootstrap.container import Container
from bootstrap.database import DatabaseProvider
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema


def main():
    parser = argparse.ArgumentParser(description="Manage BAIOS PostgreSQL storage")
    parser.add_argument(
        "command",
        choices=(
            "init-db", "db-readiness", "process-outbox",
            "outbox-status", "outbox-requeue", "outbox-dead-letters",
        ),
    )
    parser.add_argument("--message-id")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offset", type=int)
    args = parser.parse_args()
    if args.command == "outbox-requeue":
        if not args.message_id or not args.message_id.strip():
            parser.error("outbox-requeue requires a non-empty --message-id")
    elif args.message_id is not None:
        parser.error("--message-id is only accepted by outbox-requeue")

    if args.command == "outbox-dead-letters":
        limit = 20 if args.limit is None else args.limit
        offset = 0 if args.offset is None else args.offset
        if not 1 <= limit <= 100 or not 0 <= offset <= 2147483647:
            parser.error("use --limit between 1 and 100 and --offset between 0 and 2147483647")
    elif args.limit is not None or args.offset is not None:
        parser.error("--limit and --offset are only accepted by outbox-dead-letters")

    if args.command == "db-readiness":
        database = DatabaseProvider()
        ready = database.backend == "postgresql" and database.is_ready()
        print(json.dumps({"status": "ready" if ready else "not_ready"}))
        if not ready:
            raise SystemExit(1)
        return

    container = Container(backend="postgresql")

    if args.command == "init-db":
        session = container.database_provider.session
        container.unit_of_work.run(lambda: initialize_postgres_schema(session))
        print("BAIOS tables are ready.")
    elif args.command == "outbox-status":
        print(json.dumps(container.outbox_repository.get_status_counts()))
    elif args.command == "outbox-requeue":
        requeued = container.outbox_repository.requeue_dead_letter(args.message_id)
        print(json.dumps({"requeued": requeued}))
        if not requeued:
            raise SystemExit(1)
    elif args.command == "outbox-dead-letters":
        summaries = container.dead_letter_repository.list_summaries(limit=limit, offset=offset)
        for summary in summaries:
            summary["created_at"] = summary["created_at"].astimezone(UTC).isoformat()
        print(json.dumps(summaries))
    else:
        try:
            count = container.outbox_processor.process_pending()
        except Error:
            parser.exit(1, "Outbox processing failed: PostgreSQL unavailable or the operation failed.\n")
        print(f"Processed outbox messages: {count}")


if __name__ == "__main__":
    main()
