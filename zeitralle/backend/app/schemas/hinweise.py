"""
TimeStamps Backend - Schemas fuer Hinweise und Zertifikate (MS 13)

Pydantic models for /api/v1/hinweise and /api/v1/zertifikate (one model
module, app/models/hinweis.py, therefore one schema file), plus the table
of the hint rules: defaults, ranges and the validation behind
PUT /hinweise/einstellungen. tenant_settings.hinweis_regeln NULL = STANDARD_REGELN.
"""
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional
from uuid import UUID

from pydantic import BaseModel, Field

ZERTIFIKAT_TYPEN_HINWEIS = "tuev | uvv | ersthelfer | schulung | sonstige"


class HinweisSchwere(str, Enum):
    warnung = "warnung"
    kritisch = "kritisch"


class HinweisItem(BaseModel):
    """One hint. entitaet_typ/entitaet_id lead to the causing object, user_id
    to the employee it is about (None for an order budget)."""

    schluessel: str
    regel: str
    schwere: HinweisSchwere
    titel: str
    text: str
    entitaet_typ: str
    entitaet_id: UUID
    user_id: Optional[UUID] = None
    user_name: Optional[str] = None
    datum: Optional[date] = None


class HinweisZaehler(BaseModel):
    warnung: int
    kritisch: int


class HinweiseResponse(BaseModel):
    hinweise: List[HinweisItem]
    zaehler: HinweisZaehler
    regeln: Dict[str, int]
    zeitpunkt: datetime


class HinweisQuittierenRequest(BaseModel):
    """Hides the hint for seven days."""

    schluessel: str = Field(min_length=1, max_length=200)
    grund: Optional[str] = Field(default=None, max_length=500)


class HinweisRegelnResponse(BaseModel):
    """The rules in force - the stored ones or the defaults."""

    regeln: Dict[str, int]


class HinweisRegelnPutRequest(BaseModel):
    """The complete rule set. Checked as a whole by validiere_regeln: ranges,
    the cross checks and the German messages live there, so the answer is
    always {"message", "feld"}."""

    regeln: Dict[str, Any]


class HinweisUebersichtMailResponse(BaseModel):
    gesendet_an: str
    hinweise: int


# --- rule table -------------------------------------------------------------

STANDARD_REGELN: Dict[str, int] = {
    "ausstempelung_stunden": 12,
    "antrag_stunden": 48,
    "zertifikat_tage": 30,
    "budget_warnung_prozent": 80,
    "budget_kritisch_prozent": 100,
    "ampel_gelb_stunden": 20,
    "ampel_rot_stunden": 40,
}

# (minimum, maximum); maximum None = open ended
REGEL_BEREICHE: Dict[str, tuple] = {
    "ausstempelung_stunden": (1, 72),
    "antrag_stunden": (1, 336),
    "zertifikat_tage": (1, 365),
    "budget_warnung_prozent": (50, 99),
    "budget_kritisch_prozent": (81, 200),
    "ampel_gelb_stunden": (1, None),
    "ampel_rot_stunden": (1, None),
}

REGEL_LABELS: Dict[str, str] = {
    "ausstempelung_stunden": "Die Schwelle für vergessene Ausstempelungen",
    "antrag_stunden": "Die Schwelle für offene Anträge",
    "zertifikat_tage": "Der Vorlauf für Zertifikate",
    "budget_warnung_prozent": "Die Warnschwelle für das Auftragsbudget",
    "budget_kritisch_prozent": "Die kritische Schwelle für das Auftragsbudget",
    "ampel_gelb_stunden": "Die gelbe Ampelschwelle",
    "ampel_rot_stunden": "Die rote Ampelschwelle",
}


class HinweisRegelnUngueltig(ValueError):
    """A rule set that cannot be saved (German message for the surface)."""

    def __init__(self, message: str, feld: str):
        super().__init__(message)
        self.message = message
        self.feld = feld


def validiere_regeln(regeln: Mapping[str, Any]) -> Dict[str, int]:
    """The complete, checked rule set in canonical order.

    Raises HinweisRegelnUngueltig: unknown or missing keys, a value outside
    its range, a critical threshold that is not above the warning threshold.
    """
    unbekannt = sorted(set(regeln) - set(STANDARD_REGELN))
    if unbekannt:
        raise HinweisRegelnUngueltig("Unbekannte Regel(n): " + ", ".join(unbekannt), unbekannt[0])
    fehlend = [key for key in STANDARD_REGELN if key not in regeln]
    if fehlend:
        namen = ", ".join(REGEL_LABELS[key] for key in fehlend)
        raise HinweisRegelnUngueltig(f"Es fehlen Werte für: {namen}.", fehlend[0])
    for key, (minimum, maximum) in REGEL_BEREICHE.items():
        wert = regeln[key]
        label = REGEL_LABELS[key]
        if isinstance(wert, bool) or not isinstance(wert, int):
            raise HinweisRegelnUngueltig(f"{label} muss eine ganze Zahl sein.", key)
        if wert < minimum:
            raise HinweisRegelnUngueltig(f"{label} muss mindestens {minimum} sein.", key)
        if maximum is not None and wert > maximum:
            raise HinweisRegelnUngueltig(f"{label} muss zwischen {minimum} und {maximum} liegen.", key)
    if regeln["budget_kritisch_prozent"] <= regeln["budget_warnung_prozent"]:
        raise HinweisRegelnUngueltig(
            "Die kritische Budgetschwelle muss über der Warnschwelle liegen.", "budget_kritisch_prozent"
        )
    if regeln["ampel_rot_stunden"] <= regeln["ampel_gelb_stunden"]:
        raise HinweisRegelnUngueltig(
            "Die rote Ampelschwelle muss über der gelben liegen.", "ampel_rot_stunden"
        )
    return {key: regeln[key] for key in STANDARD_REGELN}


def wirksame_regeln(gespeichert: Optional[Mapping[str, Any]]) -> Dict[str, int]:
    """The rules a tenant is evaluated with: its stored values over the
    defaults (NULL = defaults).

    Stored data that fails the checks - written past the API, or a key that
    a later version added - falls back as a whole to the defaults instead of
    failing every read of the hints."""
    if not gespeichert:
        return dict(STANDARD_REGELN)
    bekannt = {key: gespeichert[key] for key in STANDARD_REGELN if key in gespeichert}
    try:
        return validiere_regeln({**STANDARD_REGELN, **bekannt})
    except HinweisRegelnUngueltig:
        return dict(STANDARD_REGELN)


# --- Zertifikate -----------------------------------------------------------

class ZertifikatCreateRequest(BaseModel):
    mitarbeiter_id: UUID
    typ: str = Field(description=ZERTIFIKAT_TYPEN_HINWEIS, max_length=20)
    bezeichnung: str = Field(min_length=1, max_length=200)
    ausgestellt_am: Optional[date] = None
    # None = unbefristet
    gueltig_bis: Optional[date] = None
    notiz: Optional[str] = Field(default=None, max_length=1000)


class ZertifikatPatchRequest(BaseModel):
    """Only the fields that are sent change; null clears a date or the note."""

    mitarbeiter_id: Optional[UUID] = None
    typ: Optional[str] = Field(default=None, description=ZERTIFIKAT_TYPEN_HINWEIS, max_length=20)
    bezeichnung: Optional[str] = Field(default=None, min_length=1, max_length=200)
    ausgestellt_am: Optional[date] = None
    gueltig_bis: Optional[date] = None
    notiz: Optional[str] = Field(default=None, max_length=1000)


class ZertifikatResponse(BaseModel):
    """status: gueltig | laeuft_ab (30 days or less) | abgelaufen;
    tage_bis_ablauf is None for an open-ended certificate."""

    id: UUID
    mitarbeiter_id: UUID
    mitarbeiter_vorname: Optional[str] = None
    mitarbeiter_nachname: Optional[str] = None
    typ: str
    bezeichnung: str
    ausgestellt_am: Optional[date] = None
    gueltig_bis: Optional[date] = None
    notiz: Optional[str] = None
    is_active: bool
    status: str
    tage_bis_ablauf: Optional[int] = None
