"""
TimeStamps Backend - Schichtplan-API-Schemas (MS 8)

Pydantic-Request/-Response-Modelle fuer den /schichtplan-Router.
Eigene Datei statt app/models/schemas.py: die Stammdaten-Datei liegt an
der 500-Zeilen-Grenze der File-Size-Governance (Prezedenz auth_schemas).
"""
from datetime import date, time
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# === Requests ================================================================


class SchichtDefinitionRequest(BaseModel):
    code: str = Field(min_length=1, max_length=10)
    name: str = Field(min_length=1, max_length=100)
    schichtart: str = Field(pattern="^(frueh|spaet|nacht|wochenende)$")
    start_zeit: time
    ende_zeit: time
    uebergabe_min: int = Field(default=15, ge=0, le=120)
    kurzpausen_bezahlt_min: int = Field(default=0, ge=0, le=120)
    kurzpausen_unbezahlt_min: int = Field(default=0, ge=0, le=240)
    mindestbesetzung: int = Field(default=1, ge=1, le=100)
    pflicht_qualifikation: Optional[str] = Field(default=None, max_length=100)
    ist_wechselschicht: bool = False


class SchichtZyklusRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    muster: str = Field(min_length=1, max_length=200)
    zyklus_startdatum: date


class SchichtGruppeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    zyklus_id: UUID
    gruppen_offset: int = Field(default=0, ge=0, le=3650)
    kolonne_id: Optional[UUID] = None


class SchichtZuordnungRequest(BaseModel):
    user_id: UUID
    datum: date
    schicht_definition_id: Optional[UUID] = None
    typ: str = Field(pattern="^(manuell|tausch|ausnahme)$", default="manuell")
    grund: Optional[str] = Field(default=None, max_length=500)
    tausch_partner: Optional[UUID] = None
    force: bool = False


class SchichtTauschRequest(BaseModel):
    """Tausch zweier Zuordnungen (wer uebernimmt wessen Schicht)."""

    zuordnung_id: UUID
    neuer_user_id: UUID
    grund: Optional[str] = Field(default=None, max_length=500)
    force: bool = False


# === Responses ===============================================================


class SchichtDefinitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    schichtart: str
    start_zeit: time
    ende_zeit: time
    uebergabe_min: int
    kurzpausen_bezahlt_min: int
    kurzpausen_unbezahlt_min: int
    mindestbesetzung: int
    pflicht_qualifikation: Optional[str]
    ist_wechselschicht: bool
    ist_aktiv: bool


class SchichtZyklusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    muster: str
    zyklus_laenge: int
    zyklus_startdatum: date
    ist_aktiv: bool


class SchichtGruppeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    zyklus_id: UUID
    gruppen_offset: int
    kolonne_id: Optional[UUID]
    ist_aktiv: bool


class GuardErgebnisResponse(BaseModel):
    ebene: str
    regel: str
    text: str


class SchichtZuordnungResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    datum: date
    schicht_definition_id: Optional[UUID]
    typ: str
    grund: Optional[str]
    tausch_partner: Optional[UUID]
    is_storniert: bool
    guards: List[GuardErgebnisResponse] = []
    # stornierte Vorgaengerin, wenn eine identische Zuordnung ersetzt wurde
    ersetzt_zuordnung_id: Optional[UUID] = None


class PlanZelle(BaseModel):
    """Eine Zelle des Plan-Grids: (Datum, Gruppe) -> aufgeloester Code."""

    datum: date
    gruppe: str
    code: Optional[str]
    quelle: str


class PlanTag(BaseModel):
    datum: date
    zellen: List[PlanZelle]


class PlanBlocker(BaseModel):
    """Hinweis auf einen ungueltigen oder noch nicht gestarteten Alt-Zyklus (kein 500)."""

    zyklus_id: Optional[UUID] = None
    name: str
    fehler_code: str
    hinweis: str


class PlanResponse(BaseModel):
    von: date
    bis: date
    beginntag_prinzip: str
    status: str = "ok"
    blocker: List[PlanBlocker] = []
    tage: List[PlanTag]
    definitionen: List[SchichtDefinitionResponse]
    zuordnungen: List[SchichtZuordnungResponse] = []


class ZyklusValidierenRequest(BaseModel):
    muster: str = Field(min_length=1, max_length=200)
    zyklus_startdatum: date
    gruppen_offset: int = Field(default=0, ge=0, le=3650)
    vorschau_tage: int = Field(default=14, ge=1, le=28)


class MusterSegmentResponse(BaseModel):
    anzahl: int
    token: str


class VorschauTagResponse(BaseModel):
    datum: date
    wochentag: str
    code: str
    von: Optional[str] = None
    bis: Optional[str] = None
    netto_stunden: float = 0.0


class ValidierungsBefundResponse(BaseModel):
    code: str
    stufe: str
    feld: str
    position: Optional[int] = None
    wert: Optional[str] = None
    hinweis: str
    beispiel: Optional[str] = None


class ZyklusValidierenResponse(BaseModel):
    status: str
    normalisiert: Optional[str] = None
    laenge: int
    segmente: List[MusterSegmentResponse] = []
    vorschau: List[VorschauTagResponse] = []
    befunde: List[ValidierungsBefundResponse] = []


class ZuschlagZeile(BaseModel):
    """Eine §3b-Zuschlags-Zeile (steuerlich, minutengenau gesplittet)."""

    tag: date
    user_id: UUID
    code: Optional[str]
    netto_stunden: float
    nacht_stunden: float
    sonntag_stunden: float
    feiertag_stunden: float
    samstag_stunden: float
    vorfeiertag_stunden: float
    wechselschicht_stunden: float
    kumuliert: bool
    kaskade_modus: str


class ZuschlagResponse(BaseModel):
    von: date
    bis: date
    kaskade_modus: str
    zeilen: List[ZuschlagZeile]
