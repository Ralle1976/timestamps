"""Wunschbericht: Spezifikation pruefen, Abfrage bauen, Zeilen formatieren.

Die Abfrage entsteht ausschliesslich aus dem Spaltenkatalog: kein Schluessel
und kein Wert aus der Anfrage wird in SQL eingebaut, Werte sind Parameter.
Der Mandant steht auf der Basistabelle und auf jedem Join.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Sequence, Tuple
from uuid import UUID

from sqlalchemy import Select, and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement

from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.zeitbuchung import Zeitbuchung
from app.schemas.wunschbericht import (
    WunschberichtAntwort,
    WunschberichtFilter,
    WunschberichtKatalog,
    WunschberichtOperatorInfo,
    WunschberichtSpalteInfo,
    WunschberichtSpec,
)
from app.services.wunschbericht_filter import (
    OPERATOREN,
    OPERATOREN_JE_ART,
    WunschberichtFehler,
    bedingung,
)
from app.services.wunschbericht_spalten import (
    QUELLEN,
    QUELLEN_LABEL,
    SPALTEN,
    Spalte,
    Tabellen,
    format_wert,
)
from app.utils.zeitfenster import pruefe_zeitraum, tageszeitraum

MAX_TAGE = 366
MAX_ZEILEN = 5000


@dataclass(frozen=True)
class Auswertung:
    """Gepruefte Spezifikation: alles, was die Abfrage braucht."""

    tabellen: Tabellen
    spalten: Tuple[Spalte, ...]
    gruppen: Tuple[Spalte, ...]
    regeln: Tuple[Tuple[Spalte, WunschberichtFilter], ...]


def pruefen(spec: WunschberichtSpec) -> Auswertung:
    """Wirft WunschberichtFehler mit Klartext, wenn die Spezifikation nicht traegt."""
    try:
        pruefe_zeitraum(spec.von, spec.bis, MAX_TAGE)
    except ValueError as exc:
        raise WunschberichtFehler(str(exc)) from exc
    spalten = _liste_pruefen(spec, spec.spalten, "Spalten")
    gruppen = _liste_pruefen(spec, spec.gruppiere_nach, "Gruppierung")

    for spalte in gruppen:
        if spalte.aggregate:
            raise WunschberichtFehler(f"'{spalte.label}' ist ein Aggregat und kann nicht gruppiert werden.")
    if gruppen:
        schluessel = set(spec.gruppiere_nach)
        fehlen = [s.label for s in spalten if not s.aggregate and s.key not in schluessel]
        if fehlen:
            raise WunschberichtFehler(
                "Bei einer Gruppierung müssen diese Spalten auch zur Gruppierung gehören: "
                + ", ".join(fehlen)
                + "."
            )
    elif any(s.aggregate for s in spalten):
        raise WunschberichtFehler(
            "Anzahl, Summen und Mittelwerte brauchen eine Gruppierung (gruppiere_nach)."
        )

    regeln = []
    for regel in spec.filter:
        spalte = _spalte_pruefen(spec, regel.spalte, "Filter")
        if spalte.aggregate:
            raise WunschberichtFehler(f"'{spalte.label}' ist ein Aggregat und kann nicht gefiltert werden.")
        regeln.append((spalte, regel))
    return Auswertung(QUELLEN[spec.quelle], tuple(spalten), tuple(gruppen), tuple(regeln))


def _spalte_pruefen(spec: WunschberichtSpec, key: str, ort: str) -> Spalte:
    spalte = SPALTEN.get(key)
    if spalte is None:
        raise WunschberichtFehler(f"Unbekannte Spalte '{key}' ({ort}).")
    if spec.quelle not in spalte.quellen:
        raise WunschberichtFehler(
            f"Spalte '{spalte.label}' gibt es nicht bei {QUELLEN_LABEL[spec.quelle]} ({ort})."
        )
    return spalte


def _liste_pruefen(spec: WunschberichtSpec, schluessel: Sequence[str], ort: str) -> List[Spalte]:
    spalten: List[Spalte] = []
    gesehen = set()
    for key in schluessel:
        spalte = _spalte_pruefen(spec, key, ort)
        if key in gesehen:
            raise WunschberichtFehler(f"Spalte '{spalte.label}' ist doppelt ({ort}).")
        gesehen.add(key)
        spalten.append(spalte)
    return spalten


# Spalten der inneren Abfrage; die Vorsilben kollidieren mit keinem Katalogschluessel
_EINGANG = "eingang__"
_SCHLUESSEL = "schluessel__"


def _abfrage(auswertung: Auswertung, tenant_id: UUID, start: datetime, ende: datetime) -> Select:
    tabellen = auswertung.tabellen
    basis = tabellen.basis
    if auswertung.gruppen:
        innen = _innen_spalten(auswertung)
    else:
        innen = {s.key: s.ausdruck(tabellen).label(s.key) for s in auswertung.spalten}
    stmt = (
        select(*innen.values())
        .select_from(basis)
        .outerjoin(Mitarbeiter, and_(Mitarbeiter.id == basis.user_id, Mitarbeiter.tenant_id == basis.tenant_id))
        .outerjoin(Auftrag, and_(Auftrag.id == basis.auftrag_id, Auftrag.tenant_id == basis.tenant_id))
        .outerjoin(Kolonne, and_(Kolonne.id == basis.kolonne_id, Kolonne.tenant_id == basis.tenant_id))
        .where(basis.tenant_id == tenant_id, tabellen.zeit >= start, tabellen.zeit <= ende)
    )
    if basis is Zeitbuchung:
        stmt = stmt.outerjoin(
            AuftragLeistung,
            and_(AuftragLeistung.id == basis.auftrag_leistung_id, AuftragLeistung.tenant_id == basis.tenant_id),
        )
    for spalte, regel in auswertung.regeln:
        stmt = stmt.where(
            bedingung(spalte, spalte.ausdruck(tabellen), regel.operator, regel.wert, regel.wert_2)
        )
    if not auswertung.gruppen:
        return stmt.order_by(tabellen.zeit, basis.id).limit(MAX_ZEILEN + 1)
    return _gruppiert(auswertung, stmt.subquery()).limit(MAX_ZEILEN + 1)


def _innen_spalten(auswertung: Auswertung) -> Dict[str, ColumnElement]:
    """Was die Gruppierung braucht: Anzeige und Identitaet je Gruppe, Eingangswert je Aggregat."""
    tabellen = auswertung.tabellen
    innen = {s.key: s.ausdruck(tabellen).label(s.key) for s in auswertung.spalten if not s.aggregate}
    for spalte in auswertung.spalten:
        if spalte.eingang is not None:
            innen[_EINGANG + spalte.key] = spalte.eingang(tabellen).label(_EINGANG + spalte.key)
    for spalte in auswertung.gruppen:
        innen.setdefault(spalte.key, spalte.ausdruck(tabellen).label(spalte.key))
        if spalte.schluessel is not spalte.ausdruck:
            innen[_SCHLUESSEL + spalte.key] = spalte.schluessel(tabellen).label(_SCHLUESSEL + spalte.key)
    return innen


def _gruppiert(auswertung: Auswertung, zeilen) -> Select:
    """Gruppiert nur nach Spalten der inneren Abfrage.

    Steht derselbe Ausdruck mit gebundenen Literalen (Zeitzone, Stellen) in
    SELECT und GROUP BY, sind es fuer PostgreSQL zwei Ausdruecke - die Abfrage
    scheitert. Darum rechnet die innere Abfrage jede Zeile einmal vor.
    """
    gruppen = [
        zeilen.c[name]
        for spalte in auswertung.gruppen
        for name in ((_SCHLUESSEL + spalte.key, spalte.key) if spalte.schluessel is not spalte.ausdruck else (spalte.key,))
    ]
    ausgabe = []
    for spalte in auswertung.spalten:
        if not spalte.aggregate:
            ausgabe.append(zeilen.c[spalte.key])
        else:
            eingang = zeilen.c[_EINGANG + spalte.key] if spalte.eingang is not None else None
            ausgabe.append(spalte.ausdruck(eingang).label(spalte.key))
    return (
        select(*ausgabe)
        .group_by(*gruppen)
        # gruppiert nach Schluessel (Identitaet), sortiert nach Anzeige
        .order_by(*[zeilen.c[spalte.key] for spalte in auswertung.gruppen])
    )


async def lade_zeilen(
    db: AsyncSession, *, tenant_id: UUID, spec: WunschberichtSpec
) -> Tuple[Auswertung, List[Tuple[Any, ...]]]:
    auswertung = pruefen(spec)
    start, ende = tageszeitraum(spec.von, spec.bis)
    zeilen = (await db.execute(_abfrage(auswertung, tenant_id, start, ende))).all()
    if len(zeilen) > MAX_ZEILEN:
        raise WunschberichtFehler(
            f"Der Bericht hätte mehr als {MAX_ZEILEN} Zeilen. Bitte Zeitraum verkürzen oder gruppieren."
        )
    return auswertung, [tuple(zeile) for zeile in zeilen]


async def wunschbericht(
    db: AsyncSession, *, tenant_id: UUID, spec: WunschberichtSpec
) -> WunschberichtAntwort:
    auswertung, zeilen = await lade_zeilen(db, tenant_id=tenant_id, spec=spec)
    return WunschberichtAntwort(
        spalten=[s.label for s in auswertung.spalten],
        zeilen=[[format_wert(s, wert) for s, wert in zip(auswertung.spalten, zeile)] for zeile in zeilen],
        zeilen_anzahl=len(zeilen),
        zeitraum=f"{spec.von:%d.%m.%Y} – {spec.bis:%d.%m.%Y}",
        gruppiert_nach=[SPALTEN[k].label for k in spec.gruppiere_nach],
    )


def katalog() -> WunschberichtKatalog:
    return WunschberichtKatalog(
        spalten=[
            WunschberichtSpalteInfo(
                key=s.key, label=s.label, art=s.art, quellen=list(s.quellen), aggregate=s.aggregate
            )
            for s in SPALTEN.values()
        ],
        operatoren=[
            WunschberichtOperatorInfo(key=key, label=anzeige, werte=anzahl)
            for key, (anzeige, anzahl) in OPERATOREN.items()
        ],
        operatoren_je_art={art: list(ops) for art, ops in OPERATOREN_JE_ART.items()},
        max_zeitraum_tage=MAX_TAGE,
        max_zeilen=MAX_ZEILEN,
    )
