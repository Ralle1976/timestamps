"""
TimeStamps Backend - Kiosk-Zugang und Anmelde-Sperre (MS 13)

KioskZugang: Zugangsdaten eines Mitarbeiters fuer das stationaere
Kiosk-/Wandterminal.

- PIN (4 Stellen): nie im Klartext, nie als schneller Hash. Gespeichert wird
  ein HMAC-SHA-256 unter einem vom JWT-Secret abgeleiteten Schluessel
  (app/services/kiosk_pin.py) - ein Datenbank-Leak allein erlaubt damit kein
  Offline-Durchprobieren der 10.000 Kombinationen.
- Badge: ein zufaelliger Token mit ~192 Bit, von dem nur der SHA-256
  gespeichert wird. Der Klartext wird genau einmal bei der Ausstellung
  ausgegeben.
- is_gesperrt: von einem Admin gesetzt (z. B. nach Austritt). Ein gesperrter
  Zugang bleibt erhalten, damit PIN/Badge nicht neu ausgegeben werden muessen.

KioskLoginSperre: Die PIN allein nennt keinen Mitarbeiter, ein falscher PIN
laesst sich also keinem Zugang zuordnen. Deshalb zaehlt die Sperre je
Mandant: ab 5 Fehlversuchen in Folge ruht die Anmeldung fuer 60 Sekunden.
Die Sperre steht in der Datenbank, damit sie ueber mehrere Worker gilt.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class KioskZugang(Base):
    __tablename__ = "kiosk_zugang"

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
    mitarbeiter_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    pin_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    pin_gesetzt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    badge_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    badge_ausgestellt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    is_gesperrt: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False
    )
    letzte_anmeldung: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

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

    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "mitarbeiter_id",
            name="uq_kiosk_zugang_mitarbeiter"
        ),
        # Partial: several accesses without a badge share NULL.
        Index(
            "uq_kiosk_zugang_badge_hash",
            "badge_hash",
            unique=True,
            postgresql_where=text("badge_hash IS NOT NULL"),
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<KioskZugang(mitarbeiter_id={self.mitarbeiter_id}, "
            f"pin={'gesetzt' if self.pin_hash else '-'}"
            f", badge={'gesetzt' if self.badge_hash else '-'}"
            f", gesperrt={self.is_gesperrt})>"
        )


class KioskLoginSperre(Base):
    __tablename__ = "kiosk_login_sperre"

    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        primary_key=True
    )

    fehlversuche: Mapped[int] = mapped_column(
        SmallInteger,
        default=0,
        server_default="0",
        nullable=False
    )
    gesperrt_bis: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        CheckConstraint(
            "fehlversuche >= 0",
            name="check_kiosk_login_sperre_fehlversuche"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<KioskLoginSperre(tenant_id={self.tenant_id}, "
            f"fehlversuche={self.fehlversuche}, bis={self.gesperrt_bis})>"
        )
