"""Schemas fuer Kalender- und Team-Matrix (MS3)."""
from datetime import date, datetime
from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class MatrixTag(BaseModel):
    """Eine Tagesspalte der Matrix."""

    datum: date
    wochentag: str
    ist_wochenende: bool
    ist_feiertag: bool
    feiertag: Optional[str] = None
    ist_heute: bool


class MatrixZelle(BaseModel):
    """Status eines Mitarbeiters an einem Tag (Farbe/Icon macht die UI)."""

    status: str
    netto_stunden: float
    pausen_minuten: int
    fehlbuchungen: List[str] = Field(default_factory=list)
    hinweise: List[str] = Field(default_factory=list)
    export_gesperrt: bool = False
    export_sperre_grund: Optional[str] = None
    korrektur_offen: int = 0


class MatrixMitarbeiter(BaseModel):
    """Eine Zeile der Matrix."""

    id: UUID
    name: str
    kolonne_id: Optional[UUID] = None
    kolonne_name: Optional[str] = None
    tage: Dict[str, MatrixZelle]


class MatrixLegendeEintrag(BaseModel):
    label: str
    ton: str
    beschreibung: str


class TeamMatrixResponse(BaseModel):
    """Antwort von GET /kalender/matrix."""

    von_datum: date
    bis_datum: date
    tage: List[MatrixTag]
    mitarbeiter: List[MatrixMitarbeiter]
    legende: Dict[str, MatrixLegendeEintrag]
    generiert_am: datetime
