"""
TimeStamps Backend - Data Breach Schemas
Pydantic v2 Schemas für DSGVO Art. 33/34 Data Breach Management
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict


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


class DataBreachReportRequest(BaseModel):
    description: str = Field(..., min_length=10)
    affected_data: List[str] = Field(..., min_length=1)
    detected_by: str
    estimated_affected_users: Optional[int] = None


class RiskClassificationRequest(BaseModel):
    risk_factors: Dict[str, Any] = Field(default_factory=dict)
    justification: Optional[str] = None


class NotificationRequest(BaseModel):
    user_ids: Optional[List[str]] = None
    message_template: Optional[str] = None
    include_remediation_steps: bool = True


class RemediationRequest(BaseModel):
    action: str = Field(..., min_length=5)
    details: str
    actor: str = "System"
    closes_breach: bool = False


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
    recipient_id: Optional[str]
    status: str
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
