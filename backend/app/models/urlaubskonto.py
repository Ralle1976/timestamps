"""
TimeStamps Backend - Urlaubskonto Model (MS 12)

Jahres-Urlaubskonto je Mitarbeiter: Anspruch, anteilige Kürzung bei
Ein-/Austritt, Resturlaub aus dem Vorjahr (mit Verfallsdatum, §7 BUrlG:
Standard 31.03. des Folgejahrs), Verbrauch aus genehmigten Urlaubs-
anträgen und Vertreter.

Der Verbrauch (verreichte_tage) wird aus den genehmigten 'urlaub'-
Anträgen des Jahres berechnet und beim Lesen je Stand ermittelt; die
Spalte ist der letzte Festschreibungs-Snapshot (Monatsabschluss), nicht
die Live-Rechnung.
"""
from datetime import datetime, date, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Date, DateTime, Integer, Numeric, Text, ForeignKey,
    CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Urlaubskonto(Base):
    """
    Urlaubskonto Model - Annual vacation account per employee.

    `jahresanspruch_tage` ist der volle Jahresanspruch; der anteilige
    Anspruch bei Ein-/Austritt wird im Service berechnet (anteiliger_
    anspruch, 1/12 je voller Beschäftigungsmonat). `uebertrag_tage` ist
    der Resturlaub aus dem Vorjahr, `verfallen_am` das Verfallsdatum
    (Standard 31.03. Folgejahr, §7 BUrlG).
    """
    __tablename__ = "urlaubskonten"

    # Primary Key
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
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    # Vertreter (deputy) who covers absences — display + collision info
    vertreter_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Deputy covering this employee's absences"
    )

    jahr: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Calendar year this account belongs to"
    )
    jahresanspruch_tage: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
        comment="Full annual entitlement in working days (0.5 steps)"
    )
    uebertrag_tage: Mapped[Decimal] = mapped_column(
        Numeric(5, 1),
        nullable=False,
        default=Decimal("0.0"),
        server_default="0",
        comment="Carried-over rest days from previous year"
    )

    # Employment window for pro-rata reduction (NULL = whole year)
    eintrittsdatum: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Hire date; NULL = employed since year start"
    )
    austrittsdatum: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Leaving date; NULL = employed through year end"
    )

    verfallen_am: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Carryover expiry (default 31.03. following year, §7 BUrlG)"
    )

    # Last snapshot written by the Monatsabschluss (not the live calc)
    verreichte_tage_snapshot: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 1),
        nullable=True,
        comment="Snapshot of consumed days at last Monatsabschluss stage"
    )

    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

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
        back_populates="urlaubskonten"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        foreign_keys=[user_id],
        back_populates="urlaubskonten"
    )
    vertreter: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        foreign_keys=[vertreter_id]
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "user_id", "jahr",
            name="unique_urlaubskonto_tenant_user_jahr"
        ),
        CheckConstraint(
            "jahresanspruch_tage >= 0 AND jahresanspruch_tage <= 365",
            name="check_urlaubskonto_anspruch_range"
        ),
        CheckConstraint(
            "uebertrag_tage >= 0 AND uebertrag_tage <= 365",
            name="check_urlaubskonto_uebertrag_range"
        ),
        Index("ix_urlaubskonto_tenant_jahr", "tenant_id", "jahr"),
    )

    def __repr__(self) -> str:
        return (
            f"<Urlaubskonto(user_id={self.user_id}, jahr={self.jahr}, "
            f"anspruch={self.jahresanspruch_tage})>"
        )
