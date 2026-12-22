"""TimeStamps Backend - Zeitmodell-Engine (MS 7)

Temporale Arbeitszeitmodelle lösen die starre Tenant-Kalender-Bindung ab:
  - zeitmodelle             Modell je Mandant mit typ-spezifischer
                            JSONB-Konfiguration (woche/monat/jahr/saison/
                            gleitzeit), Rechenlogik in zeitmodell_service
  - mitarbeiter_zeitmodelle Zuordnung mit gueltig_von/gueltig_bis
                            (gueltig_bis inklusive; NULL = offen).
                            Ueberschneidungen fängt der MS-4-Trigger
                            zeitfenster_ueberschneidung_verhindern
                            (23P01) ab — derselbe Mechanismus wie bei den
                            MS-4-Saetzen.

ASCII-Statuswerte (Umlaut-Werte verursachten in Produktion 500er).
"""
from datetime import date, datetime, timezone
from typing import Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Date, DateTime, Integer, Text, ForeignKey,
    CheckConstraint, UniqueConstraint, Index,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base

ZEITMODELL_TYPEN = ("woche", "monat", "jahr", "saison", "gleitzeit")


class Zeitmodell(Base):
    """Arbeitszeitmodell eines Mandanten (Konfiguration je Typ)."""
    __tablename__ = "zeitmodelle"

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
    name: Mapped[str] = mapped_column(Text, nullable=False)
    typ: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    konfiguration: Mapped[Dict[str, object]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Typ-spezifische Konfiguration, siehe zeitmodell_service"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    effective_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        default=lambda: date(2026, 1, 1),
        server_default=text("'2026-01-01'"),
    )
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    regelwerk: Mapped[Optional[Dict[str, object]]] = mapped_column(JSONB, nullable=True)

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
        UniqueConstraint("tenant_id", "name", name="unique_zeitmodell_name_je_tenant"),
        CheckConstraint(
            "typ IN ('woche', 'monat', 'jahr', 'saison', 'gleitzeit')",
            name="check_zeitmodell_typ",
        ),
        CheckConstraint(
            "jsonb_typeof(konfiguration) = 'object'",
            name="check_zeitmodell_konfig_objekt",
        ),
    )

    def __repr__(self) -> str:
        return f"<Zeitmodell(name={self.name}, typ={self.typ}, tenant={self.tenant_id})>"


class MitarbeiterZeitmodell(Base):
    """Zuordnung Mitarbeiter -> Zeitmodell für einen Gültigkeitszeitraum."""
    __tablename__ = "mitarbeiter_zeitmodelle"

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
    zeitmodell_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeitmodelle.id", ondelete="CASCADE"),
        nullable=False
    )
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(
        Date, nullable=True, comment="NULL = unbefristet"
    )
    grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    angelegt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    __table_args__ = (
        CheckConstraint(
            "gueltig_bis IS NULL OR gueltig_bis >= gueltig_von",
            name="check_mitarbeiter_zeitmodell_zeitraum",
        ),
        CheckConstraint(
            "grund IS NULL OR char_length(btrim(grund)) > 0",
            name="check_mitarbeiter_zeitmodell_grund",
        ),
        Index(
            "ix_mitarbeiter_zeitmodell_fenster",
            "tenant_id", "mitarbeiter_id", "gueltig_von",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<MitarbeiterZeitmodell(mitarbeiter={self.mitarbeiter_id}, "
            f"modell={self.zeitmodell_id}, ab={self.gueltig_von})>"
        )
