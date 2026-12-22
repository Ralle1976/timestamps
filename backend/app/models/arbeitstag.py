"""
TimeStamps Backend - Arbeitstag Model (Ist-Abgleich, D1)

Eine Zeile pro (tenant_id, user_id, tag) — tag ist das LOKALE Datum
(Europe/Berlin) des Schicht-STARTS; Nachtschichten gehören dem Start-Tag.

Aggregiert die Stempel-Rohdaten (Zeiteintrag kommen/gehen/pause_*) zu einem
abrechnungsfähigen Tag: Schichtfenster (RAW, ungerundet), Pausen-Union
(geclippt auf die Schichtfenster), Brutto/Pausen/Netto in Sekunden sowie
die einmalig gerundete Netto-Dauer inkl. Rundungs-Snapshot (GoBD:
Abrechenbarkeit muss nachvollziehbar bleiben, auch wenn das Tenant-Setting
später geändert wird).
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Date, DateTime, Integer, Numeric, Text, ForeignKey,
    CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base


class Arbeitstag(Base):
    """
    Arbeitstag Model - Tagesaggregat des Ist-Abgleichs (Soll vs. Ist).

    Wird ausschließlich vom IstAbgleichService (Recalc) geschrieben und
    ist idempotent neu berechenbar: gleiche Stempel => gleicher Tag.
    """
    __tablename__ = "arbeitstag"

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

    # Lokaler Kalendertag (Europe/Berlin) des Schicht-Starts
    tag: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Local calendar date (Europe/Berlin) of the shift start"
    )

    # Erste Schicht (RAW, ungerundet); ende=None => Schicht noch offen
    schicht_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="First shift start (raw); schicht_ende NULL = open shift"
    )
    schicht_ende: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="First shift end (raw)"
    )

    # Weitere Schicht-Paare des Tages: [{"start": iso, "ende": iso|null}]
    weitere_schichten: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Additional shift pairs of the day (ISO timestamps)"
    )

    # Pausen-Union, geclippt auf die Schichtfenster: [{"start": iso, "ende": iso}]
    pausen: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Merged pauses clipped to the shift windows (ISO timestamps)"
    )

    # Dauer-Felder (Sekunden); offene Schichten tragen 0 bei
    brutto_sek: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    pausen_sek: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    netto_sek: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False,
        comment="brutto_sek - pausen_sek (raw, unrounded)"
    )
    netto_gerundet_sek: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False,
        comment="Netto je Schicht einmalig dauer-basiert gerundet, dann summiert"
    )

    # Snapshot der Rundungsregel zum Berechnungszeitpunkt (GoBD)
    rundung_typ: Mapped[str] = mapped_column(
        Text, default="keine", server_default="'keine'", nullable=False,
        comment="Rounding rule snapshot (keine, 5_min, 15_min, 30_min)"
    )

    # Soll aus dem Arbeitszeitkalender (tages_soll; 0 an freien/Feiertagen)
    soll_stunden: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), server_default="0.00",
        nullable=False
    )

    # Wie der Tag saldiert wird
    saldierung_typ: Mapped[str] = mapped_column(
        Text, default="frei", server_default="'frei'", nullable=False,
        comment="arbeit, urlaub, krank, feiertag oder frei"
    )

    # Herkunft der Daten ('stempel' = Recalc aus Zeiteintrag)
    quelle: Mapped[str] = mapped_column(
        Text, default="stempel", server_default="'stempel'", nullable=False,
        comment="stempel, korrektur oder manuell"
    )

    # Paarungs-Anomalien (kommen ohne gehen, gehen ohne kommen, ...)
    anomalien: Mapped[Optional[List[str]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Pairing anomalies of the day (strings)"
    )

    # Timestamps (System)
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

    # Constraints
    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id", "tag", name="unique_arbeitstag_tenant_user_tag"),
        CheckConstraint(
            "saldierung_typ IN ('arbeit', 'urlaub', 'krank', 'feiertag', 'frei')",
            name="check_saldierung_typ_values"
        ),
        CheckConstraint(
            "quelle IN ('stempel', 'korrektur', 'manuell')",
            name="check_quelle_values"
        ),
        CheckConstraint(
            "brutto_sek >= 0 AND pausen_sek >= 0 AND netto_sek >= 0 AND netto_gerundet_sek >= 0",
            name="check_dauern_nicht_negativ"
        ),
        Index("ix_arbeitstag_tenant_user_tag", "tenant_id", "user_id", "tag"),
    )

    def __repr__(self) -> str:
        return (
            f"<Arbeitstag(user_id={self.user_id}, tag={self.tag}, "
            f"saldierung={self.saldierung_typ}, netto_gerundet_sek={self.netto_gerundet_sek})>"
        )
