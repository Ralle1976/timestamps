"""Wunschbericht-Export in CSV, XLSX und PDF mit Hinweiskopf und Audit-Eintrag.

Der Kopf nennt Mandant, Zeitraum, Ersteller und Spezifikation; er steht in
allen drei Formaten vor der Tabelle (PDF: auf jeder Seite). Der Fuss trägt den
GoBD-Hinweis, dass eine Auswertung kein Beleg ist.
"""
from datetime import datetime, timezone
from typing import Any, List, Optional, Sequence, Tuple
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import TokenPayload
from app.models.tenant import Tenant
from app.repositories.audit_repo import AuditRepo
from app.schemas.wunschbericht import WunschberichtExport, WunschberichtFilter, WunschberichtSpec
from app.services.analytics_auswertung import anzeige_name
from app.services.forensik_regeln import lokal
from app.services.tabellen_export import csv_bytes, pdf_bytes, xlsx_bytes
from app.services.wunschbericht_filter import KEIN, LISTE, OPERATOREN, ZWEI
from app.services.wunschbericht_service import lade_zeilen
from app.services.wunschbericht_spalten import QUELLEN_LABEL, SPALTEN, STUNDEN, ZAHL, format_wert

MEDIA_TYPEN = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
_FUSSNOTE = (
    "GoBD-Hinweis: Auswertung ohne Belegcharakter. Maßgeblich sind die gespeicherten "
    "Buchungen samt Änderungshistorie und Audit-Log; Prüfung und Freigabe bleiben "
    "unabhängig von diesem Bericht."
)
# Querformat A4 minus Rand (siehe tabellen_export.pdf_bytes)
_SEITEN_BREITE = 778
_SPALTEN_BREITE = 140
_ZEICHEN_BREITE = 4.2
# Der Hinweiskopf muss in eine Zeile von PDF und XLSX passen
_KOPF_WERT_LAENGE = 60
_KOPF_LISTE_EINTRAEGE = 10


def hinweiskopf(
    *,
    mandant: str,
    akteur: Optional[str],
    erstellt: datetime,
    spec: WunschberichtSpec,
    spalten: Sequence,
    zeilen: int,
    zusatz: str = "",
) -> List[str]:
    kopf = [
        "TimeStamps Wunschbericht - Auswertung, kein Beleg",
        f"Mandant: {mandant}",
        f"Zeitraum: {spec.von:%d.%m.%Y} bis {spec.bis:%d.%m.%Y} (Kalendertage in Ortszeit)",
        f"Erstellt am {erstellt:%d.%m.%Y} um {erstellt:%H:%M} Uhr von {akteur or 'unbekannt'}",
        f"Quelle: {QUELLEN_LABEL[spec.quelle]}; Spalten: {', '.join(s.label for s in spalten)}",
        "Gruppierung: "
        + (", ".join(SPALTEN[k].label for k in spec.gruppiere_nach) or "keine"),
        "Filter: " + ("; ".join(filter_text(regel) for regel in spec.filter) or "keine"),
        f"Zeilen: {zeilen}",
    ]
    if zusatz:
        kopf.append(zusatz)
    return kopf


def filter_text(regel: WunschberichtFilter) -> str:
    """Filterregel in einem Satz, fuer den Hinweiskopf."""
    spalte = SPALTEN.get(regel.spalte)
    name = spalte.label if spalte else regel.spalte
    anzeige, anzahl = OPERATOREN[regel.operator]
    if anzahl == KEIN:
        return f"{name} {anzeige}"
    if anzahl == LISTE:
        return f"{name} {anzeige} {_kopf_liste(regel.wert or [])}"
    if anzahl == ZWEI:
        return f"{name} {anzeige} {_kopf_wert(regel.wert)} und {_kopf_wert(regel.wert_2)}"
    return f"{name} {anzeige} {_kopf_wert(regel.wert)}"


def _kopf_wert(wert: Any) -> str:
    text = str(wert)
    return text if len(text) <= _KOPF_WERT_LAENGE else text[:_KOPF_WERT_LAENGE] + "…"


def _kopf_liste(werte: Sequence) -> str:
    """Die ersten Eintraege, dann die Zahl der restlichen - die Liste steht im Bericht."""
    text = ", ".join(_kopf_wert(w) for w in werte[:_KOPF_LISTE_EINTRAEGE])
    rest = len(werte) - _KOPF_LISTE_EINTRAEGE
    return f"{text}, … ({rest} weitere)" if rest > 0 else text


async def export_wunschbericht(
    db: AsyncSession,
    *,
    request: Request,
    current_user: TokenPayload,
    tenant_id: UUID,
    spec: WunschberichtExport,
) -> Tuple[bytes, str, str]:
    """Erzeugt den Bericht, protokolliert den Export und liefert (Bytes, Name, Typ)."""
    auswertung, zeilen = await lade_zeilen(db, tenant_id=tenant_id, spec=spec)
    mandant = await _mandant(db, tenant_id)
    akteur = getattr(current_user, "mitarbeiter", None)
    erstellt = lokal(datetime.now(timezone.utc))
    numerisch = spec.format == "xlsx"
    spalten = list(auswertung.spalten)
    labels = [s.label for s in spalten]
    zellen = [_zellen(spalten, zeile, numerisch) for zeile in zeilen]

    zusatz = ""
    if spec.format == "pdf":
        # Schmale Spalten kappen den Text; die anderen Formate halten alles
        zeichen = max(1, int(_pdf_breite(len(labels)) / _ZEICHEN_BREITE))
        zusatz = f"PDF zeigt je Zelle höchstens {zeichen} Zeichen; CSV und XLSX enthalten alles."
        labels = [label[:zeichen] for label in labels]
        zellen = [[None if z is None else str(z)[:zeichen] for z in zeile] for zeile in zellen]

    kopf = hinweiskopf(
        mandant=mandant,
        akteur=anzeige_name(akteur) if akteur is not None else None,
        erstellt=erstellt,
        spec=spec,
        spalten=spalten,
        zeilen=len(zeilen),
        zusatz=zusatz,
    )
    if spec.format == "csv":
        inhalt = csv_bytes(labels, zellen, fussnote=_FUSSNOTE, kopf=kopf)
    elif spec.format == "xlsx":
        inhalt = xlsx_bytes("Wunschbericht", labels, zellen, fussnote=_FUSSNOTE, kopf=kopf)
    else:
        inhalt = pdf_bytes(
            "TimeStamps Wunschbericht",
            f"{mandant} | {spec.von:%d.%m.%Y} bis {spec.bis:%d.%m.%Y}",
            labels,
            [_pdf_breite(len(labels))] * len(labels),
            zellen,
            fussnote=_FUSSNOTE,
            kopf=kopf,
        )

    await _protokollieren(
        db, request=request, current_user=current_user, tenant_id=tenant_id, spec=spec, zeilen=len(zeilen)
    )
    dateiname = f"TimeStamps_Wunschbericht_{spec.von:%Y%m%d}_{spec.bis:%Y%m%d}.{spec.format}"
    return inhalt, dateiname, MEDIA_TYPEN[spec.format]


def _pdf_breite(anzahl: int) -> int:
    return min(_SPALTEN_BREITE, _SEITEN_BREITE // max(anzahl, 1))


def _zellen(spalten: Sequence, zeile: Sequence, numerisch: bool) -> List[Any]:
    zellen: List[Any] = []
    for spalte, wert in zip(spalten, zeile):
        if wert is None:
            zellen.append(None)
        elif numerisch and spalte.art in (ZAHL, STUNDEN):
            zellen.append(float(wert))
        else:
            zellen.append(format_wert(spalte, wert))
    return zellen


async def _mandant(db: AsyncSession, tenant_id: UUID) -> str:
    stmt = select(Tenant.name).where(Tenant.id == tenant_id)
    name = (await db.execute(stmt)).scalar_one_or_none()
    return name or "unbenannter Mandant"


async def _protokollieren(
    db: AsyncSession,
    *,
    request: Request,
    current_user: TokenPayload,
    tenant_id: UUID,
    spec: WunschberichtExport,
    zeilen: int,
) -> None:
    """Export von Personendaten wird auditiert (GoBD/DSGVO-Nachweis)."""
    await AuditRepo(db).log(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        aktion="analytics_export",
        entitaet_typ="wunschbericht",
        entitaet_id=current_user.user_id,
        neuer_wert={
            "format": spec.format,
            "quelle": spec.quelle,
            "von": spec.von.isoformat(),
            "bis": spec.bis.isoformat(),
            "spalten": list(spec.spalten),
            "gruppiere_nach": list(spec.gruppiere_nach),
            "filter_anzahl": len(spec.filter),
            "zeilen": zeilen,
        },
        ip_adresse=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )
    await db.commit()
