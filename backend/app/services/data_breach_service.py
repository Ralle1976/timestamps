"""
TimeStamps Backend - DataBreach Service (DSGVO Art. 33/34)

Fuehrt das Datenpannen-Register: jeder Schritt liest die Panne, prueft ihn
gegen die Regeln (data_breach_regeln) und traegt Zeitachse und Audit in
derselben Transaktion ein. Der Router committet, wenn der Schritt ohne
Fehler lief.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, TypedDict
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data_breach import DataBreach as DataBreachORM
from app.repositories.audit_repo import AuditRepo
from app.repositories.data_breach_repo import DataBreachRepo
from app.schemas.data_breach import (
    ABGESCHLOSSEN,
    BreachStatus,
    RiskLevel,
    ist_ueberfaellig,
    status_lesen,
)
from app.services import data_breach_delivery as zustellung
from app.services.data_breach_regeln import (
    VOR_MELDUNG,
    BreachNotFound,
    BreachStateError,
    abschluss_pruefen,
    betroffenen_info_pruefen,
    offen_pruefen,
    risiko_einstufen,
)

ZUGESTELLT = ("SUCCESS", "SIMULATED")


class Herkunft(TypedDict, total=False):
    """Woher der Aufruf kam; landet im Audit-Eintrag."""

    ip_adresse: Optional[str]
    user_agent: Optional[str]


class DataBreachService:
    """Fuehrt das Register mit Audit-Trail ueber DataBreachRepo und AuditRepo."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DataBreachRepo(session)
        self.audit = AuditRepo(session)

    async def get_breach(self, *, tenant_id: UUID, breach_id: UUID) -> DataBreachORM:
        breach = await self.repo.get(tenant_id=tenant_id, breach_id=breach_id)
        if breach is None:
            raise BreachNotFound("Datenpanne nicht gefunden")
        return breach

    async def _ereignis(self, breach: DataBreachORM, event_type: str, details: Dict[str, Any]) -> None:
        await self.repo.append_timeline(
            tenant_id=breach.tenant_id, breach_id=breach.id, event_type=event_type, details=details
        )

    async def _protokollieren(
        self,
        breach: DataBreachORM,
        *,
        user_id: UUID,
        aktion: str,
        herkunft: Herkunft,
        alt_wert: Optional[Dict[str, Any]] = None,
        neuer_wert: Optional[Dict[str, Any]] = None,
    ) -> None:
        await self.audit.log(
            tenant_id=breach.tenant_id, user_id=user_id, aktion=aktion, entitaet_typ="data_breach",
            entitaet_id=breach.id, alt_wert=alt_wert, neuer_wert=neuer_wert, **herkunft,
        )

    async def _abschliessen(
        self, breach: DataBreachORM, *, closure_reason: str, lessons_learned: Optional[str],
        performed_by: UUID, herkunft: Herkunft,
    ) -> None:
        grund = {"closure_reason": closure_reason, "lessons_learned": lessons_learned}
        await self.repo.update(
            tenant_id=breach.tenant_id, breach_id=breach.id, updates={"status": BreachStatus.CLOSED.value}
        )
        await self._ereignis(breach, "BREACH_CLOSED", grund)
        await self._protokollieren(
            breach, user_id=performed_by, aktion="data_breach_closed", neuer_wert=grund, herkunft=herkunft
        )

    async def report_breach(
        self, *, tenant_id: UUID, description: str, affected_data: List[str], gemeldet_von: UUID,
        estimated_affected_users: Optional[int] = None, entdeckt_durch: Optional[str] = None,
        herkunft: Optional[Herkunft] = None,
    ) -> DataBreachORM:
        """Erstellt den Register-Eintrag und startet die 72h-Frist (Art. 33 Abs. 1)."""
        breach = await self.repo.create(
            tenant_id=tenant_id, reported_by=gemeldet_von, description=description,
            affected_data_categories=affected_data, approximate_data_subjects_count=estimated_affected_users,
            status=BreachStatus.DETECTED.value, detected_by=entdeckt_durch,
        )
        await self._ereignis(breach, "COUNTDOWN_STARTED", {"deadline": breach.notification_deadline.isoformat()})
        await self._protokollieren(
            breach, user_id=gemeldet_von, aktion="data_breach_reported",
            neuer_wert={
                "description": description,
                "affected_data_categories": affected_data,
                "approximate_data_subjects_count": estimated_affected_users,
            },
            herkunft=herkunft or {},
        )
        return breach

    async def classify_risk(
        self, *, tenant_id: UUID, breach_id: UUID, classified_by: UUID,
        risk_factors: Optional[Dict[str, Any]] = None, justification: Optional[str] = None,
        herkunft: Optional[Herkunft] = None,
    ) -> DataBreachORM:
        """Stuft das Risiko per Heuristik ein und prueft die Meldepflicht (Art. 33 Abs. 3)."""
        breach = await self.get_breach(tenant_id=tenant_id, breach_id=breach_id)
        offen_pruefen(breach)

        alt_risiko = breach.risk_level
        risiko = risiko_einstufen(breach)
        pflichtig = risiko != RiskLevel.LOW
        updates: Dict[str, Any] = {"risk_level": risiko.value, "risk_classification_rationale": justification}
        if status_lesen(breach.status) in VOR_MELDUNG:
            updates["status"] = (
                BreachStatus.NOTIFICATION_PENDING if pflichtig else BreachStatus.RISK_ASSESSMENT
            ).value
        await self.repo.update(tenant_id=tenant_id, breach_id=breach_id, updates=updates)
        await self._ereignis(
            breach, "RISK_CLASSIFIED",
            {"risk_level": risiko.value, "justification": justification, "risk_factors": risk_factors or {}},
        )
        await self._ereignis(breach, "NOTIFICATION_CHECK", {"required": pflichtig})
        await self._protokollieren(
            breach, user_id=classified_by, aktion="data_breach_classified", alt_wert={"risk_level": alt_risiko},
            neuer_wert={"risk_level": risiko.value, "notification_required": pflichtig}, herkunft=herkunft or {},
        )
        return breach

    async def notify_authority(
        self, *, tenant_id: UUID, breach_id: UUID, notified_by: UUID, recipient_id: Optional[str] = None,
        herkunft: Optional[Herkunft] = None,
    ) -> Dict[str, Any]:
        """Traegt die Meldung an die Aufsichtsbehoerde ein (Art. 33 Abs. 1).

        Rechtlich zaehlt die erste Meldung: eine Ergaenzung laesst
        authority_notified_at stehen.
        """
        breach = await self.get_breach(tenant_id=tenant_id, breach_id=breach_id)
        offen_pruefen(breach)

        jetzt = datetime.now(timezone.utc)
        frist = breach.notification_deadline
        eintrag: Dict[str, Any] = {
            "id": str(uuid4()),
            "breach_id": str(breach.id),
            "notified_at": jetzt.isoformat(),
            "notified_entity": "authority",
            "recipient_id": recipient_id,
            "content": f"Datenpanne an die Aufsichtsbehörde gemeldet: {breach.description}",
            "status": "SUCCESS",
            "error": None,
        }
        updates: Dict[str, Any] = {}
        if breach.authority_notified_at is None:
            updates["authority_notified_at"] = jetzt
        if status_lesen(breach.status) in VOR_MELDUNG:
            updates["status"] = BreachStatus.NOTIFICATION_DONE.value
        if updates:
            await self.repo.update(tenant_id=tenant_id, breach_id=breach_id, updates=updates)
        await self.repo.append_notification(tenant_id=tenant_id, breach_id=breach_id, eintrag=eintrag)
        vermerk = {"recipient": recipient_id, "on_time": frist is None or jetzt <= frist}
        await self._ereignis(breach, "AUTHORITY_NOTIFIED", vermerk)
        await self._protokollieren(
            breach, user_id=notified_by, aktion="data_breach_authority_notified", neuer_wert=vermerk,
            herkunft=herkunft or {},
        )
        return eintrag

    async def notify_affected_users(
        self, *, tenant_id: UUID, breach_id: UUID, user_ids: List[UUID], notified_by: UUID,
        message_template: Optional[str] = None, include_remediation_steps: bool = True,
        herkunft: Optional[Herkunft] = None,
    ) -> List[Dict[str, Any]]:
        """Benachrichtigt betroffene Personen (Art. 34), ab hohem Risiko vorgeschrieben.

        Die E-Mails gehen vor dem Eintrag raus: Steht eine Mitteilung im
        Register, wurde sie auch zugestellt. Schlaegt der Commit fehl, wird
        hoechstens doppelt zugestellt - nie als zugestellt gefuehrt, was nicht ging.
        """
        breach = await self.get_breach(tenant_id=tenant_id, breach_id=breach_id)
        betroffenen_info_pruefen(breach)
        try:
            eintraege = await zustellung.betroffene_benachrichtigen(
                self.session, tenant_id=tenant_id, breach=breach, user_ids=user_ids,
                message_template=message_template, include_remediation_steps=include_remediation_steps,
            )
        except zustellung.ZustellungNichtKonfiguriert as exc:
            raise BreachStateError("DELIVERY_NOT_CONFIGURED", str(exc)) from exc

        for eintrag in eintraege:
            await self.repo.append_notification(tenant_id=tenant_id, breach_id=breach_id, eintrag=eintrag)
        zugestellt = sum(eintrag["status"] in ZUGESTELLT for eintrag in eintraege)
        stand = {"count": len(eintraege), "success": zugestellt, "failed": len(eintraege) - zugestellt}
        await self._ereignis(breach, "USERS_NOTIFIED" if zugestellt else "USERS_NOTIFICATION_FAILED", stand)
        if zugestellt and breach.authority_notified_at is not None:
            await self.repo.update(
                tenant_id=tenant_id, breach_id=breach_id, updates={"status": BreachStatus.NOTIFICATION_DONE.value}
            )
        await self._protokollieren(
            breach, user_id=notified_by, aktion="data_breach_subjects_notified", neuer_wert=stand,
            herkunft=herkunft or {},
        )
        return eintraege

    async def document_remediation(
        self, *, tenant_id: UUID, breach_id: UUID, action: str, details: str, actor: str = "System",
        closes_breach: bool = False, performed_by: UUID, herkunft: Optional[Herkunft] = None,
    ) -> Dict[str, Any]:
        """Dokumentiert eine Massnahme (Art. 33 Abs. 3 d) und schliesst die Panne, wenn verlangt.

        Nach dem Abschluss darf weiter dokumentiert werden; der Status bleibt dann.
        """
        breach = await self.get_breach(tenant_id=tenant_id, breach_id=breach_id)
        if closes_breach:
            abschluss_pruefen(breach)
        herkunft = herkunft or {}

        eintrag: Dict[str, Any] = {
            "id": str(uuid4()),
            "breach_id": str(breach.id),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "details": details,
            "actor": actor,
        }
        await self.repo.append_remediation(tenant_id=tenant_id, breach_id=breach_id, eintrag=eintrag)
        await self._ereignis(breach, "REMEDIATION_LOGGED", {"action": action, "actor": actor})
        if closes_breach:
            await self._abschliessen(
                breach, closure_reason=f"{action}: {details}", lessons_learned=None,
                performed_by=performed_by, herkunft=herkunft,
            )
        elif status_lesen(breach.status) not in ABGESCHLOSSEN:
            await self.repo.update(
                tenant_id=tenant_id, breach_id=breach_id, updates={"status": BreachStatus.REMEDIATION_IN_PROGRESS.value}
            )
        await self._protokollieren(
            breach, user_id=performed_by, aktion="data_breach_remediation",
            neuer_wert={"action": action, "details": details, "closes_breach": closes_breach}, herkunft=herkunft,
        )
        return eintrag

    async def close_breach(
        self, *, tenant_id: UUID, breach_id: UUID, closure_reason: str, performed_by: UUID,
        lessons_learned: Optional[str] = None, herkunft: Optional[Herkunft] = None,
    ) -> DataBreachORM:
        """Schliesst die Panne mit Grund und Erkenntnissen; danach nimmt das Register keinen Schritt mehr an."""
        breach = await self.get_breach(tenant_id=tenant_id, breach_id=breach_id)
        abschluss_pruefen(breach)
        await self._abschliessen(
            breach, closure_reason=closure_reason, lessons_learned=lessons_learned,
            performed_by=performed_by, herkunft=herkunft or {},
        )
        return breach

    async def list_breaches(
        self, *, tenant_id: UUID, status: Optional[str] = None, limit: int = 50, offset: int = 0
    ) -> List[DataBreachORM]:
        """Alle Datenpannen des Mandanten, neueste zuerst (GET /data-breach/list)."""
        if status is not None:
            return await self.repo.list_for_tenant(tenant_id=tenant_id, status=status, limit=limit, offset=offset)
        return await self.repo.list_for_tenant(tenant_id=tenant_id, limit=limit, offset=offset)

    async def zaehlen(
        self, *, tenant_id: UUID, status: Optional[str] = None, jetzt: Optional[datetime] = None
    ) -> Dict[str, int]:
        """total gilt fuer den Listenfilter; offene und ueberfaellige zaehlen das ganze Register."""
        zustaende = await self.repo.list_zustaende(tenant_id=tenant_id)
        return {
            "total": await self.repo.count_for_tenant(tenant_id=tenant_id, status=status),
            "open_breaches": sum(status_lesen(zeile.status) not in ABGESCHLOSSEN for zeile in zustaende),
            "overdue_breaches": sum(ist_ueberfaellig(zeile, jetzt) for zeile in zustaende),
        }
