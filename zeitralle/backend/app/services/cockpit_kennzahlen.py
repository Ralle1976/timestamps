"""TimeStamps Backend - Cockpit-Kennzahlen (MS 11), Berechnungsteil

Je Kennzahl eine Funktion, tenant-scoped. Der Orchestrator
(cockpit_service.py) faengt Fehler je Kennzahl ab, damit eine nicht
berechenbare Kennzahl nicht die ganze Antwort kippt.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, Optional, Tuple
from uuid import UUID

from sqlalchemy import distinct, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.antrag import Antrag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.audit_log import AuditLog
from app.models.export_models import ExportJob
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.mitarbeiter import Mitarbeiter
from app.models.monatsabschluss import Monatsabschluss
from app.models.urlaubskonto import Urlaubskonto
from app.models.zeiteintrag import Zeiteintrag
from app.schemas.cockpit import (
    AntragKpi,
    AuditKpi,
    ExportKpi,
    HeuteKpi,
    HinweisKpi,
    KorrekturKpi,
    MitarbeiterKpi,
    MonatsabschlussKpi,
    UrlaubKpi,
)
from app.utils.schichtpaarung import LOKALE_ZEITZONE

# Stufen des 3-Stufen-Monatsabschlusses (MS 12), aufsteigend.
STUFEN_NUMMER = {"keine": 0, "mitarbeiter": 1, "vorgesetzt": 2, "lohn": 3}
STUFE_TEXT = {0: "keine", 1: "mitarbeiter", 2: "vorgesetzt", 3: "lohn"}

# Antragsstatus, die einen aktiven Urlaub/Krankheit belegen.
AKTIVE_ANTRAGSSTATUS = ("offen", "genehmigt", "angezeigt")

# Die Audit-Integritaetspruefung hasht jede Audit-Zeile des Mandanten. Fuer
# das Cockpit wird der Wert deshalb kurz gehalten.
AUDIT_CACHE_SECONDS = 300

# tenant_id -> (ablaufzeit monoton, integritaet_prozent, eintraege)
_audit_cache: Dict[UUID, Tuple[float, float, int]] = {}


def heute() -> date:
    """Heutiges Kalenderdatum in Ortszeit (Europe/Berlin)."""
    return datetime.now(timezone.utc).astimezone(LOKALE_ZEITZONE).date()


def _monatsbeginn() -> date:
    tag = heute()
    return date(tag.year, tag.month, 1)


def _monatsgrenze(jahr: int, monat: int, *, start: bool) -> datetime:
    """Erster Tag des Monats oder erster Tag des Folgemonats (UTC)."""
    if not start:
        jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
    return datetime.combine(date(jahr, monat, 1), datetime.min.time(), tzinfo=timezone.utc)


@dataclass(frozen=True)
class Anwesenheit:
    """Stempelereignisse des heutigen Tages, aggregiert."""

    gekommen: int
    gegangen: int
    im_dienst: int
    offene_schichten: int


async def _anwesenheit(db: AsyncSession, tenant_id: UUID) -> Anwesenheit:
    """Kommen/Gehen des heutigen Tages (Ortszeit-Tagesfenster)."""
    tag = heute()
    # Tagesende als lokaler Tagesbeginn des Folgetags: an den Umstellungstagen
    # ist das 23 oder 25 Stunden, nicht 24 (Europe/Berlin).
    tagesbeginn = datetime.combine(tag, datetime.min.time(), tzinfo=LOKALE_ZEITZONE)
    tagesende = datetime.combine(
        tag + timedelta(days=1), datetime.min.time(), tzinfo=LOKALE_ZEITZONE
    )

    async def _zaehle(typ: str) -> int:
        return int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(Zeiteintrag)
                    .where(
                        Zeiteintrag.tenant_id == tenant_id,
                        Zeiteintrag.typ == typ,
                        Zeiteintrag.is_storniert.is_(False),
                        Zeiteintrag.timestamp >= tagesbeginn,
                        Zeiteintrag.timestamp < tagesende,
                    )
                )
            ).scalar()
            or 0
        )

    gekommen = await _zaehle("kommen")
    gegangen = await _zaehle("gehen")

    im_dienst = int(
        (
            await db.execute(
                select(func.count(distinct(Zeiteintrag.user_id))).where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.typ == "kommen",
                    Zeiteintrag.is_storniert.is_(False),
                    Zeiteintrag.timestamp >= tagesbeginn,
                    Zeiteintrag.timestamp < tagesende,
                )
            )
        ).scalar()
        or 0
    )

    # Offene Schicht: heute gekommen, aber heute nicht gegangen.
    gegangen_ids = select(Zeiteintrag.user_id).where(
        Zeiteintrag.tenant_id == tenant_id,
        Zeiteintrag.typ == "gehen",
        Zeiteintrag.is_storniert.is_(False),
        Zeiteintrag.timestamp >= tagesbeginn,
        Zeiteintrag.timestamp < tagesende,
    )
    offene_schichten = int(
        (
            await db.execute(
                select(func.count(distinct(Zeiteintrag.user_id))).where(
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.typ == "kommen",
                    Zeiteintrag.is_storniert.is_(False),
                    Zeiteintrag.timestamp >= tagesbeginn,
                    Zeiteintrag.timestamp < tagesende,
                    ~Zeiteintrag.user_id.in_(gegangen_ids),
                )
            )
        ).scalar()
        or 0
    )

    return Anwesenheit(
        gekommen=gekommen,
        gegangen=gegangen,
        im_dienst=im_dienst,
        offene_schichten=offene_schichten,
    )


async def mitarbeiter_kpi(db: AsyncSession, tenant_id: UUID, anwesenheit: Anwesenheit) -> MitarbeiterKpi:
    gesamt = int(
        (
            await db.execute(
                select(func.count()).select_from(Mitarbeiter).where(Mitarbeiter.tenant_id == tenant_id)
            )
        ).scalar()
        or 0
    )
    aktiv = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Mitarbeiter)
                .where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.is_active.is_(True))
            )
        ).scalar()
        or 0
    )
    return MitarbeiterKpi(
        gesamt=gesamt,
        aktiv=aktiv,
        heute_im_dienst=anwesenheit.im_dienst,
        heute_offen=anwesenheit.offene_schichten,
    )


async def heute_kpi(anwesenheit: Anwesenheit) -> HeuteKpi:
    return HeuteKpi(
        gekommen=anwesenheit.gekommen,
        gegangen=anwesenheit.gegangen,
        offene_schichten=anwesenheit.offene_schichten,
    )


async def antrag_kpi(db: AsyncSession, tenant_id: UUID) -> AntragKpi:
    offen = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Antrag)
                .where(Antrag.tenant_id == tenant_id, Antrag.status == "offen")
            )
        ).scalar()
        or 0
    )
    krank = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Antrag)
                .where(
                    Antrag.tenant_id == tenant_id,
                    Antrag.typ == "krank",
                    Antrag.status.in_(AKTIVE_ANTRAGSSTATUS),
                )
            )
        ).scalar()
        or 0
    )
    return AntragKpi(offen=offen, krank=krank)


async def korrektur_kpi(db: AsyncSession, tenant_id: UUID) -> KorrekturKpi:
    offen = int(
        (
            await db.execute(
                select(func.count())
                .select_from(KorrekturAntrag)
                .where(KorrekturAntrag.tenant_id == tenant_id, KorrekturAntrag.status == "offen")
            )
        ).scalar()
        or 0
    )
    rueckfrage = int(
        (
            await db.execute(
                select(func.count())
                .select_from(KorrekturAntrag)
                .where(
                    KorrekturAntrag.tenant_id == tenant_id,
                    KorrekturAntrag.status == "rueckfrage",
                )
            )
        ).scalar()
        or 0
    )
    return KorrekturKpi(offen=offen, rueckfrage=rueckfrage)


async def monatsabschluss_kpi(db: AsyncSession, tenant_id: UUID) -> MonatsabschlussKpi:
    tag = heute()
    gesamt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(Mitarbeiter)
                .where(Mitarbeiter.tenant_id == tenant_id, Mitarbeiter.is_active.is_(True))
            )
        ).scalar()
        or 0
    )
    stufen = (
        await db.execute(
            select(Monatsabschluss.stufe).where(
                Monatsabschluss.tenant_id == tenant_id,
                Monatsabschluss.jahr == tag.year,
                Monatsabschluss.monat == tag.month,
            )
        )
    ).scalars().all()
    nummer = max((STUFEN_NUMMER.get(stufe, 0) for stufe in stufen), default=0)
    abgeschlossen = sum(1 for stufe in stufen if stufe == "lohn")
    return MonatsabschlussKpi(
        stufe=STUFE_TEXT[nummer],
        stufe_nummer=nummer,
        abgeschlossen=abgeschlossen,
        gesamt=gesamt,
    )


async def audit_kpi(db: AsyncSession, tenant_id: UUID) -> AuditKpi:
    """Audit-Chain-Integritaet aus der DB-Funktion, Eintraege aus der Tabelle.

    Die Integritaetspruefung hasht jede Audit-Zeile des Mandanten — sie ist
    damit so teuer wie der eigene Endpoint /audit/verify-integrity. Fuer ein
    Dashboard, das minuetlich laedt, wird der Wert deshalb kurz gehalten
    (AERUNG_SECONDS); der Endpoint selbst nutzt das Rate-Limit
    "audit_heavy".
    """
    eintraege = int(
        (
            await db.execute(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.tenant_id == tenant_id)
            )
        ).scalar()
        or 0
    )

    gecacht = _audit_cache.get(tenant_id)
    if gecacht is not None and gecacht[0] > time.monotonic():
        return AuditKpi(integritaet_prozent=gecacht[1], eintraege=gecacht[2])

    health = (
        await db.execute(
            text("""
                SELECT
                    total_entries,
                    valid_entries,
                    invalid_entries,
                    integrity_percentage
                FROM audit_log_health_check(:tenant_id)
            """),
            {"tenant_id": tenant_id},
        )
    ).mappings().first()
    if health is None:
        return AuditKpi(integritaet_prozent=0.0, eintraege=eintraege)

    prozent = round(float(health["integrity_percentage"]), 2)
    _audit_cache[tenant_id] = (time.monotonic() + AUDIT_CACHE_SECONDS, prozent, eintraege)
    return AuditKpi(integritaet_prozent=prozent, eintraege=int(health["total_entries"]))


async def ueberstunden_stunden(db: AsyncSession, tenant_id: UUID) -> float:
    """Netto-Ueberstunden des laufenden Monats (IST minus Soll)."""
    saldo = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(Arbeitszeitkonto.ist_stunden - Arbeitszeitkonto.soll_stunden),
                    0,
                )
            ).where(
                Arbeitszeitkonto.tenant_id == tenant_id,
                Arbeitszeitkonto.monat == _monatsbeginn(),
            )
        )
    ).scalar() or 0
    return round(float(Decimal(str(saldo))), 2)


async def urlaub_kpi(db: AsyncSession, tenant_id: UUID) -> UrlaubKpi:
    tag = heute()
    konten = (
        await db.execute(
            select(
                func.coalesce(func.sum(Urlaubskonto.jahresanspruch_tage), 0),
                func.coalesce(func.sum(Urlaubskonto.uebertrag_tage), 0),
                func.coalesce(func.sum(Urlaubskonto.verreichte_tage_snapshot), 0),
            ).where(Urlaubskonto.tenant_id == tenant_id, Urlaubskonto.jahr == tag.year)
        )
    ).one()
    anspruch, uebertrag, verreicht = (Decimal(str(wert or 0)) for wert in konten)

    offene_stunden = (
        await db.execute(
            select(func.coalesce(func.sum(Antrag.dauer_stunden), 0)).where(
                Antrag.tenant_id == tenant_id,
                Antrag.typ == "urlaub",
                Antrag.status == "offen",
            )
        )
    ).scalar() or 0

    return UrlaubKpi(
        offene_antraege_tage=round(float(Decimal(str(offene_stunden)) / Decimal(8)), 2),
        resturlaub_tage=round(float(anspruch + uebertrag - verreicht), 2),
    )


async def export_kpi(db: AsyncSession, tenant_id: UUID) -> ExportKpi:
    """Export-Sperre nach derselben Regel wie der Export-Endpoint (MS 5).

    Gesperrt heisst: fuer den laufenden Monat existiert bereits ein
    abgeschlossener Export — ein neuer Export braucht dann eine
    Vier-Augen-Wiedereroeffnung. Das ist die Regel aus
    app/api/v1/endpoints/export.py, nicht die Monatsfestschreibung.
    """
    tag = heute()
    monatsbeginn = _monatsgrenze(tag.year, tag.month, start=True)
    monatsende = _monatsgrenze(tag.year, tag.month, start=False)
    ueberlappend = int(
        (
            await db.execute(
                select(func.count())
                .select_from(ExportJob)
                .where(
                    ExportJob.tenant_id == tenant_id,
                    ExportJob.status == "COMPLETED",
                    ExportJob.zeitraum_von <= monatsende,
                    ExportJob.zeitraum_bis >= monatsbeginn,
                )
            )
        ).scalar()
        or 0
    )
    letzter_lauf = (
        await db.execute(
            select(func.max(ExportJob.abgeschlossen_am)).where(
                ExportJob.tenant_id == tenant_id,
                ExportJob.status == "COMPLETED",
            )
        )
    ).scalar()
    return ExportKpi(gesperrt=ueberlappend > 0, letzter_lauf=letzter_lauf)


async def hinweis_kpi(
    db: AsyncSession, tenant_id: UUID, *, user_id: UUID, rolle: Optional[str]
) -> HinweisKpi:
    """Offene Hinweise/Mahnwesen (MS 13) — rollenabhaengig gefiltert."""
    # Lokaler Import: hinweis_service importiert app.core.config, das wiederum
    # die Konfiguration laedt — ein Top-Level-Import wuerde beim App-Start
    # die Importreihenfolge festlegen.
    from app.services.hinweis_service import HinweisService

    zaehler = await HinweisService(db).zaehler(
        tenant_id=tenant_id, user_id=user_id, rolle=rolle
    )
    return HinweisKpi(offen=int(zaehler.get("warnung", 0)) + int(zaehler.get("kritisch", 0)))


async def alle_kennzahlen(
    db: AsyncSession, tenant_id: UUID, *, user_id: UUID, rolle: Optional[str]
) -> Tuple[
    MitarbeiterKpi,
    HeuteKpi,
    AntragKpi,
    KorrekturKpi,
    MonatsabschlussKpi,
    AuditKpi,
    float,
    UrlaubKpi,
    ExportKpi,
    HinweisKpi,
]:
    """Alle Einzelkennzahlen nacheinander berechnen (kein Fehler-Handling hier)."""
    anwesenheit = await _anwesenheit(db, tenant_id)
    return (
        await mitarbeiter_kpi(db, tenant_id, anwesenheit),
        await heute_kpi(anwesenheit),
        await antrag_kpi(db, tenant_id),
        await korrektur_kpi(db, tenant_id),
        await monatsabschluss_kpi(db, tenant_id),
        await audit_kpi(db, tenant_id),
        await ueberstunden_stunden(db, tenant_id),
        await urlaub_kpi(db, tenant_id),
        await export_kpi(db, tenant_id),
        await hinweis_kpi(db, tenant_id, user_id=user_id, rolle=rolle),
    )
