"""
TimeStamps Backend - VierAugenFreigabe Model (MS 4)

Technisches Vier-Augen-Prinzip fuer kritische Aktionen:
  - sammel_storno          Sammel-Storno von Zeiteintraegen
  - export_wiedereroeffnung  Export-Periode nach Abschluss erneut oeffnen
  - satz_aenderung         rueckwirkende Satz-Aenderung (gueltig_von < heute)
  - dsgvo_anonymisierung   DSGVO-Pseudonymisierung/Anonymisierung

Die Datenbank erzwingt die vier Augen per CHECK:
freigegeben_von != angefordert_von (Status freigegeben setzt zudem
freigegeben_von NOT NULL voraus). Eine Freigabe wird vom Dienst als
nur-freigegeben behandelt - ausgefuehrt wird die Aktion im
vier_augen_service, der an bestehende Services delegiert.
"""
from datetime import datetime, timezone
from typing import Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    DateTime, Text, ForeignKey,
    CheckConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base

VIER_AUGEN_AKTIONEN = (
    "sammel_storno",
    "export_wiedereroeffnung",
    "satz_aenderung",
    "dsgvo_anonymisierung",
    "mfa_reset",
)

VIER_AUGEN_STATUS = ("offen", "freigegeben", "abgelehnt", "abgelaufen")


class VierAugenFreigabe(Base):
    """Freigabe-Anforderung fuer eine kritische Aktion (Vier-Augen-Prinzip)."""
    __tablename__ = "vier_augen_freigaben"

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
    aktion: Mapped[str] = mapped_column(Text, nullable=False)
    ziel_referenz: Mapped[Dict[str, object]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Ziel der Aktion, z.B. {'mitarbeiter_id': ...} oder "
                "{'export_typ': ..., 'zeitraum_von': ...}"
    )
    payload: Mapped[Optional[Dict[str, object]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Aktionsspezifische Daten, die bei der Ausfuehrung gelten"
    )
    grund: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Warum die Aktion angefordert wurde (Nachweis, GoBD)"
    )

    # Wer beantragt / wer entscheidet. SET NULL: die Freigabe bleibt als
    # Nachweis bestehen, wenn ein Konto spaeter physisch entfernt wird.
    angefordert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )
    freigegeben_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True
    )

    # offen, freigegeben, abgelehnt, abgelaufen
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="offen",
        server_default="'offen'"
    )
    ablehnungsgrund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Ausgang der Ausfuehrung (erfolgreich/fehler) - Nachweis, keine Steuerung
    ausfuehrung_ergbnis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    angefordert_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )
    entschieden_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    ablauf_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Anforderungen verfallen automatisch (Dienst setzt +14 Tage)"
    )

    __table_args__ = (
        # Der Kern des Vier-Augen-Prinzips in der Datenbank: wer angefordert
        # hat, kann nicht selbst freigeben (NULL = noch nicht entschieden).
        CheckConstraint(
            "freigegeben_von IS NULL OR freigegeben_von != angefordert_von",
            name="check_vier_augen_fremd",
        ),
        CheckConstraint(
            "(status = 'freigegeben' AND freigegeben_von IS NOT NULL "
            "AND freigegeben_von != angefordert_von) "
            "OR (status IN ('offen', 'abgelehnt', 'abgelaufen') "
            "AND freigegeben_von IS NULL)",
            name="check_vier_augen_status_freigabe",
        ),
        CheckConstraint(
            f"aktion IN ({', '.join(repr(a) for a in VIER_AUGEN_AKTIONEN)})",
            name="check_vier_augen_aktion",
        ),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in VIER_AUGEN_STATUS)})",
            name="check_vier_augen_status",
        ),
        CheckConstraint(
            "char_length(btrim(grund)) > 0",
            name="check_vier_augen_grund",
        ),
        Index(
            "ix_vier_augen_tenant_status",
            "tenant_id", "status",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<VierAugenFreigabe(aktion={self.aktion}, status={self.status}, "
            f"angefordert={self.angefordert_von})>"
        )
