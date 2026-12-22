"""
TimeStamps Backend - Projekt-Stundenzettel (MS 13)

Wochenmatrix Auftrag x Mo-So fuer Buero-/Vertrauensarbeitszeit ohne
Live-Stempeluhr. Der Bogen speichert nur das, was der Mitarbeiter
tatsaechlich eingetragen hat: Netto-Stunden pro Auftrag und Tag - keine
abgeleiteten Uhrzeiten.

GoBD-Pfad: Mit dem Abgeben wird der Bogen eingefroren, jede Aenderung am
Zustand landet im AuditLog (gleiche Transaktion). Nach der Freigabe ist er
unveraenderlich; eine Korrektur ist nur der Storno des ganzen Bogens mit
Begruendung plus neuer Bogen fuer die Woche.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

STUNDENZETTEL_STATUS = ("entwurf", "abgegeben", "freigegeben", "storniert")


class Stundenzettel(Base):
    """Ein Wochenbogen eines Mitarbeiters (kw_start = Montag der ISO-Woche)."""

    __tablename__ = "stundenzettel"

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

    kw_start: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Monday of the ISO week this sheet belongs to"
    )
    status: Mapped[str] = mapped_column(
        Text,
        default="entwurf",
        # a plain string: the ORM quotes it, "'entwurf'" would be stored with quotes
        server_default="entwurf",
        nullable=False
    )

    # Summe aller Positionen beim Abgeben (GoBD-Snapshot des Standes)
    gesamt_stunden: Mapped[Decimal] = mapped_column(
        Numeric(6, 2),
        default=Decimal("0.00"),
        server_default="0.00",
        nullable=False
    )
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    abgegeben_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    abgegeben_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=True
    )

    freigegeben_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    freigegeben_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=True
    )
    freigegeben_notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    zurueckgegeben_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    zurueckgegeben_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=True
    )
    zurueckgabe_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    storniert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    storniert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=True
    )
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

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
            "status IN ('entwurf', 'abgegeben', 'freigegeben', 'storniert')",
            name="check_stundenzettel_status"
        ),
        CheckConstraint(
            "gesamt_stunden >= 0",
            name="check_stundenzettel_gesamt_nicht_negativ"
        ),
        # One live sheet per employee and week; a storniert one stays in the
        # database as the audit trail and does not block its successor.
        Index(
            "uq_stundenzettel_woche",
            "tenant_id", "user_id", "kw_start",
            unique=True,
            postgresql_where=text("status <> 'storniert'"),
        ),
        Index("ix_stundenzettel_tenant_status", "tenant_id", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<Stundenzettel(user_id={self.user_id}, kw_start={self.kw_start}, "
            f"status={self.status}, gesamt_stunden={self.gesamt_stunden})>"
        )


class StundenzettelPos(Base):
    """Eine Zelle der Wochenmatrix: Auftrag x Wochentag (0 = Montag)."""

    __tablename__ = "stundenzettel_pos"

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
    stundenzettel_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("stundenzettel.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    # RESTRICT: an order that is referenced by a recorded sheet cannot be
    # hard-deleted underneath it.
    auftrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    wochentag: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False
    )
    stunden: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False
    )
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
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
        Index(
            "uq_stundenzettel_pos_auftrag_tag",
            "stundenzettel_id",
            "auftrag_id",
            "wochentag",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        CheckConstraint(
            "wochentag BETWEEN 0 AND 6",
            name="check_stundenzettel_pos_wochentag"
        ),
        CheckConstraint(
            "stunden >= 0",
            name="check_stundenzettel_pos_stunden_nicht_negativ"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<StundenzettelPos(stundenzettel_id={self.stundenzettel_id}, "
            f"wochentag={self.wochentag}, stunden={self.stunden})>"
        )
