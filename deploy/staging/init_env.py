"""Create new staging-only credentials without printing or overwriting them."""

import json
import os
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

path = Path(__file__).with_name(".staging.env")
one, two = str(uuid4()), str(uuid4())
identities = [
    {"id": str(uuid4()), "role": role, "kind": "user", "tenant_id": tenant, "token": token_urlsafe(32)}
    for role, tenant in (("writer", one), ("owner", one), ("owner", two))
]
try:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit("Staging credential file already exists; it was not changed.")
with os.fdopen(fd, "w") as secret:
    secret.write("BAIOS_STAGING_DB_PASSWORD=" + token_urlsafe(36) + "\n")
    secret.write("BAIOS_SANDBOX_IDENTITIES='" + json.dumps(identities, separators=(",", ":")) + "'\n")
print("Created local staging credentials. Do not commit or share the file.")
