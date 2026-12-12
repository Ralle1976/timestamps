"""
TimeStamps Backend - JArbSchG Schemas
Pydantic v2 Schemas für Jugendarbeitsschutzgesetz API
"""
from datetime import date, time, datetime
from typing import Optional, List
from uuid import UUID
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict


class Altersgruppe(str, Enum):
    """Altersgruppen nach JArbSchG"""
    KIND = "KIND"
    JUGENDLICH = "JUGENDLICH"
    VOLLJAEHRIG = "VOLLJAEHRIG"


class ComplianceStatusEnum(str, Enum):
    """Compliance-Status für JArbSchG"""
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class Schweregrad(str, Enum):
    """Schweregrad von Verstößen"""
    INFO = "INFO"
    WARNUNG = "WARNUNG"
    KRITISCH = "KRITISCH"
    BLOCKIERUNG = "BLOCKIERUNG"


class VerstossTyp(str, Enum):
    """Typen von JArbSchG-Verstößen"""
    MAX_TAGESARBEITSZEIT = "MAX_TAGESARBEITSZEIT"
    MAX_WOCHENARBEITSZEIT = "MAX_WOCHENARBEITSZEIT"
    ARBEITSZEITFENSTER = "ARBEITSZEITFENSTER"
    NACHTARBEIT = "NACHTARBEIT"
    SONNTAGSARBEIT = "SONNTAGSARBEIT"
    FEIERTAGSARBEIT = "FEIERTAGSARBEIT"
    PAUSE_NICHT_EINGEHALTEN = "PAUSE_NICHT_EINGEHALTEN"
    KEINE_ERSATZRUHETAG = "KEINE_ERSATZRUHETAG"
    MIN_DESTFREIZEIT = "MIN_DESTFREIZEIT"


class JugendschutzProfilCreate(BaseModel):
    """Schema zum Erstellen eines Jugendschutz-Profils"""
    employee_id: UUID
    geburtsdatum: date
    vollzeitschulpflicht: bool = False
    # Model speichert die Anzahl der Tage/Woche (0-7), keine Wochentagsliste
    berufsschultage: Optional[int] = Field(default=None, ge=0, le=7, description="Anzahl Berufsschultage pro Woche")
    model_config = ConfigDict(from_attributes=True)


class JugendschutzProfilResponse(BaseModel):
    """Response-Schema für Jugendschutz-Profil"""
    id: UUID
    tenant_id: UUID
    employee_id: UUID
    geburtsdatum: date
    altersgruppe: Altersgruppe
    vollzeitschulpflicht: bool
    berufsschultage: Optional[int]
    ist_jarbchg_relevant: bool
    created_at: datetime
    updated_at: Optional[datetime]
    model_config = ConfigDict(from_attributes=True)


class JugendschutzRestriktionResponse(BaseModel):
    """Response-Schema für Restriktionen"""
    id: UUID
    employee_id: UUID
    max_tagesarbeitszeit: float
    max_wochenarbeitszeit: float
    arbeitszeitfenster_start: time
    arbeitszeitfenster_ende: time
    nachtarbeitsverbot: bool
    sonntagsarbeitsverbot: bool
    model_config = ConfigDict(from_attributes=True)


class JugendschutzVerstossResponse(BaseModel):
    """Response-Schema für Verstöße"""
    id: UUID
    employee_id: UUID
    datum: date
    verstoss_typ: VerstossTyp
    schweregrad: Schweregrad
    beschreibung: str
    behoben: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ComplianceStatusResponse(BaseModel):
    """Response-Schema für Compliance-Status"""
    employee_id: UUID
    status: ComplianceStatusEnum
    altersgruppe: Altersgruppe
    ist_jarbchg_relevant: bool
    aktive_verstoesse: int
    warnungen_30_tage: int
    kritische_verstoesse_30_tage: int


class ValidateWorkTimeRequest(BaseModel):
    """Request zum Validieren einer geplanten Arbeitszeit"""
    employee_id: UUID
    datum: date
    arbeitsbeginn: time
    arbeitsende: time
    geplante_pause_minuten: int = 0


class ValidateWorkTimeResponse(BaseModel):
    """Response der Arbeitszeitvalidierung"""
    is_valid: bool
    violations: List[str] = []
    warnings: List[str] = []
    required_break_minutes: int
    remaining_daily_hours: float
    remaining_weekly_hours: float
    work_window_valid: bool
    night_work_detected: bool
