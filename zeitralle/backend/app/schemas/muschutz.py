"""
TimeStamps Backend - Mutterschutz Schemas
Pydantic v2 schemas for maternity protection (MuSchG) data structures
"""

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class MutterschutzStatus(str, Enum):
    """Status of maternity protection period"""
    AKTIV = "AKTIV"
    BEENDET = "BEENDET"


class BeschaeftigungsverbotTyp(str, Enum):
    """Types of employment bans during maternity protection"""
    ABSOLUT = "ABSOLUT"
    INDIVIDUELL = "INDIVIDUELL"
    BETRIEBLICH = "BETRIEBLICH"


class RestrictionSeverity(str, Enum):
    """Severity levels for work restrictions"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Restriction(BaseModel):
    """Work restriction for pregnant employee"""
    type: str = Field(..., description="Type of restriction")
    description: str = Field(..., description="Human-readable description")
    start_date: date = Field(..., description="Start date of restriction")
    end_date: date = Field(..., description="End date of restriction")
    severity: RestrictionSeverity = Field(..., description="Severity level")


class ComplianceStatus(BaseModel):
    """Overall compliance status for maternity protection"""
    employee_id: UUID = Field(..., description="Employee ID")
    is_compliant: bool = Field(..., description="Overall compliance status")
    overall_status: str = Field(..., description="Detailed status description")
    violations: List[str] = Field(default_factory=list, description="List of violations")
    restrictions: List[Restriction] = Field(default_factory=list, description="Active restrictions")


class MutterschutzProfilBase(BaseModel):
    """Base schema for maternity protection profile"""
    employee_id: UUID = Field(..., description="Employee ID")
    schwangerschaft_gemeldet_am: date = Field(..., description="Date when pregnancy was reported")
    errechneter_entbindungstermin: date = Field(..., description="Expected delivery date")
    tatsaechlicher_entbindungstermin: Optional[date] = Field(None, description="Actual delivery date")
    schutzfrist_beginn: date = Field(..., description="Start of protection period")
    schutzfrist_ende: date = Field(..., description="End of protection period")
    status: MutterschutzStatus = Field(..., description="Current status")
    notizen: Optional[str] = Field(None, description="Additional notes")

    @model_validator(mode="after")
    def validate_dates(self) -> "MutterschutzProfilBase":
        if self.schutzfrist_ende < self.schutzfrist_beginn:
            raise ValueError("Protection end date must be after start date")
        if self.errechneter_entbindungstermin < self.schwangerschaft_gemeldet_am:
            raise ValueError("Expected delivery date must be after report date")
        return self


class MutterschutzProfilCreate(BaseModel):
    """Schema for creating maternity protection profile"""
    employee_id: UUID = Field(..., description="Employee ID")
    errechneter_entbindungstermin: date = Field(..., description="Expected delivery date")
    notizen: Optional[str] = Field(None, description="Additional notes")

    @field_validator("errechneter_entbindungstermin")
    @classmethod
    def validate_future_date(cls, v: date) -> date:
        if v < date.today():
            raise ValueError("Expected delivery date must be in the future")
        return v


class MutterschutzProfilResponse(MutterschutzProfilBase):
    """Schema for maternity protection profile response"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Profile ID")
    tenant_id: UUID = Field(..., description="Tenant ID")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class BeschaeftigungsverbotBase(BaseModel):
    """Base schema for employment ban"""
    employee_id: UUID = Field(..., description="Employee ID")
    mutterschutz_profil_id: UUID = Field(..., description="Maternity protection profile ID")
    typ: BeschaeftigungsverbotTyp = Field(..., description="Type of employment ban")
    von_datum: date = Field(..., description="Start date of ban")
    bis_datum: date = Field(..., description="End date of ban")
    begruendung: str = Field(..., description="Justification for the ban")
    aerztliches_attest_vorhanden: bool = Field(False, description="Medical certificate available")
    genehmigt_von: Optional[UUID] = Field(None, description="Approved by")
    genehmigt_am: Optional[datetime] = Field(None, description="Approval timestamp")

    @model_validator(mode="after")
    def validate_ban_period(self) -> "BeschaeftigungsverbotBase":
        if self.bis_datum < self.von_datum:
            raise ValueError("Ban end date must be after start date")
        return self


class BeschaeftigungsverbotCreate(BeschaeftigungsverbotBase):
    """Schema for creating employment ban"""
    pass


class BeschaeftigungsverbotResponse(BeschaeftigungsverbotBase):
    """Schema for employment ban response"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Ban ID")
    tenant_id: UUID = Field(..., description="Tenant ID")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class StillzeitBase(BaseModel):
    """Base schema for breastfeeding time"""
    employee_id: UUID = Field(..., description="Employee ID")
    mutterschutz_profil_id: UUID = Field(..., description="Maternity protection profile ID")
    datum: date = Field(..., description="Date of breastfeeding")
    dauer_minuten: int = Field(..., description="Duration in minutes", ge=1, le=120)
    notiz: Optional[str] = Field(None, description="Optional note")


class StillzeitCreate(StillzeitBase):
    """Schema for creating breastfeeding time record"""
    pass


class StillzeitResponse(StillzeitBase):
    """Schema for breastfeeding time response"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Record ID")
    tenant_id: UUID = Field(..., description="Tenant ID")
    erfasst_um: datetime = Field(..., description="Recording timestamp")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class GefaehrdungsbeurteilungBase(BaseModel):
    """Base schema for risk assessment"""
    employee_id: UUID = Field(..., description="Employee ID")
    mutterschutz_profil_id: UUID = Field(..., description="Maternity protection profile ID")
    datum: date = Field(..., description="Assessment date")
    gefaehrdungsfaktoren: Optional[Dict[str, Any]] = Field(None, description="Risk factors")
    massnahmen: str = Field(..., description="Recommended measures")
    beurteilung_ergebnis: str = Field(..., description="Assessment result")
    naechste_beurteilung: Optional[date] = Field(None, description="Next assessment date")
    genehmigt_von: Optional[UUID] = Field(None, description="Approved by")
    genehmigt_am: Optional[datetime] = Field(..., description="Approval timestamp") if False else Field(None, description="Approval timestamp")
    notizen: Optional[str] = Field(None, description="Additional notes")


class GefaehrdungsbeurteilungCreate(GefaehrdungsbeurteilungBase):
    """Schema for creating risk assessment"""
    pass


class GefaehrdungsbeurteilungResponse(GefaehrdungsbeurteilungBase):
    """Schema for risk assessment response"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Assessment ID")
    tenant_id: UUID = Field(..., description="Tenant ID")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class MuSchGComplianceCheck(BaseModel):
    """Schema for MuSchG compliance check request"""
    employee_id: UUID = Field(..., description="Employee ID")
    check_date: Optional[date] = Field(None, description="Date to check (default: today)")


class WorkTimeCheck(BaseModel):
    """Schema for work time compliance check"""
    employee_id: UUID = Field(..., description="Employee ID")
    work_time: datetime = Field(..., description="DateTime to check")


class NursingTimeQuery(BaseModel):
    """Schema for nursing time query parameters"""
    employee_id: UUID = Field(..., description="Employee ID")
    start_date: Optional[date] = Field(None, description="Start date for filtering")
    end_date: Optional[date] = Field(None, description="End date for filtering")


class ComplianceQuery(BaseModel):
    """Schema for compliance check query parameters"""
    employee_id: UUID = Field(..., description="Employee ID")
    check_date: Optional[date] = Field(None, description="Date to check (default: today)")
