"""
TimeStamps Backend - Planungsansicht Model (MS 10 Leitstand)

Gespeicherte Ansichten der Planungstafel: Filter, Farbmodus, Thema,
Zoom und Zeilenhoehe als JSON-Blob, je Nutzer. Bewusst einfach —
die Ansicht ist ein per-User Preset, kein geteiltes Objekt.
"""
from datetime import datetime, timezone
from typing import Optional, Dict
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Text, DateTime, ForeignKey,
    UniqueConstraint
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class PlanungsAnsicht(Base):
    """Gespeicherte Ansicht (Filter + Darstellung) eines Planers."""
    __tablename__ = "planungs_ansichten"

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
    name: Mapped[str] = mapped_column(Text, nullable=False)
    # {filter: {...}, farbmodus, thema, zoom, zeilenhoehe}
    konfig: Mapped[Optional[Dict]] = mapped_column(
        JSONB,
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

    # Rueckseite von Mitarbeiter.planungs_ansichten (back_populates)
    user: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="planungs_ansichten"
    )

    __table_args__ = (
        UniqueConstraint('tenant_id', 'user_id', 'name', name='unique_ansicht_je_nutzer'),
    )

    def __repr__(self) -> str:
        return f"<PlanungsAnsicht(id={self.id}, name={self.name}, user_id={self.user_id})>"
