"""TimeStamps Backend - Arbeitsunfall (MS 15).

Arbeitsunfall-Dokumentation nach SGB VII §193 mit BG-Melde-Workflow:
exakter Ereignis-Zeitpunkt, Ort, Hergang, Verletzungsart, Erste Hilfe und
Zeugen; Meldepflicht-Entscheidung serverseitig (Tod oder Arbeitsunfähigkeit
über 3 Kalendertage), Kenntnisnahme + Meldefrist (spätestens 3 Tage,
§193 Abs. 5) und dem Melde-PDF als Beleg (bytea + SHA-256-Hash).

Nach der BG-Meldung (``status = 'gemeldet'``) ist der Eintrag unveraenderlich -
Aenderungen laufen ueber Storno + Neuanlage. Storno statt Loeschung (GoBD).
"""
from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

ARBEITSUNFALL_STATUS = ("erfasst", "gemeldet", "abgeschlossen", "storniert")


class Arbeitsunfall(Base):
    """Dokumentierter Arbeitsunfall mit BG-Melde-Lifecycle."""

    __tablename__ = "arbeitsunfaelle"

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
    # Betroffene Person. Nach DSGVO-Loeschung SET NULL; der Name bleibt
    # als Snapshot erhalten, damit der Melde-Beleg vollstaendig bleibt.
    mitarbeiter_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Betroffene Person (DSGVO: anonymisierbar)",
    )
    # Name-Snapshot: der Beleg muss nach einer Mitarbeiter-Loeschung
    # weiter lesbar bleiben (SGB VII §193 Aufbewahrung).
    betroffener_name: Mapped[str] = mapped_column(Text, nullable=False)
    auftrag_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("auftraege.id", ondelete="SET NULL"),
        nullable=True,
        comment="Einsatzort als Auftrag (optional)",
    )
    erfasst_durch_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="Wer die Doku angelegt hat (DSGVO: anonymisierbar)",
    )

    # Fortlaufende Nummer je Tenant und Jahr, z.B. "AU-2026-001"
    unfall_nummer: Mapped[str] = mapped_column(Text, nullable=False)

    # SGB VII §193: exakter Zeitpunkt (Datum + Uhrzeit), Ort, Hergang.
    ereignis_zeitpunkt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ort: Mapped[str] = mapped_column(Text, nullable=False)
    unfallhergang: Mapped[str] = mapped_column(Text, nullable=False)
    verletzungsart: Mapped[str] = mapped_column(Text, nullable=False)
    koerperstelle: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Meldepflicht-Basis: Tod macht immer meldepflichtig, sonst zählt
    # Arbeitsunfähigkeit über 3 Kalendertagen (§193 Abs. 1).
    toedlich: Mapped[bool] = mapped_column(nullable=False, default=False)
    arbeitsunfaehig_tage: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Bekannte Ausfalltage (None = noch unbekannt)",
    )

    # Erste Hilfe (DGUV Vorschrift 1 §7 Nachweispflicht)
    erste_hilfe: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    erste_hilfe_durch: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    zeugen: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Zeugen als Namensliste-Snapshot [{name}]",
    )

    # Arbeitgeberkenntnisnahme = Frist-Start; meldefrist_bis wird
    # serverseitig aus kenntnisnahme_am + 3 Tagen gesetzt (§193 Abs. 5).
    kenntnisnahme_am: Mapped[date] = mapped_column(Date, nullable=False)
    meldefrist_bis: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[str] = mapped_column(Text, nullable=False, default="erfasst")

    # BG-Meldung: Datum der Meldung + Aktenzeichen der BG (optional)
    bg_gemeldet_am: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    bg_aktenzeichen: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Melde-PDF als Beleg (bytea + SHA-256), Stand je Generierung
    pdf_bytes: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    pdf_hash: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Storno statt Loeschung (GoBD)
    storno_grund: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    storniert_am: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    storniert_durch_user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('erfasst', 'gemeldet', 'abgeschlossen', 'storniert')",
            name="ck_arbeitsunfall_status",
        ),
        CheckConstraint(
            "arbeitsunfaehig_tage IS NULL OR arbeitsunfaehig_tage >= 0",
            name="ck_arbeitsunfall_ausfalltage",
        ),
        CheckConstraint(
            "NOT (status = 'gemeldet' AND bg_gemeldet_am IS NULL)",
            name="ck_arbeitsunfall_gemeldet_datum",
        ),
        CheckConstraint(
            "NOT (status = 'storniert' AND storno_grund IS NULL)",
            name="ck_arbeitsunfall_storno_grund",
        ),
        Index("ix_arbeitsunfall_tenant_status", "tenant_id", "status"),
        # Belegkette: eine Unfall-Nummer darf je Tenant nur einmal existieren
        # (unique enforcement gegen Race-Conditions bei der Count+1-Vergabe).
        Index(
            "uq_arbeitsunfall_nummer_je_tenant",
            "tenant_id",
            "unfall_nummer",
            unique=True,
        ),
    )
