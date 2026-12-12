"""
TimeStamps Backend - Pydantic Schemas
Export all schemas for easy imports
"""
from .auth import (
    UserLogin,
    UserRegister,
    TokenResponse,
    TokenRefresh,
    UserResponse,
    PasswordReset,
    PasswordResetConfirm,
    PasswordChange
)
from .mitarbeiter import (
    MitarbeiterBase,
    MitarbeiterCreate,
    MitarbeiterUpdate,
    MitarbeiterResponse,
    MitarbeiterList
)
from .kolonne import (
    KolonneBase,
    KolonneCreate,
    KolonneUpdate,
    KolonneResponse,
    KolonneList
)
from .auftrag import (
    AuftragBase,
    AuftragCreate,
    AuftragUpdate,
    AuftragResponse,
    AuftragList
)
from .zeiterfassung import (
    ZeiterfassungBase,
    ClockInRequest,
    ClockOutRequest,
    ZeiterfassungResponse,
    ZeiterfassungList,
    ZeiterfassungHistory
)
from .antrag import (
    AntragBase,
    AntragCreate,
    AntragUpdate,
    AntragResponse,
    AntragList,
    AntragApproval
)
from .common import (
    PaginationParams,
    PaginatedResponse,
    SuccessResponse,
    ErrorResponse
)
from .export import (
    ExportJobBase,
    ExportJobCreate,
    ExportJobResponse,
    ExportJobDetailResponse,
    ExportJobStatusResponse,
    ExportTemplateBase,
    ExportTemplateCreate,
    ExportTemplateUpdate,
    ExportTemplateResponse,
    ExportProtokollBase,
    ExportProtokollCreate,
    ExportProtokollResponse,
    ArchivierterExportBase,
    ArchivierterExportCreate,
    ArchivierterExportResponse,
    EXPORT_TYPEN,
    EXPORT_FORMATE,
    EXPORT_STATUS,
    ENCODING_OPTIONEN
)
from .muschutz import (
    # Enums
    MutterschutzStatus,
    BeschaeftigungsverbotTyp,
    RestrictionSeverity,
    # Base models
    Restriction,
    ComplianceStatus,
    MutterschutzProfilBase,
    MutterschutzProfilCreate,
    MutterschutzProfilResponse,
    BeschaeftigungsverbotBase,
    BeschaeftigungsverbotCreate,
    BeschaeftigungsverbotResponse,
    StillzeitBase,
    StillzeitCreate,
    StillzeitResponse,
    GefaehrdungsbeurteilungBase,
    GefaehrdungsbeurteilungCreate,
    GefaehrdungsbeurteilungResponse,
    MuSchGComplianceCheck,
    WorkTimeCheck
)
from .data_breach import (
    # Enums
    RiskLevel,
    BreachStatus,
    NotificationType,
    # Request schemas
    DataBreachReportRequest,
    RiskClassificationRequest,
    NotificationRequest,
    RemediationRequest,
    # Response schemas
    DataBreachResponse,
    RiskClassificationResponse,
    NotificationRecordResponse,
    RemediationLogResponse,
    BreachTimelineResponse,
    BreachListResponse
)

__all__ = [
    # Auth
    "UserLogin",
    "UserRegister",
    "TokenResponse",
    "TokenRefresh",
    "UserResponse",
    "PasswordReset",
    "PasswordResetConfirm",
    "PasswordChange",
    # Mitarbeiter
    "MitarbeiterBase",
    "MitarbeiterCreate",
    "MitarbeiterUpdate",
    "MitarbeiterResponse",
    "MitarbeiterList",
    # Kolonne
    "KolonneBase",
    "KolonneCreate",
    "KolonneUpdate",
    "KolonneResponse",
    "KolonneList",
    # Auftrag
    "AuftragBase",
    "AuftragCreate",
    "AuftragUpdate",
    "AuftragResponse",
    "AuftragList",
    # Zeiterfassung
    "ZeiterfassungBase",
    "ClockInRequest",
    "ClockOutRequest",
    "ZeiterfassungResponse",
    "ZeiterfassungList",
    "ZeiterfassungHistory",
    # Antrag
    "AntragBase",
    "AntragCreate",
    "AntragUpdate",
    "AntragResponse",
    "AntragList",
    "AntragApproval",
    # Common
    "PaginationParams",
    "PaginatedResponse",
    "SuccessResponse",
    "ErrorResponse",
    # Export
    "ExportJobBase",
    "ExportJobCreate",
    "ExportJobResponse",
    "ExportJobDetailResponse",
    "ExportJobStatusResponse",
    "ExportTemplateBase",
    "ExportTemplateCreate",
    "ExportTemplateUpdate",
    "ExportTemplateResponse",
    "ExportProtokollBase",
    "ExportProtokollCreate",
    "ExportProtokollResponse",
    "ArchivierterExportBase",
    "ArchivierterExportCreate",
    "ArchivierterExportResponse",
    "EXPORT_TYPEN",
    "EXPORT_FORMATE",
    "EXPORT_STATUS",
    "ENCODING_OPTIONEN",
    # Mutterschutz (MuSchG)
    "MutterschutzStatus",
    "BeschaeftigungsverbotTyp",
    "RestrictionSeverity",
    "Restriction",
    "ComplianceStatus",
    "MutterschutzProfilBase",
    "MutterschutzProfilCreate",
    "MutterschutzProfilResponse",
    "BeschaeftigungsverbotBase",
    "BeschaeftigungsverbotCreate",
    "BeschaeftigungsverbotResponse",
    "StillzeitBase",
    "StillzeitCreate",
    "StillzeitResponse",
    "GefaehrdungsbeurteilungBase",
    "GefaehrdungsbeurteilungCreate",
    "GefaehrdungsbeurteilungResponse",
    "MuSchGComplianceCheck",
    "WorkTimeCheck",
    # Data Breach (DSGVO Art. 33/34)
    "RiskLevel",
    "BreachStatus",
    "NotificationType",
    "DataBreachReportRequest",
    "RiskClassificationRequest",
    "NotificationRequest",
    "RemediationRequest",
    "DataBreachResponse",
    "RiskClassificationResponse",
    "NotificationRecordResponse",
    "RemediationLogResponse",
    "BreachTimelineResponse",
    "BreachListResponse",
]
