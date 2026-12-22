"""
TimeStamps Backend - Arbeitszeitkonto (Work Time Account) Model
Monthly time tracking and overtime calculation
"""
from datetime import datetime, date, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    DateTime, Date, Numeric, ForeignKey,
    UniqueConstraint, Computed
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Arbeitszeitkonto(Base):
    """
    Arbeitszeitkonto Model - Monthly work time account.

    Tracks monthly hours worked vs. expected hours, calculating overtime.
    """
    __tablename__ = "arbeitszeitkonto"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Keys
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

    # Month (first day of the month, e.g., 2025-01-01)
    monat: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="First day of the month (e.g., 2025-01-01)"
    )

    # Hours
    soll_stunden: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("160.00"),
        server_default="160.00",
        nullable=False,
        comment="Expected hours (e.g., 40h/week * 4 weeks)"
    )
    ist_stunden: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("0.00"),
        server_default="0.00",
        nullable=False,
        comment="Actual hours worked"
    )

    # Computed overtime (generated column in database)
    # Note: SQLAlchemy 2.0 uses Computed() for generated columns
    # "überstunden" is the real column name of the hand-written initial schema.
    ueberstunden: Mapped[Decimal] = mapped_column(
        "überstunden",
        Numeric(10, 2),
        Computed("ist_stunden - soll_stunden", persisted=True),
        nullable=False,
        comment="Overtime hours (calculated)"
    )

    # Leave hours
    urlaub_stunden: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("0.00"),
        server_default="0.00",
        nullable=False
    )
    krank_stunden: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=Decimal("0.00"),
        server_default="0.00",
        nullable=False
    )

    # Timestamps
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

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="arbeitszeitkonten"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="arbeitszeitkonten"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint('tenant_id', 'user_id', 'monat', name='unique_tenant_user_monat'),
    )

    def __repr__(self) -> str:
        return f"<Arbeitszeitkonto(user_id={self.user_id}, monat={self.monat}, ist={self.ist_stunden}, soll={self.soll_stunden})>"

    @property
    def completion_percentage(self) -> float:
        """Calculate percentage of expected hours completed"""
        if self.soll_stunden == 0:
            return 0.0
        return float((self.ist_stunden / self.soll_stunden) * 100)

    @property
    def has_overtime(self) -> bool:
        """Check if employee has overtime"""
        return self.ueberstunden > 0

    @property
    def has_undertime(self) -> bool:
        """Check if employee has undertime"""
        return self.ueberstunden < 0

    @classmethod
    def get_month_key(cls, dt: date) -> date:
        """
        Get the first day of the month for a given date.

        Args:
            dt: Any date in the month

        Returns:
            date: First day of the month
        """
        return date(dt.year, dt.month, 1)
