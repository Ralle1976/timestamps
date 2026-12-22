"""
TimeStamps Backend - Zertifikate und Hinweis-Quittungen (MS 13)

MitarbeiterZertifikat: TUEV-/UVV-Nachweise, Erste-Hilfe- und Schulungsscheine
mit Ablaufdatum. Ein Zertifikat wird nie geloescht, nur deaktiviert
(is_active) - der Hinweisdienst wertet nur aktive, befristete Zertifikate aus.

HinweisQuittung: ein erledigter/verschobener Hinweis bleibt bis gueltig_bis
ausgeblendet. Der Schluessel enthaelt die Schwere: steigt ein Hinweis von
'warnung' auf 'kritisch', ist das ein neuer Schluessel und erscheint wieder.
"""
from datetime import date, datetime, timezone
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
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

ZERTIFIKAT_TYPEN = ("tuev", "uvv", "ersthelfer", "schulung", "sonstige")


class MitarbeiterZertifikat(Base):
    __tablename__ = "mitarbeiter_zertifikate"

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
    mitarbeiter_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    typ: Mapped[str] = mapped_column(
        Text,
        default="sonstige",
        server_default="sonstige",
        nullable=False
    )
    bezeichnung: Mapped[str] = mapped_column(Text, nullable=False)

    ausgestellt_am: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    # NULL = unbefristet
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False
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
            "typ IN ('tuev', 'uvv', 'ersthelfer', 'schulung', 'sonstige')",
            name="check_zertifikat_typ"
        ),
        CheckConstraint(
            "gueltig_bis IS NULL OR ausgestellt_am IS NULL OR gueltig_bis >= ausgestellt_am",
            name="check_zertifikat_zeitraum"
        ),
        Index(
            "ix_mitarbeiter_zertifikate_tenant_mitarbeiter",
            "tenant_id", "mitarbeiter_id"
        ),
        Index("ix_mitarbeiter_zertifikate_tenant_gueltig", "tenant_id", "gueltig_bis"),
    )

    def __repr__(self) -> str:
        return (
            f"<MitarbeiterZertifikat(mitarbeiter_id={self.mitarbeiter_id}, "
            f"typ={self.typ}, gueltig_bis={self.gueltig_bis}, aktiv={self.is_active})>"
        )


class HinweisQuittung(Base):
    __tablename__ = "hinweis_quittung"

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

    schluessel: Mapped[str] = mapped_column(Text, nullable=False)
    regel: Mapped[str] = mapped_column(Text, nullable=False)
    schwere: Mapped[str] = mapped_column(Text, nullable=False)
    entitaet_typ: Mapped[str] = mapped_column(Text, nullable=False)
    entitaet_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True), nullable=True
    )

    quittiert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    quittiert_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )
    gueltig_bis: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "schluessel",
            name="uq_hinweis_quittung_schluessel"
        ),
        CheckConstraint(
            "schwere IN ('warnung', 'kritisch')",
            name="check_hinweis_quittung_schwere"
        ),
    )

    def __repr__(self) -> str:
        return f"<HinweisQuittung(schluessel={self.schluessel}, bis={self.gueltig_bis})>"
