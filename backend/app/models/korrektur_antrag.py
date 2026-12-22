"""
TimeStamps Backend - KorrekturAntrag (correction request) Model

GoBD-Workflow fuer Nachkorrekturen: Der Original-Stempel bleibt
unveraenderlich. Der Mitarbeiter stellt einen Korrekturantrag, ein
Sachbearbeiter entscheidet (freigeben, Rueckfrage, ablehnen). Erst die
Freigabe erzeugt einen neuen Eintrag und storniert das Original — beides
atomar mit Audit-Log.

Der Antrag speichert Alt-/Neuwert als Snapshot: Die Diff-Ansicht der
Sachbearbeiter-Inbox bleibt damit auch dann korrekt, wenn sich der
Eintrag zwischenzeitlich (z. B. durch einen anderen Antrag) aendert.
"""
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Text, DateTime, ForeignKey, CheckConstraint, Index, text
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base

# Erlaubte Statuswerte. Der Workflow ist bewusst eng:
#   offen -> rueckfrage -> offen        (Sachbearbeiter fragt, Mitarbeiter antwortet)
#   offen | rueckfrage -> gegenvorschlag -> freigegeben | abgelehnt (Gegenvorschlag)
#   offen -> freigegeben | abgelehnt    (Entscheidung)
#   offen | rueckfrage -> zurueckgezogen (Mitarbeiter zieht zurueck)
KORREKTUR_STATUS = ("offen", "rueckfrage", "gegenvorschlag", "freigegeben", "abgelehnt", "zurueckgezogen")

# Felder, die ein Antrag aendern darf. timestamp ist der Regelfall
# (Beispiel: Pause begann 12:06 statt 12:10).
KORREKTUR_FELDER = ("timestamp", "typ", "notiz")


class KorrekturAntrag(Base):
    """Korrekturantrag zu einem Zeiteintrag (GoBD-Nachkorrektur)."""

    __tablename__ = "korrektur_antrag"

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
    # SET NULL statt RESTRICT: die DSGVO-Loeschung (Art. 17) darf einen
    # Zeiteintrag physisch entfernen; der Antrag bleibt mit seinem
    # Alt-/Neu-Snapshot als Nachweis erhalten.
    zeiteintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Betroffener Original-Eintrag (NULL nach DSGVO-Loeschung)"
    )
    user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Antragsteller (NULL nach DSGVO-Anonymisierung)"
    )
    entschieden_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Sachbearbeiter, der entschieden hat"
    )

    feld: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="timestamp, typ, notiz"
    )
    alt_wert: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Snapshot des Originalwerts beim Antragstellen"
    )
    neu_wert: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Beantragter neuer Wert"
    )
    grund: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Pflichtbegruendung des Mitarbeiters"
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="offen",
        server_default=text("'offen'"),
        index=True
    )
    rueckfrage: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Frage des Sachbearbeiters (Status rueckfrage)"
    )
    antwort: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Antwort des Mitarbeiters auf die Rueckfrage"
    )
    entscheidung_notiz: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Begruendung der Freigabe/Ablehnung"
    )
    entschieden_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    # Bei Freigabe erzeugter Ersatz-Eintrag (GoBD: Original bleibt storniert
    # stehen, der neue Eintrag traegt korrektur_von_id auf das Original).
    korrigierter_eintrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("zeiteintrag.id", ondelete="SET NULL"),
        nullable=True,
        comment="Ersatz-Eintrag nach Freigabe"
    )
    gegenvorschlag_wert: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Gegenvorschlag des Sachbearbeiters (z.B. {'wert': ...})",
    )
    gegenvorschlag_grund: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Begruendung des Gegenvorschlags",
    )
    gegenvorschlag_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Sachbearbeiter, der den Gegenvorschlag erstellt hat",
    )
    gegenvorschlag_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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
        CheckConstraint(
            "feld IN ('timestamp', 'typ', 'notiz')",
            name="check_korrektur_feld_values"
        ),
        CheckConstraint(
            "status IN ('offen', 'rueckfrage', 'gegenvorschlag', 'freigegeben', 'abgelehnt', 'zurueckgezogen')",
            name="check_korrektur_status_values"
        ),
        Index('idx_korrektur_tenant_status', 'tenant_id', 'status'),
        Index('idx_korrektur_tenant_user', 'tenant_id', 'user_id', 'status'),
    )

    def __repr__(self) -> str:
        return (
            f"<KorrekturAntrag(id={self.id}, feld={self.feld}, "
            f"status={self.status}, zeiteintrag_id={self.zeiteintrag_id})>"
        )
