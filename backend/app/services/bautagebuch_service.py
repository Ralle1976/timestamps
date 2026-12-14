"""
Bautagebuch Domain Service (Wave 8B - Pure Domain / No DB DDL)

Strukturiert Baustellen-Tagesberichte pro Auftrag und Datum:
- Wetter-Snapshot (z. B. Open-Meteo oder manuelle Eingabe)
- Geraetestunden, Subunternehmer-Anwesenheit, Material/Lieferscheine
- VOB/B-Behinderungshinweis mit Plausibilitaetspruefung

Hinweis: Technisches Datenvorbereitungs- und Dokumentationsmodell; ersetzt keine
rechtsverbindliche VOB/B-§6-Behinderungsanzeige gegenueber Auftraggebern.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

RECHTLICHER_HINWEIS_BAUTAGEBUCH = (
    "Technisches Bautagebuch-Modell; ersetzt keine rechtsverbindliche "
    "VOB/B-§6-Behinderungsanzeige und keine bauaufsichtliche Abnahme."
)


class WetterSnapshot(BaseModel):
    temperatur_min_c: Decimal = Field(..., ge=Decimal("-40"), le=Decimal("55"))
    temperatur_max_c: Decimal = Field(..., ge=Decimal("-40"), le=Decimal("60"))
    niederschlag_mm: Decimal = Field(Decimal("0.0"), ge=Decimal("0"))
    wind_kmh: Decimal = Field(Decimal("0.0"), ge=Decimal("0"))
    witterung: str = Field(..., min_length=2, max_length=120)
    quelle: Literal["open-meteo", "manuell"] = "manuell"

    @model_validator(mode="after")
    def _validate_temp_range(self) -> "WetterSnapshot":
        if self.temperatur_max_c < self.temperatur_min_c:
            raise ValueError("temperatur_max_c darf nicht kleiner als temperatur_min_c sein")
        return self


class GeraeteEinsatz(BaseModel):
    geraet_name: str = Field(..., min_length=1, max_length=160)
    stunden: Decimal = Field(..., ge=Decimal("0"), le=Decimal("24"))
    kosten_eur: Optional[Decimal] = Field(None, ge=Decimal("0"))


class SubunternehmerAnwesenheit(BaseModel):
    firma: str = Field(..., min_length=1, max_length=160)
    personen: int = Field(..., ge=1, le=500)
    stunden: Decimal = Field(..., ge=Decimal("0"), le=Decimal("24"))
    gewerk: str = Field(..., min_length=1, max_length=120)


class MaterialPosition(BaseModel):
    bezeichnung: str = Field(..., min_length=1, max_length=200)
    menge: Decimal = Field(..., gt=Decimal("0"))
    einheit: str = Field(..., min_length=1, max_length=40)
    lieferschein_nr: Optional[str] = Field(None, max_length=80)


class BautagesberichtEingabe(BaseModel):
    auftrag_id: str = Field(..., min_length=1, max_length=80)
    datum: date
    arbeitsstunden_eigenpersonal: Decimal = Field(..., ge=Decimal("0"))
    wetter: Optional[WetterSnapshot] = None
    geraete: List[GeraeteEinsatz] = Field(default_factory=list)
    subunternehmer: List[SubunternehmerAnwesenheit] = Field(default_factory=list)
    materialien: List[MaterialPosition] = Field(default_factory=list)
    tagesleistung_text: Optional[str] = Field(None, max_length=2000)
    vob_behinderung: bool = False
    vob_grund: Optional[str] = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _validate_vob_behinderung(self) -> "BautagesberichtEingabe":
        if self.vob_behinderung:
            grund = (self.vob_grund or "").strip()
            if len(grund) < 10:
                raise ValueError(
                    "Bei gemeldeter VOB-Behinderung muss vob_grund mindestens 10 Zeichen enthalten"
                )
        return self


class BautagesberichtZusammenfassung(BaseModel):
    auftrag_id: str
    datum: date
    eigenpersonal_stunden: Decimal
    geraete_stunden_gesamt: Decimal
    geraete_kosten_eur_gesamt: Decimal
    subunternehmer_personen_gesamt: int
    subunternehmer_manntage_stunden: Decimal
    gesamtstunden_baustelle: Decimal
    materialpositionen_anzahl: int
    wetter: Optional[WetterSnapshot] = None
    vob_behinderung: bool
    vob_grund: Optional[str] = None
    hinweis_recht: str = RECHTLICHER_HINWEIS_BAUTAGEBUCH


def _round2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"))


def erstelle_bautagesbericht(
    eingabe: BautagesberichtEingabe,
) -> BautagesberichtZusammenfassung:
    """Validiert und aggregiert einen strukturierten Baustellen-Tagesbericht."""
    geraete_h = sum((g.stunden for g in eingabe.geraete), Decimal("0"))
    geraete_eur = sum(
        (g.kosten_eur or Decimal("0") for g in eingabe.geraete),
        Decimal("0"),
    )
    sub_personen = sum(s.personen for s in eingabe.subunternehmer)
    sub_h = sum(
        (Decimal(s.personen) * s.stunden for s in eingabe.subunternehmer),
        Decimal("0"),
    )
    gesamt_h = eingabe.arbeitsstunden_eigenpersonal + sub_h

    return BautagesberichtZusammenfassung(
        auftrag_id=eingabe.auftrag_id,
        datum=eingabe.datum,
        eigenpersonal_stunden=_round2(eingabe.arbeitsstunden_eigenpersonal),
        geraete_stunden_gesamt=_round2(geraete_h),
        geraete_kosten_eur_gesamt=_round2(geraete_eur),
        subunternehmer_personen_gesamt=sub_personen,
        subunternehmer_manntage_stunden=_round2(sub_h),
        gesamtstunden_baustelle=_round2(gesamt_h),
        materialpositionen_anzahl=len(eingabe.materialien),
        wetter=eingabe.wetter,
        vob_behinderung=eingabe.vob_behinderung,
        vob_grund=eingabe.vob_grund.strip() if eingabe.vob_grund else None,
        hinweis_recht=RECHTLICHER_HINWEIS_BAUTAGEBUCH,
    )
