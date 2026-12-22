"""
TimeStamps Backend - DataBreach Model (DSGVO Art. 33/34)

Persistente Ablage von Datenpannen pro Mandant. Vorher in-memory
(verschwand bei jedem Restart — DSGVO-Nachweis nicht erbringbar).

Verschachtelte Daten (Notifications, RemediationLogs, TimelineEvents)
werden als JSONB gespeichert. Das ist pragmatisch für Phase 1 —
Normalisierung in Phase 2 sobald Query-Muster stabil sind.

Multi-Tenancy: tenant_id + FK ist Pflicht. Zugriff nur für Admins
des jeweiligen Tenants (siehe data_breach_router).
"""
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4

from sqlalchemy import text, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB

from app.db.database import Base


class DataBreach(Base):
    """
    Datenpanne nach DSGVO Art. 33/34. Pflicht: 72h-Meldung an Aufsichtsbehoerde
    bei Risiko für betroffene Personen, Benachrichtigung der Betroffenen
    bei hohem Risiko.
    """
    __tablename__ = "data_breaches"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Multi-Tenancy
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    reported_by: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who reported/created the breach record"
    )

    # Core fields (DSGVO Art. 33(3))
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()"),
        comment="When the breach became known"
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Nature of the personal data breach"
    )
    affected_data_categories: Mapped[Optional[List[str]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Categories of data subjects and personal data affected"
    )
    approximate_data_subjects_count: Mapped[Optional[int]] = mapped_column(
        nullable=True,
        comment="Approximate number of affected data subjects"
    )

    # Risk classification (Art. 33(1))
    risk_level: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="unknown",
        comment="unknown | low | medium | high"
    )
    risk_classification_rationale: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Reasoning for the risk classification"
    )

    # Status (Art. 33 workflow)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="detected",
        comment="detected | classified | authority_notified | subjects_notified | contained | remediated | closed"
    )

    # 72h deadline tracking (Art. 33(1))
    notification_deadline: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="reported_at + 72h (deadline for authority notification)"
    )
    authority_notified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Verschachtelte Daten (JSONB, pragmatisch fuer Phase 1)
    notifications: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        default=list,
        comment="List of NotificationRecord entries"
    )
    remediation_logs: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        default=list,
        comment="List of RemediationLog entries"
    )
    timeline: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB,
        nullable=True,
        default=list,
        comment="List of TimelineEvent entries"
    )

    # System timestamps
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
    # Hinweis: back_populates entfaellt bewusst, um Edits in Tenant und
    # Mitarbeiter zu sparen. FKs funktionieren ohne ORM-relationship.

    __table_args__ = (
        Index('idx_data_breach_tenant_reported', 'tenant_id', 'reported_at'),
        Index('idx_data_breach_status', 'status'),
    )

    def __repr__(self) -> str:
        return f"<DataBreach(id={self.id}, tenant_id={self.tenant_id}, status={self.status}, risk={self.risk_level})>"
