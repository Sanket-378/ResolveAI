"""Create the first administrator from environment variables.

Required variables: ADMIN_FULL_NAME, ADMIN_EMAIL, ADMIN_PASSWORD.
The password is never printed or stored in source control.
"""

from __future__ import annotations

import os
import sys

from app.services.auth_service import create_user


def main() -> int:
    name = os.getenv("ADMIN_FULL_NAME", "").strip()
    email = os.getenv("ADMIN_EMAIL", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not name or not email or not password:
        print("Set ADMIN_FULL_NAME, ADMIN_EMAIL, and ADMIN_PASSWORD before running this command.", file=sys.stderr)
        return 2
    if len(password) < 12:
        print("ADMIN_PASSWORD must contain at least 12 characters.", file=sys.stderr)
        return 2
    try:
        user = create_user(name, email, password, role="ADMIN")
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Created administrator account for {user.email} (id={user.id}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
