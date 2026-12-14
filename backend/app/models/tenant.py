"""
TimeStamps Backend - Tenant Models
Multi-tenant support for organization isolation
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Integer, Text, DateTime, ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Tenant(Base):
    """
    Tenant Model - Represents an organization/company.

    Each tenant has isolated data and settings for multi-tenancy support.
    """
    __tablename__ = "tenants"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Core Fields
    name: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("NOW()"),
        onupdate=datetime.utcnow
    )

    # Status & Limits
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    max_users: Mapped[int] = mapped_column(Integer, default=50, server_default="50")
    subscription_tier: Mapped[str] = mapped_column(
        Text,
        default="basic",
        server_default="'basic'"
    )
    is_demo_sandbox: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    sandbox_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    settings: Mapped[Optional["TenantSettings"]] = relationship(
        "TenantSettings",
        back_populates="tenant",
        uselist=False,
        cascade="all, delete-orphan"
    )
    mitarbeiter: Mapped[List["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    kolonnen: Mapped[List["Kolonne"]] = relationship(
        "Kolonne",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    auftraege: Mapped[List["Auftrag"]] = relationship(
        "Auftrag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    zeiteintraege: Mapped[List["Zeiteintrag"]] = relationship(
        "Zeiteintrag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    antraege: Mapped[List["Antrag"]] = relationship(
        "Antrag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    # MS 12: Abwesenheitskatalog, Betriebsferien, Urlaubskonten, Monatsabschluesse
    abwesenheitsarten: Mapped[List["Abwesenheitsart"]] = relationship(
        "Abwesenheitsart",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    betriebsferien: Mapped[List["Betriebsferien"]] = relationship(
        "Betriebsferien",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    urlaubskonten: Mapped[List["Urlaubskonto"]] = relationship(
        "Urlaubskonto",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    monatsabschluesse: Mapped[List["Monatsabschluss"]] = relationship(
        "Monatsabschluss",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    arbeitszeitkonten: Mapped[List["Arbeitszeitkonto"]] = relationship(
        "Arbeitszeitkonto",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    arbeitszeitkalender: Mapped[Optional["Arbeitszeitkalender"]] = relationship(
        "Arbeitszeitkalender",
        back_populates="tenant",
        uselist=False,
        cascade="all, delete-orphan"
    )
    feiertage: Mapped[List["Feiertag"]] = relationship(
        "Feiertag",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    jugendschutz_profile: Mapped[List["JugendschutzProfil"]] = relationship(
        "JugendschutzProfil",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    jugendschutz_restriktionen: Mapped[List["JugendschutzRestriktion"]] = relationship(
        "JugendschutzRestriktion",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    jugendschutz_verstoesse: Mapped[List["JugendschutzVerstoss"]] = relationship(
        "JugendschutzVerstoss",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    mutterschutz_profile: Mapped[List["MutterschutzProfil"]] = relationship(
        "MutterschutzProfil",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    beschaeftigungsverbote: Mapped[List["Beschaeftigungsverbot"]] = relationship(
        "Beschaeftigungsverbot",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    stillzeiten: Mapped[List["Stillzeit"]] = relationship(
        "Stillzeit",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    gefaehrdungsbeurteilungen: Mapped[List["Gefaehrdungsbeurteilung"]] = relationship(
        "Gefaehrdungsbeurteilung",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    export_jobs: Mapped[List["ExportJob"]] = relationship(
        "ExportJob",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )
    export_templates: Mapped[List["ExportTemplate"]] = relationship(
        "ExportTemplate",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Tenant(id={self.id}, name={self.name}, slug={self.slug})>"

# Wave 6: TenantSettings lebt in einer eigenen Datei (Single Responsibility);
# dieser Re-Export haelt den bestehenden Import-Pfad stabil.
from app.models.tenant_settings import TenantSettings  # noqa: E402,F401
