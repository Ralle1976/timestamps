"""
TimeStamps Backend - Kolonne (Team) Model
Team/crew management for construction workers
"""
from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Kolonne(Base):
    """
    Kolonne Model - Represents a team/crew.

    Teams are groups of workers, typically led by a Kolonnenführer.
    """
    __tablename__ = "kolonnen"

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
    # The database column carries an umlaut (hand-written initial schema);
    # without the explicit name every query on this model failed with
    # "column kolonnen.kolonnenfuehrer_id does not exist" (GET /kolonnen -> 500).
    kolonnenfuehrer_id: Mapped[Optional[UUID]] = mapped_column(
        "kolonnenführer_id",
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Team leader"
    )

    # Core Fields
    name: Mapped[str] = mapped_column(Text, nullable=False)
    beschreibung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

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
        back_populates="kolonnen"
    )
    kolonnenfuehrer: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        foreign_keys=[kolonnenfuehrer_id],
        back_populates="gefuehrte_kolonnen"
    )
    mitglieder: Mapped[List["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        foreign_keys="[Mitarbeiter.kolonne_id]",
        back_populates="kolonne"
    )
    zeiteintraege: Mapped[List["Zeiteintrag"]] = relationship(
        "Zeiteintrag",
        back_populates="kolonne"
    )
    # ORG-014: normalized m:n memberships (kolonne_mitglied table)
    mitgliedschaften: Mapped[List["KolonneMitglied"]] = relationship(
        "KolonneMitglied",
        back_populates="kolonne",
        cascade="all, delete-orphan"
    )
    auftraege: Mapped[List["Auftrag"]] = relationship(
        "Auftrag",
        back_populates="kolonne"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint('tenant_id', 'name', name='unique_tenant_kolonne_name'),
    )

    def __repr__(self) -> str:
        return f"<Kolonne(id={self.id}, name={self.name}, tenant_id={self.tenant_id})>"

    @property
    def member_count(self) -> int:
        """Get number of team members"""
        return len(self.mitglieder) if self.mitglieder else 0
