"""Seed a demo tenant with an admin account for local development.

Creates (idempotently — existing rows are skipped):
  - Tenant   slug="demo", name="Demo-Betrieb"
  - Admin    admin@demo.local, rolle="admin", auth_user_id=None,
             password_hash from argv/env
  - Arbeitszeitkalender Mo-Fr, 40h/week (8h/day)

Usage (from zeitralle/backend):
    python scripts/seed_admin.py <password>
    SEED_ADMIN_PASSWORD=<password> python -m scripts.seed_admin

The password is NEVER hardcoded — the script aborts without argv[1] or
SEED_ADMIN_PASSWORD (before touching the app config). DATABASE_URL /
JWT_SECRET come from the environment or a backend/.env file.
"""
import asyncio
import os
import sys
from decimal import Decimal
from pathlib import Path

# Allow direct execution (python scripts/seed_admin.py) without package context
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv  # noqa: E402 — must run before app.core.config

DEMO_SLUG = "demo"
ADMIN_EMAIL = "admin@demo.local"
MIN_PASSWORD_LENGTH = 8


def _read_password() -> str | None:
    if len(sys.argv) > 1:
        return sys.argv[1]
    return os.environ.get("SEED_ADMIN_PASSWORD")


async def seed(password: str) -> None:
    load_dotenv()  # picks up backend/.env if present; env vars win

    from sqlalchemy import select

    import app.models  # noqa: F401 — registers all tables on Base.metadata
    from app.core.security import hash_password
    from app.db.database import close_db, get_session_factory, init_db
    from app.models.arbeitszeitkalender import Arbeitszeitkalender
    from app.models.mitarbeiter import Mitarbeiter
    from app.models.tenant import Tenant

    await init_db()
    factory = get_session_factory()
    async with factory() as session:
        tenant = (
            await session.execute(select(Tenant).where(Tenant.slug == DEMO_SLUG))
        ).scalars().first()
        if tenant is None:
            tenant = Tenant(name="Demo-Betrieb", slug=DEMO_SLUG)
            session.add(tenant)
            await session.flush()
            print(f"Created tenant '{DEMO_SLUG}' ({tenant.id})")
        else:
            print(f"Tenant '{DEMO_SLUG}' already exists — skipped")

        admin = (
            await session.execute(
                select(Mitarbeiter).where(Mitarbeiter.email == ADMIN_EMAIL)
            )
        ).scalars().first()
        if admin is None:
            admin = Mitarbeiter(
                tenant_id=tenant.id,
                email=ADMIN_EMAIL,
                name="Demo Admin",
                vorname="Demo",
                nachname="Admin",
                rolle="admin",
                auth_user_id=None,
                password_hash=hash_password(password),
            )
            session.add(admin)
            print(f"Created admin '{ADMIN_EMAIL}'")
        else:
            print(f"Admin '{ADMIN_EMAIL}' already exists — skipped")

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

        await session.commit()
    await close_db()


def main() -> None:
    password = _read_password()
    if not password:
        sys.exit(
            "Refusing to seed: pass the admin password as argv[1] "
            "or via SEED_ADMIN_PASSWORD"
        )
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")

    asyncio.run(seed(password))


if __name__ == "__main__":
    main()
