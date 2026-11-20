import argparse
import json

from bootstrap.container import Container
from infrastructure.database.schemas.postgres_schema import initialize_postgres_schema


def main():
    parser = argparse.ArgumentParser(description="Manage BAIOS PostgreSQL storage")
    parser.add_argument("command", choices=("init-db", "process-outbox", "outbox-status"))
    args = parser.parse_args()
    container = Container(backend="postgresql")

    if args.command == "init-db":
        session = container.database_provider.session
        container.unit_of_work.run(lambda: initialize_postgres_schema(session))
        print("BAIOS tables are ready.")
    elif args.command == "outbox-status":
        print(json.dumps(container.outbox_repository.get_status_counts()))
    else:
        count = container.outbox_processor.process_pending()
        print(f"Processed outbox messages: {count}")


if __name__ == "__main__":
    main()
