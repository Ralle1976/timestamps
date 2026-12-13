"""Demo-Seed v3: Exportlauf und Audit-Chain (MS 5, GoBD).

Ein abgeschlossener Exportlauf zeigt die Export-Oberflaeche mit echten
Daten. Die Audit-Eintraege ergeben eine verkettete Historie — die
Hash-Chain fuellt der DB-Trigger, hier entstehen nur die Zeilen.
"""
import hashlib
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import List, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.export_models import ExportJob
from app.models.mitarbeiter import Mitarbeiter
from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo


def _csv_inhalt(employees: List[Mitarbeiter], von: datetime, bis: datetime) -> str:
    """Kleine, echte SV-Pruef-Datei (fiktive Daten, Demo-Mandant)."""
    zeilen = [
        "Personalnummer;Nachname;Stunden",
    ]
    for mitarbeiter in employees:
        if mitarbeiter.stundenlohn_eur is None:
            continue
        stunden = Decimal("168.50")
        zeilen.append(
            f"{mitarbeiter.personalnummer};{mitarbeiter.name};{stunden}"
        )
    zeilen.append(f"# Zeitraum {von.date()} bis {bis.date()}")
    return "\n".join(zeilen) + "\n"


def _erster_des_monats(jahr: int, monat: int) -> datetime:
    """Erster Tag des Monats als UTC-Zeitpunkt (Monat 0 = Dezember des Vorjahres)."""
    jahr += (monat - 1) // 12
    monat = (monat - 1) % 12 + 1
    return datetime.combine(date(jahr, monat, 1), datetime.min.time(), tzinfo=timezone.utc)


async def seed_export_audit(
    db: AsyncSession,
    *,
    tenant: Tenant,
    employees: List[Mitarbeiter],
    today: date,
) -> Tuple[int, int]:
    """Legt einen abgeschlossenen Exportlauf und die Audit-Kette an."""
    if not employees:
        return 0, 0

    ersteller = employees[0]
    # Der Lauf betrifft den abgeschlossenen Vormonat — ein Exportlauf fuer
    # den laufenden Monat waere noch gar nicht abgeschlossen.
    monatsbeginn = _erster_des_monats(today.year, today.month - 1)
    monatsende = _erster_des_monats(today.year, today.month)

    erstellt_am = monatsende - timedelta(days=1, hours=2)
    inhalt = _csv_inhalt(employees, monatsbeginn, monatsende)
    pruefsumme = hashlib.sha256(inhalt.encode("utf-8")).hexdigest()

    # Die Exportdatei muss unter EXPORT_DIR liegen, sonst blockiert der
    # Download-Endpoint (app/api/v1/endpoints/export.py) den Pfad. Ohne
    # Mandanten-ID (Tests mit gefaekter Session) wird keine Datei geschrieben.
    dateipfad = None
    if tenant.id is not None:
        export_dir = Path(settings.EXPORT_DIR) / str(tenant.id)
        export_dir.mkdir(parents=True, exist_ok=True)
        dateipfad = export_dir / f"SV_PRUEFUNG_{monatsbeginn:%Y%m%d_%H%M%S}.csv"
        dateipfad.write_text(inhalt, encoding="utf-8")

    export = ExportJob(
        tenant_id=tenant.id,
        erstellt_von=ersteller.id,
        export_typ="SV_PRUEFUNG",
        zeitraum_von=monatsbeginn,
        zeitraum_bis=monatsende,
        format="CSV",
        status="COMPLETED",
        datei_pfad=str(dateipfad) if dateipfad else None,
        pruefsumme_sha256=pruefsumme,
        erstellt_am=erstellt_am,
        abgeschlossen_am=erstellt_am + timedelta(minutes=2),
    )
    db.add(export)
    await db.flush()

    audit = AuditRepo(db)
    eintraege = [
        ("demo_seed_mandant", "tenant", tenant.id, {"slug": tenant.slug}),
        ("demo_seed_export_create", "export_job", export.id, {"export_typ": "SV_PRUEFUNG"}),
        (
            "demo_seed_export_abgeschlossen",
            "export_job",
            export.id,
            {"status": "COMPLETED", "pruefsumme_sha256": pruefsumme},
        ),
    ]
    for aktion, entitaet_typ, entitaet_id, neuer_wert in eintraege:
        await audit.log(
            tenant_id=tenant.id,
            user_id=ersteller.id,
            aktion=aktion,
            entitaet_typ=entitaet_typ,
            entitaet_id=entitaet_id,
            neuer_wert=neuer_wert,
        )

    return 1, len(eintraege)
