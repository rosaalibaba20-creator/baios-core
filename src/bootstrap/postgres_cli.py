import argparse
import json

from bootstrap.container import Container
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema


def main():
    parser = argparse.ArgumentParser(description="Manage BAIOS PostgreSQL storage")
    parser.add_argument(
        "command", choices=("init-db", "process-outbox", "outbox-status", "outbox-requeue")
    )
    parser.add_argument("--message-id")
    args = parser.parse_args()
    if args.command == "outbox-requeue":
        if not args.message_id or not args.message_id.strip():
            parser.error("outbox-requeue requires a non-empty --message-id")
    elif args.message_id is not None:
        parser.error("--message-id is only accepted by outbox-requeue")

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
    else:
        count = container.outbox_processor.process_pending()
        print(f"Processed outbox messages: {count}")


if __name__ == "__main__":
    main()
