"""
TimeStamps Backend - Audit Repository

Schreibt AuditLog-Einträge innerhalb derselben Transaktion wie der
fachliche Vorgang. GoBD-Vollständigkeit: kein Zustandwechsel ohne
korrespondierenden Audit-Eintrag.

Schema-Hinweis: Das SQL-Schema (Migration 006 + b2c1d0e5f4a3) fuehrt eine
Hash-Chain (`previous_hash`, `current_hash`, `hash_version`) mit Trigger.
Das ORM-Model `AuditLog` kennt `hash_version`; `previous_hash`/`current_hash`/
`sequence_number` bleiben ORM-fremd — die Chain wird ausschliesslich vom
DB-Trigger gefuellt (v2: kanonisches JSON-Framing inkl. alt_wert).
"""
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


class AuditRepo:
    """Data access for AuditLog. All writes must happen in the caller's transaction."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def log(
        self,
        *,
        tenant_id: UUID,
        user_id: Optional[UUID],
        aktion: str,
        entitaet_typ: str,
        entitaet_id: UUID,
        alt_wert: Optional[Dict[str, Any]] = None,
        neuer_wert: Optional[Dict[str, Any]] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        entry = AuditLog.create_entry(
            tenant_id=tenant_id,
            user_id=user_id,
            aktion=aktion,
            entitaet_typ=entitaet_typ,
            entitaet_id=entitaet_id,
            alt_wert=alt_wert,
            neuer_wert=neuer_wert,
            ip_adresse=ip_adresse,
            user_agent=user_agent,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
