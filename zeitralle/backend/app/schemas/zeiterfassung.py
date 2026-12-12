"""
TimeStamps Backend - Zeiterfassung Schemas
Pydantic schemas for Time Tracking (Clock In/Out)
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, List
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID
from enum import Enum

from .common import BaseSchema, TimestampSchema, TenantSchema, PaginatedResponse


# =============================================================================
# ENUMS
# =============================================================================

class ZeiterfassungTyp(str, Enum):
    """Time entry types"""
    KOMMEN = "kommen"
    GEHEN = "gehen"
    PAUSE_START = "pause_start"
    PAUSE_ENDE = "pause_ende"
    DIENSTGANG = "dienstgang"


# =============================================================================
# BASE SCHEMAS
# =============================================================================

class ZeiterfassungBase(BaseSchema):
    """Base Zeiterfassung schema with common fields"""
    typ: ZeiterfassungTyp = Field(..., description="Type of time entry")
    auftrag_id: Optional[UUID] = Field(None, description="Project ID")
    kolonne_id: Optional[UUID] = Field(None, description="Team ID")
    notiz: Optional[str] = Field(None, max_length=500, description="Optional note")
    timestamp: Optional[datetime] = Field(None, description="Timestamp (defaults to now)")


# =============================================================================
# REQUEST SCHEMAS
# =============================================================================

class ClockInRequest(BaseSchema):
    """Schema for clock-in request"""
    auftrag_id: Optional[UUID] = Field(None, description="Project ID to clock in to")
    kolonne_id: Optional[UUID] = Field(None, description="Team ID to clock in with")
    notiz: Optional[str] = Field(None, max_length=500, description="Optional note")
    gps_lat: Optional[Decimal] = Field(None, ge=-90, le=90, description="GPS latitude")
    gps_lng: Optional[Decimal] = Field(None, ge=-180, le=180, description="GPS longitude")
    timestamp: Optional[datetime] = Field(None, description="Custom timestamp (defaults to now)")


class ClockOutRequest(BaseSchema):
    """Schema for clock-out request"""
    notiz: Optional[str] = Field(None, max_length=500, description="Optional note")
    gps_lat: Optional[Decimal] = Field(None, ge=-90, le=90, description="GPS latitude")
    gps_lng: Optional[Decimal] = Field(None, ge=-180, le=180, description="GPS longitude")
    timestamp: Optional[datetime] = Field(None, description="Custom timestamp (defaults to now)")


class PauseRequest(BaseSchema):
    """Schema for pause start/end request"""
    typ: ZeiterfassungTyp = Field(..., description="pause_start or pause_ende")
    notiz: Optional[str] = Field(None, max_length=500, description="Optional note")
    timestamp: Optional[datetime] = Field(None, description="Custom timestamp (defaults to now)")

    @field_validator('typ')
    @classmethod
    def validate_typ(cls, v):
        if v not in [ZeiterfassungTyp.PAUSE_START, ZeiterfassungTyp.PAUSE_ENDE]:
            raise ValueError('typ must be pause_start or pause_ende')
        return v


class ManualTimeEntryCreate(BaseSchema):
    """Schema for manually creating a time entry"""
    user_id: UUID = Field(..., description="Employee ID")
    typ: ZeiterfassungTyp = Field(..., description="Type of time entry")
    auftrag_id: Optional[UUID] = Field(None, description="Project ID")
    kolonne_id: Optional[UUID] = Field(None, description="Team ID")
    timestamp: datetime = Field(..., description="Time entry timestamp")
    notiz: Optional[str] = Field(None, max_length=500, description="Optional note")
    is_manual: bool = Field(True, description="Mark as manually created")


# =============================================================================
# RESPONSE SCHEMAS
# =============================================================================

class ZeiterfassungResponse(ZeiterfassungBase, TenantSchema, TimestampSchema):
    """Schema for Zeiterfassung response"""
    id: UUID
    user_id: UUID
    timestamp: datetime
    timestamp_gerundet: Optional[datetime] = Field(None, description="Rounded timestamp")
    gps_lat: Optional[Decimal] = None
    gps_lng: Optional[Decimal] = None
    device_info: Optional[str] = None
    is_manual: bool = Field(False, description="Was this entry manually created?")

    # Optional: Include related data
    user_name: Optional[str] = Field(None, description="Employee name")
    auftrag_name: Optional[str] = Field(None, description="Project name")
    kolonne_name: Optional[str] = Field(None, description="Team name")

    model_config = ConfigDict(from_attributes=True)


class ClockInResponse(BaseModel):
    """Schema for clock-in response"""
    success: bool = True
    message: str = "Successfully clocked in"
    entry: ZeiterfassungResponse
    status: str = Field(..., description="Current employee status: working, on_pause, etc.")

    model_config = ConfigDict(from_attributes=True)


class ClockOutResponse(BaseModel):
    """Schema for clock-out response"""
    success: bool = True
    message: str = "Successfully clocked out"
    entry: ZeiterfassungResponse
    worked_hours: Optional[Decimal] = Field(None, description="Total hours worked today")
    status: str = Field("clocked_out", description="Current employee status")

    model_config = ConfigDict(from_attributes=True)


class CurrentStatusResponse(BaseModel):
    """Schema for current employee status"""
    is_clocked_in: bool = Field(..., description="Is employee currently clocked in?")
    status: str = Field(..., description="Current status: clocked_out, working, on_pause")
    last_entry: Optional[ZeiterfassungResponse] = Field(None, description="Last time entry")
    current_session_start: Optional[datetime] = Field(None, description="When current session started")
    current_session_duration: Optional[Decimal] = Field(None, description="Duration in hours")
    auftrag_id: Optional[UUID] = Field(None, description="Current project ID")
    kolonne_id: Optional[UUID] = Field(None, description="Current team ID")

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# LIST & HISTORY SCHEMAS
# =============================================================================

class ZeiterfassungList(BaseModel):
    """Schema for list of Zeiterfassung entries"""
    entries: List[ZeiterfassungResponse]
    total: int

    model_config = ConfigDict(from_attributes=True)


class DailyTimeEntry(BaseModel):
    """Schema for daily time summary"""
    datum: date = Field(..., description="Date")
    kommen: Optional[datetime] = Field(None, description="Clock in time")
    gehen: Optional[datetime] = Field(None, description="Clock out time")
    pausen_dauer: Decimal = Field(0, description="Total pause duration in hours")
    arbeitszeit: Decimal = Field(0, description="Total work time in hours")
    auftrag_name: Optional[str] = Field(None, description="Project name")
    notizen: List[str] = Field(default_factory=list, description="Notes from the day")

    model_config = ConfigDict(from_attributes=True)


class ZeiterfassungHistory(BaseModel):
    """Schema for time tracking history"""
    entries: List[DailyTimeEntry]
    total_days: int
    total_hours: Decimal
    period_start: date
    period_end: date

    model_config = ConfigDict(from_attributes=True)


# Alias for paginated response
ZeiterfassungPaginated = PaginatedResponse[ZeiterfassungResponse]
