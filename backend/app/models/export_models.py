"""
TimeStamps Backend - Export Models
GoBD-konforme Betriebsprüfungs-Exports mit Unveränderbarkeit
"""
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    String, Text, DateTime, ForeignKey, Boolean, Index, CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base


class ExportJob(Base):
    """
    ExportJob Model - Verwaltet GoBD-konforme Exportaufträge für Betriebsprüfungen.
    
    Speichert alle Informationen zu Exportaufträgen mit Unveränderbarkeit
    gemäß GoBD und § 147 AO.
    """
    __tablename__ = "export_jobs"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Keys
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    erstellt_von: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Benutzer der den Export erstellt hat"
    )

    # Export-Details
    export_typ: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Exporttyp: SV_PRUEFUNG, LOHNSTEUER, FKS_ZOLL"
    )
    zeitraum_von: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Beginn des Exportzeitraums"
    )
    zeitraum_bis: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Ende des Exportzeitraums"
    )
    format: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Exportformat: CSV oder XML"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default='PENDING',
        comment="Status: PENDING, PROCESSING, COMPLETED, FAILED"
    )

    # Datei-Informationen
    datei_pfad: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Pfad zur exportierten Datei"
    )
    pruefsumme_sha256: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA256-Prüfsumme der Exportdatei (GoBD-konform)"
    )

    # Zeitstempel
    erstellt_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        comment="Zeitpunkt der Erstellung"
    )
    abgeschlossen_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Zeitpunkt der Fertigstellung"
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="export_jobs"
    )
    ersteller: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        back_populates="export_jobs"
    )
    protokolle: Mapped[list["ExportProtokoll"]] = relationship(
        "ExportProtokoll",
        back_populates="export_job",
        cascade="all, delete-orphan"
    )
    archivierung: Mapped[Optional["ArchivierterExport"]] = relationship(
        "ArchivierterExport",
        back_populates="export_job",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')",
            name="check_export_typ_values"
        ),
        CheckConstraint(
            "format IN ('CSV', 'XML')",
            name="check_format_values"
        ),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name="check_status_values"
        ),
        CheckConstraint(
            "zeitraum_bis >= zeitraum_von",
            name="check_zeitraum_valid"
        ),
        Index('idx_export_jobs_tenant_status', 'tenant_id', 'status'),
        Index('idx_export_jobs_typ_zeitraum', 'export_typ', 'zeitraum_von', 'zeitraum_bis'),
        Index('idx_export_jobs_erstellt', 'erstellt_am', postgresql_ops={'erstellt_am': 'DESC'}),
    )

    def __repr__(self) -> str:
        return f"<ExportJob(id={self.id}, export_typ={self.export_typ}, status={self.status})>"


class ExportTemplate(Base):
    """
    ExportTemplate Model - Vorlagen für GoBD-konforme Exportformate.
    
    Definiert wieder verwendbare Exportkonfigurationen mit Feldschemas
    für verschiedene Betriebsprüfungstypen.
    """
    __tablename__ = "export_templates"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Key
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Template-Details
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Name der Vorlage"
    )
    export_typ: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Exporttyp: SV_PRUEFUNG, LOHNSTEUER, FKS_ZOLL"
    )
    feldschema: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="JSON-Schema der zu exportierenden Felder"
    )
    encoding: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="UTF-8",
        server_default='UTF-8',
        comment="Zeichenkodierung des Exports"
    )
    trennzeichen: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=";",
        server_default=';',
        comment="Trennzeichen für CSV-Exports"
    )
    aktiv: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
        comment="Ist die Vorlage aktiv?"
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="export_templates"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "export_typ IN ('SV_PRUEFUNG', 'LOHNSTEUER', 'FKS_ZOLL')",
            name="check_template_export_typ_values"
        ),
        CheckConstraint(
            "encoding IN ('UTF-8', 'ISO-8859-1', 'UTF-16')",
            name="check_encoding_values"
        ),
        Index('idx_export_templates_tenant_typ', 'tenant_id', 'export_typ'),
        Index('idx_export_templates_aktiv', 'aktiv'),
    )

    def __repr__(self) -> str:
        return f"<ExportTemplate(id={self.id}, name={self.name}, export_typ={self.export_typ})>"


class ExportProtokoll(Base):
    """
    ExportProtokoll Model - Protokollierung aller Exportaktivitäten.
    
    Lückenlose Dokumentation aller Aktionen während des Exportprozesses
    gemäß GoBD für Prüfungsnachweise.
    """
    __tablename__ = "export_protokoll"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Key
    export_job_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("export_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Protokoll-Details
    aktion: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Durchgeführte Aktion"
    )
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Detaillierte Informationen zur Aktion (JSON)"
    )
    zeitstempel: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        comment="Zeitpunkt der Aktion"
    )

    # Relationships
    export_job: Mapped["ExportJob"] = relationship(
        "ExportJob",
        back_populates="protokolle"
    )

    # Indexes
    __table_args__ = (
        Index('idx_export_protokoll_job_zeit', 'export_job_id', 'zeitstempel', postgresql_ops={'zeitstempel': 'DESC'}),
        Index('idx_export_protokoll_aktion', 'aktion'),
    )

    def __repr__(self) -> str:
        return f"<ExportProtokoll(id={self.id}, aktion={self.aktion}, zeitstempel={self.zeitstempel})>"


class ArchivierterExport(Base):
    """
    ArchivierterExport Model - Archivierung und digitale Signatur.
    
    Speichert Informationen zu archivierten Exporten mit digitaler Signatur
    für die langfristige, unveränderbare Aufbewahrung gemäß GoBD.
    """
    __tablename__ = "archivierte_exports"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Key
    export_job_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("export_jobs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True
    )

    # Archiv-Informationen
    archiv_pfad: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Pfad zur archivierten Datei"
    )
    signatur: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Digitale Signatur des Exports"
    )
    signiert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Zeitpunkt der digitalen Signatur"
    )
    aufbewahrungsfrist_bis: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Ende der gesetzlichen Aufbewahrungsfrist"
    )

    # Relationships
    export_job: Mapped["ExportJob"] = relationship(
        "ExportJob",
        back_populates="archivierung"
    )

    # Indexes
    __table_args__ = (
        Index('idx_archivierte_exports_aufbewahrung', 'aufbewahrungsfrist_bis'),
    )

    def __repr__(self) -> str:
        return f"<ArchivierterExport(id={self.id}, export_job_id={self.export_job_id})>"