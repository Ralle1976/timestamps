"""
TimeStamps Backend - Export-Ledger (Festschreibung & Delta)

`export_batches` ist ein abgeschlossener Lohn-Exportlauf, `export_batch_items`
sind die darin festgeschriebenen Lohnarten-Werte. Das Ledger ist append-only:
eine spaetere Korrektur erzeugt eine NEUE Zeile (Differenz), sie ueberschreibt
niemals die alte. Genau daran haengt der Schutz vor Doppelausgabe - die Summe
aller exportierten Zeilen eines Schluessels ist der beim Empfaenger
angekommene Stand.

`exported_in_batch_id` ist die Festschreibung: nur Zeilen mit gesetztem Wert
gelten als beim Empfaenger angekommen. Ein Dry-Run schreibt keine Zeilen.

`lohnart_mappings` ist die mandantenfaehige Zuordnung interne Lohnart ->
Ziel-Lohnart (DATEV/LODAS-Nummer) inkl. Kostenstelle.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String,
    Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class ExportBatch(Base):
    """Ein Exportlauf (Erstlauf, Delta oder Nachberechnung) je Mandant."""

    __tablename__ = "export_batches"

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
    batch_nummer: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="Laufende Nummer je Mandant (1, 2, ...)"
    )
    profil_code: Mapped[str] = mapped_column(
        String(40), nullable=False, comment="Exportprofil, z.B. DATEV_LODAS"
    )
    format_code: Mapped[str] = mapped_column(
        String(40), nullable=False, comment="Generator, z.B. DATEV_LODAS_ASCII"
    )
    zeitraum_von: Mapped[date] = mapped_column(Date, nullable=False)
    zeitraum_bis: Mapped[date] = mapped_column(Date, nullable=False)
    lauf_typ: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ERSTLAUF",
        comment="ERSTLAUF, DELTA oder NACHBERECHNUNG",
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="FESTGESCHRIEBEN",
        comment="FESTGESCHRIEBEN oder STORNIERT",
    )
    positionen_anzahl: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summe_wert: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, default=Decimal("0.00")
    )
    datei_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    datei_pfad: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="Ablage der ausgelieferten Datei (GoBD)"
    )
    pruefsumme_sha256: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True,
        comment="SHA256 der ausgelieferten Datei (Reproduzierbarkeit)",
    )
    basis_batch_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("export_batches.id", ondelete="SET NULL"),
        nullable=True,
        comment="Vorgaengerlauf, gegen den das Delta gerechnet wurde",
    )
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )
    erstellt_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )
    notiz: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "batch_nummer", name="unique_tenant_batch_nummer"),
        Index("idx_export_batches_tenant_zeitraum", "tenant_id", "zeitraum_von", "zeitraum_bis"),
        Index("idx_export_batches_tenant_status", "tenant_id", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<ExportBatch(id={self.id}, nummer={self.batch_nummer}, "
            f"profil={self.profil_code}, status={self.status})>"
        )


class ExportBatchItem(Base):
    """Eine festgeschriebene Lohnarten-Zeile eines Exportlaufs."""

    __tablename__ = "export_batch_items"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    batch_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("export_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mitarbeiter_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    personalnummer: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="Schnappschuss (bleibt nach Loeschung)"
    )
    mitarbeiter_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lohnart: Mapped[str] = mapped_column(String(50), nullable=False)
    bezeichnung: Mapped[str] = mapped_column(String(120), nullable=False)
    kostenstelle: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    einheit: Mapped[str] = mapped_column(String(10), nullable=False, default="STD")
    zeitraum_von: Mapped[date] = mapped_column(Date, nullable=False)
    zeitraum_bis: Mapped[date] = mapped_column(Date, nullable=False)
    wert: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False,
        comment="Exportierter Delta-Wert (bei NEU der Vollwert)",
    )
    voll_wert: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False,
        comment="Vollstand zum Zeitpunkt des Laufs (Basis der naechsten Differenz)",
    )
    korrektur_typ: Mapped[str] = mapped_column(
        String(20), nullable=False,
        comment="NEU, KORREKTUR oder STORNO",
    )
    vorgaenger_item_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("export_batch_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    quell_hash: Mapped[str] = mapped_column(
        String(64), nullable=False,
        comment="SHA256 ueber Schluessel + Vollwert (Idempotenz-Nachweis)",
    )
    exported_in_batch_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("export_batches.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="Festschreibung: gesetzt = beim Empfaenger angekommen",
    )
    erstellt_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    batch: Mapped["ExportBatch"] = relationship(
        "ExportBatch", foreign_keys=[batch_id]
    )

    __table_args__ = (
        Index(
            "idx_export_batch_items_schluessel",
            "tenant_id", "mitarbeiter_id", "lohnart", "zeitraum_von", "zeitraum_bis",
        ),
        Index("idx_export_batch_items_festschreibung", "exported_in_batch_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<ExportBatchItem(id={self.id}, lohnart={self.lohnart}, "
            f"wert={self.wert}, typ={self.korrektur_typ})>"
        )


class LohnartMapping(Base):
    """Mandantenfaehige Zuordnung interne Lohnart -> Ziel-Lohnart + Kostenstelle.

    Ohne Mandantenzeile gilt das Standardprofil (datev_standard_mapping()).
    Gueltigkeitsfenster erlauben Tarif-/Profilwechsel ohne Geschichtsklitterung.
    """

    __tablename__ = "lohnart_mappings"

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
    quelle: Mapped[str] = mapped_column(
        String(30), nullable=False,
        comment="normalstunden, ueberstunden, nachtstunden, sonntagsstunden, "
                "feiertagsstunden, urlaub, krank",
    )
    ziel_schluessel: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="Ziel-Lohnart, z.B. '1000'"
    )
    ziel_bezeichnung: Mapped[str] = mapped_column(String(120), nullable=False)
    kostenstelle: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    gueltig_ab: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    aktiv: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    erstellt_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    __table_args__ = (
        Index("idx_lohnart_mappings_tenant_quelle", "tenant_id", "quelle"),
    )

    def __repr__(self) -> str:
        return (
            f"<LohnartMapping(quelle={self.quelle}, ziel={self.ziel_schluessel}, "
            f"kostenstelle={self.kostenstelle})>"
        )
