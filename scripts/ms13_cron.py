#!/usr/bin/env python3
"""
MS 13 Cron: Pausenautomatik und Hinweis-Tagesdigest.

Aufruf (Arbeitsverzeichnis Repository-Root oder backend/):
    python -m scripts.ms13_cron pausen
        Pausenautomatik fuer alle Mandanten mit pause_automatisch, gestern..heute.
    python -m scripts.ms13_cron hinweise
        Tagesdigest an jeden Mandanten-Admin - nur wenn Hinweise offen sind.

Beide Laeufe sind idempotent: die Pausenautomatik rechnet den Fehlbedarf aus den
vorhandenen Stempeln (ein zweiter Lauf findet nichts), der Digest liest nur.
Ein Fehler je Mandant bricht den Lauf nicht ab; der Exit-Code ist 1, sobald
mindestens ein Mandant gescheitert ist.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

_ROOT_DIR = Path(__file__).resolve().parents[1]
for _candidate in (_ROOT_DIR / "backend", _ROOT_DIR):
    if (_candidate / "app").is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from sqlalchemy import select  # noqa: E402

from app.db.database import close_db, get_session_factory, init_db  # noqa: E402
from app.models.tenant import Tenant, TenantSettings  # noqa: E402
from app.repositories.hinweis_repo import HinweisRepo  # noqa: E402
from app.services.hinweis_mail_service import (  # noqa: E402
    HinweisMailNichtKonfiguriert,
    HinweisMailService,
)
from app.services.hinweis_service import HinweisService  # noqa: E402
from app.services.pausen_automatik_service import PausenAutomatikService  # noqa: E402
from app.utils.schichtpaarung import LOKALE_ZEITZONE  # noqa: E402


def _heute():
    return datetime.now(LOKALE_ZEITZONE).date()


async def _pausen(session_factory) -> int:
    """Runs the break automation for every tenant that activated it."""
    fehler = 0
    async with session_factory() as db:
        tenant_ids = list(
            (
                await db.execute(
                    select(TenantSettings.tenant_id).where(
                        TenantSettings.pause_automatisch.is_(True)
                    )
                )
            ).scalars().all()
        )
    for tenant_id in tenant_ids:
        async with session_factory() as db:
            try:
                heute = _heute()
                ergebnis = await PausenAutomatikService(db).ergaenze_fuer_zeitraum(
                    tenant_id=tenant_id,
                    von=heute - timedelta(days=1),
                    bis=heute,
                )
                await db.commit()
                print(
                    f"{tenant_id}: {ergebnis.gepruefte_tage} Tage geprueft, "
                    f"{len(ergebnis.ergaenzt)} Pausen ergaenzt, "
                    f"{len(ergebnis.uebersprungen)} uebersprungen"
                )
            except Exception as exc:  # one tenant must not stop the run
                await db.rollback()
                fehler += 1
                print(f"{tenant_id}: FEHLER {exc}", file=sys.stderr)
    return fehler


async def _hinweise(session_factory) -> int:
    """Sends the daily digest to each tenant admin, only if hints are open."""
    fehler = 0
    async with session_factory() as db:
        tenant_ids = list(
            (await db.execute(select(Tenant.id))).scalars().all()
        )
    for tenant_id in tenant_ids:
        async with session_factory() as db:
            try:
                admins = await HinweisRepo(db).aktive_admins(tenant_id=tenant_id)
                if not admins:
                    continue
                offene, _ = await HinweisService(db).sammle(
                    tenant_id=tenant_id, user_id=admins[0][0], rolle="admin"
                )
                if not offene:
                    continue
                print(f"{tenant_id}: {len(offene)} Hinweise offen")
                for admin_id, email in admins:
                    await HinweisMailService(db).sende_uebersicht(
                        tenant_id=tenant_id,
                        user_id=admin_id,
                        rolle="admin",
                        email=email,
                    )
                await db.commit()
            except HinweisMailNichtKonfiguriert as exc:
                await db.rollback()
                fehler += 1
                print(f"{tenant_id}: Mail nicht konfiguriert ({exc})", file=sys.stderr)
            except Exception as exc:
                await db.rollback()
                fehler += 1
                print(f"{tenant_id}: FEHLER {exc}", file=sys.stderr)
    return fehler


async def main(aktion: str) -> int:
    await init_db()
    try:
        session_factory = get_session_factory()
        fehler = await (_pausen if aktion == "pausen" else _hinweise)(session_factory)
    finally:
        await close_db()
    return 1 if fehler else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="TimeStamps MS 13 Cron")
    parser.add_argument("aktion", choices=("pausen", "hinweise"))
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.aktion)))
