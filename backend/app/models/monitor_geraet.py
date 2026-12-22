"""
TimeStamps Backend - MonitorGeraet Model (MS 10 DSGVO-Zweitmonitor)

Abkoppelbare Leitstands-Monitore authentifizieren sich mit einem
Mandanten-Geraete-Token, das nur gegen die gehashte Referenz in dieser
Tabelle geprueft wird (SHA-256). Der Token selbst wird nur einmalig
bei der Erstellung ausgegeben; Geraete sind revokierbar.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, ForeignKey, String
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class MonitorGeraet(Base):
    """Registriertes Zweitmonitor-Geraet (token-hash, revokierbar)."""
    __tablename__ = "monitor_geraete"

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
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    # SHA-256 token-Präfix (8 Hexzeichen) für Audit-Referenz ohne Hash-Rate-Suche
    token_pruefpraefix: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    letzter_zugriff: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    def __repr__(self) -> str:
        return f"<MonitorGeraet(id={self.id}, name={self.name}, is_active={self.is_active})>"
