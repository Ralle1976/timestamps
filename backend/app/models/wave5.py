"""Wave 5 Models: Mitarbeiter-Historie, Konto-Bewegungen (+/-), Flexible Merkmale & API-Tokens."""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class MitarbeiterHistorie(Base):
    """Append-only Lebenszyklus- & Stammdaten-Historie pro Mitarbeiter."""

    __tablename__ = "mitarbeiter_historie"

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
    kategorie: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="beschaeftigung | qualifikation | abteilung | stammabteilung | rolle | erfassungsmodus",
    )
    aktion: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="eintritt | austritt | wiedereintritt | wechsel",
    )
    alter_wert: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    neuer_wert: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gueltig_ab: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actor_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint(
            "kategorie IN ('beschaeftigung', 'qualifikation', 'abteilung', 'stammabteilung', 'rolle', 'erfassungsmodus')",
            name="check_ma_historie_kategorie",
        ),
        CheckConstraint(
            "aktion IN ('eintritt', 'austritt', 'wiedereintritt', 'wechsel')",
            name="check_ma_historie_aktion",
        ),
        Index("idx_ma_historie_lookup", "tenant_id", "mitarbeiter_id", "created_at"),
    )


class KontoBewegung(Base):
    """GoBD-konformes Ledger fuer Ueberstunden- & Urlaubskonto (+/- Auszahlung & Korrektur)."""

    __tablename__ = "konto_bewegungen"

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
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    konto_typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="ueberstunden | urlaub",
    )
    vorgangsart: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="auszahlung | korrektur | uebertrag | verfall | storno",
    )
    betrag: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Signierter Konto-Wert (+ Gutschrift/Zuschlag, - Auszahlung/Abzug; != 0)",
    )
    periode_jahr: Mapped[int] = mapped_column(Integer, nullable=False)
    periode_monat: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gueltig_am: Mapped[date] = mapped_column(Date, nullable=False)
    grund: Mapped[str] = mapped_column(Text, nullable=False)
    storniert_bewegung_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("konto_bewegungen.id", ondelete="SET NULL"),
        nullable=True,
    )
    lohn_export_batch_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        nullable=True,
    )
    actor_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint("konto_typ IN ('ueberstunden', 'urlaub')", name="check_konto_bewegung_typ"),
        CheckConstraint(
            "vorgangsart IN ('auszahlung', 'korrektur', 'uebertrag', 'verfall', 'storno')",
            name="check_konto_bewegung_vorgangsart",
        ),
        CheckConstraint("betrag <> 0", name="check_konto_bewegung_nonzero"),
        Index("idx_konto_bewegungen_user_typ", "tenant_id", "user_id", "konto_typ", "periode_jahr"),
    )


class MerkmalDefinition(Base):
    """Mandantenspezifische Custom-Attribute fuer Mitarbeiter & Auftraege (String/Bool/Select)."""

    __tablename__ = "merkmal_definitionen"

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
    ziel_typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="mitarbeiter | auftrag",
    )
    schluessel: Mapped[str] = mapped_column(Text, nullable=False)
    bezeichnung: Mapped[str] = mapped_column(Text, nullable=False)
    datentyp: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="text",
        server_default=text("'text'"),
        comment="text | boolean | select",
    )
    optionen_json: Mapped[Optional[List[str]]] = mapped_column(JSONB, nullable=True)
    ist_filterrelevant: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    vorne_anzeigen: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    sichtbarkeit: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="backoffice",
        server_default=text("'backoffice'"),
        comment="team | backoffice | admin_lohn",
    )
    dsgvo_relevant: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    sortierung: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint("ziel_typ IN ('mitarbeiter', 'auftrag')", name="check_merkmal_ziel_typ"),
        CheckConstraint("datentyp IN ('text', 'boolean', 'select')", name="check_merkmal_datentyp"),
        CheckConstraint(
            "sichtbarkeit IN ('team', 'backoffice', 'admin_lohn')",
            name="check_merkmal_sichtbarkeit",
        ),
        UniqueConstraint("tenant_id", "ziel_typ", "schluessel", name="uq_merkmal_tenant_ziel_key"),
    )


class MerkmalWert(Base):
    """Gespeicherter Attributwert eines konkreten Mitarbeiters oder Auftrags."""

    __tablename__ = "merkmal_werte"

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
    definition_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("merkmal_definitionen.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    entitaet_typ: Mapped[str] = mapped_column(Text, nullable=False)
    entitaet_id: Mapped[UUID] = mapped_column(PostgreSQL_UUID(as_uuid=True), nullable=False, index=True)
    wert_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    wert_bool: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        CheckConstraint("entitaet_typ IN ('mitarbeiter', 'auftrag')", name="check_merkmal_wert_entitaet"),
        UniqueConstraint("tenant_id", "definition_id", "entitaet_id", name="uq_merkmal_wert_entity"),
        Index("idx_merkmal_werte_lookup", "tenant_id", "entitaet_typ", "entitaet_id"),
    )


class ApiToken(Base):
    """Mandantenspezifischer REST-API-Schluessel (SHA-256 gehasht) fuer externe Systeme."""

    __tablename__ = "api_tokens"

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
    name: Mapped[str] = mapped_column(Text, nullable=False)
    prefix: Mapped[str] = mapped_column(Text, nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    scope: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="read",
        server_default=text("'read'"),
        comment="read | read_write | admin",
    )
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    letzte_nutzung_am: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    gueltig_bis: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint("scope IN ('read', 'read_write', 'admin')", name="check_api_token_scope"),
        Index("idx_api_tokens_tenant_active", "tenant_id", "is_active"),
    )
