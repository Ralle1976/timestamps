"""
TimeStamps Backend - Temporale Saetze (MS 4)
Pydantic schemas for /api/v1/saetze

Geldbetraege kommen als str mit zwei Nachkommastellen zurueck
(wie settings.py) - kein Float-Runden im Client.
"""
from datetime import date
from decimal import Decimal
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.saetze import ZUSCHLAG_TYPEN

GELD_MIN = Decimal("0.00")
GELD_MAX = Decimal("9999.99")


def _geld() -> dict:
    return dict(ge=GELD_MIN, le=GELD_MAX, decimal_places=2)


class QualifikationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    beschreibung: Optional[str] = Field(default=None, max_length=500)
    is_active: bool = True


class QualifikationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    beschreibung: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None


class QualifikationResponse(BaseModel):
    id: UUID
    name: str
    beschreibung: Optional[str] = None
    is_active: bool


class SatzBasisRequest(BaseModel):
    """Gemeinsame Pflichtfelder aller Satztabelle-Requests."""
    gueltig_von: date
    gueltig_bis: Optional[date] = None
    grund: str = Field(min_length=1, max_length=500, description="Warum (GoBD-Nachweis)")

    @field_validator("grund")
    @classmethod
    def _grund_nicht_leer(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("grund darf nicht nur Leerzeichen enthalten")
        return value

    @model_validator(mode="after")
    def _zeitraum_ordnung(self):
        if self.gueltig_bis is not None and self.gueltig_bis < self.gueltig_von:
            raise ValueError("gueltig_bis darf nicht vor gueltig_von liegen")
        return self


class QualifikationSatzCreate(SatzBasisRequest):
    qualifikation_id: UUID
    # mindestens einer von beiden (DB-CHECK check_qualifikation_satz_wert)
    lohnsatz_eur: Optional[Decimal] = Field(default=None, **_geld())
    kostensatz_eur: Optional[Decimal] = Field(default=None, **_geld())

    @model_validator(mode="after")
    def _mindestens_ein_satz(self):
        if self.lohnsatz_eur is None and self.kostensatz_eur is None:
            raise ValueError("lohnsatz_eur oder kostensatz_eur muss gesetzt sein")
        return self


class MitarbeiterStundensatzCreate(SatzBasisRequest):
    mitarbeiter_id: UUID
    lohnsatz_eur: Optional[Decimal] = Field(default=None, **_geld())
    kostensatz_eur: Optional[Decimal] = Field(default=None, **_geld())

    @model_validator(mode="after")
    def _mindestens_ein_satz(self):
        if self.lohnsatz_eur is None and self.kostensatz_eur is None:
            raise ValueError("lohnsatz_eur oder kostensatz_eur muss gesetzt sein")
        return self


class VerrechnungssatzCreate(SatzBasisRequest):
    auftrag_id: Optional[UUID] = None  # NULL = gilt mandantenweit
    leistung: str = Field(min_length=1, max_length=200)
    satz_eur: Decimal = Field(**_geld())


class ZuschlagssatzCreate(SatzBasisRequest):
    typ: Literal["ueberstunden", "nacht", "sonntag", "feiertag", "zulage"]
    qualifikation_id: Optional[UUID] = None  # NULL = gilt mandantenweit
    prozent: Optional[Decimal] = Field(
        default=None, ge=Decimal("0.00"), le=Decimal("200.00"), decimal_places=2
    )
    fix_eur: Optional[Decimal] = Field(default=None, **_geld())

    @model_validator(mode="after")
    def _genau_ein_wert(self):
        if (self.prozent is None) == (self.fix_eur is None):
            raise ValueError("genau eines von prozent oder fix_eur muss gesetzt sein")
        return self


class SatzZeitraumUpdate(BaseModel):
    """Zeitraum einer bestehenden Version anpassen (Schliessen bzw. Aufteilen).

    gueltig_bis=None schliesst nicht; zum Schliessen ein Ende angeben.
    Neue Saetze gehoeren nicht hierher - dafuer eine neue Version anlegen.
    """
    gueltig_bis: Optional[date] = None
    grund: str = Field(min_length=1, max_length=500)

    @field_validator("grund")
    @classmethod
    def _grund_nicht_leer(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("grund darf nicht nur Leerzeichen enthalten")
        return value


class SatzVersionResponse(BaseModel):
    """Eine zeitliche Version eines Satzes (Basis aller vier Tabellen)."""
    id: UUID
    lohnsatz_eur: Optional[str] = None
    kostensatz_eur: Optional[str] = None
    satz_eur: Optional[str] = None
    prozent: Optional[str] = None
    fix_eur: Optional[str] = None
    gueltig_von: date
    gueltig_bis: Optional[date] = None
    erstellt_von: Optional[UUID] = None
    grund: str
    created_at: str


class MitarbeiterStundensatzResponse(SatzVersionResponse):
    mitarbeiter_id: UUID


class QualifikationSatzResponse(SatzVersionResponse):
    qualifikation_id: UUID


class VerrechnungssatzResponse(SatzVersionResponse):
    auftrag_id: Optional[UUID] = None
    leistung: str


class ZuschlagssatzResponse(SatzVersionResponse):
    typ: str
    qualifikation_id: Optional[UUID] = None


class SatzListeResponse(BaseModel):
    """Alle Versionen eines Sachverhalts, absteigend nach gueltig_von."""
    versionen: List[SatzVersionResponse] = Field(default_factory=list)


class QualifikationMitSaetzenResponse(QualifikationResponse):
    satze_versionen: List[QualifikationSatzResponse] = Field(default_factory=list)
