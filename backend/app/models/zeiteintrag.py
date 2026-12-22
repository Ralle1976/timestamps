"""
TimeStamps Backend - Zeiteintrag (Time Entry) Model
Clock in/out and time tracking functionality
"""
from datetime import datetime, timezone
from typing import Optional
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean, Text, DateTime, Integer, Numeric, ForeignKey,
    CheckConstraint, Index, text
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Zeiteintrag(Base):
    """
    Zeiteintrag Model - Represents a time entry (clock in/out).

    Tracks employee work time with support for breaks, GPS, and rounding.
    """
    __tablename__ = "zeiteintrag"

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
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True
    )

    # Entry Type
    typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="kommen, gehen, pause_start, pause_ende, dienstgang"
    )

    # Timestamps
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        index=True
    )
    timestamp_gerundet: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Rounded timestamp according to tenant settings"
    )

    # Additional Information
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

    # GPS Location (Optional)
    gps_lat: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 8),
        nullable=True,
        comment="GPS Latitude"
    )
    gps_lng: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(11, 8),
        nullable=True,
        comment="GPS Longitude"
    )
    gps_accuracy_m: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="W3C geolocation accuracy in meters",
    )
    gps_status: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="captured_high_accuracy | captured_coarse_or_fused | permission_denied | signal_unavailable | timeout | not_supported | skipped_by_user | disabled_by_policy",
    )
    gps_source_hint: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="gnss_candidate | fused_or_network_possible | unavailable",
    )
    gps_platform: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="android | ios | desktop",
    )
    gps_zone_status: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="green | yellow | red | uncertain_accuracy | unknown",
    )
    distance_to_target_m: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Distance in meters to closest active order site pin",
    )
    matched_standort_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftrag_standort.id", ondelete="SET NULL"),
        nullable=True,
        comment="Closest active auftrag_standort matched at punch time",
    )

    # Device & Manual Entry
    device_info: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Browser/App information"
    )
    is_manual: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Manually added entry (not clocked)"
    )

    # Minimum wage compliance check (required by FKS/Zoll export, MiLoG)
    mindestlohn_geprueft: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="MiLoG minimum wage compliance checked"
    )

    # Work day details (Zeitwirtschaft - required by GoBD/SV/Lohnsteuer/Zoll exports)
    arbeitsbeginn: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Start of work on the entry day"
    )
    arbeitsende: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="End of work on the entry day"
    )
    reisezeit: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Travel time in hours (Lohnsteuer export)"
    )
    bereitschaftszeit: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="On-call time in hours (Lohnsteuer export)"
    )
    pause_dauer: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Break duration in hours (JArbSchG §11 pause check)"
    )
    homeoffice: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Work day performed in home office"
    )
    dienstwagen_nutzung: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="Company car used on the entry day"
    )

    # Storno statt physischer Loeschung (GoBD: kein Datensatz vernichten,
    # kaufmaennische Korrektur bleibt auditierbar). DELETE /entries/{id}
    # setzt Flags + AuditLog; die Zeile bleibt bestehen.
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

    # GoBD-Provenienz (MS3): woher der Eintrag stammt und wer ihn erzeugt hat.
    # Der Stempel selbst bleibt unveraenderlich; Korrekturen erzeugen einen
    # NEUEN Eintrag (korrektur_von_id) und stornieren den alten. Klone tragen
    # die Quelle (geklont_von_zeiteintrag_id) und den Ausloeser
    # (erstellt_von_user_id) — ohne diese Felder waere im Export nicht
    # erkennbar, dass eine Zeile nicht am Terminal entstanden ist.
    herkunft: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="stempel",
        server_default=text("'stempel'"),
        comment="stempel, manuell, geklont, korrektur"
    )
    geklont_von_zeiteintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True,
        comment="Quell-Eintrag beim Klonen (GoBD-Nachvollziehbarkeit)"
    )
    erstellt_von_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Wer den Eintrag erzeugt hat (Klon/Korrektur), nicht der Gestempelte"
    )
    korrektur_von_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True,
        comment="Stornierter Original-Eintrag, den dieser Eintrag ersetzt"
    )
    herkunft_grund: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Pflichtbegruendung des freigegebenen Korrekturantrags"
    )

    # §12.3 / §12.4 Raw timing & drift capture
    occurred_at_utc: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Client/device event time in UTC",
    )
    server_received_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        comment="Authoritative server receipt timestamp (UTC)",
    )
    event_timezone: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Europe/Berlin",
        server_default=text("'Europe/Berlin'"),
        comment="IANA timezone reported at punch time",
    )
    client_clock_drift_sec: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Signed drift in seconds between device and server clock",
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
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="zeiteintraege"
    )
    mitarbeiter: Mapped["Mitarbeiter"] = relationship(
        "Mitarbeiter",
        foreign_keys=[user_id],
        back_populates="zeiteintraege"
    )
    auftrag: Mapped[Optional["Auftrag"]] = relationship(
        "Auftrag",
        back_populates="zeiteintraege"
    )
    kolonne: Mapped[Optional["Kolonne"]] = relationship(
        "Kolonne",
        back_populates="zeiteintraege"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "typ IN ('kommen', 'gehen', 'pause_start', 'pause_ende', 'dienstgang')",
            name="check_typ_values"
        ),
        CheckConstraint(
            "herkunft IN ('stempel', 'manuell', 'geklont', 'korrektur')",
            name="check_herkunft_values"
        ),
        CheckConstraint(
            "gps_accuracy_m IS NULL OR gps_accuracy_m >= 0",
            name="check_zeiteintrag_gps_accuracy",
        ),
        CheckConstraint(
            "gps_status IS NULL OR gps_status IN ('captured_high_accuracy', 'captured_coarse_or_fused', 'permission_denied', 'signal_unavailable', 'timeout', 'not_supported', 'skipped_by_user', 'disabled_by_policy')",
            name="check_zeiteintrag_gps_status",
        ),
        CheckConstraint(
            "gps_source_hint IS NULL OR gps_source_hint IN ('gnss_candidate', 'fused_or_network_possible', 'unavailable')",
            name="check_zeiteintrag_gps_source_hint",
        ),
        CheckConstraint(
            "gps_platform IS NULL OR gps_platform IN ('android', 'ios', 'desktop')",
            name="check_zeiteintrag_gps_platform",
        ),
        CheckConstraint(
            "gps_zone_status IS NULL OR gps_zone_status IN ('green', 'yellow', 'red', 'uncertain_accuracy', 'unknown')",
            name="check_zeiteintrag_gps_zone_status",
        ),
        Index('idx_zeiteintrag_user_tenant', 'user_id', 'tenant_id'),
        Index('idx_zeiteintrag_timestamp', 'timestamp', postgresql_ops={'timestamp': 'DESC'}),
        Index('idx_zeiteintrag_auftrag', 'auftrag_id'),
        Index('idx_zeiteintrag_korrektur_von', 'korrektur_von_id'),
        Index('idx_zeiteintrag_matched_standort', 'matched_standort_id'),
    )

    def __repr__(self) -> str:
        return f"<Zeiteintrag(id={self.id}, typ={self.typ}, user_id={self.user_id}, timestamp={self.timestamp})>"

    @property
    def effective_timestamp(self) -> datetime:
        """Get the effective timestamp (rounded if available, otherwise original)"""
        return self.timestamp_gerundet if self.timestamp_gerundet else self.timestamp

    @property
    def has_gps(self) -> bool:
        """Check if GPS coordinates are available"""
        return self.gps_lat is not None and self.gps_lng is not None
