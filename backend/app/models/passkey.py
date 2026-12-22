"""TimeStamps Backend - WebAuthn / Passkey Model (Smartphone Biometrie & 2FA-Alternative).

Speichert ausschliesslich oeffentliche kryptografische Schluessel (kein Bild,
keine Biometriedaten im Sinne von Art. 9 DSGVO). Face ID / Fingerabdruck /
Windows Hello bleiben auf dem Geraet des Nutzers.
"""
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class UserPasskey(Base):
    """Registrierter WebAuthn-Passkey (Smartphone / Geraete-Biometrie)."""

    __tablename__ = "user_passkeys"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mitarbeiter_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    credential_id: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Base64url-kodierte WebAuthn Credential-ID",
    )
    public_key_pem: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Oeffentlicher COSE-Schluessel als SPKI-PEM (keine Biometrie)",
    )
    alg: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=-7,
        server_default="-7",
        comment="COSE-Algorithmus (-7=ES256, -257=RS256, -8=EdDSA)",
    )
    sign_count: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default="0",
        comment="Monotoner Signatur-Zaehler gegen Klonen",
    )
    transports: Mapped[Optional[List[str]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="WebAuthn Transports wie ['internal', 'hybrid']",
    )
    geraete_name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Smartphone / Gerät",
        server_default="'Smartphone / Gerät'",
    )
    letzte_nutzung: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        UniqueConstraint("credential_id", name="unique_user_passkeys_credential_id"),
        CheckConstraint("sign_count >= 0", name="check_user_passkeys_sign_count"),
        Index("ix_user_passkeys_tenant_mitarbeiter", "tenant_id", "mitarbeiter_id"),
    )

    def __repr__(self) -> str:
        return f"<UserPasskey(id={self.id}, mitarbeiter={self.mitarbeiter_id}, geraet={self.geraete_name!r})>"
