"""
TimeStamps Backend - Ressource (MS 9 Kapazitaets- & Ressourcenplaner)

Employees, machines and external workers are planned through ONE model.
A resource carries its qualifications (with an expiry date), time-valid
hourly rates and blocked days. A machine can demand a qualification
(benoetigte_qualifikation): if nobody qualified is assigned to an entry,
the planner blocks or warns (Bedienpflicht).
"""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    text,
    Boolean, String, Text, DateTime, Numeric, ForeignKey,
    CheckConstraint, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID

from app.db.database import Base

RESSOURCE_TYPEN = ("mitarbeiter", "maschine", "extern", "fahrzeug")

# Same format as arbeitszeitkalender.arbeitstage; kept as its own constant
# so this model does not depend on a file other milestones edit.
ARBEITSTAGE_REGEX = "^(mo|di|mi|do|fr|sa|so)(,(mo|di|mi|do|fr|sa|so))*$"


class Ressource(Base):
    """Employee, machine or external worker - the unit that gets planned.

    An employee resource links mitarbeiter_id (one row per employee) and
    takes name and crew from the employee; every other type carries name
    and an optional crew (kolonne_id) of its own.
    """
    __tablename__ = "ressourcen"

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

    typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="mitarbeiter | maschine | extern | fahrzeug"
    )
    mitarbeiter_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="CASCADE"),
        nullable=True,
        comment="Only for typ = mitarbeiter"
    )
    name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    kennzeichen: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Inventory number or licence plate of a machine or vehicle"
    )
    kategorie: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Vehicle category; only for typ = fahrzeug"
    )
    kolonne_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("kolonnen.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Crew of a maschine/extern resource"
    )
    benoetigte_qualifikation_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("plan_qualifikationen.id", ondelete="SET NULL"),
        nullable=True,
        comment="Only for typ = maschine (Bedienpflicht)"
    )

    # NULL = the tenant calendar decides; otherwise a comma-separated list
    arbeitstage: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Comma-separated weekdays: mo,di,mi,do,fr,sa,so"
    )
    tages_soll_stunden: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Daily target hours; NULL for employees = tenant calendar"
    )
    ist_aktiv: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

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

    # selectin: response and conflict guard always need these, and the
    # async session cannot lazy-load.
    mitarbeiter: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        lazy="selectin"
    )
    kolonne: Mapped[Optional["Kolonne"]] = relationship("Kolonne", lazy="selectin")
    benoetigte_qualifikation: Mapped[Optional["PlanQualifikation"]] = relationship(
        "PlanQualifikation",
        lazy="selectin"
    )
    qualifikationen: Mapped[List["RessourceQualifikation"]] = relationship(
        "RessourceQualifikation",
        back_populates="ressource",
        cascade="all, delete-orphan",
        lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint(
            "typ IN ('mitarbeiter', 'maschine', 'extern', 'fahrzeug')",
            name="check_ressource_typ",
        ),
        CheckConstraint(
            "(typ = 'mitarbeiter' AND mitarbeiter_id IS NOT NULL) OR "
            "(typ <> 'mitarbeiter' AND mitarbeiter_id IS NULL AND name IS NOT NULL)",
            name="check_ressource_identitaet"
        ),
        CheckConstraint(
            "kategorie IS NULL OR typ = 'fahrzeug'",
            name="check_ressource_kategorie"
        ),
        CheckConstraint(
            "benoetigte_qualifikation_id IS NULL OR typ = 'maschine'",
            name="check_ressource_bedienerpflicht"
        ),
        CheckConstraint(
            f"arbeitstage IS NULL OR arbeitstage ~ '{ARBEITSTAGE_REGEX}'",
            name="check_ressource_arbeitstage"
        ),
        CheckConstraint(
            "tages_soll_stunden IS NULL OR (tages_soll_stunden > 0 AND tages_soll_stunden <= 24)",
            name="check_ressource_tages_soll"
        ),
        UniqueConstraint("mitarbeiter_id", name="uq_ressource_mitarbeiter"),
    )

    def __repr__(self) -> str:
        return f"<Ressource(id={self.id}, typ={self.typ}, name={self.name})>"

    @property
    def anzeigename(self) -> str:
        if self.typ == "mitarbeiter" and self.mitarbeiter is not None:
            return self.mitarbeiter.full_name
        return self.name or ""

    @property
    def plan_kolonne_id(self) -> Optional[UUID]:
        """Crew this resource is planned in.

        Employees follow their primary crew live instead of a copy that
        goes stale as soon as the crew changes.
        """
        if self.typ == "mitarbeiter":
            return self.mitarbeiter.kolonne_id if self.mitarbeiter else None
        return self.kolonne_id

    @property
    def arbeitstage_liste(self) -> Optional[List[str]]:
        """Working days, or None when the tenant calendar applies."""
        if not self.arbeitstage:
            return None
        seen: set = set()
        tage: List[str] = []
        for token in self.arbeitstage.split(","):
            token = token.strip().lower()
            if token and token not in seen:
                seen.add(token)
                tage.append(token)
        return tage
