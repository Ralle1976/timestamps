"""
TimeStamps Backend - Abwesenheit Models (MS 12)

Abwesenheitsart: der pro Mandant pflegbare DACH-Abwesenheitskatalog
(Urlaub, Sonderurlaub, Krank/eAU, Kind-krank, Berufsschule, Fortbildung,
Mutterschutz/Elternzeit, Freizeitausgleich, unbezahlt, Kurzarbeit/
Saison-KUG). Der Standardkatalog wird beim ersten Zugriff lazily
eingesät (abwesenheitskatalog_service.STANDARD_KATALOG); eigene Einträge
kommen über die API dazu.

Betriebsferien: mandantweite Sperrzeiträume (betriebsweite Urlaubssperre),
z. B. Betriebsferien im Sommer oder Jahreswechsel. Überlappungen werden
im Service abgewiesen (409).
"""
from datetime import datetime, date, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, Date, DateTime, Integer, Text, ForeignKey,
    CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base


class Abwesenheitsart(Base):
    """
    Abwesenheitsart Model - One absence-type catalog entry per tenant.

    `code` ist die stabile Kennung, die der Antrag (antrag.typ) trägt;
    der Standardkatalog nutzt gesiegelte Codes (urlaub, sonderurlaub,
    krank, kind_krank, ...). `kategorie` gruppiert die Oberfläche;
    `genehmigung_noetig` steuert Antrag vs. Anzeige (wie krank §5 EFZG).
    """
    __tablename__ = "abwesenheitsarten"

    # Primary Key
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

    # Stable identifier carried by antrag.typ
    code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Stable code carried by antrag.typ (urlaub, krank, ...)"
    )
    bezeichnung: Mapped[str] = mapped_column(Text, nullable=False)
    kategorie: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="sonstiges",
        server_default="'sonstiges'",
        comment="urlaub, krank, bildung, schutz, ausgleich, sonstiges"
    )

    # Workflow
    genehmigung_noetig: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
        comment="TRUE = Antrag (approve flow), FALSE = Anzeige (like krank)"
    )
    aktiv: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true"
    )

    # Defaults for surface/limits (NULL = nicht beschränkt)
    max_tage_jahr: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Legal/contractual cap per year (e.g. sonderurlaub §616 BGB)"
    )
    bezahlt: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true"
    )
    farbe: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Hex colour for calendar rendering (optional)"
    )
    hinweis: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Short legal note shown in the UI (optional)"
    )

    # Timestamps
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

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="abwesenheitsarten"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="unique_abwesenheitsart_tenant_code"),
        CheckConstraint(
            "kategorie IN ('urlaub', 'krank', 'bildung', 'schutz', "
            "'ausgleich', 'sonstiges')",
            name="check_abwesenheitsart_kategorie"
        ),
        Index("ix_abwesenheitsart_tenant_aktiv", "tenant_id", "aktiv"),
    )

    def __repr__(self) -> str:
        return (
            f"<Abwesenheitsart(tenant_id={self.tenant_id}, code={self.code}, "
            f"aktiv={self.aktiv})>"
        )


class Betriebsferien(Base):
    """
    Betriebsferien Model - Tenant-wide closure period.

    Sperrt den Betrieb für den Zeitraum [von_datum, bis_datum]; die
    Urlaubstage-Berechnung zählt diese Tage nicht als Arbeitstage, und
    neue Urlaubsanträge im gesperrten Zeitraum werden abgewiesen.
    """
    __tablename__ = "betriebsferien"

    # Primary Key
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

    von_datum: Mapped[date] = mapped_column(Date, nullable=False)
    bis_datum: Mapped[date] = mapped_column(Date, nullable=False)
    bezeichnung: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Betriebsferien",
        server_default="'Betriebsferien'"
    )
    jahr: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Calendar year of von_datum (denormalized for listing)"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="betriebsferien"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "bis_datum >= von_datum",
            name="check_betriebsferien_zeitraum"
        ),
        Index("ix_betriebsferien_tenant_von", "tenant_id", "von_datum"),
    )

    def __repr__(self) -> str:
        return (
            f"<Betriebsferien(tenant_id={self.tenant_id}, "
            f"von={self.von_datum}, bis={self.bis_datum})>"
        )
