"""
TimeStamps Backend - Antrag (Request) Model
Leave requests (vacation, sick leave, etc.)
"""
from datetime import datetime, date, timezone
from typing import Optional
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Text, DateTime, Date, Numeric, ForeignKey,
    CheckConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Antrag(Base):
    """
    Antrag Model - Represents leave/absence requests.

    Handles vacation, sick leave, flextime, and other absence types.
    """
    __tablename__ = "antrag"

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
    genehmigt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Approved/Rejected by (Mitarbeiter ID)"
    )

    # Request Type
    typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="MS 12 catalog codes: urlaub, krank, gleitzeit, sonderurlaub, "
                "unbezahlt, kind_krank, berufsschule, fortbildung, mutterschutz, "
                "elternzeit, fza, kurzarbeit, saison_kug"
    )

    # Date Range
    von_datum: Mapped[date] = mapped_column(Date, nullable=False)
    bis_datum: Mapped[date] = mapped_column(Date, nullable=False)

    # Duration
    dauer_stunden: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Calculated from von_datum to bis_datum"
    )

    # Reason & Status
    grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        Text,
        default="offen",
        server_default="'offen'",
        nullable=False
    )

    # Approval Information
    genehmigt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    ablehnungsgrund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Storno (Aufhebung einer bereits erteilten Genehmigung, GoBD)
    storniert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    storniert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Gegenvorschlag (§12.4)
    gegenvorschlag_von_datum: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gegenvorschlag_bis_datum: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gegenvorschlag_typ: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gegenvorschlag_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gegenvorschlag_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    gegenvorschlag_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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
        back_populates="antraege"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        foreign_keys=[user_id],
        back_populates="antraege"
    )
    genehmiger: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        foreign_keys=[genehmigt_von],
        back_populates="genehmigte_antraege"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "typ IN ('urlaub', 'krank', 'krank_ohne_lfz', 'gleitzeit', 'sonderurlaub', 'unbezahlt', "
            "'kind_krank', 'berufsschule', 'fortbildung', 'mutterschutz', "
            "'elternzeit', 'fza', 'kurzarbeit', 'saison_kug')",
            name="check_typ_values"
        ),
        CheckConstraint(
            "status IN ('offen', 'gegenvorschlag', 'genehmigt', 'abgelehnt', 'zurückgezogen', 'storniert', 'angezeigt')",
            name="check_status_values"
        ),
        Index('idx_antrag_user_status', 'user_id', 'status'),
    )

    def __repr__(self) -> str:
        return f"<Antrag(id={self.id}, typ={self.typ}, user_id={self.user_id}, status={self.status})>"

    @property
    def is_pending(self) -> bool:
        """Check if request is pending approval"""
        return self.status == "offen"

    @property
    def is_approved(self) -> bool:
        """Check if request is approved"""
        return self.status == "genehmigt"

    @property
    def is_rejected(self) -> bool:
        """Check if request is rejected"""
        return self.status == "abgelehnt"

    @property
    def is_anzeige(self) -> bool:
        """Check if request is a sick report (krank / krank_ohne_lfz = Anzeige, §5 EFZG)"""
        return self.typ in ("krank", "krank_ohne_lfz")

    @property
    def duration_days(self) -> int:
        """Calculate duration in days"""
        return (self.bis_datum - self.von_datum).days + 1
