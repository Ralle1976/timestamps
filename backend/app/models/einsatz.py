"""
TimeStamps Backend - Einsatz Model (MS 10 Leitstand)

Geplante Zuordnung eines Mitarbeiters zu Auftrag/Kolonne/Maschine am
Datum+Slot. Die Planungstafel rendert daraus Zellen; Konflikte
(Doppelbelegung, Abwesenheit, Maschinen-Kollision, inaktiver Auftrag)
erkennt der Board-Service serverseitig.
"""
from datetime import datetime, date, time, timezone
from typing import Optional
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, Date, Time, ForeignKey,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Einsatz(Base):
    """Geplanter Einsatz: Mitarbeiter auf Auftrag/Kolonne/Maschine, Datum + Slot."""
    __tablename__ = "einsaetze"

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
    mitarbeiter_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )
    ressource_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("ressourcen.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="Main resource (fahrzeug/maschine) instead of an employee"
    )
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    maschine_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("maschinen.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    datum: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    # Planungs-Slot: 'tag' = ganztägig, frueh/spaet/nacht = Schichtslots
    slot: Mapped[str] = mapped_column(
        Text,
        default="tag",
        server_default="'tag'",
        nullable=False
    )
    # Optionaler Uhrzeit-Range für die Stunde-Zoomstufe
    start_zeit: Mapped[Optional[time]] = mapped_column(Time, nullable=True)
    end_zeit: Mapped[Optional[time]] = mapped_column(Time, nullable=True)

    status: Mapped[str] = mapped_column(
        Text,
        default="geplant",
        server_default="'geplant'",
        nullable=False
    )
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Planungsdaten sind nicht GoBD-relevant, aber Storno statt Delete:
    # der DELETE-Endpunkt setzt das Flag statt die Zeile zu löschen.
    is_storniert: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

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
    # Niemals ueber die Relationship dissoziieren (delete-orphan auf
    # Mitarbeiter.einsaetze wuerde den Einsatz loeschen): Haupt-Ressource
    # immer nur ueber die Spalten mitarbeiter_id/ressource_id aendern.
    mitarbeiter: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        back_populates="einsaetze"
    )
    ressource: Mapped[Optional["Ressource"]] = relationship("Ressource")
    auftrag: Mapped[Optional["Auftrag"]] = relationship(
        "Auftrag",
        back_populates="einsaetze"
    )
    maschine: Mapped[Optional["Maschine"]] = relationship(
        "Maschine",
        back_populates="einsaetze"
    )

    __table_args__ = (
        CheckConstraint(
            "(mitarbeiter_id IS NOT NULL) <> (ressource_id IS NOT NULL)",
            name="check_einsatz_haupt_ressource",
        ),
        CheckConstraint(
            "slot IN ('tag', 'frueh', 'spaet', 'nacht')",
            name="check_einsatz_slot_values"
        ),
        CheckConstraint(
            "status IN ('geplant', 'bestaetigt', 'abgesagt')",
            name="check_einsatz_status_values"
        ),
        CheckConstraint(
            "(end_zeit IS NULL) OR (start_zeit IS NULL) OR (end_zeit > start_zeit)",
            name="check_einsatz_zeit_range"
        ),
    )

    def __repr__(self) -> str:
        return f"<Einsatz(id={self.id}, datum={self.datum}, slot={self.slot}, status={self.status})>"

    @property
    def slot_stunden(self) -> Decimal:
        """Planungs-Stunden je Slot für die Auslastungs-Anzeige."""
        if self.start_zeit and self.end_zeit:
            delta = (
                datetime.combine(self.datum, self.end_zeit)
                - datetime.combine(self.datum, self.start_zeit)
            )
            stunden = Decimal(delta.total_seconds()) / Decimal(3600)
            if stunden <= 0:
                # Nacht-Slot über Mitternacht: end_zeit < start_zeit
                stunden += Decimal(24)
            return stunden
        return {
            "tag": Decimal(8),
            "frueh": Decimal(8),
            "spaet": Decimal(8),
            "nacht": Decimal(8),
        }.get(self.slot, Decimal(8))
