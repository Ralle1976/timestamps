"""Demo-Seed SüdWerk: Überstunden-Ampel, Konto-Bewegungen & ArbZG-Hinweis-Quittungen."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hinweis import HinweisQuittung
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.models.wave5 import KontoBewegung

from demo_seed_suedwerk.plan_2y import ZweiJahresPlan, _det_uuid


async def seed_ueberstunden_ampel(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    plan: ZweiJahresPlan,
) -> Dict[str, int]:
    """Erzeugt KontoBewegungen (Übertrag/Auszahlung/Korrektur) & HinweisQuittungen (Ampel)."""
    stamping = [e for e in employees if e.erfasst_eigene_zeit]
    if not stamping:
        return {"konto_bewegungen": 0, "hinweis_quittungen": 0, "gruen": 0, "gelb": 0, "rot": 0}

    admin = next((e for e in employees if e.rolle == "admin"), employees[0])
    lohn = next((e for e in employees if e.rolle == "sachbearbeiter_lohn"), admin)

    bewegungen = 0
    quittungen = 0
    ampel_counts = {"gruen": 0, "gelb": 0, "rot": 0}

    for idx, emp in enumerate(stamping):
        # Jahresübertrag 2025 -> 2026 für jedes 2. Konto
        if idx % 2 == 0:
            db.add(
                KontoBewegung(
                    id=_det_uuid(f"kb-uebertrag-2026-{emp.id}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    konto_typ="ueberstunden",
                    vorgangsart="uebertrag",
                    betrag=Decimal("18.50") if idx % 6 == 0 else Decimal("8.00"),
                    periode_jahr=2026,
                    periode_monat=1,
                    gueltig_am=date(2026, 1, 1),
                    grund="Jahresübertrag Zeitkonto 2025 -> 2026",
                    actor_user_id=lohn.id,
                )
            )
            bewegungen += 1

        # Urlaubsübertrag 2025 -> 2026
        if idx % 4 == 0:
            db.add(
                KontoBewegung(
                    id=_det_uuid(f"kb-urlaub-ueb-{emp.id}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    konto_typ="urlaub",
                    vorgangsart="uebertrag",
                    betrag=Decimal("2.50"),
                    periode_jahr=2026,
                    periode_monat=1,
                    gueltig_am=date(2026, 1, 1),
                    grund="Resturlaub-Übertrag 2025 (Verfall 31.03.2026)",
                    actor_user_id=lohn.id,
                )
            )
            bewegungen += 1

        # Ampel-Statusverteilung + Überstundenauszahlung für Gelb/Rot
        if idx % 10 == 0:
            ampel_counts["rot"] += 1
            db.add(
                KontoBewegung(
                    id=_det_uuid(f"kb-ausz-rot-{emp.id}"),
                    tenant_id=tenant.id,
                    user_id=emp.id,
                    konto_typ="ueberstunden",
                    vorgangsart="auszahlung",
                    betrag=Decimal("-24.00"),
                    periode_jahr=2026,
                    periode_monat=6,
                    gueltig_am=date(2026, 6, 30),
                    grund="Teilauszahlung Überstundenabbau (Ampel Rot >60h)",
                    actor_user_id=lohn.id,
                )
            )
            bewegungen += 1
            q_ts = datetime.combine(max(date(2026, 1, 15), min(date.today() - timedelta(days=5), date(2026, 12, 1))), time(11, 0), tzinfo=timezone.utc)
            db.add(
                HinweisQuittung(
                    id=_det_uuid(f"hq-rot-{emp.id}"),
                    tenant_id=tenant.id,
                    schluessel=f"ampel-rot-{emp.personalnummer}",
                    regel="arbeitszeitkonto_schwelle_rot",
                    schwere="kritisch",
                    entitaet_typ="mitarbeiter",
                    entitaet_id=emp.id,
                    quittiert_von=admin.id,
                    quittiert_am=q_ts,
                    gueltig_bis=q_ts + timedelta(days=45),
                    grund="Freizeitausgleich-Plan für Montagespitze abgenommen",
                )
            )
            quittungen += 1
        elif idx % 5 == 0:
            ampel_counts["gelb"] += 1
            q_ts = datetime.combine(date(2026, 5, 10), time(9, 30), tzinfo=timezone.utc)
            db.add(
                HinweisQuittung(
                    id=_det_uuid(f"hq-gelb-{emp.id}"),
                    tenant_id=tenant.id,
                    schluessel=f"ampel-gelb-{emp.personalnummer}",
                    regel="arbeitszeitkonto_schwelle_gelb",
                    schwere="warnung",
                    entitaet_typ="mitarbeiter",
                    entitaet_id=emp.id,
                    quittiert_von=admin.id,
                    quittiert_am=q_ts,
                    gueltig_bis=q_ts + timedelta(days=30),
                    grund="Abfeiern im Folgemonat über Schichtplan eingeplant",
                )
            )
            quittungen += 1
        else:
            ampel_counts["gruen"] += 1

    await db.flush()
    return {
        "konto_bewegungen": bewegungen,
        "hinweis_quittungen": quittungen,
        **ampel_counts,
    }
