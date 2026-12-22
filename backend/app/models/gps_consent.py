"""
TimeStamps Backend - GPS-Consent Model (DSGVO Art. 7 Abs. 1)

Persistiert die Einwilligung zur GPS-Erfassung beim Stempeln. Der bisherige
Weg validierte Consent nur im Request (ClockInRequest.validate_gps_consent)
und warf ihn danach weg — ein Nachweis der Einwilligung war unmöglich.

Jede Zeile ist der Protokoll-Satz EINER Einwilligung, ausgelöst durch einen
konkreten Stempel (zeiteintrag_id). Widerruf setzt widerrufen_am statt die
Zeile zu loeschen (Nachweisbarkeit bleibt erhalten).
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class GPSConsent(Base):
    """GPS-Consent Model - Einwilligungsprotokoll zur Standorterfassung."""

    __tablename__ = "gps_consent"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Keys — tenant-scoped wie jeder Personendatensatz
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
    # Referenz auf den Stempel, der die Einwilligung ausloeste. Nullable +
    # SET NULL: die GDPR-Loeschung darf Zeiteintraege entfernen, ohne den
    # Einwilligungsnachweis zu vernichten.
    zeiteintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True
    )

    # Consent-Inhalt
    zweck: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Zweck der Standorterfassung (Pflicht bei GPS, Art. 13 DSGVO)"
    )
    consent_given: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="Einwilligung erteilt (False = ausdruecklich verweigert)"
    )
    gegeben_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        comment="Zeitpunkt der Einwilligung (serverseitig)"
    )
    widerrufen_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Widerrufszeitpunkt (Art. 7 Abs. 3); NULL = aktiv"
    )

    # Nachweis-Metadaten (Art. 7 Abs. 1: Nachweisbarkeit)
    # Bewusst Text statt INET: der Nachweis darf bei Proxy-/Forwarded-Headern
    # nicht an einer INET-Cast-Exception scheitern.
    ip_adresse: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="IP des einwilligenden Requests"
    )
    user_agent: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Client-Header des einwilligenden Requests"
    )

    __table_args__ = (
        Index('idx_gps_consent_tenant_user', 'tenant_id', 'user_id'),
    )

    def __repr__(self) -> str:
        return (
            f"<GPSConsent(id={self.id}, user_id={self.user_id}, "
            f"consent_given={self.consent_given}, "
            f"widerrufen_am={self.widerrufen_am})>"
        )

    @property
    def is_active(self) -> bool:
        """Consent ist wirksam, bis er widerrufen wird (Art. 7 Abs. 3)."""
        return self.consent_given and self.widerrufen_am is None
