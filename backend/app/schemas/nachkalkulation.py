"""
TimeStamps Backend - Soll-Ist-Nachkalkulation (MS 4)
Pydantic schemas for /api/v1/nachkalkulation

Soll-Ist-Vergleich pro Auftrag/Kolonne/Zeitraum: Lohn- und Kostensaetze
werden historisch zum Buchungsdatum aufgeloest (nicht heute gueltig!),
Zuschlaege aus den versionierten zuschlagssaetze, der Verrechnungssatz
aus verrechnungssaetze (auftragsspezifisch vor mandantenweit).
"""
from datetime import date
from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models.saetze import ZUSCHLAG_TYPEN


class NachkalkulationAnfrage(BaseModel):
    """Zeitraum obligatorisch; Auftraege/Kolonnen optional einschraenken."""

    zeitraum_von: date
    zeitraum_bis: date
    auftrag_id: Optional[UUID] = None
    kolonne_id: Optional[UUID] = None

    @model_validator(mode="after")
    def _zeitraum_ordnung(self):
        if self.zeitraum_bis < self.zeitraum_von:
            raise ValueError("zeitraum_bis darf nicht vor zeitraum_von liegen")
        return self


class NachkalkulationExportAnfrage(NachkalkulationAnfrage):
    format: str = Field(default="csv", pattern="^(csv|pdf)$")


class NachkalkulationZuschlag(BaseModel):
    """Zuschlag auf Lohn-/Kostensatz fuer geleistete Stunden (Prozent oder Fix)."""
    typ: str
    stunden: float
    betrag_eur: str
    quelle: str = Field(description="z.B. '25%' oder 'fix 2.50 EUR/Std'")


class NachkalkulationZeile(BaseModel):
    """Ein Mitarbeiter an einem Buchungstag in einer Gruppe (Saetze zum Tag)."""
    mitarbeiter_id: UUID
    mitarbeiter_name: str
    qualifikation_name: Optional[str] = None
    tag: Optional[date] = None
    stunden: float
    satz_basis: str = Field(
        description="'mitarbeiter' | 'qualifikation' | 'kein_satz'"
    )
    lohnsatz_eur: Optional[str] = None
    kostensatz_eur: Optional[str] = None
    zuschlaege: List[NachkalkulationZuschlag] = Field(default_factory=list)
    lohn_eur: str
    kosten_eur: str
    verrechnung_eur: str
    deckungsbeitrag_eur: str


class NachkalkulationSumme(BaseModel):
    stunden: float
    zuschlag_eur: str
    lohn_eur: str
    kosten_eur: str
    verrechnung_eur: str
    deckungsbeitrag_eur: str


class NachkalkulationGruppe(BaseModel):
    """Soll-Ist je Auftrag x Kolonne (NULL = ohne Zuordnung)."""
    auftrag_id: Optional[UUID] = None
    auftrag_name: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    kolonne_name: Optional[str] = None
    zeilen: List[NachkalkulationZeile] = Field(default_factory=list)
    summe: Optional[NachkalkulationSumme] = None


class NachkalkulationResponse(BaseModel):
    """Soll-Ist-Nachkalkulation fuer einen Zeitraum, gruppiert nach Auftrag/Kolonne."""
    zeitraum_von: date
    zeitraum_bis: date
    gruppen: List[NachkalkulationGruppe] = Field(default_factory=list)
    summen: NachkalkulationSumme
    warnungen: List[str] = Field(default_factory=list)

