"""
TimeStamps Backend - KolonneMitglied Model
ORG-014: Employees can be members of multiple crews.

`kolonne_mitglied` is the normalized membership table (m:n). The legacy
column `mitarbeiter.kolonne_id` remains as the primary-crew shortcut and
is synchronized whenever a membership with ist_haupt=True is written.

Neither source is complete on its own: the migration did not backfill
existing crews into kolonne_mitglied, and members added with
ist_haupt=False are not written to the legacy column. The absence matrix
and the collision check read both through
KolonneRepo.kolonnenkreis_im_zeitraum (GitHub #216): a membership row
governs through its validity window, the legacy column stands in for
pairs without one. Other evaluations still read a single source.
"""
from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Date, DateTime, ForeignKey, Text, CheckConstraint,
    UniqueConstraint, Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class KolonneMitglied(Base):
    """
    KolonneMitglied Model - Represents a crew membership (m:n).

    rolle: 'mitglied' or 'fuehrer' (crew leader role within the crew).
    ist_haupt: primary crew of the employee — at most one per employee
    (enforced by partial unique index uq_kolonne_mitglied_haupt) and
    kept in sync with mitarbeiter.kolonne_id by KolonneRepo.
    """
    __tablename__ = "kolonne_mitglied"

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
    kolonne_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Membership attributes
    rolle: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="mitglied",
        server_default="'mitglied'",
        comment="mitglied | fuehrer"
    )
    ist_haupt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="Primary crew (synced to mitarbeiter.kolonne_id)"
    )
    gueltig_von: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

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
    kolonne: Mapped["Kolonne"] = relationship(
        "Kolonne",
        back_populates="mitgliedschaften"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        back_populates="kolonne_mitgliedschaften"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "rolle IN ('mitglied', 'fuehrer')",
            name="check_kolonne_mitglied_rolle"
        ),
        UniqueConstraint('kolonne_id', 'user_id', name='uq_kolonne_mitglied'),
        # At most one primary crew per employee (ORG-014)
        Index(
            'uq_kolonne_mitglied_haupt',
            'user_id',
            unique=True,
            postgresql_where=text("ist_haupt"),
        ),
        CheckConstraint(
            "gueltig_von IS NULL OR gueltig_bis IS NULL OR gueltig_von <= gueltig_bis",
            name="check_kolonne_mitglied_zeitraum"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<KolonneMitglied(kolonne_id={self.kolonne_id}, "
            f"user_id={self.user_id}, rolle={self.rolle}, ist_haupt={self.ist_haupt})>"
        )
