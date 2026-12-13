"""
TimeStamps Backend - Mutterschutz (Maternity Protection) Models
MuSchG (Mutterschutzgesetz) compliance models for maternity protection
"""
from datetime import datetime, date
from typing import Optional, List, Dict, Any
from enum import Enum as PyEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    String, Boolean, Integer, DateTime, Date, ForeignKey,
    CheckConstraint, UniqueConstraint, Text, Index, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class MutterschutzStatus(PyEnum):
    """Status of maternity protection period"""
    AKTIV = "AKTIV"
    BEENDET = "BEENDET"


class BeschaeftigungsverbotTyp(PyEnum):
    """Types of employment bans during maternity protection"""
    ABSOLUT = "ABSOLUT"  # Absolute employment ban
    INDIVIDUELL = "INDIVIDUELL"  # Individual employment ban based on risk assessment
    BETRIEBLICH = "BETRIEBLICH"  # Operational employment ban


class MutterschutzProfil(Base):
    """
    MutterschutzProfil Model - Maternity protection profile for employees.
    
    Tracks pregnancy notification, calculated and actual delivery dates,
    and protection periods according to MuSchG.
    """
    __tablename__ = "mutterschutz_profil"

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

    # Pregnancy Information
    schwangerschaft_gemeldet_am: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Date when pregnancy was reported to employer"
    )
    errechneter_entbindungstermin: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Calculated delivery date (estimated)"
    )
    tatsaechlicher_entbindungstermin: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Actual delivery date (filled after birth)"
    )

    # Protection Periods (calculated from delivery date)
    schutzfrist_beginn: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Start of protection period (6 weeks before calculated delivery)"
    )
    schutzfrist_ende: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="End of protection period (8 weeks after delivery)"
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=MutterschutzStatus.AKTIV.value,
        server_default="AKTIV",
        comment="Current status: AKTIV or BEENDET"
    )

    # Additional Information
    notizen: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Additional notes and observations"
    )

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

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="mutterschutz_profile"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="mutterschutz_profil",
        single_parent=True
    )
    beschaeftigungsverbote: Mapped[List["Beschaeftigungsverbot"]] = relationship(
        "Beschaeftigungsverbot",
        back_populates="mutterschutz_profil",
        cascade="all, delete-orphan"
    )
    stillzeiten: Mapped[List["Stillzeit"]] = relationship(
        "Stillzeit",
        back_populates="mutterschutz_profil",
        cascade="all, delete-orphan"
    )
    gefaehrdungsbeurteilungen: Mapped[List["Gefaehrdungsbeurteilung"]] = relationship(
        "Gefaehrdungsbeurteilung",
        back_populates="mutterschutz_profil",
        cascade="all, delete-orphan"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "status IN ('AKTIV', 'BEENDET')",
            name="check_mutterschutz_status_values"
        ),
        CheckConstraint(
            "schutzfrist_ende >= schutzfrist_beginn",
            name="check_mutterschutz_period_valid"
        ),
        CheckConstraint(
            "schwangerschaft_gemeldet_am <= errechneter_entbindungstermin",
            name="check_pregnancy_report_date"
        ),
        UniqueConstraint('tenant_id', 'employee_id', name='unique_tenant_employee_mutterschutz'),
    )

    def __repr__(self) -> str:
        return f"<MutterschutzProfil(id={self.id}, employee_id={self.employee_id}, status={self.status})>"

    @property
    def ist_aktiv(self) -> bool:
        """Check if maternity protection is currently active"""
        return self.status == MutterschutzStatus.AKTIV.value

    @property
    def schutzfrist_dauer_tage(self) -> int:
        """Calculate protection period duration in days"""
        return (self.schutzfrist_ende - self.schutzfrist_beginn).days


class Beschaeftigungsverbot(Base):
    """
    Beschaeftigungsverbot Model - Employment ban during maternity protection.
    
    Tracks different types of employment bans (absolute, individual, operational)
    with their validity periods and justifications.
    """
    __tablename__ = "beschaeftigungsverbot"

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
    mutterschutz_profil_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mutterschutz_profil.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Employment Ban Details
    typ: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="Type: ABSOLUT, INDIVIDUELL, or BETRIEBLICH"
    )
    von_datum: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Start date of employment ban"
    )
    bis_datum: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="End date of employment ban"
    )
    begruendung: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Detailed justification for the employment ban"
    )
    aerztliches_attest_vorhanden: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Whether medical certificate is available"
    )

    # Additional Information
    genehmigt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Approved by (supervisor/admin)"
    )
    genehmigt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Approval timestamp"
    )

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

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="beschaeftigungsverbote"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        foreign_keys=[employee_id],
        back_populates="beschaeftigungsverbote_employee"
    )
    genehmiger: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        foreign_keys=[genehmigt_von],
        back_populates="genehmigte_beschaeftigungsverbote"
    )
    mutterschutz_profil: Mapped["MutterschutzProfil"] = relationship(
        "MutterschutzProfil",
        back_populates="beschaeftigungsverbote"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "typ IN ('ABSOLUT', 'INDIVIDUELL', 'BETRIEBLICH')",
            name="check_beschaeftigungsverbot_typ_values"
        ),
        CheckConstraint(
            "bis_datum >= von_datum",
            name="check_beschaeftigungsverbot_period_valid"
        ),
        CheckConstraint(
            "genehmigt_am IS NULL OR genehmigt_von IS NOT NULL",
            name="check_beschaeftigungsverbot_approval_consistency"
        ),
        Index('idx_beschaeftigungsverbot_employee_date', 'employee_id', 'von_datum'),
        Index('idx_beschaeftigungsverbot_mutterschutz', 'mutterschutz_profil_id'),
    )

    def __repr__(self) -> str:
        return f"<Beschaeftigungsverbot(id={self.id}, employee_id={self.employee_id}, typ={self.typ})>"

    @property
    def ist_aktuell_aktiv(self) -> bool:
        """Check if employment ban is currently active"""
        today = date.today()
        return self.von_datum <= today <= self.bis_datum

    @property
    def dauer_tage(self) -> int:
        """Calculate employment ban duration in days"""
        return (self.bis_datum - self.von_datum).days


class Stillzeit(Base):
    """
    Stillzeit Model - Breastfeeding period tracking.
    
    Records breastfeeding times during the breastfeeding period
    with duration and timestamp information.
    """
    __tablename__ = "stillzeit"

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
    mutterschutz_profil_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mutterschutz_profil.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Breastfeeding Details
    datum: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
        comment="Date of breastfeeding"
    )
    dauer_minuten: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Duration of breastfeeding in minutes"
    )
    erfasst_um: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
        server_default=text("NOW()"),
        comment="Timestamp when breastfeeding was recorded"
    )

    # Additional Information
    notiz: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Optional note about breastfeeding session"
    )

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

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="stillzeiten"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="stillzeiten"
    )
    mutterschutz_profil: Mapped["MutterschutzProfil"] = relationship(
        "MutterschutzProfil",
        back_populates="stillzeiten"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "dauer_minuten > 0 AND dauer_minuten <= 120",
            name="check_stillzeit_dauer_range"
        ),
        Index('idx_stillzeit_employee_date', 'employee_id', 'datum'),
        Index('idx_stillzeit_mutterschutz', 'mutterschutz_profil_id'),
    )

    def __repr__(self) -> str:
        return f"<Stillzeit(id={self.id}, employee_id={self.employee_id}, datum={self.datum}, dauer_minuten={self.dauer_minuten})>"


class Gefaehrdungsbeurteilung(Base):
    """
    Gefaehrdungsbeurteilung Model - Risk assessment for pregnant employees.
    
    Documents risk assessments with hazard factors, measures, and approval information
    according to workplace safety regulations for pregnant employees.
    """
    __tablename__ = "gefaehrdungsbeurteilung"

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
    mutterschutz_profil_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mutterschutz_profil.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Risk Assessment Details
    datum: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
        comment="Date of risk assessment"
    )
    gefaehrdungsfaktoren: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="JSON field with hazard factors and their assessment"
    )
    massnahmen: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Measures taken to eliminate or reduce risks"
    )
    genehmigt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Approved by (supervisor/safety officer)"
    )
    genehmigt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Approval timestamp"
    )

    # Assessment Result
    beurteilung_ergebnis: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Result of risk assessment: UNBEDENKLICH, EINSCHRAENKUNGEN, BESCHAEFTIGUNGSVERBOT"
    )
    naechste_beurteilung: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Date of next required risk assessment"
    )

    # Additional Information
    notizen: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Additional notes about risk assessment"
    )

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

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="gefaehrdungsbeurteilungen"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        foreign_keys=[employee_id],
        back_populates="gefaehrdungsbeurteilungen_employee"
    )
    beurteiler: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        foreign_keys=[genehmigt_von],
        back_populates="genehmigte_gefaehrdungsbeurteilungen"
    )
    mutterschutz_profil: Mapped["MutterschutzProfil"] = relationship(
        "MutterschutzProfil",
        back_populates="gefaehrdungsbeurteilungen"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "beurteilung_ergebnis IN ('UNBEDENKLICH', 'EINSCHRAENKUNGEN', 'BESCHAEFTIGUNGSVERBOT')",
            name="check_beurteilung_ergebnis_values"
        ),
        CheckConstraint(
            "genehmigt_am IS NULL OR genehmigt_von IS NOT NULL",
            name="check_gefaehrdungsbeurteilung_approval_consistency"
        ),
        Index('idx_gefaehrdungsbeurteilung_employee_date', 'employee_id', 'datum'),
        Index('idx_gefaehrdungsbeurteilung_mutterschutz', 'mutterschutz_profil_id'),
    )

    def __repr__(self) -> str:
        return f"<Gefaehrdungsbeurteilung(id={self.id}, employee_id={self.employee_id}, datum={self.datum})>"

    @property
    def ist_genehmigt(self) -> bool:
        """Check if risk assessment has been approved"""
        return self.genehmigt_am is not None and self.genehmigt_von is not None