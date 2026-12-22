"""
TimeStamps Backend - BMF Pauschalen Registry (Wave 10B)

Versionierte Auslandspauschalen je Mandant. `bmf_pauschalen_version` haelt
die importierten Saetze (Gueltigkeit, Stand der Quelle, Pruefsumme),
`bmf_aktualitaet_bestaetigung` fest, welcher Admin welchen Tabellenstand fuer
ein Jahr geprueft hat. Der mitgelieferte Standard liegt im Code
(services.bmf_registry) und steht nicht in der DB - die Auswertung laeuft
deshalb auch ohne Registry-Eintrag, nur mit Hinweis statt Bestaetigung.
"""
from datetime import date, datetime, timezone
from typing import Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    CheckConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base


class BmfPauschalenVersion(Base):
    """Ein importierter Tabellenstand (BMF-Schreiben bzw. daraus abgeleitetes JSON).

    Kennung + Mandant sind eindeutig: ein erneuter Import unter derselben
    Kennung ersetzt Saetze, Stand und Pruefsumme (Stichtagsversionierung
    ueber `gueltig_ab`). Vorherige Bestaetigungen verlieren durch die
    geaenderte Pruefsumme ihre Wirkung.
    """

    __tablename__ = "bmf_pauschalen_version"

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

    # logische Kennung des Dokuments, z. B. 'bmf-ausland-2027'
    kennung: Mapped[str] = mapped_column(String(64), nullable=False)

    # erster Tag, ab dem die Saetze gelten (i. d. R. 1. Januar)
    gueltig_ab: Mapped[date] = mapped_column(Date, nullable=False)

    # Stand/Datum der Quelle (Datum des BMF-Schreibens bzw. Abruf)
    stand_datum: Mapped[date] = mapped_column(Date, nullable=False)

    quelle_typ: Mapped[str] = mapped_column(Text, nullable=False)
    # freie Quellenangabe fuer den Ausdruck, z. B. 'BMF-Schreiben vom 04.12.2026'
    quelle_hinweis: Mapped[str] = mapped_column(Text, nullable=False)
    quelle_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Liste der Saetze: code, land, stadt, vma_24h_eur, vma_8h_eur, uebernachtung_eur, waehrung
    pauschalen: Mapped[List[Dict[str, object]]] = mapped_column(JSONB, nullable=False)

    # SHA-256 ueber die normalisierten Saetze; bindet die Bestaetigung an genau diesen Stand
    pruefsumme: Mapped[str] = mapped_column(String(64), nullable=False)

    importiert_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    # NULL, sobald das Konto geloescht wurde (DSGVO) - der Zeitpunkt bleibt erhalten
    importiert_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "kennung", name="uq_bmf_version_tenant_kennung"),
        CheckConstraint(
            "kennung ~ '^[a-z0-9][a-z0-9-]{2,63}$'",
            name="check_bmf_version_kennung",
        ),
        CheckConstraint(
            "quelle_typ IN ('upload', 'url')",
            name="check_bmf_version_quelle_typ",
        ),
        CheckConstraint(
            "jsonb_typeof(pauschalen) = 'array' AND jsonb_array_length(pauschalen) BETWEEN 1 AND 400",
            name="check_bmf_version_pauschalen",
        ),
        CheckConstraint(
            "pruefsumme ~ '^[0-9a-f]{64}$'",
            name="check_bmf_version_pruefsumme",
        ),
        Index("idx_bmf_version_tenant_gueltig_ab", "tenant_id", "gueltig_ab"),
    )

    def __repr__(self) -> str:
        return f"<BmfPauschalenVersion(kennung={self.kennung}, gueltig_ab={self.gueltig_ab})>"


class BmfAktualitaetBestaetigung(Base):
    """Admin hat den Tabellenstand `kennung` (mit dieser Pruefsumme) fuer `jahr` geprueft.

    Gilt nur, solange die Pruefsumme zur aktuell fuer das Jahr wirksamen
    Version passt - ein erneuter Import unter derselben Kennung entwertet sie.
    """

    __tablename__ = "bmf_aktualitaet_bestaetigung"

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

    jahr: Mapped[int] = mapped_column(Integer, nullable=False)
    kennung: Mapped[str] = mapped_column(String(64), nullable=False)
    pruefsumme: Mapped[str] = mapped_column(String(64), nullable=False)

    bestaetigt_am: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
    )

    # NULL, sobald das Konto geloescht wurde (DSGVO) - der Zeitpunkt bleibt erhalten
    bestaetigt_von: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "jahr", "kennung", name="uq_bmf_bestaetigung_tenant_jahr_kennung"),
        CheckConstraint(
            "jahr BETWEEN 2000 AND 2100",
            name="check_bmf_bestaetigung_jahr",
        ),
        CheckConstraint(
            "pruefsumme ~ '^[0-9a-f]{64}$'",
            name="check_bmf_bestaetigung_pruefsumme",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<BmfAktualitaetBestaetigung(jahr={self.jahr}, kennung={self.kennung})>"
        )
