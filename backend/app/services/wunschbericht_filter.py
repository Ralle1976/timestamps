"""Filter des Wunschberichts: Operatoren whitelisten, Werte typisieren, Bedingung bauen.

Jeder Wert wird vor dem Vergleich in den Typ der Spalte uebersetzt und als
Parameter gebunden. Die Freitext-Suche maskiert Wildcards im Suchwort.
"""
import re
from datetime import date, time
from decimal import Decimal, InvalidOperation
from operator import eq, ge, gt, le, lt
from typing import Any

from sqlalchemy import ColumnElement, or_

from app.services.wunschbericht_spalten import (
    ART_LABEL,
    BOOL,
    DATUM,
    STUNDEN,
    TEXT,
    UHRZEIT,
    ZAHL,
    Spalte,
)

KEIN, EIN, ZWEI, LISTE = 0, 1, 2, 3
# Schluessel -> (Anzeige, Anzahl Werte)
OPERATOREN = {
    "eq": ("ist", EIN),
    "ne": ("ist nicht", EIN),
    "in": ("ist eines von", LISTE),
    "not_in": ("ist keines von", LISTE),
    "lt": ("kleiner", EIN),
    "le": ("kleiner oder gleich", EIN),
    "gt": ("größer", EIN),
    "ge": ("größer oder gleich", EIN),
    "between": ("zwischen", ZWEI),
    "contains": ("enthält", EIN),
    "ist_null": ("ist leer", KEIN),
    "nicht_null": ("ist nicht leer", KEIN),
}
VERGLEICHE = ("eq", "ne", "in", "not_in", "lt", "le", "gt", "ge", "between", "ist_null", "nicht_null")
OPERATOREN_JE_ART = {
    TEXT: ("eq", "ne", "in", "not_in", "contains", "ist_null", "nicht_null"),
    ZAHL: VERGLEICHE,
    STUNDEN: VERGLEICHE,
    DATUM: VERGLEICHE,
    UHRZEIT: VERGLEICHE,
    BOOL: ("eq", "ne"),
}


class WunschberichtFehler(ValueError):
    """Ungueltige Berichtsspezifikation; der Router meldet sie als 422."""


_UHRZEIT_FORMAT = re.compile(r"^(\d{1,2}):(\d{2})$")
_WILDCARD = re.compile(r"[\\%_]")
_VERGLEICH = {"eq": eq, "lt": lt, "le": le, "gt": gt, "ge": ge}
_JA = ("ja", "true", "wahr", "1")
_NEIN = ("nein", "false", "falsch", "0")
MAX_ZAHL = Decimal("1e15")


def typisiert(spalte: Spalte, wert: Any) -> Any:
    """Wert in den Typ der Spalte; Unpassendes wird mit Klartext abgelehnt."""
    if wert is None:
        raise WunschberichtFehler(f"Filter '{spalte.label}': Wert fehlt.")
    if spalte.art == TEXT:
        if not isinstance(wert, str):
            raise WunschberichtFehler(f"Filter '{spalte.label}': Text erwartet.")
        return wert
    if spalte.art == BOOL:
        if isinstance(wert, bool):
            return wert
        text = str(wert).strip().lower()
        if text in _JA:
            return True
        if text in _NEIN:
            return False
        raise WunschberichtFehler(f"Filter '{spalte.label}': ja oder nein erwartet.")
    if spalte.art in (ZAHL, STUNDEN):
        try:
            zahl = Decimal(str(wert).strip().replace(",", "."))
        except InvalidOperation:
            zahl = None
        if zahl is None or not zahl.is_finite():
            raise WunschberichtFehler(f"Filter '{spalte.label}': Zahl erwartet.")
        # kein belastbarer Betrag, aber zu gross fuer jeden Zahlvergleich in SQL
        if abs(zahl) >= MAX_ZAHL:
            raise WunschberichtFehler(f"Filter '{spalte.label}': Zahl im zulässigen Bereich erwartet.")
        return zahl
    if spalte.art == DATUM:
        try:
            return date.fromisoformat(str(wert).strip()[:10])
        except ValueError:
            raise WunschberichtFehler(
                f"Filter '{spalte.label}': Datum im Format JJJJ-MM-TT erwartet."
            ) from None
    treffer = _UHRZEIT_FORMAT.match(str(wert).strip())
    if not treffer or int(treffer[1]) > 23 or int(treffer[2]) > 59:
        raise WunschberichtFehler(f"Filter '{spalte.label}': Uhrzeit im Format SS:MM erwartet.")
    return time(int(treffer[1]), int(treffer[2]))


def bedingung(
    spalte: Spalte,
    ausdruck: ColumnElement,
    operator: str,
    wert: Any,
    wert_2: Any = None,
) -> ColumnElement:
    """SQL-Bedingung einer Filterregel; alle Werte sind Parameter."""
    anzeige, anzahl = OPERATOREN[operator]
    if operator not in OPERATOREN_JE_ART[spalte.art]:
        raise WunschberichtFehler(
            f"Filter '{spalte.label}': '{anzeige}' passt nicht zu {ART_LABEL[spalte.art]}."
        )
    if operator == "ist_null":
        return ausdruck.is_(None)
    if operator == "nicht_null":
        return ausdruck.is_not(None)
    if operator in ("in", "not_in"):
        if not isinstance(wert, list) or not wert:
            raise WunschberichtFehler(f"Filter '{spalte.label}': '{anzeige}' braucht eine Werteliste.")
        werte = [typisiert(spalte, eintrag) for eintrag in wert]
        if operator == "in":
            return ausdruck.in_(werte)
        # "ist keines von" schliesst leere Werte ein
        return or_(ausdruck.not_in(werte), ausdruck.is_(None))
    if operator == "between":
        if wert is None or wert_2 is None:
            raise WunschberichtFehler(f"Filter '{spalte.label}': '{anzeige}' braucht zwei Werte.")
        von, bis = typisiert(spalte, wert), typisiert(spalte, wert_2)
        if von > bis:
            raise WunschberichtFehler(f"Filter '{spalte.label}': zweite Grenze liegt vor der ersten.")
        return ausdruck.between(von, bis)
    if operator == "contains":
        begriff = typisiert(spalte, wert)
        muster = "%" + _WILDCARD.sub(r"\\\g<0>", begriff) + "%"
        return ausdruck.ilike(muster, escape="\\")
    if operator == "ne":
        # "ist nicht" schliesst leere Werte ein
        return or_(ausdruck != typisiert(spalte, wert), ausdruck.is_(None))
    return _VERGLEICH[operator](ausdruck, typisiert(spalte, wert))
