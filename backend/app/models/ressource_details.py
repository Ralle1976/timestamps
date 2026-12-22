"""
TimeStamps Backend - Qualifikationen, Saetze und Sperrzeiten einer Ressource

Three one-to-many detail tables of the resource master data (MS 9):
qualifications with an expiry date, time-valid hourly rates and blocked
days. They share the tenant/ressource key, so they live in one file.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, Date, Numeric, ForeignKey,
    CheckConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

# Whole-day blocks. 'abwesenheit' is an absence WITHOUT any reason (Art. 9
# GDPR): the table forbids a label for it and the API never reads antrag.grund.
SPERRZEIT_TYPEN = ("wartung", "tuev_uvv", "abwesenheit", "sonstiges")


class RessourceQualifikation(Base):
    """One qualification (ticket) of a resource; gueltig_bis NULL = open-ended."""
    __tablename__ = "ressource_qualifikationen"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    ressource_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("ressourcen.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    qualifikation_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("plan_qualifikationen.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    ausgestellt_am: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    ressource: Mapped["Ressource"] = relationship(
        "Ressource",
        back_populates="qualifikationen"
    )
    qualifikation: Mapped["PlanQualifikation"] = relationship("PlanQualifikation", lazy="selectin")

    __table_args__ = (
        Index(
            "uq_ressource_qualifikation",
            "ressource_id",
            "qualifikation_id",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        CheckConstraint(
            "ausgestellt_am IS NULL OR gueltig_bis IS NULL OR gueltig_bis >= ausgestellt_am",
            name="check_ressource_qualifikation_zeitraum"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<RessourceQualifikation(ressource_id={self.ressource_id}, "
            f"qualifikation_id={self.qualifikation_id}, gueltig_bis={self.gueltig_bis})>"
        )


class RessourceStundensatz(Base):
    """Machine/device hourly rate, valid from gueltig_von to gueltig_bis.

    Rates of one resource must not overlap - the service rejects that
    (409); gaps are allowed and mean 'no rate'.
    """
    __tablename__ = "ressource_stundensaetze"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    ressource_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("ressourcen.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    satz_eur: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    __table_args__ = (
        CheckConstraint("satz_eur >= 0", name="check_stundensatz_satz"),
        CheckConstraint(
            "gueltig_bis IS NULL OR gueltig_bis >= gueltig_von",
            name="check_stundensatz_zeitraum"
        ),
        Index("ix_stundensatz_ressource_gueltig", "ressource_id", "gueltig_von"),
    )

    def __repr__(self) -> str:
        return (
            f"<RessourceStundensatz(ressource_id={self.ressource_id}, "
            f"satz_eur={self.satz_eur}, gueltig_von={self.gueltig_von})>"
        )


class RessourceSperrzeit(Base):
    """Whole days a resource is not available.

    wartung / tuev_uvv / sonstiges carry a label; abwesenheit is an
    absence without any reason (Art. 9 GDPR) - the CHECK forbids a label.
    """
    __tablename__ = "ressource_sperrzeiten"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    ressource_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("ressourcen.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="wartung | tuev_uvv | abwesenheit | sonstiges"
    )
    von: Mapped[date] = mapped_column(Date, nullable=False)
    bis: Mapped[date] = mapped_column(Date, nullable=False)
    bezeichnung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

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

    __table_args__ = (
        CheckConstraint(
            "typ IN ('wartung', 'tuev_uvv', 'abwesenheit', 'sonstiges')",
            name="check_sperrzeit_typ"
        ),
        CheckConstraint("bis >= von", name="check_sperrzeit_zeitraum"),
        CheckConstraint(
            "typ <> 'abwesenheit' OR bezeichnung IS NULL",
            name="check_sperrzeit_abwesenheit_grundlos"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<RessourceSperrzeit(ressource_id={self.ressource_id}, "
            f"typ={self.typ}, von={self.von}, bis={self.bis})>"
        )
