"""
TimeStamps Backend - Planung Schemas: Ressourcen-Stammdaten (MS 9)

Employees, machines and external workers share one resource shape; the
detail schema adds the time-valid rates and the blocked days.
"""
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import Field, model_validator

from .common import BaseSchema


class RessourceTyp(str, Enum):
    MITARBEITER = "mitarbeiter"
    MASCHINE = "maschine"
    EXTERN = "extern"
    FAHRZEUG = "fahrzeug"


class SperrzeitTyp(str, Enum):
    WARTUNG = "wartung"
    TUEV_UVV = "tuev_uvv"
    ABWESENHEIT = "abwesenheit"
    SONSTIGES = "sonstiges"


class Wochentag(str, Enum):
    MO = "mo"
    DI = "di"
    MI = "mi"
    DO = "do"
    FR = "fr"
    SA = "sa"
    SO = "so"


class QualifikationIn(BaseSchema):
    code: str = Field(..., min_length=1, max_length=50, description="Kurzcode, eindeutig je Mandant")
    bezeichnung: str = Field(..., min_length=1, max_length=200)
    beschreibung: Optional[str] = Field(None, max_length=2000)
    ist_aktiv: bool = True


class QualifikationOut(BaseSchema):
    id: UUID
    code: str
    bezeichnung: str
    beschreibung: Optional[str] = None
    ist_aktiv: bool


class QualifikationPatch(BaseSchema):
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    bezeichnung: Optional[str] = Field(None, min_length=1, max_length=200)
    beschreibung: Optional[str] = Field(None, max_length=2000)
    ist_aktiv: Optional[bool] = None


class RessourceIn(BaseSchema):
    typ: RessourceTyp
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    mitarbeiter_id: Optional[UUID] = None
    kennzeichen: Optional[str] = Field(None, max_length=100)
    kategorie: Optional[str] = Field(None, max_length=100)
    kolonne_id: Optional[UUID] = None
    benoetigte_qualifikation_id: Optional[UUID] = None
    arbeitstage: Optional[List[Wochentag]] = Field(None, min_length=1, max_length=7)
    tages_soll_stunden: Optional[Decimal] = Field(None, gt=0, le=24)
    ist_aktiv: bool = True

    @model_validator(mode="after")
    def _identitaet(self) -> "RessourceIn":
        if self.typ == RessourceTyp.MITARBEITER and self.mitarbeiter_id is None:
            raise ValueError("mitarbeiter_id ist bei einer Mitarbeiter-Ressource erforderlich")
        if self.typ == RessourceTyp.MITARBEITER and self.kolonne_id is not None:
            raise ValueError("Mitarbeiter folgen der Kolonne des Mitarbeiterstamms")
        if self.typ != RessourceTyp.MITARBEITER and not self.name:
            raise ValueError("name ist bei Maschinen und externen Ressourcen erforderlich")
        if self.typ != RessourceTyp.MASCHINE and self.benoetigte_qualifikation_id is not None:
            raise ValueError("benoetigte_qualifikation_id ist nur bei Maschinen erlaubt")
        if self.arbeitstage is not None and len(set(self.arbeitstage)) != len(self.arbeitstage):
            raise ValueError("arbeitstage enthält einen Wochentag mehrfach")
        return self


class RessourcePatch(BaseSchema):
    """typ and mitarbeiter_id are immutable: a resource is never re-bound to
    another employee (qualifications, rates and history hang on it)."""
    # kolonne_id is the crew of a machine/extern resource; null clears it

    name: Optional[str] = Field(None, min_length=1, max_length=200)
    kennzeichen: Optional[str] = Field(None, max_length=100)
    kategorie: Optional[str] = Field(None, max_length=100)
    kolonne_id: Optional[UUID] = None
    benoetigte_qualifikation_id: Optional[UUID] = None
    arbeitstage: Optional[List[Wochentag]] = Field(None, min_length=1, max_length=7)
    tages_soll_stunden: Optional[Decimal] = Field(None, gt=0, le=24)
    ist_aktiv: Optional[bool] = None


class QualifikationKurz(BaseSchema):
    id: UUID
    code: str
    bezeichnung: str


class RessourceQualifikationOut(BaseSchema):
    qualifikation_id: UUID
    code: str
    bezeichnung: str
    ausgestellt_am: Optional[date] = None
    gueltig_bis: Optional[date] = None


class RessourceOut(BaseSchema):
    id: UUID
    typ: RessourceTyp
    # display name: employee resources carry the person's name
    name: str
    mitarbeiter_id: Optional[UUID] = None
    kennzeichen: Optional[str] = None
    kategorie: Optional[str] = None
    kolonne_id: Optional[UUID] = None
    benoetigte_qualifikation: Optional[QualifikationKurz] = None
    arbeitstage: Optional[List[Wochentag]] = None
    tages_soll_stunden: Optional[Decimal] = None
    ist_aktiv: bool
    qualifikationen: List[RessourceQualifikationOut]


class RessourceQualifikationIn(BaseSchema):
    qualifikation_id: UUID
    ausgestellt_am: Optional[date] = None
    # None = open-ended; the conflict guard compares it with the entry's first day
    gueltig_bis: Optional[date] = None

    @model_validator(mode="after")
    def _zeitraum(self) -> "RessourceQualifikationIn":
        if (
            self.gueltig_bis is not None
            and self.ausgestellt_am is not None
            and self.gueltig_bis < self.ausgestellt_am
        ):
            raise ValueError("gueltig_bis darf nicht vor ausgestellt_am liegen")
        return self


class RessourceStundensatzIn(BaseSchema):
    satz_eur: Decimal = Field(..., ge=0, max_digits=10, decimal_places=2)
    gueltig_von: date
    gueltig_bis: Optional[date] = None

    @model_validator(mode="after")
    def _zeitraum(self) -> "RessourceStundensatzIn":
        if self.gueltig_bis is not None and self.gueltig_bis < self.gueltig_von:
            raise ValueError("gueltig_bis darf nicht vor gueltig_von liegen")
        return self


class RessourceStundensatzOut(BaseSchema):
    id: UUID
    satz_eur: Decimal
    gueltig_von: date
    gueltig_bis: Optional[date] = None


class RessourceSperrzeitIn(BaseSchema):
    typ: SperrzeitTyp
    von: date
    bis: date
    bezeichnung: Optional[str] = Field(None, max_length=200)

    @model_validator(mode="after")
    def _zeitraum(self) -> "RessourceSperrzeitIn":
        if self.bis < self.von:
            raise ValueError("bis darf nicht vor von liegen")
        if self.typ == SperrzeitTyp.ABWESENHEIT and self.bezeichnung:
            raise ValueError("Abwesenheiten tragen keine Bezeichnung (Art. 9 DSGVO)")
        return self


class RessourceSperrzeitOut(BaseSchema):
    id: UUID
    typ: SperrzeitTyp
    von: date
    bis: date
    bezeichnung: Optional[str] = None


class RessourceDetailOut(RessourceOut):
    stundensaetze: List[RessourceStundensatzOut]
    sperrzeiten: List[RessourceSperrzeitOut]


class MitarbeiterSyncIn(BaseSchema):
    # explicit yes: the call creates one row per employee, so a blind or
    # empty request (monitoring sweeps send {}) must not trigger it
    bestaetigt: bool


class MitarbeiterSyncOut(BaseSchema):
    erstellt: int
