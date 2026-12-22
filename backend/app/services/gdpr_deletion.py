"""
TimeStamps Backend - GDPR Deletion Service
DSGVO-konforme Löschung & Pseudonymisierung (Art. 17 DSGVO)

WICHTIG: Wegen HGB §257 (10-Jahres-Aufbewahrungspflicht) erfolgt
Pseudonymisierung statt vollständiger Löschung!
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
import logging

from app.services.mitarbeiter_foto_service import delete_mitarbeiter_foto_file

logger = logging.getLogger(__name__)


class GDPRDeletionService:
    """
    Service für DSGVO-konforme Löschung von Mitarbeiterdaten

    Implementiert:
    - Art. 17 DSGVO (Recht auf Löschung)
    - HGB §257 (10-Jahres-Aufbewahrungspflicht)
    - Admin-Approval-Workflow
    - Pseudonymisierung statt vollständiger Löschung
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def request_deletion(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        reason: str
    ) -> Dict[str, Any]:
        """
        Erstellt Löschantrag (Art. 17 DSGVO)

        Args:
            user_id: ID des Mitarbeiters, der Löschung beantragt
            tenant_id: Tenant-ID
            reason: Begründung des Löschantrags

        Returns:
            Dict mit deletion_request Daten

        Raises:
            ValueError: Wenn User nicht existiert oder bereits inaktiv
        """
        # Prüfe, ob User existiert und aktiv ist

        query = """
            SELECT id, email, name, is_active
            FROM mitarbeiter
            WHERE id = :user_id AND tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(query),
            {"user_id": str(user_id), "tenant_id": str(tenant_id)}
        )
        user = result.fetchone()

        if not user:
            raise ValueError(f"User {user_id} not found")

        if not user.is_active:
            raise ValueError(f"User {user_id} is already inactive")

        # Prüfe, ob bereits ein offener Löschantrag existiert
        check_query = """
            SELECT id, status
            FROM deletion_requests
            WHERE user_id = :user_id
            AND tenant_id = :tenant_id
            AND status = 'pending'
        """

        existing = await self.db.execute(
            text(check_query),
            {"user_id": str(user_id), "tenant_id": str(tenant_id)}
        )
        existing_request = existing.fetchone()

        if existing_request:
            raise ValueError(
                f"User {user_id} already has a pending deletion request "
                f"(ID: {existing_request.id})"
            )

        # Erstelle Löschantrag
        insert_query = """
            INSERT INTO deletion_requests (
                id, tenant_id, user_id, requested_at,
                requested_reason, status
            )
            VALUES (
                :id, :tenant_id, :user_id, :requested_at,
                :requested_reason, 'pending'
            )
            RETURNING id, tenant_id, user_id, requested_at,
                      requested_reason, status
        """

        request_id = uuid.uuid4()
        result = await self.db.execute(
            text(insert_query),
            {
                "id": str(request_id),
                "tenant_id": str(tenant_id),
                "user_id": str(user_id),
                "requested_at": datetime.now(timezone.utc),
                "requested_reason": reason
            }
        )

        await self.db.commit()

        deletion_request = result.fetchone()

        logger.info(
            f"Deletion request created: {request_id} for user {user_id}"
        )

        # Audit-Log
        await self._create_audit_log(
            tenant_id=tenant_id,
            aktion="deletion_request_created",
            entitaet_typ="deletion_requests",
            entitaet_id=request_id,
            user_id=user_id,
            neuer_wert={
                "requested_reason": reason,
                "status": "pending"
            }
        )

        return {
            "id": deletion_request.id,
            "tenant_id": deletion_request.tenant_id,
            "user_id": deletion_request.user_id,
            "requested_at": deletion_request.requested_at,
            "requested_reason": deletion_request.requested_reason,
            "status": deletion_request.status,
            "user_email": user.email,
            "user_name": user.name
        }

    async def approve_deletion(
        self,
        request_id: uuid.UUID,
        admin_id: uuid.UUID,
        tenant_id: uuid.UUID,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Genehmigt Löschantrag und führt Pseudonymisierung aus

        Args:
            request_id: ID des Löschantrags
            admin_id: ID des genehmigenden Admins
            tenant_id: Tenant-ID
            reason: Optionale Begründung

        Returns:
            Dict mit Ergebnis der Pseudonymisierung

        Raises:
            ValueError: Wenn Request nicht existiert oder bereits bearbeitet
        """
        # Hole Löschantrag
        query = """
            SELECT id, user_id, status
            FROM deletion_requests
            WHERE id = :request_id AND tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(query),
            {"request_id": str(request_id), "tenant_id": str(tenant_id)}
        )
        request = result.fetchone()

        if not request:
            raise ValueError(f"Deletion request {request_id} not found")

        if request.status != "pending":
            raise ValueError(
                f"Deletion request {request_id} already processed "
                f"(status: {request.status})"
            )

        # Update Löschantrag
        update_query = """
            UPDATE deletion_requests
            SET status = 'approved',
                admin_id = :admin_id,
                admin_decision_at = :decision_at,
                admin_decision_reason = :decision_reason
            WHERE id = :request_id
        """

        await self.db.execute(
            text(update_query),
            {
                "request_id": str(request_id),
                "admin_id": str(admin_id),
                "decision_at": datetime.now(timezone.utc),
                "decision_reason": reason
            }
        )

        # Führe Pseudonymisierung aus
        pseudo_result = await self.execute_pseudonymization(
            user_id=request.user_id,
            tenant_id=tenant_id
        )

        # Update executed_at
        await self.db.execute(
            text("""
            UPDATE deletion_requests
            SET executed_at = :executed_at
            WHERE id = :request_id
            """),
            {
                "request_id": str(request_id),
                "executed_at": datetime.now(timezone.utc)
            }
        )

        await self.db.commit()

        logger.info(
            f"Deletion request {request_id} approved by admin {admin_id}, "
            f"pseudonymization executed for user {request.user_id}"
        )

        # Audit-Log
        await self._create_audit_log(
            tenant_id=tenant_id,
            aktion="deletion_approved",
            entitaet_typ="deletion_requests",
            entitaet_id=request_id,
            user_id=admin_id,
            neuer_wert={
                "status": "approved",
                "admin_decision_reason": reason,
                "pseudonymization_result": pseudo_result
            }
        )

        return pseudo_result

    async def reject_deletion(
        self,
        request_id: uuid.UUID,
        admin_id: uuid.UUID,
        tenant_id: uuid.UUID,
        reason: str
    ) -> Dict[str, Any]:
        """
        Lehnt Löschantrag ab

        Args:
            request_id: ID des Löschantrags
            admin_id: ID des ablehnenden Admins
            tenant_id: Tenant-ID
            reason: Begründung der Ablehnung (PFLICHT nach Art. 17(3) DSGVO)

        Returns:
            Dict mit rejection Daten

        Raises:
            ValueError: Wenn Request nicht existiert oder bereits bearbeitet
        """
        # Hole Löschantrag
        query = """
            SELECT id, user_id, status
            FROM deletion_requests
            WHERE id = :request_id AND tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(query),
            {"request_id": str(request_id), "tenant_id": str(tenant_id)}
        )
        request = result.fetchone()

        if not request:
            raise ValueError(f"Deletion request {request_id} not found")

        if request.status != "pending":
            raise ValueError(
                f"Deletion request {request_id} already processed "
                f"(status: {request.status})"
            )

        # Update Löschantrag
        update_query = """
            UPDATE deletion_requests
            SET status = 'rejected',
                admin_id = :admin_id,
                admin_decision_at = :decision_at,
                admin_decision_reason = :decision_reason
            WHERE id = :request_id
        """

        await self.db.execute(
            text(update_query),
            {
                "request_id": str(request_id),
                "admin_id": str(admin_id),
                "decision_at": datetime.now(timezone.utc),
                "decision_reason": reason
            }
        )

        await self.db.commit()

        logger.info(
            f"Deletion request {request_id} rejected by admin {admin_id}"
        )

        # Audit-Log
        await self._create_audit_log(
            tenant_id=tenant_id,
            aktion="deletion_rejected",
            entitaet_typ="deletion_requests",
            entitaet_id=request_id,
            user_id=admin_id,
            neuer_wert={
                "status": "rejected",
                "admin_decision_reason": reason
            }
        )

        return {
            "id": str(request_id),
            "status": "rejected",
            "admin_id": str(admin_id),
            "admin_decision_reason": reason
        }

    async def execute_pseudonymization(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> Dict[str, Any]:
        """
        Führt Pseudonymisierung aus (Art. 17 DSGVO + HGB §257)

        WICHTIG:
        - Personenbezogene Daten werden pseudonymisiert
        - Zeitstempel bleiben ERHALTEN (HGB §257 10-Jahres-Pflicht!)
        - Audit-Log bleibt ERHALTEN (forensische Beweise!)

        Args:
            user_id: ID des zu pseudonymisierenden Users
            tenant_id: Tenant-ID

        Returns:
            Dict mit Pseudonymisierungsergebnis
        """
        records_modified = {}

        # 0. Eventuelles Profilfoto auf Platte spurlos entfernen
        delete_mitarbeiter_foto_file(f"{tenant_id}/{user_id}.webp")

        # 1. Pseudonymisiere mitarbeiter Tabelle
        mitarbeiter_query = """
            UPDATE mitarbeiter
            SET email = 'gelöscht_' || id::text || '@anonymisiert.local',
                name = 'Gelöschter Mitarbeiter ' || id::text,
                vorname = 'Gelöscht',
                nachname = 'Anonymisiert',
                namenskuerzel = NULL,
                personalnummer = NULL,
                stammabteilung = NULL,
                email_privat = NULL,
                telefon = NULL,
                telefon_privat = NULL,
                berechtigungen_json = NULL,
                foto_storage_key = NULL,
                foto_einwilligung_am = NULL,
                is_active = false,
                updated_at = :updated_at
            WHERE id = :user_id AND tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(mitarbeiter_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
                "updated_at": datetime.now(timezone.utc)
            }
        )
        records_modified["mitarbeiter"] = result.rowcount

        # 1b. DSGVO-relevante Merkmalwerte loeschen
        merkmal_query = """
            DELETE FROM merkmal_werte
            WHERE tenant_id = :tenant_id
              AND entitaet_typ = 'mitarbeiter'
              AND entitaet_id = :user_id
              AND definition_id IN (
                  SELECT id FROM merkmal_definitionen
                  WHERE tenant_id = :tenant_id
                    AND dsgvo_relevant = true
              )
        """
        mw_res = await self.db.execute(
            text(merkmal_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
            }
        )
        records_modified["merkmal_werte"] = mw_res.rowcount

        # 2. Pseudonymisiere zeiteintrag Tabelle
        # WICHTIG: Zeitstempel bleiben erhalten!
        zeiteintrag_query = """
            UPDATE zeiteintrag
            SET notiz = NULL,
                intern_notiz = NULL,
                gps_lat = NULL,
                gps_lng = NULL,
                gps_accuracy_m = NULL,
                gps_status = NULL,
                gps_source_hint = NULL,
                gps_platform = NULL,
                gps_zone_status = NULL,
                distance_to_target_m = NULL,
                matched_standort_id = NULL,
                device_info = NULL,
                updated_at = :updated_at
            WHERE user_id = :user_id AND tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(zeiteintrag_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
                "updated_at": datetime.now(timezone.utc)
            }
        )
        records_modified["zeiteintrag"] = result.rowcount

        zeitbuchung_gps_query = """
            UPDATE zeiteintrag_leistungen
            SET start_gps_lat = NULL,
                start_gps_lng = NULL,
                start_gps_accuracy_m = NULL,
                start_gps_status = NULL,
                start_gps_source_hint = NULL,
                start_gps_platform = NULL,
                start_gps_zone_status = NULL,
                start_distance_to_target_m = NULL,
                start_matched_standort_id = NULL,
                end_gps_lat = NULL,
                end_gps_lng = NULL,
                end_gps_accuracy_m = NULL,
                end_gps_status = NULL,
                end_gps_source_hint = NULL,
                end_gps_platform = NULL,
                end_gps_zone_status = NULL,
                end_distance_to_target_m = NULL,
                end_matched_standort_id = NULL,
                updated_at = :updated_at
            WHERE user_id = :user_id AND tenant_id = :tenant_id
        """
        zb_res = await self.db.execute(
            text(zeitbuchung_gps_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
                "updated_at": datetime.now(timezone.utc)
            }
        )
        records_modified["zeiteintrag_leistungen"] = zb_res.rowcount

        # 3. Pseudonymisiere antrag Tabelle
        antrag_query = """
            UPDATE antrag
            SET grund = 'Gelöscht nach DSGVO Art. 17',
                updated_at = :updated_at
            WHERE user_id = :user_id AND tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(antrag_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
                "updated_at": datetime.now(timezone.utc)
            }
        )
        records_modified["antrag"] = result.rowcount

        # 3b. Pseudonymisiere urlaubskonten Freitext-Notizen
        # (Anspruch/Uebertrag/Verfallsdatum bleiben fuer HGB §257 / BUrlG erhalten)
        urlaubskonto_query = """
            UPDATE urlaubskonten
            SET notiz = NULL,
                updated_at = :updated_at
            WHERE user_id = :user_id AND tenant_id = :tenant_id
        """
        uk_res = await self.db.execute(
            text(urlaubskonto_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
                "updated_at": datetime.now(timezone.utc),
            },
        )
        records_modified["urlaubskonten"] = uk_res.rowcount

        # 3c. Pseudonymisiere konto_bewegungen Freitext-Begruendungen
        # (Betraege, Vorgangsart und Perioden bleiben fuer GoBD/HGB §257 erhalten)
        konto_bewegung_query = """
            UPDATE konto_bewegungen
            SET grund = 'Gelöscht nach DSGVO Art. 17'
            WHERE user_id = :user_id AND tenant_id = :tenant_id
        """
        kb_res = await self.db.execute(
            text(konto_bewegung_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
            },
        )
        records_modified["konto_bewegungen"] = kb_res.rowcount

        # 3d. Pseudonymisiere mitarbeiter_historie Freitext-Begruendungen
        # (Kategorie/Aktion/Gueltigkeitsdaten bleiben erhalten)
        historie_query = """
            UPDATE mitarbeiter_historie
            SET grund = NULL
            WHERE mitarbeiter_id = :user_id AND tenant_id = :tenant_id
        """
        mh_res = await self.db.execute(
            text(historie_query),
            {
                "user_id": str(user_id),
                "tenant_id": str(tenant_id),
            },
        )
        records_modified["mitarbeiter_historie"] = mh_res.rowcount

        # 4. Audit-Log NICHT löschen (forensische Beweise!)
        # Aber: Protokolliere Pseudonymisierung
        await self._create_audit_log(
            tenant_id=tenant_id,
            aktion="gdpr_pseudonymization",
            entitaet_typ="mitarbeiter",
            entitaet_id=user_id,
            user_id=user_id,
            neuer_wert={
                "pseudonymized": True,
                "records_modified": records_modified,
                "retention_period": "10 Jahre (HGB §257)"
            }
        )

        await self.db.commit()

        logger.info(
            f"User {user_id} pseudonymized successfully. "
            f"Records modified: {records_modified}"
        )

        return {
            "user_id": str(user_id),
            "pseudonymized_at": datetime.now(timezone.utc).isoformat(),
            "tables_affected": list(records_modified.keys()),
            "records_modified": records_modified
        }

    async def get_deletion_requests(
        self,
        tenant_id: uuid.UUID,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Holt Liste aller Löschanträge (Admin only)

        Args:
            tenant_id: Tenant-ID
            status: Optional: Filter nach Status (pending/approved/rejected)
            limit: Max. Anzahl Ergebnisse
            offset: Offset für Pagination

        Returns:
            Liste von deletion_request Dicts
        """
        where_clause = "WHERE dr.tenant_id = :tenant_id"
        params = {"tenant_id": str(tenant_id), "limit": limit, "offset": offset}

        if status:
            where_clause += " AND dr.status = :status"
            params["status"] = status

        query = f"""
            SELECT
                dr.id,
                dr.tenant_id,
                dr.user_id,
                dr.requested_at,
                dr.requested_reason,
                dr.status,
                dr.admin_id,
                dr.admin_decision_at,
                dr.admin_decision_reason,
                dr.executed_at,
                m.email as user_email,
                m.name as user_name,
                a.email as admin_email,
                a.name as admin_name
            FROM deletion_requests dr
            LEFT JOIN mitarbeiter m ON dr.user_id = m.id
            LEFT JOIN mitarbeiter a ON dr.admin_id = a.id
            {where_clause}
            ORDER BY dr.requested_at DESC
            LIMIT :limit OFFSET :offset
        """

        result = await self.db.execute(text(query), params)
        rows = result.fetchall()

        requests = []
        for row in rows:
            requests.append({
                "id": row.id,
                "tenant_id": row.tenant_id,
                "user_id": row.user_id,
                "requested_at": row.requested_at,
                "requested_reason": row.requested_reason,
                "status": row.status,
                "admin_id": row.admin_id,
                "admin_decision_at": row.admin_decision_at,
                "admin_decision_reason": row.admin_decision_reason,
                "executed_at": row.executed_at,
                "user_email": row.user_email,
                "user_name": row.user_name,
                "admin_email": row.admin_email,
                "admin_name": row.admin_name
            })

        return requests

    async def get_deletion_request(
        self,
        request_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        """
        Holt einzelnen Löschantrag

        Args:
            request_id: ID des Löschantrags
            tenant_id: Tenant-ID

        Returns:
            Dict mit deletion_request Daten oder None
        """
        query = """
            SELECT
                dr.id,
                dr.tenant_id,
                dr.user_id,
                dr.requested_at,
                dr.requested_reason,
                dr.status,
                dr.admin_id,
                dr.admin_decision_at,
                dr.admin_decision_reason,
                dr.executed_at,
                m.email as user_email,
                m.name as user_name,
                a.email as admin_email,
                a.name as admin_name
            FROM deletion_requests dr
            LEFT JOIN mitarbeiter m ON dr.user_id = m.id
            LEFT JOIN mitarbeiter a ON dr.admin_id = a.id
            WHERE dr.id = :request_id AND dr.tenant_id = :tenant_id
        """

        result = await self.db.execute(
            text(query),
            {"request_id": str(request_id), "tenant_id": str(tenant_id)}
        )
        row = result.fetchone()

        if not row:
            return None

        return {
            "id": row.id,
            "tenant_id": row.tenant_id,
            "user_id": row.user_id,
            "requested_at": row.requested_at,
            "requested_reason": row.requested_reason,
            "status": row.status,
            "admin_id": row.admin_id,
            "admin_decision_at": row.admin_decision_at,
            "admin_decision_reason": row.admin_decision_reason,
            "executed_at": row.executed_at,
            "user_email": row.user_email,
            "user_name": row.user_name,
            "admin_email": row.admin_email,
            "admin_name": row.admin_name
        }

    async def _create_audit_log(
        self,
        tenant_id: uuid.UUID,
        aktion: str,
        entitaet_typ: str,
        entitaet_id: uuid.UUID,
        user_id: Optional[uuid.UUID] = None,
        alt_wert: Optional[Dict] = None,
        neuer_wert: Optional[Dict] = None,
        ip_adresse: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> None:
        """Erstellt Audit-Log Eintrag"""
        import json

        query = """
            INSERT INTO audit_log (
                id, tenant_id, aktion, entitaet_typ, entitaet_id,
                user_id, alt_wert, neuer_wert, ip_adresse, user_agent,
                timestamp
            )
            VALUES (
                :id, :tenant_id, :aktion, :entitaet_typ, :entitaet_id,
                :user_id, :alt_wert, :neuer_wert, :ip_adresse, :user_agent,
                :timestamp
            )
        """

        await self.db.execute(
            text(query),
            {
                "id": str(uuid.uuid4()),
                "tenant_id": str(tenant_id),
                "aktion": aktion,
                "entitaet_typ": entitaet_typ,
                "entitaet_id": str(entitaet_id),
                "user_id": str(user_id) if user_id else None,
                "alt_wert": json.dumps(alt_wert) if alt_wert else None,
                "neuer_wert": json.dumps(neuer_wert) if neuer_wert else None,
                "ip_adresse": ip_adresse,
                "user_agent": user_agent,
                "timestamp": datetime.now(timezone.utc)
            }
        )
