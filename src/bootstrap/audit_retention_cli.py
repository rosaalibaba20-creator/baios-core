"""CLI for dry-run-by-default retention of non-personal audit logs.

Implements the owner-approved 12-month retention limit recorded in
``docs/L4_HUMAN_ACTIONS_FA.md`` for ``baios_access_audit`` (default scope)
and, when explicitly requested with ``--scope tenant`` or ``--scope all``,
``baios_tenant_audit``.
"""

import argparse
import json
from datetime import UTC
from uuid import UUID

from psycopg import Error, OperationalError

from bootstrap.container import Container
from infrastructure.security.access_audit_repository import AUDIT_RETENTION_DAYS
from infrastructure.tenancy.postgres import purge_expired_tenant_audit


def _run_access(container: Container, retention_days: int, apply: bool) -> dict:
    audit = container.repository_provider.access_audit_repository
    result = audit.purge_expired(retention_days=retention_days, apply=apply)
    return {
        **result,
        "cutoff": result["cutoff"].astimezone(UTC).isoformat(),
    }


def _run_tenant(
    container: Container,
    retention_days: int,
    apply: bool,
    tenant_id: UUID | None,
) -> dict:
    session = container.database_provider.session
    result = container.unit_of_work.run(
        lambda: purge_expired_tenant_audit(
            session,
            retention_days=retention_days,
            apply=apply,
            tenant_id=tenant_id,
        )
    )
    return {**result, "dry_run": not result["applied"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Count or purge expired non-personal audit logs",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--scope",
        choices=("access", "tenant", "all"),
        default="access",
        help="Audit table scope to inspect or purge (default: access)",
    )
    parser.add_argument(
        "--tenant-id",
        type=UUID,
        help="Optional non-zero tenant UUID filter for --scope tenant or --scope all",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=AUDIT_RETENTION_DAYS,
        help="Maximum age in days to retain (default: 365)",
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if args.retention_days < 1:
        parser.error("--retention-days must be a positive integer")
    if args.tenant_id is not None:
        if args.scope == "access":
            parser.error("--tenant-id requires --scope tenant or --scope all")
        if args.tenant_id.int == 0:
            parser.error("--tenant-id must be a non-zero UUID")

    try:
        container = Container(backend="postgresql")
    except ValueError:
        print(json.dumps({"error": "database_not_configured"}))
        return 1

    try:
        if args.scope == "access":
            payload = _run_access(container, args.retention_days, args.apply)
        elif args.scope == "tenant":
            payload = _run_tenant(
                container, args.retention_days, args.apply, args.tenant_id
            )
        else:
            def run_all():
                access = _run_access(container, args.retention_days, args.apply)
                tenant = purge_expired_tenant_audit(
                    container.database_provider.session,
                    retention_days=args.retention_days,
                    apply=args.apply,
                    tenant_id=args.tenant_id,
                )
                return {
                    "dry_run": not args.apply,
                    "retention_days": args.retention_days,
                    "access_audit": access,
                    "tenant_audit": {**tenant, "dry_run": not tenant["applied"]},
                }

            payload = (
                container.unit_of_work.run(run_all)
                if args.apply
                else run_all()
            )
        print(json.dumps(payload, ensure_ascii=False))
        return 0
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
