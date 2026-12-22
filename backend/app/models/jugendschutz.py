"""
TimeStamps Backend - Jugendschutz (Youth Protection) Models
JArbSchG (Jugendarbeitsschutzgesetz) compliance models for youth employment protection
"""
from datetime import datetime, date, timezone
from typing import Optional, List
from enum import Enum as PyEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    String, Boolean, Integer, DateTime, Date, ForeignKey,
    CheckConstraint, UniqueConstraint, Text, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Altersgruppe(PyEnum):
    """Age groups according to JArbSchG"""
    KIND = "KIND"  # unter 15 Jahre
    JUGENDLICH = "JUGENDLICH"  # 15-17 Jahre
    VOLLJAEHRIG = "VOLLJAEHRIG"  # 18+ Jahre (nicht mehr JArbSchG-relevant)


class VerstossTyp(PyEnum):
    """Types of JArbSchG violations"""
    MAX_TAGESARBEITSZEIT = "MAX_TAGESARBEITSZEIT"
    MAX_WOCHENARBEITSZEIT = "MAX_WOCHENARBEITSZEIT"
    ARBEITSZEITFENSTER = "ARBEITSZEITFENSTER"
    NACHTARBEIT = "NACHTARBEIT"
    SONNTAGSARBEIT = "SONNTAGSARBEIT"
    FEIERTAGSARBEIT = "FEIERTAGSARBEIT"
    PAUSE_NICHT_EINGEHALTEN = "PAUSE_NICHT_EINGEHALTEN"
    KEINE_ERSATZRUHETAG = "KEINE_ERSATZRUHETAG"
    MIN_DESTFREIZEIT = "MIN_DESTFREIZEIT"


class Schweregrad(PyEnum):
    """Severity levels for violations"""
    INFO = "INFO"  # Hinweis, keine Verletzung
    WARNUNG = "WARNUNG"  # Warnung, leichte Verletzung
    KRITISCH = "KRITISCH"  # Kritische Verletzung, Handlung erforderlich
    BLOCKIERUNG = "BLOCKIERUNG"  # Harte Blockierung, sofortige Unterbrechung


class JugendschutzProfil(Base):
    """
    JugendschutzProfil Model - Youth protection profile for employees.
    
    Tracks age-related information and school obligations for JArbSchG compliance.
    """
    __tablename__ = "jugendschutz_profil"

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
    employee_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )

    # Personal Information
    geburtsdatum: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Birth date for age calculation"
    )
    
    # Age Classification (calculated from birth date)
    altersgruppe: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Age group: KIND, JUGENDLICH, VOLLJAEHRIG"
    )

    # School Obligations
    vollzeitschulpflicht: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Full-time school obligation (affects work restrictions)"
    )
    berufsschultage: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Number of vocational school days per week"
    )

    # Additional Information
    ausbildungsverhaeltnis: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Whether this is an apprenticeship relationship"
    )
    eltern_email: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Parent email for notifications (optional)"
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
        back_populates="jugendschutz_profile"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="jugendschutz_profil",
        single_parent=True
    )
    restriktionen: Mapped["JugendschutzRestriktion"] = relationship(
        "JugendschutzRestriktion",
        back_populates="profil",
        cascade="all, delete-orphan"
    )
    verstoesse: Mapped[List["JugendschutzVerstoss"]] = relationship(
        "JugendschutzVerstoss",
        back_populates="profil",
        cascade="all, delete-orphan"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "altersgruppe IN ('KIND', 'JUGENDLICH', 'VOLLJAEHRIG')",
            name="check_altersgruppe_values"
        ),
        CheckConstraint(
            "berufsschultage >= 0 AND berufsschultage <= 7",
            name="check_berufsschultage_range"
        ),
        UniqueConstraint('tenant_id', 'employee_id', name='unique_tenant_employee_jugendschutz'),
    )

    def __repr__(self) -> str:
        return f"<JugendschutzProfil(id={self.id}, employee_id={self.employee_id}, altersgruppe={self.altersgruppe})>"

    @property
    def alter_in_jahren(self) -> int:
        """Calculate current age in years"""
        today = date.today()
        return today.year - self.geburtsdatum.year - ((today.month, today.day) < (self.geburtsdatum.month, self.geburtsdatum.day))

    @property
    def ist_jarbchg_relevant(self) -> bool:
        """Check if employee is still subject to youth protection laws"""
        return self.altersgruppe in [Altersgruppe.KIND.value, Altersgruppe.JUGENDLICH.value]


class JugendschutzRestriktion(Base):
    """
    JugendschutzRestriktion Model - Youth protection restrictions for employees.
    
    Defines work time restrictions based on age and legal requirements.
    """
    __tablename__ = "jugendschutz_restriktion"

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
    employee_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )
    profil_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("jugendschutz_profil.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Work Time Restrictions
    max_tagesarbeitszeit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=8,
        server_default="8",
        comment="Maximum daily working hours (default: 8 hours for youth)"
    )
    max_wochenarbeitszeit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=40,
        server_default="40",
        comment="Maximum weekly working hours (default: 40 hours for youth)"
    )

    # Work Time Window
    arbeitszeitfenster_start: Mapped[str] = mapped_column(
        String(5),
        nullable=False,
        default="06:00",
        server_default="06:00",
        comment="Start of work time window (HH:MM format)"
    )
    arbeitszeitfenster_ende: Mapped[str] = mapped_column(
        String(5),
        nullable=False,
        default="20:00",
        server_default="20:00",
        comment="End of work time window (HH:MM format)"
    )

    # Work Restrictions
    nachtarbeitsverbot: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        comment="Prohibition of night work (20:00-06:00)"
    )
    sonntagsarbeitsverbot: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        comment="Prohibition of Sunday work"
    )
    feiertagsarbeitsverbot: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        comment="Prohibition of holiday work"
    )

    # Special Rules
    min_destruhezeit_nach_nachtarbeit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=14,
        server_default="14",
        comment="Minimum rest time after night work in hours"
    )
    ersatzruhetag_nach_sonntagsarbeit: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        comment="Replacement rest day required after Sunday work"
    )

    # Custom Exceptions (if allowed by authorities)
    ausnahme_genehmigt: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Exception approved by authorities"
    )
    ausnahme_begruendung: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Reason for approved exception"
    )
    ausnahme_gueltig_bis: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Validity end date for exception"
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
        back_populates="jugendschutz_restriktionen"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="jugendschutz_restriktion"
    )
    profil: Mapped["JugendschutzProfil"] = relationship(
        "JugendschutzProfil",
        back_populates="restriktionen"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "max_tagesarbeitszeit >= 0 AND max_tagesarbeitszeit <= 24",
            name="check_max_tagesarbeitszeit_range"
        ),
        CheckConstraint(
            "max_wochenarbeitszeit >= 0 AND max_wochenarbeitszeit <= 168",
            name="check_max_wochenarbeitszeit_range"
        ),
        CheckConstraint(
            "char_length(arbeitszeitfenster_start) = 5 AND arbeitszeitfenster_start LIKE '__:__'",
            name="check_arbeitszeitfenster_start_format"
        ),
        CheckConstraint(
            "char_length(arbeitszeitfenster_ende) = 5 AND arbeitszeitfenster_ende LIKE '__:__'",
            name="check_arbeitszeitfenster_ende_format"
        ),
        CheckConstraint(
            "min_destruhezeit_nach_nachtarbeit >= 0 AND min_destruhezeit_nach_nachtarbeit <= 48",
            name="check_min_destruhezeit_range"
        ),
        UniqueConstraint('tenant_id', 'employee_id', name='unique_tenant_employee_restriktion'),
    )

    def __repr__(self) -> str:
        return f"<JugendschutzRestriktion(id={self.id}, employee_id={self.employee_id}, max_tagesarbeitszeit={self.max_tagesarbeitszeit})>"


class JugendschutzVerstoss(Base):
    """
    JugendschutzVerstoss Model - Youth protection violations.
    
    Documents violations of JArbSchG regulations for audit purposes.
    """
    __tablename__ = "jugendschutz_verstoss"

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
    employee_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    profil_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("jugendschutz_profil.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Violation Details
    datum: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
        comment="Date of the violation"
    )
    verstoss_typ: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Type of violation"
    )
    schweregrad: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Severity level: INFO, WARNUNG, KRITISCH, BLOCKIERUNG"
    )
    beschreibung: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Detailed description of the violation"
    )

    # Reporting Information
    gemeldet_an: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Reported to (e.g., supervisor email, authority)"
    )
    gemeldet_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when violation was reported"
    )
    meldung_gesendet: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Whether notification was sent successfully"
    )

    # Action Taken
    massnahme: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Measures taken to address the violation"
    )
    abhilfe_bis: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Deadline for remedy"
    )
    abgeschlossen: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Whether the violation has been resolved"
    )
    abgeschlossen_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when violation was resolved"
    )

    # System Information
    system_benachrichtigung: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        comment="Whether system notification was sent to user/supervisor"
    )
    blockierung_erfolgt: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Whether work was blocked due to this violation"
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
        back_populates="jugendschutz_verstoesse"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="jugendschutz_verstoesse"
    )
    profil: Mapped["JugendschutzProfil"] = relationship(
        "JugendschutzProfil",
        back_populates="verstoesse"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "verstoss_typ IN ('MAX_TAGESARBEITSZEIT', 'MAX_WOCHENARBEITSZEIT', 'ARBEITSZEITFENSTER', 'NACHTARBEIT', 'SONNTAGSARBEIT', 'FEIERTAGSARBEIT', 'PAUSE_NICHT_EINGEHALTEN', 'KEINE_ERSATZRUHETAG', 'MIN_DESTFREIZEIT')",
            name="check_verstoss_typ_values"
        ),
        CheckConstraint(
            "schweregrad IN ('INFO', 'WARNUNG', 'KRITISCH', 'BLOCKIERUNG')",
            name="check_schweregrad_values"
        ),
        Index('idx_jugendschutz_verstoss_employee_date', 'employee_id', 'datum'),
        Index('idx_jugendschutz_verstoss_tenant_date', 'tenant_id', 'datum'),
        Index('idx_jugendschutz_verstoss_typ', 'verstoss_typ'),
        Index('idx_jugendschutz_verstoss_schweregrad', 'schweregrad'),
    )

    def __repr__(self) -> str:
        return f"<JugendschutzVerstoss(id={self.id}, employee_id={self.employee_id}, verstoss_typ={self.verstoss_typ}, schweregrad={self.schweregrad})>"

    @property
    def ist_kritisch(self) -> bool:
        """Check if this is a critical violation requiring immediate action"""
        return self.schweregrad in [Schweregrad.KRITISCH.value, Schweregrad.BLOCKIERUNG.value]