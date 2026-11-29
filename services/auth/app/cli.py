"""Administrative commands.

    python -m app.cli create-owner --email you@example.com --name "Anita"
    python -m app.cli reset-password --email you@example.com

The password is read from the OWNER_PASSWORD environment variable or prompted.
reset-password also clears a sign-in lockout and signs the account out everywhere.
"""

import argparse
import asyncio
import getpass
import os
import sys

from sqlalchemy import select, update

from memorial_common.db import Database, utcnow

from .config import get_settings
from .models import RefreshToken, User
from .passwords import hash_password


async def create_owner(email: str, name: str, password: str) -> int:
    settings = get_settings()
    if len(password) < settings.min_password_length:
        print(f"Password must be at least {settings.min_password_length} characters.", file=sys.stderr)
        return 2
    db = Database(settings.database_url)
    async with db.sessionmaker() as s:
        existing = (await s.execute(select(User).where(User.email == email.lower()))).scalar_one_or_none()
        if existing:
            existing.roles = ",".join(sorted(set(existing.role_list) | {"owner"}))
            existing.is_active = True
            print(f"{email} already existed; owner role granted.")
        else:
            s.add(User(email=email.lower(), display_name=name, password_hash=hash_password(password), roles="owner"))
            print(f"Owner account created for {email}.")
        await s.commit()
    await db.dispose()
    return 0


async def reset_password(email: str, password: str) -> int:
    settings = get_settings()
    if len(password) < settings.min_password_length:
        print(f"Password must be at least {settings.min_password_length} characters.", file=sys.stderr)
        return 2
    db = Database(settings.database_url)
    async with db.sessionmaker() as s:
        user = (await s.execute(select(User).where(User.email == email.lower()))).scalar_one_or_none()
        if not user:
            emails = (await s.execute(select(User.email).order_by(User.email))).scalars().all()
            print(f"No account for {email}. Accounts: {', '.join(emails) or 'none'}", file=sys.stderr)
            await db.dispose()
            return 1
        user.password_hash = hash_password(password)
        user.failed_logins = 0
        user.locked_until = None
        user.is_active = True
        await s.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
        await s.commit()
        print(f"Password reset for {user.email}; you can sign in now.")
    await db.dispose()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-owner")
    c.add_argument("--email", required=True)
    c.add_argument("--name", required=True)
    r = sub.add_parser("reset-password")
    r.add_argument("--email", required=True)
    args = parser.parse_args()
    if args.cmd == "create-owner":
        pw = os.environ.get("OWNER_PASSWORD") or getpass.getpass("Password: ")
        return asyncio.run(create_owner(args.email, args.name, pw))
    if args.cmd == "reset-password":
        pw = os.environ.get("OWNER_PASSWORD") or getpass.getpass("New password: ")
        return asyncio.run(reset_password(args.email, pw))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
