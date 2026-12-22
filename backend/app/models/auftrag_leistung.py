"""
TimeStamps Backend - AuftragLeistung Model (Unified MS 2 + MS 6)

Vereint auf derselben Tabelle `auftrag_leistungen`:
- MS 6 GAEB-Leistungsverzeichnisse (DA81 LV / DA83 Angebot / DA86 AB)
- MS 2 Taetigkeits-/Leistungs-Katalog je Auftrag fuer Schicht-B-Buchungen
  (`zeiteintrag_leistungen`) und Nachkalkulation/Faktura.

Namens-Hygiene: alle Spalten ASCII.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

# art: Art der LV-Zeile (GAEB-Semantik vereinfacht auf 6 Werte)
LEISTUNG_ARTEN = ("position", "titel", "pauschal", "stundenlohn", "wahl", "hinweis")

# quelle: Woher kommt die Zeile (GAEB-Quellformat oder manuell)
LEISTUNG_QUELLEN = ("manuell", "gaeb_da_xml", "gaeb_90")


class AuftragLeistung(Base):
    """Leistungs-/LV-Position je Auftrag (MS 2 Katalog + MS 6 GAEB-LV)."""

    __tablename__ = "auftrag_leistungen"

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

    # MS 6 GAEB-LV Felder
    pos_nummer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    art: Mapped[str] = mapped_column(
        Text, default="position", server_default="'position'", nullable=False
    )
    kurztext: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    langtext: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    menge: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 3), nullable=True)
    einheit: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, default="h", server_default="'h'"
    )
    einzelpreis: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    gesamtpreis_netto: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2), nullable=True
    )
    quelle: Mapped[str] = mapped_column(
        Text, default="manuell", server_default="'manuell'", nullable=False
    )
    gaeb_phase: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="GAEB-Austauschphase: 81 (LV), 83 (Angebot), 86 (AB)"
    )
    import_lauf_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        nullable=True,
        comment="Gruppiert alle Zeilen eines Import-Laufs (Nachvollziehbarkeit)",
    )

    # MS 2 Taetigkeits-/Leistungs-Katalog Felder
    name: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Leistungsbezeichnung, z.B. 'Mauerwerk' oder 'Elektroinstallation'",
    )
    code: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Kuerzel/Firmen-Nr. der Leistung (optional)",
    )
    beschreibung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    stundensatz: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Verrechnungssatz pro Stunde (optional)",
    )
    ist_produktiv: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="True = produktive Wertschoepfung, False = Ruest-/Wartezeit/Pause",
    )
    ist_bezahlt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="True = verguetet/abrechenbar, False = unbezahlt (z. B. Pause/Rueckfahrt)",
    )
    ist_standard: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="Standard-Leistung des Auftrags (Vorauswahl im Stempel-UI)",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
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

    auftrag: Mapped["Auftrag"] = relationship(
        "Auftrag",
        back_populates="leistungen",
    )

    __table_args__ = (
        CheckConstraint(
            f"art IN ({', '.join(repr(a) for a in LEISTUNG_ARTEN)})",
            name="check_leistung_art",
        ),
        CheckConstraint(
            f"quelle IN ({', '.join(repr(q) for q in LEISTUNG_QUELLEN)})",
            name="check_leistung_quelle",
        ),
        Index(
            "uq_leistung_pos_je_auftrag",
            "tenant_id",
            "auftrag_id",
            "pos_nummer",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<AuftragLeistung(id={self.id}, name={self.name}, "
            f"pos={self.pos_nummer}, auftrag={self.auftrag_id})>"
        )


# Kompatibilitaets-Alias fuer MS 2 Module/Tests
AuftragsLeistung = AuftragLeistung
