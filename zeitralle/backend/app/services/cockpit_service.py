"""TimeStamps Backend - Cockpit-Kennzahlen (MS 11), Orchestrierung

Sammelt die Kennzahlen, die eine Verwaltung morgens braucht, in EINEM
konsistenten Moment: Bestand, heutige Anwesenheit, offene Anträge und
Korrekturen, Monatsabschluss-Stufe, GoBD-Audit-Integrität, Überstunden,
Resturlaub, Export-Sperre und offene Hinweise.

Zwei Grundsätze:
- Tenant-scoped. Jede Abfrage filtert auf tenant_id; es gibt keinen
  mandantenübergreifenden Blick.
- Ausfallsicher. Eine Kennzahl, die nicht berechenbar ist (fehlende
  Tabelle, nicht installierte DB-Funktion), kippt nicht die ganze
  Antwort: ihr Name landet in ``fehler`` und der Wert bleibt leer.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Awaitable, Callable, List, Optional, TypeVar
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.cockpit import (
    AntragKpi,
    AuditKpi,
    CockpitKpiResponse,
    ExportKpi,
    HeuteKpi,
    HinweisKpi,
    KorrekturKpi,
    MitarbeiterKpi,
    MonatsabschlussKpi,
    UrlaubKpi,
)
from app.services import cockpit_kennzahlen as kennzahlen

logger = structlog.get_logger()

T = TypeVar("T")


async def _rollback(db: AsyncSession) -> None:
    """Lese-Transaktion zurueckrollen (best effort)."""
    try:
        await db.rollback()
    except Exception:  # pragma: no cover - ein Rollback-Fehler ist nicht heilbar
        logger.warning("cockpit_kpi_rollback_fehler")


async def _sicher(
    db: AsyncSession,
    fehler: List[str],
    name: str,
    abruf: Callable[[], Awaitable[T]],
    standardwert: T,
) -> T:
    """Kennzahl berechnen; Fehler sammeln statt die Antwort zu kippen.

    Nach einem DB-Fehler ist die Transaktion in PostgreSQL abgebrochen
    (25P02) — jede weitere Abfrage in derselben Session scheitert dann
    ebenfalls. Deshalb wird hier zurueckgerollt; der Endpoint liest nur,
    es geht nichts verloren.
    """
    try:
        return await abruf()
    except Exception as exc:  # noqa: BLE001 - eine Kennzahl darf den Rest nicht kippen
        await _rollback(db)
        logger.warning("cockpit_kpi_fehler", kennzahl=name, fehler=str(exc))
        fehler.append(name)
        return standardwert


async def cockpit_kpi(
    db: AsyncSession, tenant_id: UUID, *, user_id: UUID, rolle: Optional[str]
) -> CockpitKpiResponse:
    """Alle Cockpit-Kennzahlen in einem konsistenten Moment."""
    fehler: List[str] = []

    anwesenheit = await _sicher(
        db,
        fehler,
        "heute",
        lambda: kennzahlen._anwesenheit(db, tenant_id),
        kennzahlen.Anwesenheit(gekommen=0, gegangen=0, im_dienst=0, offene_schichten=0),
    )

    mitarbeiter = await _sicher(
        db,
        fehler,
        "mitarbeiter",
        lambda: kennzahlen.mitarbeiter_kpi(db, tenant_id, anwesenheit),
        MitarbeiterKpi(gesamt=0, aktiv=0, heute_im_dienst=0, heute_offen=0),
    )
    heute = await _sicher(
        db,
        fehler,
        "heute",
        lambda: kennzahlen.heute_kpi(anwesenheit),
        HeuteKpi(gekommen=0, gegangen=0, offene_schichten=0),
    )
    antrage = await _sicher(
        db,
        fehler,
        "antraege",
        lambda: kennzahlen.antrag_kpi(db, tenant_id),
        AntragKpi(offen=0, krank=0),
    )
    korrekturen = await _sicher(
        db,
        fehler,
        "korrekturen",
        lambda: kennzahlen.korrektur_kpi(db, tenant_id),
        KorrekturKpi(offen=0, rueckfrage=0),
    )
    monatsabschluss = await _sicher(
        db,
        fehler,
        "monatsabschluss",
        lambda: kennzahlen.monatsabschluss_kpi(db, tenant_id),
        MonatsabschlussKpi(stufe="keine", stufe_nummer=0, abgeschlossen=0, gesamt=0),
    )
    audit = await _sicher(
        db,
        fehler,
        "audit",
        lambda: kennzahlen.audit_kpi(db, tenant_id),
        AuditKpi(integritaet_prozent=0.0, eintraege=0),
    )
    ueberstunden = await _sicher(
        db, fehler, "ueberstunden", lambda: kennzahlen.ueberstunden_stunden(db, tenant_id), 0.0
    )
    urlaub = await _sicher(
        db,
        fehler,
        "urlaub",
        lambda: kennzahlen.urlaub_kpi(db, tenant_id),
        UrlaubKpi(offene_antraege_tage=0.0, resturlaub_tage=0.0),
    )
    export = await _sicher(
        db,
        fehler,
        "export",
        lambda: kennzahlen.export_kpi(db, tenant_id),
        ExportKpi(gesperrt=False, letzter_lauf=None),
    )
    hinweise = await _sicher(
        db,
        fehler,
        "hinweise",
        lambda: kennzahlen.hinweis_kpi(db, tenant_id, user_id=user_id, rolle=rolle),
        HinweisKpi(offen=0),
    )

    return CockpitKpiResponse(
        stand=datetime.now(timezone.utc),
        mitarbeiter=mitarbeiter,
        heute=heute,
        antraege=antrage,
        korrekturen=korrekturen,
        monatsabschluss=monatsabschluss,
        audit=audit,
        ueberstunden_stunden=ueberstunden,
        urlaub=urlaub,
        export=export,
        hinweise=hinweise,
        fehler=fehler,
    )
