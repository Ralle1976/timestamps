"""Registry-Zugriff der BMF-Pauschalen: lesen mit Standard-Fallback, importieren, bestaetigen.

Jeder Lesezugriff laeuft in einem Savepoint. Ist die Registry nicht lesbar
(Tabelle fehlt, DB-Fehler, ungueltiger Eintrag), rechnet die Auswertung mit dem
mitgelieferten Standard weiter und meldet `fallback` - ein Export scheitert nie
an der Registry, aber der Hinweis sagt es dem Mandanten.
"""
import asyncio
import json
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import httpx
import structlog
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.bmf import BmfAktualitaetBestaetigung, BmfPauschalenVersion
from app.repositories.audit_repo import AuditRepo
from app.schemas.bmf import formatiere_dokumentfehler
from app.services.bmf_bewertung import (
    bewerte_zeitraum,
    version_fuer_datum,
    version_ist_wirksam_fuer_jahr,
)
from app.services.bmf_registry import (
    BERLIN_TZ,
    BMF_QUELLE_URL,
    Bestaetigung,
    BmfVersion,
    dokument_pruefen,
    pauschalen_als_dict,
    pruefsumme_berechnen,
    standard_version,
)

logger = structlog.get_logger()

_MAX_QUELLE_BYTES = 1_000_000
# alles, was ein Registry-Eintrag oder die Verbindung an Lesefehlern werfen kann
_LESEFEHLER = (SQLAlchemyError, ValueError, TypeError, KeyError, AttributeError)


class BmfSyncError(Exception):
    """Der Import/die Bestaetigung ist unzulaessig oder die Quelle nicht nutzbar."""

    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


async def lade_quelle(url: str) -> Any:
    """Laedt das JSON-Dokument einer https-Quelle (5 s je Schritt, 1 MB, keine Redirects)."""
    # ohne TLS waere der Tabellenstand auf dem Weg austauschbar
    if not url.startswith("https://"):
        raise BmfSyncError(
            "Die BMF-Quelle muss über https:// erreichbar sein (BMF_PAUSCHALEN_QUELLE_URL). "
            "Es wurde nichts geändert.",
            409,
        )
    roh = bytearray()
    try:
        async with asyncio.timeout(10.0):
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(5.0), follow_redirects=False
            ) as client:
                async with client.stream("GET", url) as antwort:
                    if antwort.status_code != 200:
                        raise BmfSyncError(
                            f"Die BMF-Quelle antwortet mit HTTP {antwort.status_code}. "
                            "Es wurde nichts geändert.",
                            502,
                        )
                    async for block in antwort.aiter_bytes():
                        roh.extend(block)
                        if len(roh) > _MAX_QUELLE_BYTES:
                            raise BmfSyncError("Die BMF-Quelle ist größer als 1 MB.", 502)
    except httpx.InvalidURL as exc:
        raise BmfSyncError(
            "Die konfigurierte BMF-Quelle ist keine gültige URL (BMF_PAUSCHALEN_QUELLE_URL). "
            "Es wurde nichts geändert.",
            409,
        ) from exc
    except (httpx.HTTPError, TimeoutError) as exc:
        raise BmfSyncError(
            "Die BMF-Quelle ist nicht erreichbar. Es wurde nichts geändert.", 502
        ) from exc
    try:
        return json.loads(roh)
    except ValueError as exc:
        raise BmfSyncError("Die BMF-Quelle liefert kein gültiges JSON.", 502) from exc


def heute() -> date:
    """Geschaeftszeit des Mandanten: derselbe Tag wie in den Auswertungs-Portfolio-Berichten."""
    return datetime.now(BERLIN_TZ).date()


def _version_aus_zeile(zeile: BmfPauschalenVersion) -> BmfVersion:
    return BmfVersion(
        kennung=zeile.kennung,
        gueltig_ab=zeile.gueltig_ab,
        stand_datum=zeile.stand_datum,
        quelle_hinweis=zeile.quelle_hinweis,
        quelle_url=zeile.quelle_url,
        quelle_typ=zeile.quelle_typ,
        pauschalen=tuple(dict(satz) for satz in zeile.pauschalen),
        pruefsumme=zeile.pruefsumme,
        importiert_am=zeile.importiert_am,
        importiert_von=str(zeile.importiert_von) if zeile.importiert_von else None,
    )


async def _lade_registry(
    db: AsyncSession, tenant_id: UUID
) -> Tuple[List[BmfVersion], List[BmfAktualitaetBestaetigung]]:
    """Standard + Eintraege des Mandanten; wirft, wenn die Registry nicht lesbar ist."""
    async with db.begin_nested():
        zeilen = (
            (
                await db.execute(
                    select(BmfPauschalenVersion).where(BmfPauschalenVersion.tenant_id == tenant_id)
                )
            )
            .scalars()
            .all()
        )
        bestaetigungen = (
            (
                await db.execute(
                    select(BmfAktualitaetBestaetigung).where(
                        BmfAktualitaetBestaetigung.tenant_id == tenant_id
                    )
                )
            )
            .scalars()
            .all()
        )
    return [standard_version()] + [_version_aus_zeile(zeile) for zeile in zeilen], list(bestaetigungen)


def _bestaetigung(eintrag: BmfAktualitaetBestaetigung) -> Bestaetigung:
    return Bestaetigung(
        jahr=eintrag.jahr,
        kennung=eintrag.kennung,
        pruefsumme=eintrag.pruefsumme,
        bestaetigt_am=eintrag.bestaetigt_am,
        bestaetigt_von=str(eintrag.bestaetigt_von) if eintrag.bestaetigt_von else None,
    )


async def _lese_mit_fallback(
    db: AsyncSession, tenant_id: UUID
) -> Tuple[List[BmfVersion], List[BmfAktualitaetBestaetigung], bool]:
    try:
        versionen, bestaetigungen = await _lade_registry(db, tenant_id)
        return versionen, bestaetigungen, False
    except _LESEFEHLER as exc:
        logger.warning("bmf_registry_not_readable", tenant_id=str(tenant_id), error=type(exc).__name__)
        return [standard_version()], [], True


async def aktualitaet_pruefen(
    db: AsyncSession,
    tenant_id: UUID,
    *,
    von: Optional[date] = None,
    bis: Optional[date] = None,
) -> Dict[str, Any]:
    """Zustand fuer den Zeitraum (ohne Angabe: heute) - fuer Auswertung, Export und GoBD-Doku."""
    stichtag = bis or heute()
    von_datum = von or stichtag
    versionen, eintraege, fallback = await _lese_mit_fallback(db, tenant_id)
    ergebnis = bewerte_zeitraum(von_datum, stichtag, versionen, [_bestaetigung(e) for e in eintraege])
    if fallback:
        ergebnis["fallback"] = True
        ergebnis["warnung"] = (
            "Hinweis: Die Registry der BMF-Pauschalen ist gerade nicht lesbar - "
            "Bestätigungen konnten nicht geprüft werden, es gilt der mitgelieferte Standard. "
            f"{ergebnis['warnung']}"
        )
    return ergebnis


def _version_info(version: BmfVersion) -> Dict[str, Any]:
    return {
        "kennung": version.kennung,
        "gueltig_ab": version.gueltig_ab.isoformat(),
        "stand_datum": version.stand_datum.isoformat(),
        "quelle_hinweis": version.quelle_hinweis,
        "quelle_url": version.quelle_url,
        "quelle_typ": version.quelle_typ,
        "pruefsumme": version.pruefsumme,
        "importiert_am": version.importiert_am.isoformat() if version.importiert_am else None,
        "ist_standard": version.quelle_typ == "fixture",
    }


async def pauschalen_stand(
    db: AsyncSession, tenant_id: UUID, *, bezugsdatum: Optional[date] = None
) -> Dict[str, Any]:
    """Tabelle, wirksamer Stand, alle Staende und Bestaetigungen fuer ein Bezugsdatum."""
    stichtag = bezugsdatum or heute()
    versionen, eintraege, fallback = await _lese_mit_fallback(db, tenant_id)
    bestaetigungen = [_bestaetigung(eintrag) for eintrag in eintraege]
    aktualitaet = bewerte_zeitraum(stichtag, stichtag, versionen, bestaetigungen)
    if fallback:
        aktualitaet["fallback"] = True
    version = version_fuer_datum(versionen, stichtag) or min(
        versionen, key=lambda v: (v.gueltig_ab, v.quelle_typ != "fixture")
    )
    pruefsummen = {v.kennung: v.pruefsumme for v in versionen}
    return {
        "bmf_aktualitaet": aktualitaet,
        "version": _version_info(version),
        "pauschalen": pauschalen_als_dict(version),
        "versionen": [
            _version_info(v)
            for v in sorted(versionen, key=lambda v: (v.gueltig_ab, v.quelle_typ == "fixture"))
        ],
        "bestaetigungen": [
            {
                "jahr": b.jahr,
                "kennung": b.kennung,
                "bestaetigt_am": b.bestaetigt_am.isoformat(),
                # entwertet, sobald der Stand unter dieser Kennung neu importiert wurde
                "gueltig": pruefsummen.get(b.kennung) == b.pruefsumme,
            }
            for b in sorted(bestaetigungen, key=lambda b: (b.jahr, b.kennung))
        ],
        # die Oberflaeche bietet den Abruf nur an, wenn der Server eine Quelle kennt
        "quelle_konfiguriert": bool(settings.BMF_PAUSCHALEN_QUELLE_URL),
        "amtliche_quelle_url": BMF_QUELLE_URL,
    }


async def importiere(
    db: AsyncSession,
    tenant_id: UUID,
    user_id: UUID,
    payload: Any,
    *,
    quelle_typ: str,
) -> Tuple[BmfVersion, bool]:
    """Nimmt ein Dokument als Tabellenstand auf (Upsert ueber die Kennung). Liefert (Version, ersetzt)."""
    try:
        dokument, saetze = dokument_pruefen(payload)
    except ValidationError as exc:
        raise BmfSyncError(formatiere_dokumentfehler(exc), 422) from exc
    try:
        zeile = (
            await db.execute(
                select(BmfPauschalenVersion)
                .where(
                    BmfPauschalenVersion.tenant_id == tenant_id,
                    BmfPauschalenVersion.kennung == dokument.kennung,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
    except SQLAlchemyError as exc:
        # gleiche Antwort wie beim Bestaetigen: Registry nicht verfuegbar, nichts geaendert
        raise BmfSyncError("Die Registry der BMF-Pauschalen ist nicht lesbar.", 503) from exc
    ersetzt = zeile is not None
    alt_wert = None
    if zeile is None:
        zeile = BmfPauschalenVersion(tenant_id=tenant_id, kennung=dokument.kennung)
        db.add(zeile)
    else:
        alt_wert = {"pruefsumme": zeile.pruefsumme, "stand_datum": zeile.stand_datum.isoformat()}
    zeile.gueltig_ab = dokument.gueltig_ab
    zeile.stand_datum = dokument.stand_datum
    zeile.quelle_typ = quelle_typ
    zeile.quelle_hinweis = dokument.quelle_hinweis
    zeile.quelle_url = dokument.quelle_url
    zeile.pauschalen = saetze
    zeile.pruefsumme = pruefsumme_berechnen(saetze)
    zeile.importiert_am = datetime.now(timezone.utc)
    zeile.importiert_von = user_id
    await db.flush()
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=user_id,
        aktion="bmf_pauschalen_import",
        entitaet_typ="bmf_pauschalen_version",
        entitaet_id=zeile.id,
        alt_wert=alt_wert,
        neuer_wert={
            "kennung": dokument.kennung,
            "gueltig_ab": dokument.gueltig_ab.isoformat(),
            "stand_datum": dokument.stand_datum.isoformat(),
            "quelle_typ": quelle_typ,
            "quelle_hinweis": dokument.quelle_hinweis,
            "anzahl": len(saetze),
            "pruefsumme": zeile.pruefsumme,
        },
    )
    return _version_aus_zeile(zeile), ersetzt


async def importiere_aus_quelle(
    db: AsyncSession, tenant_id: UUID, user_id: UUID
) -> Tuple[BmfVersion, bool]:
    """Abruf der serverseitig konfigurierten JSON-Quelle; bei jedem Fehler bleibt alles unveraendert."""
    url = settings.BMF_PAUSCHALEN_QUELLE_URL
    if not url:
        raise BmfSyncError(
            "Keine Quelle für BMF-Pauschalen konfiguriert (BMF_PAUSCHALEN_QUELLE_URL). "
            "Alternativ ein JSON-Dokument importieren.",
            409,
        )
    nutzlast = await lade_quelle(url)
    # Die Abruf-URL ist Server-Konfiguration und kann Zugangsdaten enthalten:
    # gespeichert und angezeigt wird nur, was das Dokument selbst als Quelle nennt.
    return await importiere(db, tenant_id, user_id, nutzlast, quelle_typ="url")


async def bestaetige(
    db: AsyncSession, tenant_id: UUID, user_id: UUID, *, jahr: int, kennung: str
) -> Dict[str, Any]:
    """Haelt fest, dass ein Admin den Stand `kennung` fuer `jahr` geprueft hat."""
    versionen, _, fallback = await _lese_mit_fallback(db, tenant_id)
    if fallback:
        raise BmfSyncError("Die Registry der BMF-Pauschalen ist nicht lesbar.", 503)
    version = next((v for v in versionen if v.kennung == kennung), None)
    if version is None:
        raise BmfSyncError(f'Kein Tabellenstand mit der Kennung "{kennung}".', 404)
    if not version_ist_wirksam_fuer_jahr(version, jahr, versionen):
        raise BmfSyncError(
            f'Der Tabellenstand "{kennung}" gilt im Jahr {jahr} nicht. '
            "Bitte zuerst den passenden Stand importieren.",
            409,
        )
    eintrag = (
        await db.execute(
            select(BmfAktualitaetBestaetigung)
            .where(
                BmfAktualitaetBestaetigung.tenant_id == tenant_id,
                BmfAktualitaetBestaetigung.jahr == jahr,
                BmfAktualitaetBestaetigung.kennung == kennung,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    alt_wert = None
    if eintrag is None:
        eintrag = BmfAktualitaetBestaetigung(tenant_id=tenant_id, jahr=jahr, kennung=kennung)
        db.add(eintrag)
    else:
        # die fruehere Bestaetigung bleibt nachvollziehbar
        alt_wert = {
            "pruefsumme": eintrag.pruefsumme,
            "bestaetigt_am": eintrag.bestaetigt_am.isoformat(),
            "bestaetigt_von": str(eintrag.bestaetigt_von) if eintrag.bestaetigt_von else None,
        }
    eintrag.pruefsumme = version.pruefsumme
    eintrag.bestaetigt_am = datetime.now(timezone.utc)
    eintrag.bestaetigt_von = user_id
    await db.flush()
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=user_id,
        aktion="bmf_aktualitaet_bestaetigt",
        entitaet_typ="bmf_aktualitaet_bestaetigung",
        entitaet_id=eintrag.id,
        alt_wert=alt_wert,
        neuer_wert={"jahr": jahr, "kennung": kennung, "pruefsumme": version.pruefsumme},
    )
    return await aktualitaet_pruefen(db, tenant_id, von=date(jahr, 1, 1), bis=date(jahr, 12, 31))
