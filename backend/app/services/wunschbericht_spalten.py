"""Spalten-Katalog des Wunschberichts: die einzige Stelle, die SQL-Ausdruecke nennt.

Ein Spaltenschluessel aus der Anfrage ist nur ein Tabellen-Schluessel in
SPALTEN - was dort nicht steht, wird nicht gebaut. Freitexte (Notizen,
Leistungsbeschreibungen) fehlen bewusst: der Bericht strukturiert Zeiten und
Zuordnungen, er zitiert nicht.
"""
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple

from sqlalchemy import Integer, String, Time, and_, case, cast, extract, func
from sqlalchemy.sql import ColumnElement

from app.models.auftrag import Auftrag
from app.models.auftrag_leistung import AuftragLeistung
from app.models.kolonne import Kolonne
from app.models.mitarbeiter import Mitarbeiter
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.services.forensik_stempel import HERKUNFT_LABEL, STEMPEL_TYPEN
from app.utils.download_headers import dezimal_de
from app.utils.zeitfenster import berlin, lokaler_tag

BUCHUNGEN = "buchungen"
STEMPELUNGEN = "stempelungen"
QUELLEN_LABEL = {BUCHUNGEN: "Buchungen", STEMPELUNGEN: "Stempelungen"}

TEXT, ZAHL, DATUM, UHRZEIT, STUNDEN, BOOL = "text", "zahl", "datum", "zeit", "stunden", "bool"
ART_LABEL = {
    TEXT: "Text",
    ZAHL: "Zahl",
    DATUM: "Datum",
    UHRZEIT: "Uhrzeit",
    STUNDEN: "Stunden",
    BOOL: "Ja/Nein",
}


@dataclass(frozen=True)
class Tabellen:
    """Basis-Tabelle einer Quelle und ihre Zeit-Spalte (Fenster, Sortierung)."""

    basis: Any
    zeit: ColumnElement


QUELLEN: Dict[str, Tabellen] = {
    BUCHUNGEN: Tabellen(Zeitbuchung, Zeitbuchung.start_zeit),
    STEMPELUNGEN: Tabellen(Zeiteintrag, Zeiteintrag.timestamp),
}


@dataclass(frozen=True)
class Spalte:
    key: str
    label: str
    art: str
    # Anzeigeausdruck; bei Aggregaten die Aggregatfunktion ueber dem Eingangswert
    ausdruck: Callable[..., ColumnElement]
    # Gruppierungsschluessel, wo der Anzeigeausdruck keine Identitaet ist:
    # zwei Auftraege mit gleichem Namen bleiben getrennte Gruppen
    schluessel: Callable[[Tabellen], ColumnElement]
    quellen: Tuple[str, ...]
    aggregate: bool
    formatier: Optional[Callable[[Any], str]]
    # je Zeile vorberechneter Eingangswert eines Aggregats (Anzahl hat keinen)
    eingang: Optional[Callable[[Tabellen], ColumnElement]] = None


def _spalte(
    key: str,
    label: str,
    art: str,
    ausdruck: Callable[..., ColumnElement],
    *,
    schluessel: Callable[[Tabellen], ColumnElement] = None,
    quellen: Tuple[str, ...] = (BUCHUNGEN, STEMPELUNGEN),
    aggregate: bool = False,
    formatier: Optional[Callable[[Any], str]] = None,
    eingang: Callable[[Tabellen], ColumnElement] = None,
) -> Spalte:
    return Spalte(
        key=key,
        label=label,
        art=art,
        ausdruck=ausdruck,
        schluessel=schluessel or ausdruck,
        quellen=quellen,
        aggregate=aggregate,
        formatier=formatier,
        eingang=eingang,
    )


_WOCHENTAGE = (
    "Sonntag",
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
)
_MONATE = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)
_NUR_BUCHUNGEN = (BUCHUNGEN,)
_NUR_STEMPELUNGEN = (STEMPELUNGEN,)


def _anzeigename(t: Tabellen) -> ColumnElement:
    """Vor- und Nachname, wenn beide gepflegt sind, sonst der Anzeigename."""
    beide = and_(
        func.coalesce(Mitarbeiter.vorname, "") != "",
        func.coalesce(Mitarbeiter.nachname, "") != "",
    )
    return case((beide, Mitarbeiter.vorname + " " + Mitarbeiter.nachname), else_=Mitarbeiter.name)


def _wochentag(t: Tabellen) -> ColumnElement:
    return case(*[(extract("dow", berlin(t.zeit)) == i, name) for i, name in enumerate(_WOCHENTAGE)])


def _monat(t: Tabellen) -> ColumnElement:
    # "2026-03": sortierbarer Schluessel, erst bei der Ausgabe wird er "März 2026"
    return func.substr(cast(lokaler_tag(t.zeit), String), 1, 7)


def _dauer(t: Tabellen) -> ColumnElement:
    return extract("epoch", Zeitbuchung.end_zeit - t.zeit) / 3600


def _als_kw(wert: Any) -> str:
    return f"KW {int(wert)}"


def _als_monat(wert: Any) -> str:
    jahr, monat = str(wert).split("-")
    return f"{_MONATE[int(monat) - 1]} {jahr}"


SPALTEN: Dict[str, Spalte] = {
    s.key: s
    for s in (
        _spalte("mitarbeiter", "Mitarbeiter", TEXT, _anzeigename, schluessel=lambda t: Mitarbeiter.id),
        _spalte("personalnummer", "Personalnummer", TEXT, lambda t: Mitarbeiter.personalnummer),
        _spalte("abteilung", "Abteilung", TEXT, lambda t: Mitarbeiter.abteilung),
        _spalte("kolonne", "Kolonne", TEXT, lambda t: Kolonne.name, schluessel=lambda t: Kolonne.id),
        _spalte("auftrag", "Auftrag", TEXT, lambda t: Auftrag.name, schluessel=lambda t: Auftrag.id),
        _spalte("auftrag_nummer", "Auftragsnummer", TEXT, lambda t: Auftrag.nummer),
        _spalte("kunde", "Kunde", TEXT, lambda t: Auftrag.kunde),
        _spalte("tag", "Tag", DATUM, lambda t: lokaler_tag(t.zeit)),
        _spalte("wochentag", "Wochentag", TEXT, _wochentag),
        _spalte("woche", "Kalenderwoche", ZAHL, lambda t: cast(extract("week", berlin(t.zeit)), Integer), formatier=_als_kw),
        _spalte("monat", "Monat", TEXT, _monat, formatier=_als_monat),
        _spalte("jahr", "Jahr", ZAHL, lambda t: cast(extract("year", berlin(t.zeit)), Integer)),
        _spalte("storniert", "Storniert", BOOL, lambda t: t.basis.is_storniert),
        _spalte("leistung", "Leistung", TEXT, lambda t: AuftragLeistung.name, quellen=_NUR_BUCHUNGEN),
        _spalte("start", "Start", UHRZEIT, lambda t: cast(berlin(t.zeit), Time), quellen=_NUR_BUCHUNGEN),
        _spalte("ende", "Ende", UHRZEIT, lambda t: cast(berlin(Zeitbuchung.end_zeit), Time), quellen=_NUR_BUCHUNGEN),
        _spalte("dauer_stunden", "Stunden", STUNDEN, _dauer, quellen=_NUR_BUCHUNGEN),
        _spalte("ist_produktiv", "Produktiv", BOOL, lambda t: Zeitbuchung.ist_produktiv, quellen=_NUR_BUCHUNGEN),
        _spalte("ist_bezahlt", "Bezahlt", BOOL, lambda t: Zeitbuchung.ist_bezahlt, quellen=_NUR_BUCHUNGEN),
        _spalte(
            "unproduktiv_grund",
            "Unproduktiv-Grund",
            TEXT,
            lambda t: Zeitbuchung.unproduktiv_grund,
            quellen=_NUR_BUCHUNGEN,
        ),
        _spalte(
            "typ",
            "Stempelart",
            TEXT,
            lambda t: case(STEMPEL_TYPEN, value=Zeiteintrag.typ, else_=Zeiteintrag.typ),
            quellen=_NUR_STEMPELUNGEN,
        ),
        _spalte("zeit", "Stempelzeit", UHRZEIT, lambda t: cast(berlin(t.zeit), Time), quellen=_NUR_STEMPELUNGEN),
        _spalte(
            "herkunft",
            "Herkunft",
            TEXT,
            lambda t: case(HERKUNFT_LABEL, value=Zeiteintrag.herkunft, else_=Zeiteintrag.herkunft),
            quellen=_NUR_STEMPELUNGEN,
        ),
        _spalte(
            "manuell",
            "Nachgetragen",
            BOOL,
            lambda t: Zeiteintrag.herkunft == "manuell",
            quellen=_NUR_STEMPELUNGEN,
        ),
        _spalte(
            "drift_sekunden",
            "Uhrenabweichung (s)",
            ZAHL,
            lambda t: Zeiteintrag.client_clock_drift_sec,
            quellen=_NUR_STEMPELUNGEN,
        ),
        _spalte("anzahl", "Anzahl", ZAHL, lambda _: func.count(), aggregate=True),
        _spalte(
            "summe_stunden",
            "Summe Stunden",
            STUNDEN,
            lambda e: func.coalesce(func.sum(e), 0),
            quellen=_NUR_BUCHUNGEN,
            aggregate=True,
            eingang=_dauer,
        ),
        _spalte(
            "durchschnitt_stunden",
            "Ø Stunden",
            STUNDEN,
            lambda e: func.avg(e),
            quellen=_NUR_BUCHUNGEN,
            aggregate=True,
            eingang=_dauer,
        ),
        _spalte("min_stunden", "Min. Stunden", STUNDEN, lambda e: func.min(e), quellen=_NUR_BUCHUNGEN, aggregate=True, eingang=_dauer),
        _spalte("max_stunden", "Max. Stunden", STUNDEN, lambda e: func.max(e), quellen=_NUR_BUCHUNGEN, aggregate=True, eingang=_dauer),
        _spalte(
            "erste_start",
            "Erster Start",
            UHRZEIT,
            lambda e: cast(berlin(func.min(e)), Time),
            aggregate=True,
            eingang=lambda t: t.zeit,
        ),
        _spalte(
            "letztes_ende",
            "Letztes Ende",
            UHRZEIT,
            lambda e: cast(berlin(func.max(e)), Time),
            quellen=_NUR_BUCHUNGEN,
            aggregate=True,
            eingang=lambda t: Zeitbuchung.end_zeit,
        ),
    )
}


def format_wert(spalte: Spalte, wert: Any) -> Optional[str]:
    """Zelle als Text fuer JSON, CSV und PDF (XLSX haelt Zahlen numerisch)."""
    if wert is None:
        return None
    if spalte.formatier is not None:
        return spalte.formatier(wert)
    if spalte.art == BOOL:
        return "ja" if wert else "nein"
    if spalte.art == STUNDEN:
        return dezimal_de(wert)
    if spalte.art == DATUM:
        return wert.strftime("%d.%m.%Y")
    if spalte.art == UHRZEIT:
        return wert.strftime("%H:%M")
    return str(wert)
