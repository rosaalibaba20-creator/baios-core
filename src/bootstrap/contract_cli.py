"""Run the Contract Sandbox against a configured PostgreSQL database."""

import argparse
import json
import sys

from psycopg import Error

from application.commands.create_contract import CreateContractCommand
from application.use_cases.create_contract import ContractCreationConflict
from bootstrap.container import Container
from domains.contracts.entities.contract import ContractValidationError
from shared.result import Failure


def main(argv=None):
    parser = argparse.ArgumentParser(description="Create and read BAIOS Sandbox contracts")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Store a contract and its Outbox event")
    read = commands.add_parser("get", help="Read a stored contract by ID")
    for command in (create, read):
        command.add_argument("--contract-id", required=True)
    create.add_argument("--customer-id", required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--start-date", required=True)
    create.add_argument("--end-date", required=True)
    args = parser.parse_args(argv)

    try:
        container = Container(backend="postgresql")
    except ValueError:
        return _report_error(1, "database_not_configured")

    try:
        if args.command == "create":
            contract = container.create_contract_handler.handle(
                CreateContractCommand(
                    contract_id=args.contract_id,
                    customer_id=args.customer_id,
                    title=args.title,
                    start_date=args.start_date,
                    end_date=args.end_date,
                )
            )
        else:
            result = container.get_contract_use_case.lookup(args.contract_id)
            if isinstance(result, Failure):
                return _report_error(3, result.error)
            contract = result.value
    except ContractValidationError as error:
        return _report_error(2, "invalid_contract", detail=str(error))
    except ContractCreationConflict:
        return _report_error(4, "contract_conflict")
    except Error as error:
        return _report_error(1, "database_error", sqlstate=error.sqlstate)

    if contract is None:
        return _report_error(3, "contract_not_found")

    print(
        json.dumps(
            {
                "id": contract.id,
                "customer_id": contract.customer,
                "title": contract.title,
                "start_date": contract.start_date,
                "end_date": contract.end_date,
            },
            ensure_ascii=False,
        )
    )
    return 0


def _report_error(exit_code, error, **details):
    print(json.dumps({"error": error, **details}, ensure_ascii=False), file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
