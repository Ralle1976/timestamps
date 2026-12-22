"""
TimeStamps Backend - Monatsabschluss Model (MS 12)

3-Stufen-Monatsabschluss je Mitarbeiter und Monat:

1. `mitarbeiter`   - Mitarbeiter-Freigabe (die Person erklärt den Monat
                     für abgeschlossen).
2. `vorgesetzt`    - Vorgesetzten-Prüfung gegen die Blocker-Checkliste
                     (offene Schichten, fehlende Stempel, offene Anträge/
                     Korrekturen, unbestätigte ArbZG-Verstöße). Mit
                     Blockern wird die Prüfung abgewiesen (409).
3. `lohn`          - Lohn-Festschreibung (Admin): Monat ist abgerechnet
                     und gilt als unveränderlich; der Helper
                     MonatsabschlussService.ist_festgeschrieben() ist der
                     Anschlusspunkt für bestehende Schreibpfade.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, DateTime, Integer, Text, ForeignKey,
    CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Monatsabschluss(Base):
    """
    Monatsabschluss Model - Three-stage monthly closing per employee+month.

    `stufe` = höchste erreichte Stufe. Jede Stufe protokolliert wer/wann
    plus einen JSON-Snapshot der geprüften Blocker (Checkliste im Augen-
    blick der Prüfung — GoBD-Nachweis). `arbzg_verstoesse_bestaetigt`
    dokumentiert die ausdrückliche Kenntnisnahme der ArbZG-Warnungen des
    Monats (Warnungen leben im audit_log, aktion 'compliance_warning').
    """
    __tablename__ = "monatsabschluesse"

    # Primary Key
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

    jahr: Mapped[int] = mapped_column(Integer, nullable=False)
    monat: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="1-12"
    )

    # Stage: mitarbeiter -> vorgesetzt -> lohn
    stufe: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="keine",
        server_default="'keine'",
        comment="keine, mitarbeiter, vorgesetzt, lohn"
    )

    # Stage 1: employee self-approval
    freigabe_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    freigabe_kommentar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Stage 2: supervisor check against the blocker checklist
    geprueft_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    geprueft_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    blocker_snapshot: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Blocker checklist at last check (evidence, GoBD)"
    )
    arbzg_verstoesse_bestaetigt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="Supervisor explicitly acknowledged ArbZG warnings of the month"
    )

    # Stage 3: payroll fixation
    festgeschrieben_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    festgeschrieben_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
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
        back_populates="monatsabschluesse"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        foreign_keys=[user_id],
        back_populates="monatsabschluesse"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "user_id", "jahr", "monat",
            name="unique_monatsabschluss_tenant_user_monat"
        ),
        CheckConstraint(
            "monat >= 1 AND monat <= 12",
            name="check_monatsabschluss_monat"
        ),
        CheckConstraint(
            "stufe IN ('keine', 'mitarbeiter', 'vorgesetzt', 'lohn')",
            name="check_monatsabschluss_stufe"
        ),
        Index("ix_monatsabschluss_tenant_monat", "tenant_id", "jahr", "monat"),
    )

    def __repr__(self) -> str:
        return (
            f"<Monatsabschluss(user_id={self.user_id}, {self.jahr}-{self.monat:02d}, "
            f"stufe={self.stufe})>"
        )
