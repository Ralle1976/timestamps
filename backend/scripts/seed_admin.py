"""Seed an initial tenant with an admin account for local or self-hosted setup.

Creates (idempotently — existing rows are skipped):
  - Tenant   slug="demo" (or --tenant-slug / SEED_TENANT_SLUG)
  - Admin    admin@demo.local (or --email / SEED_ADMIN_EMAIL), rolle="admin",
             erfasst_eigene_zeit=False, auth_user_id=None, password_hash from
             argv/env
  - Arbeitszeitkalender Mo-Fr, 40h/week (8h/day)

Usage (from backend):
    python scripts/seed_admin.py <password>
    SEED_ADMIN_PASSWORD=<password> python -m scripts.seed_admin
    SEED_ADMIN_PASSWORD=<password> python scripts/seed_admin.py \\
        --email admin@ihre-firma.de --tenant-slug meine-firma \\
        --tenant-name "Meine Firma GmbH" --name "Vorname Nachname"

The password is NEVER hardcoded — the script aborts without a password
(before touching the app config). DATABASE_URL / JWT_SECRET come from the
environment or a backend/.env file.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from decimal import Decimal
from pathlib import Path

# Allow direct execution (python scripts/seed_admin.py) without package context
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv  # noqa: E402 — must run before app.core.config

# loads no app config: the refusal below comes before any app import
from app.core.passwort_regel import MIN_PASSWORD_LENGTH, passwort_regel  # noqa: E402

DEMO_SLUG = "demo"
DEMO_TENANT_NAME = "Demo-Betrieb"
ADMIN_EMAIL = "admin@demo.local"
DEFAULT_ADMIN_NAME = "Demo Admin"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Legt Mandant, Erst-Admin und Standard-Arbeitszeitkalender idempotent an.",
    )
    parser.add_argument(
        "password_pos",
        nargs="?",
        default=None,
        help="Admin-Passwort (alternativ via --password oder SEED_ADMIN_PASSWORD)",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Admin-Passwort (alternativ via SEED_ADMIN_PASSWORD)",
    )
    parser.add_argument(
        "--email",
        default=os.environ.get("SEED_ADMIN_EMAIL", ADMIN_EMAIL),
        help=f"Admin-E-Mail (Default: {ADMIN_EMAIL} oder SEED_ADMIN_EMAIL)",
    )
    parser.add_argument(
        "--tenant-slug",
        default=os.environ.get("SEED_TENANT_SLUG", DEMO_SLUG),
        help=f"Mandanten-Slug (Default: {DEMO_SLUG} oder SEED_TENANT_SLUG)",
    )
    parser.add_argument(
        "--tenant-name",
        default=os.environ.get("SEED_TENANT_NAME", DEMO_TENANT_NAME),
        help=f"Mandanten-Name (Default: {DEMO_TENANT_NAME} oder SEED_TENANT_NAME)",
    )
    parser.add_argument(
        "--name",
        default=os.environ.get("SEED_ADMIN_NAME", DEFAULT_ADMIN_NAME),
        help=f"Anzeigename des Admins (Default: {DEFAULT_ADMIN_NAME} oder SEED_ADMIN_NAME)",
    )
    return parser.parse_args(argv)


def _split_name(full_name: str) -> tuple[str, str | None]:
    parts = full_name.strip().split(None, 1)
    if not parts:
        return "Admin", None
    if len(parts) == 1:
        return parts[0], None
    return parts[0], parts[1]


async def seed(
    password: str,
    *,
    email: str = ADMIN_EMAIL,
    tenant_slug: str = DEMO_SLUG,
    tenant_name: str = DEMO_TENANT_NAME,
    admin_name: str = DEFAULT_ADMIN_NAME,
) -> None:
    load_dotenv()  # picks up backend/.env if present; env vars win

    from sqlalchemy import select

    import app.models  # noqa: F401 — registers all tables on Base.metadata
    from app.core.security import hash_password
    from app.db.database import close_db, get_session_factory, init_db
    from app.models.arbeitszeitkalender import Arbeitszeitkalender
    from app.models.mitarbeiter import Mitarbeiter
    from app.models.tenant import Tenant
    from app.repositories.tenant_settings_repo import TenantSettingsRepo

    vorname, nachname = _split_name(admin_name)
    norm_email = email.strip().lower()
    norm_slug = tenant_slug.strip().lower()

    await init_db()
    factory = get_session_factory()
    try:
        async with factory() as session:
            tenant = (
                await session.execute(select(Tenant).where(Tenant.slug == norm_slug))
            ).scalars().first()
            if tenant is None:
                tenant = Tenant(name=tenant_name.strip(), slug=norm_slug)
                session.add(tenant)
                await session.flush()
                print(f"Created tenant '{norm_slug}' ({tenant.id})")
            else:
                print(f"Tenant '{norm_slug}' already exists — skipped")

            admin = (
                await session.execute(
                    select(Mitarbeiter).where(Mitarbeiter.email == norm_email)
                )
            ).scalars().first()
            if admin is None:
                admin = Mitarbeiter(
                    tenant_id=tenant.id,
                    email=norm_email,
                    name=admin_name.strip(),
                    vorname=vorname,
                    nachname=nachname,
                    rolle="admin",
                    erfasst_eigene_zeit=False,
                    auth_user_id=None,
                    password_hash=hash_password(password),
                )
                session.add(admin)
                print(f"Created admin '{norm_email}'")
            else:
                print(f"Admin '{norm_email}' already exists — skipped")

            kalender = (
                await session.execute(
                    select(Arbeitszeitkalender).where(
                        Arbeitszeitkalender.tenant_id == tenant.id
                    )
                )
            ).scalars().first()
            if kalender is None:
                kalender = Arbeitszeitkalender(
                    tenant_id=tenant.id,
                    arbeitstage="mo,di,mi,do,fr",
                    soll_wochenstunden=Decimal("40.00"),
                )
                session.add(kalender)
                print("Created Arbeitszeitkalender Mo-Fr, 40h/week")
            else:
                print("Arbeitszeitkalender already exists — skipped")

            settings_repo = TenantSettingsRepo(session)
            if await settings_repo.get(tenant_id=tenant.id) is None:
                await settings_repo.get_or_create(tenant_id=tenant.id)
                print("Created default TenantSettings")
            else:
                print("TenantSettings already exists — skipped")

            await session.commit()
    finally:
        await close_db()


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    password = args.password or args.password_pos or os.environ.get("SEED_ADMIN_PASSWORD")
    if not password:
        sys.exit(
            "Refusing to seed: pass the admin password as argv[1], --password, "
            "or via SEED_ADMIN_PASSWORD"
        )
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    try:
        passwort_regel(password)
    except ValueError as fehler:
        sys.exit(str(fehler))

    asyncio.run(
        seed(
            password,
            email=args.email,
            tenant_slug=args.tenant_slug,
            tenant_name=args.tenant_name,
            admin_name=args.name,
        )
    )


if __name__ == "__main__":
    main()
