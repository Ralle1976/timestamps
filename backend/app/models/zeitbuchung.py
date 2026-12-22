"""
TimeStamps Backend - Zeitbuchung Model (MS 2, Schicht B)
Tabelle `zeiteintrag_leistungen`: die Auftrags- und Leistungsbuchung.

Zwei-Schichten-Zeitmodell: Schicht A (`zeiteintrag`) erfasst die
Anwesenheit (kommen/pause/gehen, ArbZG/Lohn) und funktioniert immer —
auch ohne Auftrag/Kolonne. Schicht B (diese Tabelle) ordnet dieselbe
Zeit einem Auftrag + Leistung zu (Nachkalkulation/Faktura). Beide
Schichten sind entkoppelt: Ein Auftragswechsel stoert die Anwesenheit
nicht, und eine Anwesenheit existiert auch ohne Buchung.

Eine Buchung gehoert immer zu einem Auftrag (NOT NULL): Zeiten ohne
Kundenauftrag laufen auf den internen Gemeinkosten-Sammelauftrag
(`auftraege.typ = 'intern'`).
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Text, DateTime, Numeric, ForeignKey,
    CheckConstraint, Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Zeitbuchung(Base):
    """
    Zeitbuchung Model - One order/activity booking (Schicht B).

    end_zeit NULL = offene Buchung (der aktuell laufende Auftrag).
    Bei Kolonnen-/Multikolonnen-Buchung legt der Server je ausgewaehltem
    Mitglied eine eigene Zeile an; die Ueberschneidungspruefung laeuft
    pro Mitarbeiter (parallele Buchungen verschiedener Mitarbeiter sind
    kein Konflikt).
    """
    __tablename__ = "zeiteintrag_leistungen"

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
    auftrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Immer gesetzt — Fallback ist der interne Sammelauftrag"
    )
    auftrag_leistung_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftrag_leistungen.id", ondelete="SET NULL"),
        nullable=True,
        comment="Leistung/Taetigkeit (optional, Leistung kann deaktiviert sein)"
    )
    zeiteintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True,
        comment="Optionaler Bezug zum Anwesenheits-Stempel (Schicht A)"
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        comment="Bei Kolonnen-Buchung die gebuchte Kolonne"
    )

    # Booking window
    start_zeit: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
        comment="Beginn der Buchung (auch vor Mitternacht endend erlaubt)"
    )
    end_zeit: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Ende der Buchung; NULL = offene Buchung"
    )

    # Optional note (legacy notiz + §5.4 two-tier note)
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    intern_notiz: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Zwei-Ebenen-Notiz (§5.4): rein interne Team-/Buero-Notiz (nie Kunden-PDF)",
    )
    kunden_leistungsbeschreibung: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Zwei-Ebenen-Notiz (§5.4): freigegebener Leistungstext fuer Kunden/Regiebericht",
    )
    ist_produktiv: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="Produktive Auftragszeit (true) vs. unproduktiv/Ruest/Wartezeit",
    )
    ist_bezahlt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="Bezahlt/fakturierbar (true) vs. unbezahlt (z. B. Pause/Rueckfahrt)",
    )
    unproduktiv_grund: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Optionaler Grund bei unproduktiver Zeit",
    )

    # GPS Waypoints (Schicht B Start / Umstempeln / Ende)
    start_gps_lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 8), nullable=True)
    start_gps_lng: Mapped[Optional[Decimal]] = mapped_column(Numeric(11, 8), nullable=True)
    start_gps_accuracy_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    start_gps_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_gps_source_hint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_gps_platform: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_gps_zone_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_distance_to_target_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    start_matched_standort_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftrag_standort.id", ondelete="SET NULL"),
        nullable=True,
    )
    end_gps_lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 8), nullable=True)
    end_gps_lng: Mapped[Optional[Decimal]] = mapped_column(Numeric(11, 8), nullable=True)
    end_gps_accuracy_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    end_gps_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    end_gps_source_hint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    end_gps_platform: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    end_gps_zone_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    end_distance_to_target_m: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    end_matched_standort_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftrag_standort.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Storno statt physischer Loeschung (GoBD, wie zeiteintrag)
    is_storniert: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="Storniert statt geloescht (GoBD) - Zeile bleibt erhalten"
    )
    storniert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Zeitpunkt des Stornos (serverseitig)"
    )
    storniert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Mitarbeiter, der storniert hat (DSGVO: anonymisierbar)"
    )
    storno_grund: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Pflichtbegruendung (min. 5 Zeichen) fuer den Storno"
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

    # Relationships
    auftrag: Mapped["Auftrag"] = relationship(
        "Auftrag",
        foreign_keys=[auftrag_id],
        back_populates="zeitbuchungen"
    )
    leistung: Mapped[Optional["AuftragLeistung"]] = relationship(
        "AuftragLeistung"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "end_zeit IS NULL OR end_zeit >= start_zeit",
            name="check_zeitbuchung_zeitraum"
        ),
        CheckConstraint(
            "start_gps_accuracy_m IS NULL OR start_gps_accuracy_m >= 0",
            name="check_zb_start_gps_accuracy",
        ),
        CheckConstraint(
            "start_gps_status IS NULL OR start_gps_status IN ('captured_high_accuracy', 'captured_coarse_or_fused', 'permission_denied', 'signal_unavailable', 'timeout', 'not_supported', 'skipped_by_user', 'disabled_by_policy')",
            name="check_zb_start_gps_status",
        ),
        CheckConstraint(
            "start_gps_source_hint IS NULL OR start_gps_source_hint IN ('gnss_candidate', 'fused_or_network_possible', 'unavailable')",
            name="check_zb_start_gps_source_hint",
        ),
        CheckConstraint(
            "start_gps_platform IS NULL OR start_gps_platform IN ('android', 'ios', 'desktop')",
            name="check_zb_start_gps_platform",
        ),
        CheckConstraint(
            "start_gps_zone_status IS NULL OR start_gps_zone_status IN ('green', 'yellow', 'red', 'uncertain_accuracy', 'unknown')",
            name="check_zb_start_gps_zone_status",
        ),
        CheckConstraint(
            "end_gps_accuracy_m IS NULL OR end_gps_accuracy_m >= 0",
            name="check_zb_end_gps_accuracy",
        ),
        CheckConstraint(
            "end_gps_status IS NULL OR end_gps_status IN ('captured_high_accuracy', 'captured_coarse_or_fused', 'permission_denied', 'signal_unavailable', 'timeout', 'not_supported', 'skipped_by_user', 'disabled_by_policy')",
            name="check_zb_end_gps_status",
        ),
        CheckConstraint(
            "end_gps_source_hint IS NULL OR end_gps_source_hint IN ('gnss_candidate', 'fused_or_network_possible', 'unavailable')",
            name="check_zb_end_gps_source_hint",
        ),
        CheckConstraint(
            "end_gps_platform IS NULL OR end_gps_platform IN ('android', 'ios', 'desktop')",
            name="check_zb_end_gps_platform",
        ),
        CheckConstraint(
            "end_gps_zone_status IS NULL OR end_gps_zone_status IN ('green', 'yellow', 'red', 'uncertain_accuracy', 'unknown')",
            name="check_zb_end_gps_zone_status",
        ),
        Index(
            'idx_zeitbuchung_user_start',
            'tenant_id', 'user_id', 'start_zeit',
        ),
        Index(
            'idx_zeitbuchung_auftrag',
            'tenant_id', 'auftrag_id',
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Zeitbuchung(id={self.id}, user_id={self.user_id}, "
            f"auftrag_id={self.auftrag_id}, start={self.start_zeit}, "
            f"end={self.end_zeit})>"
        )

    @property
    def is_offen(self) -> bool:
        """Offene Buchung = der aktuell laufende Auftrag."""
        return self.end_zeit is None and not self.is_storniert

    @property
    def dauer_minuten(self) -> Optional[int]:
        """Dauer in ganzen Minuten; None bei offener Buchung."""
        if self.end_zeit is None:
            return None
        sekunden = (self.end_zeit - self.start_zeit).total_seconds()
        return int(round(sekunden / 60))
