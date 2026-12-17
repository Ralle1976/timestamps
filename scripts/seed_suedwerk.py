#!/usr/bin/env python3
"""
SüdWerk Demo-Seed & Reset-Skript für 'SüdWerk Technik & Bau AG' (105 MA, 6 Abteilungen).

Erzeugt deterministische 2-Jahres-Daten (2025–2026) inklusive Planer 2.0,
Schichtplänen, >42d EFZG-Langzeitkrankmeldungen, Zeitkonten, Urlaub & Bautagebuch
als **externer Demo-Simulator** (isoliert in scripts/, ohne Produkt-Abhängigkeit).

Verwendung:
    python scripts/seed_suedwerk.py          # Idempotentes Seeding
    python scripts/seed_suedwerk.py --reset  # Mandant neu aufsetzen
    python scripts/seed_suedwerk.py --reset --years 2 --start-date 2025-01-01
"""
from __future__ import annotations

import argparse
import asyncio
import os
import secrets
import shutil
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Optional

_ROOT_DIR = Path(__file__).resolve().parents[1]
for _candidate in (_ROOT_DIR / "backend", _ROOT_DIR / "scripts", _ROOT_DIR):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from sqlalchemy import delete, select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.database import close_db, get_session_factory, init_db  # noqa: E402
from app.models.tenant import Tenant, TenantSettings  # noqa: E402
from app.services.branchen_presets import wende_preset_an  # noqa: E402
from app.services.demo_sandbox_bulk import delete_sandbox_bulk_dependencies  # noqa: E402
from app.services.demo_sandbox_orm import delete_sandbox_orm  # noqa: E402
from app.services.demo_sandbox_service import _dialect_name, _is_real_postgres_session  # noqa: E402

from demo_seed_suedwerk import (  # noqa: E402
    seed_suedwerk_auftraege,
    seed_suedwerk_fachdaten,
    seed_suedwerk_mitarbeiter,
    seed_suedwerk_qualifikationen,
)

DEMO_TENANT_SLUG = "suedwerk-technik-bau"
DEMO_TENANT_NAME = "SüdWerk Technik & Bau AG"


async def _reset_existing_tenant(db, existing_id) -> None:
    if _is_real_postgres_session(db):
        await delete_sandbox_bulk_dependencies(db, existing_id)
        await db.execute(delete(Tenant).where(Tenant.id == existing_id))
        await db.flush()
    else:
        await delete_sandbox_orm(db, existing_id, _dialect_name(db))
    for base_dir in (
        Path(settings.EXPORT_DIR) / str(existing_id),
        Path(settings.EXPORT_DIR).resolve().parent / "bauakte" / str(existing_id),
    ):
        shutil.rmtree(base_dir, ignore_errors=True)


async def seed_suedwerk(
    *,
    reset: bool = False,
    branche: Optional[str] = None,
    years: int = 2,
    start_date: date = date(2025, 1, 1),
    today: Optional[date] = None,
) -> Optional[Dict[str, Any]]:
    if settings.ENVIRONMENT == "production" or not settings.DEMO_MODE:
        raise RuntimeError(
            "Sicherheitsabbruch: seed_suedwerk.py darf nur bei DEMO_MODE=true und ENVIRONMENT!=production laufen."
        )

    demo_pw = os.environ.get("DEMO_SEED_PASSWORD") or secrets.token_urlsafe(24)
    pw_hash = hash_password(demo_pw)

    await init_db()
    try:
        return await _seed_suedwerk_session(
            get_session_factory(),
            pw_hash=pw_hash,
            reset=reset,
            branche=branche,
            years=years,
            start_date=start_date,
            today=today,
        )
    finally:
        await close_db()


async def _seed_suedwerk_session(
    session_factory,
    *,
    pw_hash: str,
    reset: bool = False,
    branche: Optional[str] = None,
    years: int = 2,
    start_date: date = date(2025, 1, 1),
    today: Optional[date] = None,
) -> Optional[Dict[str, Any]]:
    ref_today = today or date.today()
    async with session_factory() as db:
        existing = (
            await db.execute(select(Tenant).where(Tenant.slug == DEMO_TENANT_SLUG))
        ).scalar_one_or_none()

        if existing is not None:
            if not reset:
                print(f"Demo-Mandant '{DEMO_TENANT_SLUG}' existiert bereits (nutze --reset fuer Neuaufbau).")
                if branche is not None:
                    print("--branche wirkt nur beim Neuaufbau (mit --reset).")
                return None
            await _reset_existing_tenant(db, existing.id)

        tenant = Tenant(
            name=DEMO_TENANT_NAME,
            slug=DEMO_TENANT_SLUG,
            is_active=True,
            max_users=150,
            subscription_tier="enterprise",
        )
        db.add(tenant)
        await db.flush()

        settings_row = TenantSettings(
            tenant_id=tenant.id,
            mindestlohn_eur=Decimal("13.90"),
            gps_addon_aktiv=True,
            gps_modus="optional",
            gps_default_radius_green_m=100,
            gps_default_radius_yellow_m=300,
            gps_max_accuracy_m=150,
            gps_retention_days=90,
            gps_sichtbar_admin=True,
            gps_sichtbar_zentral_hr=True,
            gps_sichtbar_abteilungsleiter=True,
            gps_sichtbar_mitarbeiter_eigene=True,
            aussendienst_pro_aktiv=True,
        )
        wende_preset_an(settings_row, branche or "bau_handwerk")
        db.add(settings_row)
        await db.flush()

        qualifikationen = await seed_suedwerk_qualifikationen(db, tenant=tenant)
        employees, kolonnen, ma_summary = await seed_suedwerk_mitarbeiter(
            db,
            tenant=tenant,
            kolonnen=[],
            qualifikationen=qualifikationen,
            today=ref_today,
            pw_hash=pw_hash,
        )
        auftraege, auftrag_summary = await seed_suedwerk_auftraege(
            db, tenant=tenant, kolonnen=kolonnen, employees=employees
        )

        end_date = date(start_date.year + years - 1, 12, 31)
        suedwerk_summary = await seed_suedwerk_fachdaten(
            db,
            tenant=tenant,
            employees=employees,
            kolonnen=kolonnen,
            qualifikationen=qualifikationen,
            auftraege=auftraege,
            today=ref_today,
            start_date=start_date,
            end_date=end_date,
        )
        await db.commit()

        summary: Dict[str, Any] = {
            "tenant_id": str(tenant.id),
            "tenant_slug": tenant.slug,
            **ma_summary,
            **auftrag_summary,
            **suedwerk_summary,
        }
        print(
            f"Demo-Mandant '{DEMO_TENANT_NAME}' ({DEMO_TENANT_SLUG}) erfolgreich "
            f"{'zurückgesetzt und ' if reset else ''}geseedet: "
            f"{ma_summary['mitarbeiter']} MA, {ma_summary['kolonnen_gesamt']} Kolonnen, "
            f"{auftrag_summary['auftraege']} Aufträge, {suedwerk_summary['planer2_einsaetze']} Einsätze."
        )
        return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="SüdWerk Demo-Daten-Seeder (externer Simulator)")
    parser.add_argument("--reset", action="store_true", help="Demo-Mandant vor dem Seeding löschen")
    parser.add_argument(
        "--branche",
        choices=["bau_handwerk", "buero_agentur", "einzelbetrieb", "industrie_schicht", "gastro_pflege"],
        help="Branchen-Preset (Default: bau_handwerk)",
    )
    parser.add_argument("--years", type=int, default=2, help="Anzahl Jahre (Default: 2)")
    parser.add_argument("--start-date", type=date.fromisoformat, default=date(2025, 1, 1), help="Startdatum ISO")
    args = parser.parse_args()

    asyncio.run(
        seed_suedwerk(
            reset=args.reset,
            branche=args.branche,
            years=args.years,
            start_date=args.start_date,
        )
    )


if __name__ == "__main__":
    main()
