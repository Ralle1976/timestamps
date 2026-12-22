"""
TimeStamps Backend - AuditLog Model
Audit trail for security and compliance (DSGVO)
"""
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from uuid import UUID, uuid4

from sqlalchemy import text, SmallInteger, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID as PostgreSQL_UUID, JSONB, INET

from app.db.database import Base


class AuditLog(Base):
    """
    AuditLog Model - Tracks all changes for security and compliance.

    Records all actions for manipulation protection and GDPR compliance.
    """
    __tablename__ = "audit_log"

    # Primary Key
    id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("uuid_generate_v4()")
    )

    # Foreign Keys
    # ondelete=RESTRICT: Audit-Log darf nie durch Tenant-Löschung verschwinden.
    # GoBD/HGB §257 verlangen 10 Jahre Aufbewahrung. Wenn ein Mandant
    # gelöscht werden soll, muss erst das Audit-Log archiviert werden.
    tenant_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    # ondelete=SET NULL: DSGVO Art. 17 (Recht auf Löschung) erlaubt Anonymisierung
    # statt Löschung. Der Audit-Eintrag bleibt, wird aber anonym (user_id=NULL).
    # Kombination erfüllt BEIDE: DSGVO-Löschung möglich + GoBD-Vollständigkeit.
    user_id: Mapped[Optional[UUID]] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        ForeignKey("mitarbeiter.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who performed the action (NULL after DSGVO anonymization)"
    )

    # Action Details
    aktion: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="clockin, edit, storno (statt delete, GoBD), approve_antrag, etc."
    )
    entitaet_typ: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="zeiteintrag, antrag, mitarbeiter, etc."
    )
    entitaet_id: Mapped[UUID] = mapped_column(
        PostgreSQL_UUID(as_uuid=True),
        nullable=False,
        comment="ID of the entity being modified"
    )

    # Change Tracking
    alt_wert: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Old value (JSON)"
    )
    neuer_wert: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="New value (JSON)"
    )

    # Hash-Chain version (Migration b2c1d0e5f4a3). Rows written before the
    # migration keep hash_version=1 ('|'-framing, no alt_wert); the DB trigger
    # sets hash_version=2 (canonical JSON framing, alt_wert bound, UTC epoch)
    # on every new INSERT. Never rewritten: historical hashes stay untouched.
    hash_version: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default="1",
        comment="Hash algorithm: 1 = v1 '|'-framing (legacy), 2 = v2 JSON framing + alt_wert + UTC epoch"
    )

    # Request Metadata
    ip_adresse: Mapped[Optional[str]] = mapped_column(
        INET,
        nullable=True,
        comment="IP address of the request"
    )
    user_agent: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Browser/Client user agent"
    )

    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("NOW()")
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="audit_logs"
    )
    mitarbeiter: Mapped[Optional["Mitarbeiter"]] = relationship(
        "Mitarbeiter",
        back_populates="audit_logs"
    )

    # Indexes for performance
    __table_args__ = (
        Index('idx_audit_log_tenant_timestamp', 'tenant_id', 'timestamp', postgresql_ops={'timestamp': 'DESC'}),
        Index('idx_audit_log_entitaet', 'entitaet_typ', 'entitaet_id'),
    )

    def __repr__(self) -> str:
        return f"<AuditLog(id={self.id}, aktion={self.aktion}, entitaet_typ={self.entitaet_typ}, timestamp={self.timestamp})>"

    @classmethod
    def create_entry(
        cls,
        tenant_id: UUID,
        user_id: Optional[UUID],
        aktion: str,
        entitaet_typ: str,
        entitaet_id: UUID,
        alt_wert: Optional[Dict[str, Any]] = None,
        neuer_wert: Optional[Dict[str, Any]] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> "AuditLog":
        """
        Factory method to create audit log entry.

        Args:
            tenant_id: Tenant ID
            user_id: User who performed the action
            aktion: Action performed (clockin, edit, delete, etc.)
            entitaet_typ: Type of entity (zeiteintrag, antrag, etc.)
            entitaet_id: ID of the entity
            alt_wert: Old value (for updates)
            neuer_wert: New value
            ip_adresse: IP address
            user_agent: User agent string

        Returns:
            AuditLog: New audit log entry
        """
        return cls(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion=aktion,
            entitaet_typ=entitaet_typ,
            entitaet_id=entitaet_id,
            alt_wert=alt_wert,
            neuer_wert=neuer_wert,
            ip_adresse=ip_adresse,
            user_agent=user_agent
        )
