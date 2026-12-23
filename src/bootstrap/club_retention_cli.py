"""CLI for PII-free tenant club retention status and explicit deletion execution.

Implements the owner-approved retention/deletion policy recorded in
``docs/L4_HUMAN_ACTIONS_FA.md`` (2026-12-23):

- ``status`` prints aggregate counts only (zero PII, zero member IDs).
- ``execute-deletion`` defaults to dry-run; identifiers are anonymized
  (``mobile=NULL``, ``first_name=NULL``) only when ``--apply`` is explicitly
  passed. Aggregate activity rows and non-identifying UUIDs stay intact for
  shop accounting.
"""

import argparse
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from psycopg import Error, OperationalError

from application.use_cases.customer_club import CustomerClub, MemberNotFound
from application.use_cases.tenant_consent import (
    ConsentConflict,
    DeletionRequestNotFound,
    TenantConsent,
)
from bootstrap.container import Container
from infrastructure.tenancy.customer_club import (
    PostgresTenantClubRepository,
    TenantClubOutbox,
)
from shared.tenant_context import TenantContext


def _serialize(payload: dict[str, object]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in payload.items():
        if isinstance(value, UUID):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.astimezone(UTC).isoformat()
        else:
            result[key] = value
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Inspect tenant club retention counts, execute approved deletion "
            "requests, and anonymize inactive members"
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "command", choices=("status", "execute-deletion", "anonymize-inactive")
    )
    parser.add_argument("--tenant-id", type=UUID, required=True)
    parser.add_argument("--actor-id", type=UUID, required=True)
    parser.add_argument("--operation-id", type=UUID)
    parser.add_argument("--apply", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.tenant_id.int == 0:
        parser.error("--tenant-id must be a non-zero UUID")
    if args.actor_id.int == 0:
        parser.error("--actor-id must be a non-zero UUID")
    if args.operation_id is not None and args.operation_id.int == 0:
        parser.error("--operation-id must be a non-zero UUID")
    if args.command == "execute-deletion" and args.operation_id is None:
        parser.error("execute-deletion requires --operation-id")
    if args.command != "execute-deletion" and args.operation_id is not None:
        parser.error("--operation-id is only accepted by execute-deletion")
    if args.command == "status" and args.apply:
        parser.error("--apply is only accepted by execute-deletion or anonymize-inactive")

    try:
        container = Container(backend="postgresql")
    except ValueError:
        print(json.dumps({"error": "database_not_configured"}))
        return 1

    try:
        context = TenantContext(args.tenant_id, args.actor_id)
        repository = PostgresTenantClubRepository(
            container.database_provider.session, context
        )
        club = CustomerClub(
            repository,
            container.unit_of_work,
            TenantClubOutbox(repository.scope, context.tenant_id),
        )
        lifecycle = TenantConsent(club)
        if args.command == "status":
            print(json.dumps(_serialize(lifecycle.retention_summary()), ensure_ascii=False))
            return 0
        if args.command == "anonymize-inactive":
            outcome = lifecycle.anonymize_inactive_members(
                args.actor_id,
                uuid4(),
                apply=args.apply,
            )
            print(json.dumps(_serialize(outcome), ensure_ascii=False))
            return 0
        outcome = lifecycle.execute_deletion(
            args.operation_id,
            args.actor_id,
            uuid4(),
            apply=args.apply,
        )
        print(json.dumps(_serialize(outcome), ensure_ascii=False))
        return 0
    except DeletionRequestNotFound:
        print(json.dumps({"error": "deletion_request_not_found"}))
        return 1
    except MemberNotFound:
        print(json.dumps({"error": "club_member_not_found"}))
        return 1
    except ConsentConflict:
        print(json.dumps({"error": "consent_operation_conflict"}))
        return 1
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
