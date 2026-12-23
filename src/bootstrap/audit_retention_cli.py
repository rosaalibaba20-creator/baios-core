"""CLI for dry-run-by-default retention of non-personal access audit logs.

Implements the owner-approved 12-month retention limit for
``baios_access_audit`` recorded in ``docs/L4_HUMAN_ACTIONS_FA.md``.
``baios_tenant_audit`` currently has no timestamp column and is not touched
by this tool.
"""

import argparse
import json
from datetime import UTC

from psycopg import Error, OperationalError

from bootstrap.container import Container
from infrastructure.security.access_audit_repository import AUDIT_RETENTION_DAYS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Count or purge expired non-personal access audit logs"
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

    try:
        container = Container(backend="postgresql")
    except ValueError:
        print(json.dumps({"error": "database_not_configured"}))
        return 1

    try:
        audit = container.repository_provider.access_audit_repository
        result = audit.purge_expired(
            retention_days=args.retention_days,
            apply=args.apply,
        )
        payload = {
            **result,
            "cutoff": result["cutoff"].astimezone(UTC).isoformat(),
        }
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
