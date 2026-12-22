"""TimeStamps Backend - AuftragStandort Model (Multi-Pin OSM Geofencing).

Ein Auftrag kann mehrere benannte Standorte/Zonen besitzen (z. B. Haupteingang,
Lieferparkplatz Hinterhof, Bauabschnitt West) mit optionalen Standort-Radien.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, Text, text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class AuftragStandort(Base):
    """Named geofence pin belonging to an Auftrag."""

    __tablename__ = "auftrag_standort"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    auftrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    adresse: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lat: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(11, 7), nullable=False)
    radius_green_m: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    radius_yellow_m: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), server_default=text("NOW()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    auftrag: Mapped["Auftrag"] = relationship("Auftrag", back_populates="standorte")

    __table_args__ = (
        CheckConstraint("lat >= -90 AND lat <= 90", name="check_standort_lat"),
        CheckConstraint("lng >= -180 AND lng <= 180", name="check_standort_lng"),
        CheckConstraint(
            "(radius_green_m IS NULL OR (radius_green_m >= 10 AND radius_green_m <= 50000)) "
            "AND (radius_yellow_m IS NULL OR (radius_yellow_m >= 10 AND radius_yellow_m <= 50000)) "
            "AND (radius_green_m IS NULL OR radius_yellow_m IS NULL OR radius_yellow_m > radius_green_m)",
            name="check_standort_radii",
        ),
        Index("idx_auftrag_standort_tenant_auftrag", "tenant_id", "auftrag_id"),
    )

    def __repr__(self) -> str:
        return f"<AuftragStandort(id={self.id}, auftrag_id={self.auftrag_id}, name={self.name})>"
