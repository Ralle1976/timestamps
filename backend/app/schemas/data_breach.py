"""
TimeStamps Backend - Data Breach Schemas
Pydantic v2 Schemas für DSGVO Art. 33/34 Data Breach Management

Die Response-Modelle werden ausdrücklich per Abbildungsfunktion aus dem
Register-Eintrag gebaut - ein ORM-Objekt direkt zurückzugeben endete in 500.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from app.models.data_breach import DataBreach


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class BreachStatus(str, Enum):
    DETECTED = "DETECTED"
    RISK_ASSESSMENT = "RISK_ASSESSMENT"
    NOTIFICATION_PENDING = "NOTIFICATION_PENDING"
    NOTIFICATION_DONE = "NOTIFICATION_DONE"
    REMEDIATION_IN_PROGRESS = "REMEDIATION_IN_PROGRESS"
    CLOSED = "CLOSED"
    DOCUMENTED = "DOCUMENTED"


class NotificationType(str, Enum):
    """Types of notifications for data breaches (DSGVO Art. 33/34)"""
    AUTHORITY = "AUTHORITY"  # Notification to supervisory authority
    DATA_SUBJECTS = "DATA_SUBJECTS"  # Notification to affected individuals


# Mit einem dieser Status ist die Panne erledigt: keine Schritte mehr, nie ueberfaellig
ABGESCHLOSSEN = (BreachStatus.CLOSED, BreachStatus.DOCUMENTED)


class DataBreachReportRequest(BaseModel):
    description: str = Field(..., min_length=10)
    affected_data: List[str] = Field(..., min_length=1)
    # Freitext, wo die Panne auffiel (z. B. "Audit-Log"); im Event BREACH_DETECTED
    detected_by: Optional[str] = Field(default=None, max_length=200)
    estimated_affected_users: Optional[int] = Field(default=None, ge=0)


class RiskClassificationRequest(BaseModel):
    risk_factors: Dict[str, Any] = Field(default_factory=dict)
    justification: Optional[str] = Field(default=None, max_length=2000)


class AuthorityNotificationRequest(BaseModel):
    authority_name: Optional[str] = Field(default=None, max_length=200)


class NotificationRequest(BaseModel):
    # Eine leere Liste ist keine Eingabe; der Router antwortet darauf mit 400, nicht 422
    user_ids: Optional[List[UUID]] = None
    message_template: Optional[str] = Field(default=None, max_length=2000)
    include_remediation_steps: bool = True


class RemediationRequest(BaseModel):
    action: str = Field(..., min_length=5)
    details: str
    actor: str = "System"
    closes_breach: bool = False


class ClosureRequest(BaseModel):
    closure_reason: str = Field(..., min_length=3, max_length=1000)
    lessons_learned: Optional[str] = Field(default=None, max_length=4000)


class TimelineEventResponse(BaseModel):
    timestamp: datetime
    event_type: str
    details: Dict[str, Any]
    model_config = ConfigDict(from_attributes=True)


class NotificationRecordResponse(BaseModel):
    id: str
    breach_id: str
    notified_at: datetime
    notified_entity: str
    recipient_id: Optional[str] = None
    status: str
    error: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class RemediationLogResponse(BaseModel):
    id: str
    breach_id: str
    timestamp: datetime
    action: str
    details: str
    actor: str
    model_config = ConfigDict(from_attributes=True)


class DataBreachResponse(BaseModel):
    id: str
    description: str
    affected_data: List[str]
    detected_by: str
    detection_timestamp: datetime
    deadline_72h: Optional[datetime]
    risk_level: Optional[RiskLevel]
    notification_required: Optional[bool]
    status: BreachStatus
    remediation_logs: List[RemediationLogResponse] = []
    notifications: List[NotificationRecordResponse] = []
    hours_until_deadline: Optional[float] = None
    is_overdue: bool = False
    model_config = ConfigDict(from_attributes=True)


class RiskClassificationResponse(BaseModel):
    breach_id: str
    risk_level: RiskLevel
    notification_required: bool
    deadline_72h: datetime


class BreachTimelineResponse(BaseModel):
    breach_id: str
    events: List[TimelineEventResponse]
    total_events: int
    current_status: BreachStatus


class BreachSummaryResponse(BaseModel):
    id: str
    description: str
    status: BreachStatus
    risk_level: Optional[RiskLevel]
    detection_timestamp: datetime
    is_overdue: bool
    model_config = ConfigDict(from_attributes=True)


class BreachListResponse(BaseModel):
    items: List[BreachSummaryResponse]
    total: int
    open_breaches: int
    overdue_breaches: int
    page: int
    page_size: int


# --- Abbildung Register-Eintrag -> Antwort ---


def risiko_lesen(wert: Optional[str]) -> Optional[RiskLevel]:
    """unknown oder leer heisst: noch nicht eingestuft."""
    try:
        return RiskLevel(str(wert).upper())
    except ValueError:
        return None


def status_lesen(wert: str) -> BreachStatus:
    return BreachStatus(str(wert).upper())


def meldepflicht(risiko: Optional[RiskLevel]) -> Optional[bool]:
    """Art. 33: zu melden ausser bei unwahrscheinlichem Risiko - im Zweifel melden."""
    return None if risiko is None else risiko != RiskLevel.LOW


def ist_ueberfaellig(breach: "DataBreach", jetzt: Optional[datetime] = None) -> bool:
    """Frist um, weder der Behoerde gemeldet noch abgeschlossen; LOW ist nie ueberfaellig."""
    if status_lesen(breach.status) in ABGESCHLOSSEN or risiko_lesen(breach.risk_level) == RiskLevel.LOW:
        return False
    deadline = breach.notification_deadline
    if deadline is None:
        return False
    return deadline < (jetzt or datetime.now(timezone.utc)) and breach.authority_notified_at is None


def data_breach_response(breach: "DataBreach", jetzt: Optional[datetime] = None) -> DataBreachResponse:
    risiko = risiko_lesen(breach.risk_level)
    deadline = breach.notification_deadline
    stunden = (
        round((deadline - (jetzt or datetime.now(timezone.utc))).total_seconds() / 3600, 2)
        if deadline is not None
        else None
    )
    return DataBreachResponse(
        id=str(breach.id),
        description=breach.description,
        affected_data=list(breach.affected_data_categories or []),
        detected_by=str(breach.reported_by),
        detection_timestamp=breach.reported_at,
        deadline_72h=deadline,
        risk_level=risiko,
        notification_required=meldepflicht(risiko),
        status=status_lesen(breach.status),
        remediation_logs=list(breach.remediation_logs or []),
        notifications=list(breach.notifications or []),
        hours_until_deadline=stunden,
        is_overdue=ist_ueberfaellig(breach, jetzt),
    )


def breach_summary_response(breach: "DataBreach", jetzt: Optional[datetime] = None) -> BreachSummaryResponse:
    return BreachSummaryResponse(
        id=str(breach.id),
        description=breach.description,
        status=status_lesen(breach.status),
        risk_level=risiko_lesen(breach.risk_level),
        detection_timestamp=breach.reported_at,
        is_overdue=ist_ueberfaellig(breach, jetzt),
    )


def risk_classification_response(breach: "DataBreach") -> RiskClassificationResponse:
    risiko = risiko_lesen(breach.risk_level)
    return RiskClassificationResponse(
        breach_id=str(breach.id),
        risk_level=risiko,
        notification_required=bool(meldepflicht(risiko)),
        deadline_72h=breach.notification_deadline,
    )


def zeitachse(breach: "DataBreach") -> List[TimelineEventResponse]:
    return [TimelineEventResponse.model_validate(eintrag) for eintrag in breach.timeline or []]
