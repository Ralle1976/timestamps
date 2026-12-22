"""TimeStamps Backend - Multi-Faktor-Authentifizierung (MS 7)

Pflicht-2FA per TOTP (RFC 6238):
  - user_mfa_totp           genau eine Zeile je Konto; das Secret liegt als
                            Fernet-Token verschluesselt (SETTINGS_ENCRYPTION_KEY,
                            analog tenant_settings.smtp_password_enc). Es
                            verlaesst die Datenbank nie im Klartext.
  - user_mfa_recovery_codes Einmal-Codes ausschliesslich als SHA-256-Hash;
                            verbraucht_am markiert den Einsatz.

last_used_step (HOTP-Zaehler der letzten akzeptierten Verifikation)
verhindert das Wiedereinspielen desselben Codes im naechsten Zeitfenster.
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, BigInteger, DateTime, Text, ForeignKey,
    CheckConstraint, UniqueConstraint, Index,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class UserMfaTotp(Base):
    """TOTP-Registrierung eines Kontos (genau eine Zeile je Mitarbeiter)."""
    __tablename__ = "user_mfa_totp"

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
        nullable=False
    )
    totp_secret_enc: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Fernet-Token (SETTINGS_ENCRYPTION_KEY); nie im Klartext"
    )
    # TRUE erst nach bestätigtem Code - vorher ist das Setup unvollständig.
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_step: Mapped[Optional[int]] = mapped_column(
        BigInteger, nullable=True,
        comment="HOTP-Zaehler des letzten akzeptierten Codes (Replay-Schutz)"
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
        UniqueConstraint("mitarbeiter_id", name="unique_user_mfa_totp_mitarbeiter"),
        CheckConstraint(
            "last_used_step IS NULL OR last_used_step >= 0",
            name="check_user_mfa_totp_step",
        ),
    )

    def __repr__(self) -> str:
        return f"<UserMfaTotp(mitarbeiter={self.mitarbeiter_id}, enabled={self.enabled})>"


class UserMfaRecoveryCode(Base):
    """Einmal-Wiederherstellungscode (nur SHA-256-Hash in der DB)."""
    __tablename__ = "user_mfa_recovery_codes"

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
    code_hash: Mapped[str] = mapped_column(Text, nullable=False)
    verbraucht_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    __table_args__ = (
        Index(
            "ix_user_mfa_recovery_mitarbeiter",
            "mitarbeiter_id",
        ),
    )

    def __repr__(self) -> str:
        return f"<UserMfaRecoveryCode(mitarbeiter={self.mitarbeiter_id}, verbraucht={self.verbraucht_am is not None})>"
