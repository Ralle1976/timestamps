"""
TimeStamps Backend - PlanEintrag (MS 9 Ressourcenplaner)

One planned appointment (date, time, order, crew, resources). Entries of
a series keep their original slot in serie_start (UNIQUE with serie_id)
so regenerating the series stays idempotent while a moved day keeps its
own time. The status chain is entwurf -> vorgemerkt -> freigegeben ->
bestaetigt -> abgeschlossen, plus entfallen as the cancellation.
"""
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, ForeignKey,
    CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

PLAN_STATUS = ("entwurf", "vorgemerkt", "freigegeben", "bestaetigt", "abgeschlossen", "entfallen")


class PlanEintrag(Base):
    __tablename__ = "plan_eintraege"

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
    serie_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("plan_serien.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    serie_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Original slot of the series occurrence"
    )

    titel: Mapped[str] = mapped_column(Text, nullable=False)
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ende: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="entwurf",
        server_default="entwurf"
    )

    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    # Ausnahme-Flags: Standard ist Skip für Sonntage, Feiertage und Tage
    # außerhalb des Arbeitszeitmodells. Der Planer darf einzeln ausnehmen.
    include_saturdays: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    include_sundays: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    include_holidays: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    # why this occurrence deviates from its series (single-day exception)
    ausnahme_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[UUID]] = mapped_column(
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # selectin: every read of an entry maps its resources (response and
    # conflict guard); the async session cannot lazy-load.
    ressourcen: Mapped[List["Ressource"]] = relationship(
        "Ressource",
        secondary="plan_eintrag_ressourcen",
        lazy="selectin"
    )
    auftrag: Mapped[Optional["Auftrag"]] = relationship("Auftrag", lazy="selectin")
    kolonne: Mapped[Optional["Kolonne"]] = relationship("Kolonne", lazy="selectin")

    __table_args__ = (
        CheckConstraint(
            "status IN ('entwurf', 'vorgemerkt', 'freigegeben', 'bestaetigt', "
            "'abgeschlossen', 'entfallen')",
            name="check_plan_eintrag_status"
        ),
        CheckConstraint("ende > start", name="check_plan_eintrag_zeitraum"),
        UniqueConstraint("serie_id", "serie_start", name="uq_plan_eintrag_serie_slot"),
        Index("ix_plan_eintraege_tenant_zeitraum", "tenant_id", "start", "ende"),
    )

    def __repr__(self) -> str:
        return f"<PlanEintrag(id={self.id}, titel={self.titel}, start={self.start}, status={self.status})>"


class PlanEintragRessource(Base):
    """Assignment entry <-> resource (composite key, no columns of its own).

    The tenant follows always from the entry, so there is no tenant_id.
    """
    __tablename__ = "plan_eintrag_ressourcen"

    eintrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("plan_eintraege.id", ondelete="CASCADE"),
        primary_key=True
    )
    ressource_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("ressourcen.id", ondelete="CASCADE"),
        primary_key=True,
        index=True
    )
