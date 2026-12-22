"""TimeStamps Backend - Kunden-Regiebericht (MS 14).

Mobiler digitaler Kunden-Regiebericht (Regie-Arbeiten) mit Touch-/Maus-
Signatur (PNG), Unterzeichner, Zeitstempel und dem gebrandeten Kunden-PDF
als Beweis (bytea + SHA-256-Hash). Nach dem Signieren
(``status = 'signiert'``) sind Signatur, Positionen und Name
unveraenderlich - Aenderungen laufen ueber Storno + Neuanlage.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

REGIEBERICHT_STATUS = ("offen", "signiert", "storniert")


class Regiebericht(Base):
    """Vom Kunden digital signierter Regie-Arbeits-Bericht."""

    __tablename__ = "regieberichte"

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
    auftrag_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    zeitbuchung_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag_leistungen.id", ondelete="SET NULL"),
        nullable=True,
        comment="Optionaler Bezug zur Auftragsbuchung (Schicht B)",
    )
    erstellt_von_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Wer den Bericht angelegt hat (DSGVO: anonymisierbar)",
    )

    # Fortlaufende Nummer je Tenant, z.B. "RG-2026-007"
    bericht_nummer: Mapped[str] = mapped_column(Text, nullable=False)
    titel: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Positionen-Snapshot: [{beschreibung, menge, einheit, einzelpreis?}]
    positionen: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Regie-Positionen als Dokument-Snapshot (nach Signatur fix)",
    )
    material_notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    kunden_notiz: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Freigegebene kundenrelevante Leistungs-/Materialnotiz fuer Kunden-PDF",
    )

    ist_produktiv: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="Produktive Leistung (true) vs. unproduktiv/Regie-Wartezeit",
    )
    uebernachtung: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="Uebernachtung beim Einsatz",
    )
    kilometer: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 1),
        nullable=True,
        comment="Gefahrene Kilometer (>= 0)",
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="offen",
        server_default="'offen'",
        comment="offen | signiert | storniert",
    )

    # Signatur (PNG data-URL), Unterzeichner, Zeitpunkt + Hash als Nachweis
    unterschrift_png: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Signatur als PNG data-URL (data:image/png;base64,...)",
    )
    unterzeichner_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    unterschrift_zeitpunkt: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Serverseitiger Signaturzeitpunkt",
    )
    unterschrift_hash: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="SHA-256 ueber PNG-Bytes + Name + Zeitpunkt (Audit-Nachweis)",
    )

    # Gebrandetes Kunden-PDF (letzte generierte Version als Beweis)
    pdf_bytes: Mapped[Optional[bytes]] = mapped_column(
        LargeBinary,
        nullable=True,
        comment="Letztes generiertes Kunden-PDF (GoBD-Nachweis)",
    )
    pdf_hash: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="SHA-256 des PDF-Bytes"
    )
    pdf_erzeugt_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Storno statt Loeschung (GoBD), Grund ist Pflicht (min. 5 Zeichen)
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    storniert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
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

    auftrag: Mapped["Auftrag"] = relationship("Auftrag")

    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in REGIEBERICHT_STATUS)})",
            name="check_regiebericht_status",
        ),
        CheckConstraint(
            "kilometer IS NULL OR kilometer >= 0",
            name="check_regiebericht_kilometer",
        ),
        UniqueConstraint("tenant_id", "bericht_nummer", name="uq_regiebericht_nummer"),
        Index("idx_regiebericht_tenant_auftrag", "tenant_id", "auftrag_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<Regiebericht(id={self.id}, nummer={self.bericht_nummer}, "
            f"status={self.status})>"
        )
