"""TimeStamps Backend - Aussendienst-Buchung (MS 14).

Optionales Modul "Aussendienst Pro" (Tenant-Feature-Flag
``tenant_settings.aussendienst_pro_aktiv``): Fahrtzeit (bezahlt/unbezahlt),
Kilometer, Verpflegungsmehraufwand (VMA, R 9.11 LStR) und Ausloese 1:1 zur
Auftragsbuchung (Schicht B, ``zeiteintrag_leistungen``). Die Kern-Schicht-B-
Tabelle bleibt unveraendert - das Modul haengt als eigene Tabelle daneben.
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

# VMA-Arten: 'kein' (< 8 h), '8h' (>= 8 h bis 24 h), '24h' (> 24 h).
# Die Betraege stehen in app.services.vma und werden beim Schreiben fixiert.
VMA_TYPEN = ("kein", "8h", "24h")


class AussendienstBuchung(Base):
    """Fahrt-/Ausloese-Daten 1:1 zu einer Auftragsbuchung (Schicht B)."""

    __tablename__ = "aussendienst_buchungen"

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
    zeitbuchung_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag_leistungen.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Auftragsbuchung (zeiteintrag_leistungen), zu der dies gehoert",
    )
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="Denormalisiert aus der Buchung fuer Auftragsfilter",
    )

    # Fahrtzeit (bezahlt/unbezahlt)
    fahrtzeit_minuten: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Fahrtzeit in Minuten (>= 0)",
    )
    fahrtzeit_bezahlt: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        nullable=True,
        comment="Fahrtzeit bezahlt (true) / unbezahlt (false); NULL = offen",
    )

    # Kilometer
    kilometer: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 1),
        nullable=True,
        comment="gefahrene Kilometer (>= 0)",
    )

    # VMA: Typ waehlt der Nutzer (Vorschlag aus der Buchungsdauer), der
    # Betrag wird serverseitig fixiert und mitgeschrieben - historisch
    # stabil, auch wenn die Satzhoehen sich gesetzlich aendern.
    vma_typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="kein",
        server_default="'kein'",
        comment="kein | 8h | 24h (R 9.11 LStR)",
    )
    vma_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Zum Schreibzeitpunkt fixierter VMA-Betrag in EUR",
    )

    # Ausloese (freier Betrag, z.B. nach Tarif)
    ausloese_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Ausloese in EUR (>= 0)",
    )

    # Material-/Foto-Notiz (freier Text; Fotos werden als Verweis benannt)
    material_notiz: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Material-/Foto-Notiz, z.B. 'Fliesen 5 Kartons, Fotos #12-#15'",
    )

    # Uebernachtung (§12.4)
    uebernachtung: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="Uebernachtung erforderlich/erfolgt",
    )
    uebernachtung_pauschale_eur: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
        comment="Uebernachtungspauschale in EUR (>= 0)",
    )
    uebernachtung_ort: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Uebernachtungsort/Hotel",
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

    zeitbuchung: Mapped["Zeitbuchung"] = relationship("Zeitbuchung")

    __table_args__ = (
        CheckConstraint(
            f"vma_typ IN ({', '.join(repr(v) for v in VMA_TYPEN)})",
            name="check_aussendienst_vma_typ",
        ),
        CheckConstraint(
            "fahrtzeit_minuten IS NULL OR fahrtzeit_minuten >= 0",
            name="check_aussendienst_fahrtzeit",
        ),
        CheckConstraint(
            "kilometer IS NULL OR kilometer >= 0",
            name="check_aussendienst_kilometer",
        ),
        CheckConstraint(
            "ausloese_eur IS NULL OR ausloese_eur >= 0",
            name="check_aussendienst_ausloese",
        ),
        CheckConstraint(
            "uebernachtung_pauschale_eur IS NULL OR uebernachtung_pauschale_eur >= 0",
            name="check_aussendienst_uebernachtung_pauschale",
        ),
        Index("idx_aussendienst_tenant_auftrag", "tenant_id", "auftrag_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<AussendienstBuchung(id={self.id}, "
            f"zeitbuchung_id={self.zeitbuchung_id}, vma_typ={self.vma_typ})>"
        )
