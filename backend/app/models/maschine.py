"""
TimeStamps Backend - Maschine Model (MS 10 Leitstand)

Maschinen als planbare Ressourcen der Planungstafel: die Maschinen-
Belegung (Print-Dokument + Maschinen-Filter) liest Einsaetze gegen
diese Tabelle.
"""
from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Maschine(Base):
    """Planbare Maschine/Ressource (Stammdaten, nicht versioniert)."""
    __tablename__ = "maschinen"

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
    nummer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    standort: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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

    einsaetze: Mapped[List["Einsatz"]] = relationship(
        "Einsatz",
        back_populates="maschine"
    )

    __table_args__ = (
        UniqueConstraint('tenant_id', 'nummer', name='unique_tenant_maschine_nummer'),
    )

    def __repr__(self) -> str:
        return f"<Maschine(id={self.id}, name={self.name}, nummer={self.nummer})>"
