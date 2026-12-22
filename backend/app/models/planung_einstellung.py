"""
TimeStamps Backend - PlanEinstellung (MS 9 Ressourcenplaner)

How far ahead employees may see released appointments (visibility
horizon, in days). One value per tenant, optionally one per crew
(kolonne): a crew without its own row inherits the tenant value.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import text, Integer, DateTime, ForeignKey, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

STANDARD_HORIZONT_TAGE = 28


class PlanEinstellung(Base):
    __tablename__ = "plan_einstellungen"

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
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="CASCADE"),
        nullable=True,
        comment="NULL = tenant-wide value"
    )

    sichtbarkeits_horizont_tage: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=STANDARD_HORIZONT_TAGE,
        server_default="28"
    )
    updated_by: Mapped[Optional[UUID]] = mapped_column(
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

    # Two partial unique indexes instead of NULLS NOT DISTINCT (PG 15+ only
    # syntax would break older databases): one tenant row, one row per crew.
    __table_args__ = (
        CheckConstraint(
            "sichtbarkeits_horizont_tage BETWEEN 1 AND 365",
            name="check_plan_einstellung_horizont"
        ),
        Index(
            "uq_plan_einstellungen_tenant", "tenant_id",
            unique=True,
            postgresql_where=text("kolonne_id IS NULL")
        ),
        Index(
            "uq_plan_einstellungen_kolonne", "kolonne_id",
            unique=True,
            postgresql_where=text("kolonne_id IS NOT NULL")
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<PlanEinstellung(tenant_id={self.tenant_id}, kolonne_id={self.kolonne_id}, "
            f"horizont={self.sichtbarkeits_horizont_tage})>"
        )
