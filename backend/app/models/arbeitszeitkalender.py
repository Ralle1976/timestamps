"""
TimeStamps Backend - Arbeitszeitkalender Model
Soll-Arbeitszeitkalender pro Tenant (Arbeitstage, Soll-Wochenstunden)
und betriebliche Feiertage

Ein Tenant pflegt genau EINEN aktiven Kalender: an welchen Wochentagen
wie lange gearbeitet wird. Feiertage werden PRO Tenant gepflegt (je
Bundesland unterschiedlich) — der Admin trägt die für seinen Betrieb
gültigen Tage ein. `gueltig_ab` ist für die spätere Kalenderhistorie
vorgesehen; das MVP liest immer den neuesten Satz.
"""
from datetime import datetime, date, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, List
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, DateTime, Date, Text, Numeric, ForeignKey,
    CheckConstraint, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

# Wochentags-Kürzel; Index entspricht Python date.weekday() (0 = Montag).
WOCHENTAGE = ("mo", "di", "mi", "do", "fr", "sa", "so")

# Postgres-Regex: nur gültige Tages-Kürzel, mindestens ein Tag
_ARBEITSTAGE_REGEX = "^(mo|di|mi|do|fr|sa|so)(,(mo|di|mi|do|fr|sa|so))*$"


def parse_arbeitstage(arbeitstage: str) -> List[str]:
    """Parses the comma-separated day list; duplicates removed, order kept."""
    seen: set = set()
    tage: List[str] = []
    for token in arbeitstage.split(","):
        token = token.strip().lower()
        if token and token not in seen:
            seen.add(token)
            tage.append(token)
    return tage


class Arbeitszeitkalender(Base):
    """
    Arbeitszeitkalender Model - Tenant-wide target working time calendar.

    Exactly one active row per tenant (unique tenant_id): which weekdays
    are working days and how many hours per week are targeted. The daily
    target is derived (weekly hours / number of working days).
    """
    __tablename__ = "arbeitszeitkalender"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Key — one calendar per tenant (MVP: no history yet,
    # `gueltig_ab` prepares the schema for it)
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        unique=True,
        nullable=False
    )

    # Working days, e.g. "mo,di,mi,do,fr"
    arbeitstage: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Comma-separated weekdays: mo,di,mi,do,fr,sa,so"
    )

    # Target hours
    soll_wochenstunden: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        comment="Target hours per week (> 0, <= 60)"
    )

    # Validity start (for later calendar history; MVP always reads latest)
    gueltig_ab: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        default=date.today,
        server_default=text("CURRENT_DATE")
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
        back_populates="arbeitszeitkalender"
    )

    # Constraints
    __table_args__ = (
        CheckConstraint(
            f"arbeitstage ~ '{_ARBEITSTAGE_REGEX}'",
            name="check_arbeitstage_values"
        ),
        CheckConstraint(
            "soll_wochenstunden > 0 AND soll_wochenstunden <= 60",
            name="check_soll_wochenstunden_range"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Arbeitszeitkalender(tenant_id={self.tenant_id}, "
            f"arbeitstage={self.arbeitstage}, soll={self.soll_wochenstunden})>"
        )

    @property
    def arbeitstage_liste(self) -> List[str]:
        """Parsed working days, duplicates removed, order kept."""
        return parse_arbeitstage(self.arbeitstage)

    @property
    def tages_soll(self) -> Decimal:
        """Daily target hours = weekly hours / number of working days.

        ROUND_HALF_UP (kaufmännisch), bewusst NICHT Python-round()
        (Banker's Rounding) — abrechnungsrelevante Werte müssen
        deterministisch kaufmännisch runden.
        """
        tage = self.arbeitstage_liste
        if not tage:
            return Decimal("0.00")
        wert = Decimal(self.soll_wochenstunden) / len(tage)
        return wert.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Feiertag(Base):
    """
    Feiertag Model - Tenant-specific public/business holiday.

    Feiertage unterscheiden sich je Bundesland, deshalb pro Tenant
    gepflegt. Einträge sind unveränderlich — Korrekturen laufen über
    Löschen + Neuanlegen (deshalb kein updated_at).
    """
    __tablename__ = "feiertag"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Key
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False
    )

    # Holiday date + optional label
    datum: Mapped[date] = mapped_column(Date, nullable=False)
    bezeichnung: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # MS 12: half-day holidays (24.12./31.12. in several federal states)
    # count 0.5 in working-day calculations instead of a full day off.
    halber_tag: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        comment="TRUE = half-day holiday (counts 0.5, e.g. 24.12./31.12.)"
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
        back_populates="feiertage"
    )

    # Constraints
    __table_args__ = (
        UniqueConstraint("tenant_id", "datum", name="unique_feiertag_tenant_datum"),
        Index("ix_feiertag_tenant_datum", "tenant_id", "datum"),
    )

    def __repr__(self) -> str:
        return f"<Feiertag(tenant_id={self.tenant_id}, datum={self.datum})>"
