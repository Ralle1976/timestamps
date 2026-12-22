"""
TimeStamps Backend - Temporale Saetze (MS 4)

Versionierte Saetze mit gueltig_von/gueltig_bis (gueltig_bis = letzter
gueltiger Tag, inklusive; NULL = unbefristet):
  - MitarbeiterStundensatz  Lohn-/Kostensatz je Mitarbeiter
  - Verrechnungssatz        Leistungs-Verrechnungssatz (Firmenleistung),
                            optional auf einen Auftrag eingrenzt
  - Zuschlagssatz           Zuschlaege: ueberstunden/nacht/sonntag/
                            feiertag/zulage, als Prozent oder Fixbetrag

Ueberlappungen verhindert der DB-Trigger
zeitfenster_ueberschneidung_verhindern (23P01), erstellt in Migration
b9a4f2c8d1e7. Rueckwirkende Aenderungen (gueltig_von < heute) laufen ueber
das Vier-Augen-Prinzip (vier_augen_service).
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Date, DateTime, Numeric, Text, ForeignKey,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

ZUSCHLAG_TYPEN = ("ueberstunden", "nacht", "sonntag", "feiertag", "zulage")


def _zeitraum_constraints(praefix: str) -> tuple:
    """CHECKs, die jede Satztabelle teilt: Zeitraum-Ordnung, Grund, Urheber."""
    return (
        CheckConstraint(
            "gueltig_bis IS NULL OR gueltig_bis >= gueltig_von",
            name=f"check_{praefix}_zeitraum"
        ),
        CheckConstraint(
            "char_length(btrim(grund)) > 0",
            name=f"check_{praefix}_grund"
        ),
    )


class MitarbeiterStundensatz(Base):
    """Lohn-/Kostensatz eines Mitarbeiters, gueltig fuer einen Zeitraum."""
    __tablename__ = "mitarbeiter_stundensaetze"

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
    lohnsatz_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Lohnsatz je Stunde (MiLoG-Basis); NULL = nur Kostensatz"
    )
    kostensatz_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Kostensatz je Stunde (Nachkalkulation); NULL = nur Lohnsatz"
    )
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    grund: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    __table_args__ = _zeitraum_constraints("mitarbeiter_stundensatz") + (
        CheckConstraint(
            "lohnsatz_eur IS NOT NULL OR kostensatz_eur IS NOT NULL",
            name="check_mitarbeiter_stundensatz_wert"
        ),
    )

    def __repr__(self) -> str:
        return f"<MitarbeiterStundensatz(mitarbeiter={self.mitarbeiter_id}, ab={self.gueltig_von})>"


class Verrechnungssatz(Base):
    """Leistungs-Verrechnungssatz; optional nur fuer einen Auftrag."""
    __tablename__ = "verrechnungssaetze"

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
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="NULL = Satz gilt mandantenweit fuer die Leistung"
    )
    leistung: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Firmenleistung, z.B. 'Maurerarbeiten'"
    )
    satz_eur: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Verrechnungssatz je Stunde"
    )
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    grund: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    __table_args__ = _zeitraum_constraints("verrechnungssatz")

    def __repr__(self) -> str:
        return f"<Verrechnungssatz(leistung={self.leistung}, ab={self.gueltig_von})>"


class Zuschlagssatz(Base):
    """Zuschlagssatz (Prozent oder Fixbetrag), optional je Qualifikation.

    typ-Werte sind ASCII (Umlaut-Spalten/-werte verursachten in Produktion
    500er): ueberstunden, nacht, sonntag, feiertag, zulage.
    """
    __tablename__ = "zuschlagssaetze"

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
    typ: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    qualifikation_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("qualifikationen.id", ondelete="SET NULL"),
        nullable=True,
        comment="NULL = Zuschlag gilt mandantenweit"
    )
    prozent: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Zuschlag in Prozent des Lohn-/Kostensatzes"
    )
    fix_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Fixer Zuschlag je Stunde"
    )
    gueltig_von: Mapped[date] = mapped_column(Date, nullable=False)
    gueltig_bis: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    erstellt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    grund: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    __table_args__ = _zeitraum_constraints("zuschlagssatz") + (
        CheckConstraint(
            "typ IN ('ueberstunden', 'nacht', 'sonntag', 'feiertag', 'zulage')",
            name="check_zuschlagssatz_typ"
        ),
        CheckConstraint(
            "(prozent IS NOT NULL AND fix_eur IS NULL) "
            "OR (prozent IS NULL AND fix_eur IS NOT NULL)",
            name="check_zuschlagssatz_wert"
        ),
    )

    def __repr__(self) -> str:
        return f"<Zuschlagssatz(typ={self.typ}, ab={self.gueltig_von})>"
