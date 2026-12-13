"""
TimeStamps Backend - Export Schemas
Pydantic Models für Betriebsprüfungs-Export API
"""
from datetime import datetime
from typing import Optional, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


# Basis-Schemas
class ExportJobBase(BaseModel):
    """Basis-Schema für ExportJob"""
    export_typ: str = Field(..., description="Exporttyp: SV_PRUEFUNG, LOHNSTEUER, FKS_ZOLL")
    zeitraum_von: datetime = Field(..., description="Beginn des Exportzeitraums")
    zeitraum_bis: datetime = Field(..., description="Ende des Exportzeitraums")
    format: str = Field(..., description="Exportformat: CSV oder XML")


class ExportJobCreate(ExportJobBase):
    """Schema für das Erstellen eines neuen ExportJobs"""
    pass


# ExportJobUpdate wurde entfernt: Status, datei_pfad und pruefsumme_sha256
# sind GoBD-Integritätsfelder und werden ausschließlich serverseitig gesetzt.


class ExportJobResponse(ExportJobBase):
    """Response-Schema für ExportJob"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    erstellt_von: Optional[UUID]
    status: str
    datei_pfad: Optional[str]
    pruefsumme_sha256: Optional[str]
    erstellt_am: datetime
    abgeschlossen_am: Optional[datetime]


class ExportTemplateBase(BaseModel):
    """Basis-Schema für ExportTemplate"""
    name: str = Field(..., description="Name der Vorlage", max_length=255)
    export_typ: str = Field(..., description="Exporttyp: SV_PRUEFUNG, LOHNSTEUER, FKS_ZOLL")
    feldschema: Dict[str, Any] = Field(..., description="JSON-Schema der zu exportierenden Felder")
    encoding: str = Field(default="UTF-8", description="Zeichenkodierung des Exports")
    trennzeichen: str = Field(default=";", description="Trennzeichen für CSV-Exports", max_length=10)
    aktiv: bool = Field(default=True, description="Ist die Vorlage aktiv?")


class ExportTemplateCreate(ExportTemplateBase):
    """Schema für das Erstellen eines neuen ExportTemplates"""
    pass


class ExportTemplateUpdate(BaseModel):
    """Schema für das Aktualisieren eines ExportTemplates"""
    name: Optional[str] = Field(None, description="Name der Vorlage", max_length=255)
    export_typ: Optional[str] = Field(None, description="Exporttyp: SV_PRUEFUNG, LOHNSTEUER, FKS_ZOLL")
    feldschema: Optional[Dict[str, Any]] = Field(None, description="JSON-Schema der zu exportierenden Felder")
    encoding: Optional[str] = Field(None, description="Zeichenkodierung des Exports")
    trennzeichen: Optional[str] = Field(None, description="Trennzeichen für CSV-Exports", max_length=10)
    aktiv: Optional[bool] = Field(None, description="Ist die Vorlage aktiv?")


class ExportTemplateResponse(ExportTemplateBase):
    """Response-Schema für ExportTemplate"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID


class ExportProtokollBase(BaseModel):
    """Basis-Schema für ExportProtokoll"""
    aktion: str = Field(..., description="Durchgeführte Aktion", max_length=100)
    details: Optional[Dict[str, Any]] = Field(None, description="Detaillierte Informationen zur Aktion")


class ExportProtokollCreate(ExportProtokollBase):
    """Schema für das Erstellen eines neuen ExportProtokoll-Eintrags"""
    export_job_id: UUID = Field(..., description="ID des zugehörigen ExportJobs")


class ExportProtokollResponse(ExportProtokollBase):
    """Response-Schema für ExportProtokoll"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    export_job_id: UUID
    zeitstempel: datetime


class ArchivierterExportBase(BaseModel):
    """Basis-Schema für ArchivierterExport"""
    archiv_pfad: str = Field(..., description="Pfad zur archivierten Datei")
    signatur: Optional[str] = Field(None, description="Digitale Signatur des Exports")
    signiert_am: Optional[datetime] = Field(None, description="Zeitpunkt der digitalen Signatur")
    aufbewahrungsfrist_bis: datetime = Field(..., description="Ende der gesetzlichen Aufbewahrungsfrist")


class ArchivierterExportCreate(ArchivierterExportBase):
    """Schema für das Erstellen eines neuen ArchivierterExport"""
    export_job_id: UUID = Field(..., description="ID des zugehörigen ExportJobs")


class ArchivierterExportResponse(ArchivierterExportBase):
    """Response-Schema für ArchivierterExport"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    export_job_id: UUID


# Spezielle Response-Schemas mit zusätzlichen Informationen
class ExportJobDetailResponse(ExportJobResponse):
    """Detailliertes Response-Schema für ExportJob mit Protokollen"""
    protokolle: list[ExportProtokollResponse] = []
    archivierung: Optional[ArchivierterExportResponse] = None


class ExportJobStatusResponse(BaseModel):
    """Schema für Export-Job Status-Updates"""
    job_id: UUID
    status: str
    message: Optional[str] = None
    progress: Optional[int] = Field(None, ge=0, le=100, description="Fortschritt in Prozent")
    datei_pfad: Optional[str] = None
    pruefsumme_sha256: Optional[str] = None
    abgeschlossen_am: Optional[datetime] = None


# Enum-ähnliche Konstanten für Frontend
EXPORT_TYPEN = ["SV_PRUEFUNG", "LOHNSTEUER", "FKS_ZOLL"]
EXPORT_FORMATE = ["CSV", "XML"]
EXPORT_STATUS = ["PENDING", "PROCESSING", "COMPLETED", "FAILED"]
ENCODING_OPTIONEN = ["UTF-8", "ISO-8859-1", "UTF-16"]