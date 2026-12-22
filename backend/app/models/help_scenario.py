"""
TimeStamps Backend - Help Scenarios & Interactive Wizard Steps Models (Pillar 4)

Dynamische, datenbankgestuetzte Schritt-fuer-Schritt-Szenarien fuer den globalen
Spotlight- & SVG-Pfeil-Assistenten (`HelpWizardOverlay`) sowie die Regie-Video-Fabrik.
Globale Standard-Szenarien tragen `tenant_id IS NULL`; mandantenspezifische
Szenarien tragen die jeweilige `tenant_id` (ON DELETE CASCADE).
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PostgreSQL_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class HelpScenario(Base):
    """Gefuehrtes Interaktions-Szenario (global built-in oder mandantenspezifisch)."""

    __tablename__ = "help_scenarios"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    slug: Mapped[str] = mapped_column(
        Text,
        unique=True,
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
        comment="NULL = global built-in scenario; non-NULL = tenant-owned scenario",
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    role_scope: Mapped[List[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
        comment="Erlaubte Rollen; leere Liste [] = fuer alle Rollen sichtbar",
    )
    module_flag: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Optionales Branchen-Modul-Flag (z. B. stempeluhr, auftragsbuchung)",
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default=text("''"),
    )
    estimated_sec: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=120,
        server_default=text("120"),
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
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

    steps: Mapped[List["HelpWizardStep"]] = relationship(
        "HelpWizardStep",
        back_populates="scenario",
        cascade="all, delete-orphan",
        order_by="HelpWizardStep.step_order",
    )

    __table_args__ = (
        CheckConstraint(
            "estimated_sec >= 10 AND estimated_sec <= 7200",
            name="check_help_scenario_estimated_sec",
        ),
        CheckConstraint(
            "version >= 1",
            name="check_help_scenario_version",
        ),
        Index("idx_help_scenarios_tenant_active", "tenant_id", "is_active", "sort_order"),
        Index("idx_help_scenarios_category", "category", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<HelpScenario(id={self.id}, slug={self.slug}, category={self.category})>"


class HelpWizardStep(Base):
    """Einzelner Spotlight-/Pfeil-Schritt innerhalb eines HelpScenario."""

    __tablename__ = "help_wizard_steps"

    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    scenario_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("help_scenarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    route: Mapped[str] = mapped_column(Text, nullable=False)
    target_selectors: Mapped[List[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    action_type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="observe",
        server_default=text("'observe'"),
        comment="observe | click | fill | navigate",
    )
    action_payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )
    arrow_placement: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="auto",
        server_default=text("'auto'"),
        comment="auto | top | bottom | left | right | none",
    )
    mobile_hint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    scenario: Mapped["HelpScenario"] = relationship(
        "HelpScenario",
        back_populates="steps",
    )

    __table_args__ = (
        UniqueConstraint("scenario_id", "step_order", name="uq_help_wizard_step_order"),
        CheckConstraint("step_order >= 1", name="check_help_step_order_positive"),
        CheckConstraint(
            "action_type IN ('observe', 'click', 'fill', 'navigate')",
            name="check_help_step_action_type",
        ),
        CheckConstraint(
            "arrow_placement IN ('auto', 'top', 'bottom', 'left', 'right', 'none')",
            name="check_help_step_arrow_placement",
        ),
        Index("idx_help_wizard_steps_scenario_order", "scenario_id", "step_order"),
    )

    def __repr__(self) -> str:
        return f"<HelpWizardStep(scenario_id={self.scenario_id}, step_order={self.step_order})>"
