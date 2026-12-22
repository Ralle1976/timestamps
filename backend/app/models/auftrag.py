"""
TimeStamps Backend - Auftrag (Project/Job) Model
Project and job site management
"""
from datetime import datetime, date, timezone
from typing import Optional, List
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, Date, Numeric, ForeignKey, String,
    CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Auftrag(Base):
    """
    Auftrag Model - Represents a project/job.

    Tracks construction projects, job sites, and work orders.
    """
    __tablename__ = "auftraege"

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
    # AUF-023: chain Mitarbeiter -> Kolonne -> Auftrag
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Crew assigned to this order"
    )

    # Core Fields
    name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Project name, e.g., 'Baustelle Musterstraße 12'"
    )
    nummer: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Job/Project number (optional)"
    )
    beschreibung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # MS 2 Zwei-Schichten-Zeitmodell: interner Gemeinkosten-Sammelauftrag
    # fuer Zeiten ohne Kundenauftrag (Werkstatt, Lager, Ruestzeit, Buero).
    # Pro Tenant genau einer (geseedet, nicht loesch-/deaktivierbar).
    typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="kunde",
        server_default="'kunde'",
        comment="kunde | intern"
    )

    # Client & Location
    kunde: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    adresse: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Schedule
    start_datum: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    ende_datum: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Status
    status: Mapped[str] = mapped_column(
        Text,
        default="aktiv",
        server_default="'aktiv'",
        nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # Wave 6 ArbZG: Zeitzone des Einsatzorts (IANA). NULL = Mandanten-Setting
    # (tenant_settings.arbzg_zeitzone); damit bekommt ein Auslandsauftrag
    # DST-sichere eigene Tagesgrenzen, ohne den Rest des Mandanten zu veraendern.
    arbzg_zeitzone: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="IANA-Zeitzone der ArbZG-Tagesgrenzen fuer diesen Auftrag; NULL = Mandanten-Setting",
    )

    # Budget
    budget_stunden: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Budgeted hours for project"
    )

    # Inbound-Schnittstellen (MS 5): idempotente Zuordnung einer externen
    # Auftragskennung. Manuelle Auftraege bleiben NULL - Postgres erlaubt
    # mehrere NULLs im Unique-Index, doppelte externe IDs aber nicht.
    extern_quelle: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Herkunftssystem, z.B. 'csv-import' oder 'erp-api'"
    )
    extern_id: Mapped[Optional[str]] = mapped_column(
        String(120),
        nullable=True,
        comment="Schluessel im Herkunftssystem"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="auftraege"
    )
    zeiteintraege: Mapped[List["Zeiteintrag"]] = relationship(
        "Zeiteintrag",
        back_populates="auftrag"
    )
    zeitbuchungen: Mapped[List["Zeitbuchung"]] = relationship(
        "Zeitbuchung",
        foreign_keys="Zeitbuchung.auftrag_id",
        back_populates="auftrag"
    )
    leistungen: Mapped[List["AuftragLeistung"]] = relationship(
        "AuftragLeistung",
        back_populates="auftrag"
    )
    kolonne: Mapped[Optional["Kolonne"]] = relationship(
        "Kolonne",
        back_populates="auftraege"
    )
    einsaetze: Mapped[List["Einsatz"]] = relationship(
        "Einsatz",
        back_populates="auftrag"
    )
    standorte: Mapped[List["AuftragStandort"]] = relationship(
        "AuftragStandort",
        back_populates="auftrag",
        cascade="all, delete-orphan"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "status IN ('aktiv', 'pausiert', 'abgeschlossen', 'archiviert')",
            name="check_status_values"
        ),
        CheckConstraint(
            "typ IN ('kunde', 'intern')",
            name="check_auftrag_typ_values"
        ),
        UniqueConstraint('tenant_id', 'nummer', name='unique_tenant_auftrag_nummer'),
        UniqueConstraint(
            'tenant_id', 'extern_quelle', 'extern_id',
            name='unique_tenant_auftrag_extern'
        ),
    )

    def __repr__(self) -> str:
        return f"<Auftrag(id={self.id}, name={self.name}, nummer={self.nummer}, status={self.status})>"

    @property
    def is_aktiv(self) -> bool:
        """Check if project is active"""
        return self.status == "aktiv" and self.is_active

    @property
    def duration_days(self) -> Optional[int]:
        """Calculate project duration in days"""
        if self.start_datum and self.ende_datum:
            return (self.ende_datum - self.start_datum).days
        return None
