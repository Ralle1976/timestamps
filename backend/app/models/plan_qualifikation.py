"""
TimeStamps Backend - PlanQualifikation (MS 9 Ressourcenplaner)

Qualification catalogue for machine operator licences and certificates.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import text, Boolean, Text, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class PlanQualifikation(Base):
    """One qualification of the tenant planning catalogue; `code` is unique per tenant."""
    __tablename__ = "plan_qualifikationen"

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

    code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Short key, unique per tenant, e.g. 'KMW'"
    )
    bezeichnung: Mapped[str] = mapped_column(Text, nullable=False)
    beschreibung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ist_aktiv: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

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
        UniqueConstraint("tenant_id", "code", name="uq_plan_qualifikation_tenant_code"),
    )

    def __repr__(self) -> str:
        return f"<PlanQualifikation(id={self.id}, code={self.code})>"
