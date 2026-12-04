"""Create or safely reuse local staging credentials without printing values."""

import json
import os
import stat
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4


def validate_existing(path: Path) -> None:
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_uid != os.geteuid()
        or info.st_nlink != 1
        or info.st_size == 0
    ):
        raise ValueError("Existing staging file must be a nonempty owner-only regular file (0600, no links).")


def initialize(path: Path) -> bool:
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        validate_existing(path)
        return False

    with os.fdopen(fd, "w", encoding="utf-8") as secret:
        os.fchmod(secret.fileno(), 0o600)
        one, two = str(uuid4()), str(uuid4())
        identities = [
            {"id": str(uuid4()), "role": role, "kind": "user", "tenant_id": tenant, "token": token_urlsafe(32)}
            for role, tenant in (("writer", one), ("owner", one), ("owner", two))
        ]
        secret.write("BAIOS_STAGING_DB_PASSWORD=" + token_urlsafe(36) + "\n")
        secret.write("BAIOS_SANDBOX_IDENTITIES='" + json.dumps(identities, separators=(",", ":")) + "'\n")
    return True


if __name__ == "__main__":
    try:
        created = initialize(Path(__file__).with_name(".staging.env"))
    except ValueError as error:
        raise SystemExit(str(error)) from None
    except OSError:
        raise SystemExit("Unable to prepare the local staging file; check the host permissions.") from None
    print("Created private staging credentials." if created else "Reusing the private staging credential file unchanged.")
