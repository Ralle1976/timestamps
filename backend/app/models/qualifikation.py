"""
TimeStamps Backend - Qualifikation (Qualifikationen/Tarifgruppen) Model

Katalog der Qualifikationen (Tarifgruppen) mit temporal versionierten
Saetzen (gueltig_von/gueltig_bis). Der Mitarbeiter haengt per
mitarbeiter.qualifikation_id an genau einer Qualifikation; die Preise
stehen in den versionierten Saetzen, nicht am Katalogeintrag.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional, List
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Date, DateTime, Numeric, Text, ForeignKey,
    CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Qualifikation(Base):
    """Katalogeintrag Qualifikation/Tarifgruppe (Stammdaten, nicht versioniert)."""
    __tablename__ = "qualifikationen"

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
    name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Bezeichnung, z.B. 'Geselle' oder 'Meister'"
    )
    beschreibung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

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

    saetze: Mapped[List["QualifikationSatz"]] = relationship(
        "QualifikationSatz",
        back_populates="qualifikation",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="unique_qualifikation_name_je_tenant"),
    )

    def __repr__(self) -> str:
        return f"<Qualifikation(id={self.id}, name={self.name})>"


class QualifikationSatz(Base):
    """Temporale Tarifgruppen-Saetze (Lohn-/Kostensatz) einer Qualifikation.

    gueltig_bis = letzter gueltiger Tag (inklusive); NULL = unbefristet.
    Ueberlappungen fuer dieselbe Qualifikation verhindert der DB-Trigger
    zeitfenster_ueberschneidung_verhindern (23P01).
    """
    __tablename__ = "qualifikation_saetze"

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
    qualifikation_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("qualifikationen.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    lohnsatz_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Lohnsatz je Stunde; NULL = nur Kostensatz gepflegt"
    )
    kostensatz_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Kostensatz je Stunde; NULL = nur Lohnsatz gepflegt"
    )
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        comment="Letzter gueltiger Tag (inklusive); NULL = unbefristet"
    )
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    grund: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Aenderungsgrund (Nachweis, GoBD)"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    qualifikation: Mapped["Qualifikation"] = relationship(
        "Qualifikation",
        back_populates="saetze"
    )

    __table_args__ = (
        CheckConstraint(
            "gueltig_bis IS NULL OR gueltig_bis >= gueltig_von",
            name="check_qualifikation_satz_zeitraum"
        ),
        CheckConstraint(
            "lohnsatz_eur IS NOT NULL OR kostensatz_eur IS NOT NULL",
            name="check_qualifikation_satz_wert"
        ),
        CheckConstraint(
            "char_length(btrim(grund)) > 0",
            name="check_qualifikation_satz_grund"
        ),
    )

    def __repr__(self) -> str:
        return f"<QualifikationSatz(qualifikation={self.qualifikation_id}, ab={self.gueltig_von})>"
