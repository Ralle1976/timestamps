"""Disposable accounts for browser end-to-end tests.

Why dedicated accounts: the Playwright specs sign in through the real login
form, and the admin password should never leave the server for that. The
accounts live in the demo tenant and are deactivated again after the run:
one with the role "mitarbeiter" for the journeys, one with "admin" for the
admin-only pages (settings).

Usage (from backend, DATABASE_URL/JWT_SECRET from the environment):
    E2E_USER_PASSWORD=<password> python scripts/e2e_user.py create
    python scripts/e2e_user.py deactivate

"create" is idempotent: an existing account gets the new password and is
reactivated. "deactivate" also bumps token_version, so outstanding refresh
tokens stop working.
"""
import asyncio
import os
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# (email, display name, role)
KONTEN = (
    ("e2e@demo.local", "E2E Test", "mitarbeiter"),
    ("e2e-admin@demo.local", "E2E Admin", "admin"),
)
E2E_EMAIL = KONTEN[0][0]
DEMO_SLUG = os.environ.get("E2E_TENANT_SLUG", "demo")
MIN_PASSWORD_LENGTH = 8


async def _session():
    from app.db.database import get_session_factory, init_db

    await init_db()
    return get_session_factory()


async def create(password: str) -> None:
    from sqlalchemy import select

    import app.models  # noqa: F401 - registers all tables on Base.metadata
    from app.core.security import hash_password
    from app.db.database import close_db
    from app.models.mitarbeiter import Mitarbeiter
    from app.models.tenant import Tenant
    from app.repositories.tenant_settings_repo import TenantSettingsRepo

    async with (await _session())() as session:
        tenant = (
            await session.execute(select(Tenant).where(Tenant.slug == DEMO_SLUG))
        ).scalars().first()
        if tenant is None:
            sys.exit(f"tenant '{DEMO_SLUG}' does not exist - run seed_admin.py first")

        await TenantSettingsRepo(session).get_or_create(tenant_id=tenant.id)

        for email, name, rolle in KONTEN:
            user = (
                await session.execute(select(Mitarbeiter).where(Mitarbeiter.email == email))
            ).scalars().first()
            if user is None:
                user = Mitarbeiter(
                    tenant_id=tenant.id,
                    email=email,
                    name=name,
                    vorname="E2E",
                    nachname=name.removeprefix("E2E ").strip(),
                    rolle=rolle,
                    erfasst_eigene_zeit=(rolle != "admin"),
                    auth_user_id=None,
                )
                session.add(user)
                print(f"created e2e account '{email}' (role {rolle})")
            else:
                user.tenant_id = tenant.id
                user.rolle = rolle
                user.erfasst_eigene_zeit = rolle != "admin"
                print(f"e2e account '{email}' already exists - password reset")
            user.password_hash = hash_password(password)
            user.is_active = True
        await session.commit()
    await close_db()


async def deactivate() -> None:
    from sqlalchemy import select

    import app.models  # noqa: F401 - registers all tables on Base.metadata
    from app.db.database import close_db
    from app.models.mitarbeiter import Mitarbeiter

    async with (await _session())() as session:
        for email, _, _ in KONTEN:
            user = (
                await session.execute(select(Mitarbeiter).where(Mitarbeiter.email == email))
            ).scalars().first()
            if user is None:
                print(f"no e2e account '{email}' - nothing to do")
                continue
            user.is_active = False
            user.token_version = (user.token_version or 0) + 1
            print(f"deactivated e2e account '{email}'")
        await session.commit()
    await close_db()


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "create":
        password = os.environ.get("E2E_USER_PASSWORD")
        if not password:
            sys.exit("Refusing: pass the password via E2E_USER_PASSWORD")
        if len(password) < MIN_PASSWORD_LENGTH:
            sys.exit(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
        asyncio.run(create(password))
    elif mode == "deactivate":
        asyncio.run(deactivate())
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
