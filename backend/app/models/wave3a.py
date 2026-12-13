"""Wave 3A Models: Retro-Deltas (R7) & Auftrags-Bauakte mit 3-Schichten-Foto-Beweissicherung (§ 5.4)."""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional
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
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MonatsRetroDelta(Base):
    """Signiertes Nachberechnungs-Delta aus festgeschriebenem GoBD-Monat fuer den Folgemonat."""

    __tablename__ = "monats_retro_deltas"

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
    )
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=False,
    )
    ziel_jahr: Mapped[int] = mapped_column(Integer, nullable=False)
    ziel_monat: Mapped[int] = mapped_column(Integer, nullable=False)
    ursprung_jahr: Mapped[int] = mapped_column(Integer, nullable=False)
    ursprung_monat: Mapped[int] = mapped_column(Integer, nullable=False)
    datum: Mapped[date] = mapped_column(Date, nullable=False)
    lohnart: Mapped[str] = mapped_column(
        Text, nullable=False, default="1001", server_default=text("'1001'")
    )
    stunden_delta: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    grund: Mapped[str] = mapped_column(Text, nullable=False)
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint("ziel_monat >= 1 AND ziel_monat <= 12", name="check_retro_ziel_monat"),
        CheckConstraint("ursprung_monat >= 1 AND ursprung_monat <= 12", name="check_retro_ursprung_monat"),
        Index("ix_retro_delta_ziel", "tenant_id", "ziel_jahr", "ziel_monat"),
        Index("ix_retro_delta_user", "tenant_id", "user_id", "ursprung_jahr", "ursprung_monat"),
    )


class AuftragDokument(Base):
    """Bauakte-Foto/PDF mit unveraenderlichem Rohbild-Hash, Preview-Derivat & DSGVO-Schwaerzung."""

    __tablename__ = "auftrag_dokumente"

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
    )
    auftrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="CASCADE"),
        nullable=False,
    )
    uploaded_by: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    zeitbuchung_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag_leistungen.id", ondelete="SET NULL"),
        nullable=True,
    )
    regiebericht_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("regieberichte.id", ondelete="SET NULL"),
        nullable=True,
    )
    datei_typ: Mapped[str] = mapped_column(Text, nullable=False)
    datei_name: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)
    groesse_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    raw_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    preview_storage_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    preview_sha256: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    annotation_json: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)
    enthaelt_schwaerzung: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    sichtbarkeit: Mapped[str] = mapped_column(
        Text, nullable=False, default="intern", server_default=text("'intern'")
    )
    lesebestaetigungen_json: Mapped[List[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    aufbewahrung_typ: Mapped[str] = mapped_column(
        Text, nullable=False, default="bauakte_8y", server_default=text("'bauakte_8y'")
    )
    is_storniert: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    ordner: Mapped[str] = mapped_column(
        Text, nullable=False, default="Allgemein", server_default=text("'Allgemein'")
    )
    storniert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    storniert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint("datei_typ IN ('foto', 'pdf')", name="check_auftrag_dok_typ"),
        CheckConstraint(
            "sichtbarkeit IN ('intern', 'kundenrelevant')",
            name="check_auftrag_dok_sichtbarkeit",
        ),
        CheckConstraint(
            "char_length(btrim(ordner)) BETWEEN 1 AND 80",
            name="check_auftrag_dok_ordner_len",
        ),
        Index("ix_auftrag_dok_scope", "tenant_id", "auftrag_id", "created_at_utc"),
        Index(
            "ix_auftrag_dok_ordner",
            "tenant_id",
            "auftrag_id",
            "ordner",
            "is_storniert",
        ),
    )


class AuftragAkteEintrag(Base):
    """Chronologischer Bauakte-Stream pro Auftrag (Chat, Foto, PDF, Zeitnotiz, Regiebericht)."""

    __tablename__ = "auftrag_akte_eintraege"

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
    )
    auftrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    typ: Mapped[str] = mapped_column(Text, nullable=False)
    sichtbarkeit: Mapped[str] = mapped_column(
        Text, nullable=False, default="intern", server_default=text("'intern'")
    )
    titel: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inhalt_text: Mapped[str] = mapped_column(Text, nullable=False)
    zeitbuchung_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag_leistungen.id", ondelete="SET NULL"),
        nullable=True,
    )
    regiebericht_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("regieberichte.id", ondelete="SET NULL"),
        nullable=True,
    )
    dokument_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftrag_dokumente.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_storniert: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    storniert_am: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    storniert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=text("NOW()"),
    )

    __table_args__ = (
        CheckConstraint(
            "typ IN ('nachricht', 'foto', 'pdf_dokument', 'zeitnotiz', 'regiebericht')",
            name="check_auftrag_akte_typ",
        ),
        CheckConstraint(
            "sichtbarkeit IN ('intern', 'kundenrelevant')",
            name="check_auftrag_akte_sichtbarkeit",
        ),
        Index("ix_auftrag_akte_stream", "tenant_id", "auftrag_id", "created_at_utc"),
    )
