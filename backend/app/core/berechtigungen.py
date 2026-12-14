"""Granulare Berechtigungsprofile pro Rolle & Mitarbeiter-Ueberschreibung (Wave 5).

Kanonische Schluessel:
  - mitarbeiter_lesen:       alle | abteilung | kolonne | keine
  - mitarbeiter_bearbeiten:  bool
  - zeitmodelle_bearbeiten:  bool
  - auftraege_sichtbarkeit:  alle | abteilung | kolonne | eigene
  - auftraege_bearbeiten:    bool
  - auswertung_sichtbarkeit: mandant | abteilung | kolonne | eigene | keine
  - auswertung_export:       bool
  - lohn_auszahlung_buchen:  bool
  - konten_historie_sehen:   bool
  - merkmale_verwalten:      bool
  - api_schluessel_verwalten: bool
  - audit_lesen:             bool

Invarianten:
  - `admin` behaelt immer vollen Mandantenzugriff.
  - `pruefer_readonly` bleibt strikt schreibgeschuetzt (alle Schreib-/Mutationsflags False).
"""
from __future__ import annotations

from typing import Any, Dict, Literal, Mapping, Optional
from pydantic import BaseModel, ConfigDict


MitarbeiterLesenScope = Literal["alle", "abteilung", "kolonne", "keine"]
AuftraegeSichtbarkeitScope = Literal["alle", "abteilung", "kolonne", "eigene"]
AuswertungSichtbarkeitScope = Literal["mandant", "abteilung", "kolonne", "eigene", "keine"]


class BerechtigungsProfil(BaseModel):
    """Aufgeloestes Berechtigungsprofil eines Mitarbeiters."""

    model_config = ConfigDict(extra="forbid")

    mitarbeiter_lesen: MitarbeiterLesenScope = "keine"
    mitarbeiter_bearbeiten: bool = False
    zeitmodelle_bearbeiten: bool = False
    auftraege_sichtbarkeit: AuftraegeSichtbarkeitScope = "kolonne"
    auftraege_bearbeiten: bool = False
    auswertung_sichtbarkeit: AuswertungSichtbarkeitScope = "eigene"
    auswertung_export: bool = False
    lohn_auszahlung_buchen: bool = False
    konten_historie_sehen: bool = False
    merkmale_verwalten: bool = False
    api_schluessel_verwalten: bool = False
    audit_lesen: bool = False


BERECHTIGUNGS_SCHLUESSEL = tuple(BerechtigungsProfil.model_fields.keys())

_READONLY_LOCKED_FALSE_KEYS = frozenset(
    {
        "mitarbeiter_bearbeiten",
        "zeitmodelle_bearbeiten",
        "auftraege_bearbeiten",
        "auswertung_export",
        "lohn_auszahlung_buchen",
        "merkmale_verwalten",
        "api_schluessel_verwalten",
    }
)


ROLLE_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "admin": {
        "mitarbeiter_lesen": "alle",
        "mitarbeiter_bearbeiten": True,
        "zeitmodelle_bearbeiten": True,
        "auftraege_sichtbarkeit": "alle",
        "auftraege_bearbeiten": True,
        "auswertung_sichtbarkeit": "mandant",
        "auswertung_export": True,
        "lohn_auszahlung_buchen": True,
        "konten_historie_sehen": True,
        "merkmale_verwalten": True,
        "api_schluessel_verwalten": True,
        "audit_lesen": True,
    },
    "sachbearbeiter_lohn": {
        "mitarbeiter_lesen": "alle",
        "mitarbeiter_bearbeiten": False,
        "zeitmodelle_bearbeiten": False,
        "auftraege_sichtbarkeit": "alle",
        "auftraege_bearbeiten": False,
        "auswertung_sichtbarkeit": "mandant",
        "auswertung_export": True,
        "lohn_auszahlung_buchen": True,
        "konten_historie_sehen": True,
        "merkmale_verwalten": False,
        "api_schluessel_verwalten": False,
        "audit_lesen": True,
    },
    "pruefer_readonly": {
        "mitarbeiter_lesen": "alle",
        "mitarbeiter_bearbeiten": False,
        "zeitmodelle_bearbeiten": False,
        "auftraege_sichtbarkeit": "alle",
        "auftraege_bearbeiten": False,
        "auswertung_sichtbarkeit": "mandant",
        "auswertung_export": False,
        "lohn_auszahlung_buchen": False,
        "konten_historie_sehen": True,
        "merkmale_verwalten": False,
        "api_schluessel_verwalten": False,
        "audit_lesen": True,
    },
    "projektleiter": {
        "mitarbeiter_lesen": "abteilung",
        "mitarbeiter_bearbeiten": False,
        "zeitmodelle_bearbeiten": False,
        "auftraege_sichtbarkeit": "abteilung",
        "auftraege_bearbeiten": False,
        "auswertung_sichtbarkeit": "abteilung",
        "auswertung_export": False,
        "lohn_auszahlung_buchen": False,
        "konten_historie_sehen": False,
        "merkmale_verwalten": False,
        "api_schluessel_verwalten": False,
        "audit_lesen": False,
    },
    "disponent": {
        "mitarbeiter_lesen": "abteilung",
        "mitarbeiter_bearbeiten": False,
        "zeitmodelle_bearbeiten": False,
        "auftraege_sichtbarkeit": "abteilung",
        "auftraege_bearbeiten": False,
        "auswertung_sichtbarkeit": "abteilung",
        "auswertung_export": False,
        "lohn_auszahlung_buchen": False,
        "konten_historie_sehen": False,
        "merkmale_verwalten": False,
        "api_schluessel_verwalten": False,
        "audit_lesen": False,
    },
    "kolonnenführer": {
        "mitarbeiter_lesen": "kolonne",
        "mitarbeiter_bearbeiten": False,
        "zeitmodelle_bearbeiten": False,
        "auftraege_sichtbarkeit": "kolonne",
        "auftraege_bearbeiten": False,
        "auswertung_sichtbarkeit": "kolonne",
        "auswertung_export": False,
        "lohn_auszahlung_buchen": False,
        "konten_historie_sehen": False,
        "merkmale_verwalten": False,
        "api_schluessel_verwalten": False,
        "audit_lesen": False,
    },
    "mitarbeiter": {
        "mitarbeiter_lesen": "keine",
        "mitarbeiter_bearbeiten": False,
        "zeitmodelle_bearbeiten": False,
        "auftraege_sichtbarkeit": "kolonne",
        "auftraege_bearbeiten": False,
        "auswertung_sichtbarkeit": "eigene",
        "auswertung_export": False,
        "lohn_auszahlung_buchen": False,
        "konten_historie_sehen": False,
        "merkmale_verwalten": False,
        "api_schluessel_verwalten": False,
        "audit_lesen": False,
    },
}


def validate_berechtigungen_override(
    raw: Optional[Mapping[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Validiert ein partielles Berechtigungs-Override-Objekt (wirft ValueError bei Fehlern)."""
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        raise ValueError("berechtigungen_json muss ein JSON-Objekt sein")
    unknown = set(raw.keys()) - set(BERECHTIGUNGS_SCHLUESSEL)
    if unknown:
        raise ValueError(f"Unbekannte Berechtigungsschluessel: {', '.join(sorted(unknown))}")
    cleaned: Dict[str, Any] = {}
    base = dict(ROLLE_DEFAULTS["mitarbeiter"])
    for k, v in raw.items():
        if v is None:
            continue
        if isinstance(base[k], bool) and not isinstance(v, bool):
            raise ValueError(f"Berechtigung '{k}' erfordert einen booleschen Wert")
        test_payload = {**base, k: v}
        validated = BerechtigungsProfil.model_validate(test_payload)
        cleaned[k] = getattr(validated, k)
    return cleaned or None


def resolve_berechtigungen(mitarbeiter: Any) -> BerechtigungsProfil:
    """Berechnet das effektive Berechtigungsprofil aus Rolle + berechtigungen_json."""
    if mitarbeiter is None:
        return BerechtigungsProfil(**ROLLE_DEFAULTS["mitarbeiter"])

    rolle = (getattr(mitarbeiter, "rolle", None) or "mitarbeiter").strip()
    if rolle == "admin":
        return BerechtigungsProfil(**ROLLE_DEFAULTS["admin"])

    merged = dict(ROLLE_DEFAULTS.get(rolle, ROLLE_DEFAULTS["mitarbeiter"]))
    raw_overrides = getattr(mitarbeiter, "berechtigungen_json", None)
    if isinstance(raw_overrides, Mapping):
        for k, v in raw_overrides.items():
            if k in merged and v is not None:
                if isinstance(merged[k], bool) and not isinstance(v, bool):
                    continue
                merged[k] = v

    if rolle == "pruefer_readonly":
        for locked_key in _READONLY_LOCKED_FALSE_KEYS:
            merged[locked_key] = False

    try:
        return BerechtigungsProfil.model_validate(merged)
    except Exception:
        return BerechtigungsProfil(**ROLLE_DEFAULTS.get(rolle, ROLLE_DEFAULTS["mitarbeiter"]))


def has_override(mitarbeiter: Any, key: str) -> bool:
    """True wenn `berechtigungen_json` den Schluessel explizit setzt."""
    raw = getattr(mitarbeiter, "berechtigungen_json", None)
    return isinstance(raw, Mapping) and key in raw and raw[key] is not None
