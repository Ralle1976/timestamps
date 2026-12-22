"""
TimeStamps - Audit Log Integrity Monitoring Service
Überwacht die Integrität der Audit-Log-Hash-Chain
"""
import uuid
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Any
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session_factory
import structlog

logger = structlog.get_logger()


class AuditIntegrityMonitor:
    """
    Service für automatische Überwachung der Audit-Log-Integrität

    Features:
    - Tägliche Integrity-Checks
    - Alert-System bei Manipulation
    - Forensischer Export
    - Compliance-Reports
    """

    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session
        self.logger = logger
        self.alerts_sent: Dict[uuid.UUID, datetime] = {}

    @asynccontextmanager
    async def _db(self):
        # Singleton/Cron usage has no bound session, so each call gets its own
        if self.session is not None:
            yield self.session
        else:
            factory = get_session_factory()
            async with factory() as session:
                yield session

    async def check_integrity_daily(self) -> Dict[str, Any]:
        """
        Täglicher Integrity-Check für alle Tenants

        Läuft als Cronjob (täglich um 3:00 AM)

        Returns:
            Summary mit Ergebnissen pro Tenant
        """
        self.logger.info("Starting daily audit log integrity check...")

        results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tenants_checked": 0,
            "tenants_ok": 0,
            "tenants_with_issues": 0,
            "details": []
        }

        try:
            async with self._db() as session:
                # Hole alle aktiven Tenants
                tenants_result = await session.execute(
                    text("""
                        SELECT id, name, slug
                        FROM tenants
                        WHERE is_active = true
                    """)
                )
                tenants = tenants_result.mappings().all()

                for tenant in tenants:
                    tenant_id = tenant['id']
                    tenant_name = tenant['name']

                    try:
                        # Prüfe Integrität für diesen Tenant
                        health_result = await session.execute(
                            text("""
                                SELECT
                                    total_entries,
                                    valid_entries,
                                    invalid_entries,
                                    integrity_percentage
                                FROM audit_log_health_check(:tenant_id)
                            """),
                            {"tenant_id": tenant_id},
                        )
                        health = health_result.mappings().first()

                        results["tenants_checked"] += 1

                        if health['invalid_entries'] > 0:
                            # TAMPERING DETECTED!
                            results["tenants_with_issues"] += 1

                            tampered_result = await session.execute(
                                text("SELECT find_first_tampered_entry(:tenant_id)"),
                                {"tenant_id": tenant_id},
                            )
                            first_tampered = tampered_result.scalar_one_or_none()

                            self.logger.critical(
                                f"TAMPERING DETECTED for tenant {tenant_name} ({tenant_id})",
                                extra={
                                    "tenant_id": str(tenant_id),
                                    "invalid_entries": health['invalid_entries'],
                                    "first_tampered": str(first_tampered)
                                }
                            )

                            # Sende Alert
                            await self.alert_on_tampering(
                                tenant_id=tenant_id,
                                tenant_name=tenant_name,
                                invalid_entries=health['invalid_entries'],
                                first_tampered_entry=first_tampered
                            )

                            results["details"].append({
                                "tenant_id": str(tenant_id),
                                "tenant_name": tenant_name,
                                "status": "CRITICAL",
                                "total_entries": health['total_entries'],
                                "invalid_entries": health['invalid_entries'],
                                "first_tampered": str(first_tampered)
                            })
                        else:
                            # Alles OK
                            results["tenants_ok"] += 1

                            self.logger.info(
                                f"Audit log integrity OK for tenant {tenant_name}",
                                extra={
                                    "tenant_id": str(tenant_id),
                                    "total_entries": health['total_entries']
                                }
                            )

                            results["details"].append({
                                "tenant_id": str(tenant_id),
                                "tenant_name": tenant_name,
                                "status": "OK",
                                "total_entries": health['total_entries'],
                                "integrity_percentage": float(health['integrity_percentage'])
                            })

                    except Exception as e:
                        self.logger.error(
                            f"Error checking integrity for tenant {tenant_name}: {str(e)}",
                            exc_info=True
                        )
                        results["details"].append({
                            "tenant_id": str(tenant_id),
                            "tenant_name": tenant_name,
                            "status": "ERROR",
                            "error": str(e)
                        })

        except Exception as e:
            self.logger.error(f"Error in daily integrity check: {str(e)}", exc_info=True)
            results["error"] = str(e)

        self.logger.info(
            f"Daily integrity check completed: {results['tenants_ok']}/{results['tenants_checked']} OK"
        )

        return results

    async def alert_on_tampering(
        self,
        tenant_id: uuid.UUID,
        tenant_name: str,
        invalid_entries: int,
        first_tampered_entry: Optional[uuid.UUID]
    ):
        """
        Sendet Alert bei erkannter Manipulation

        Channels:
        - Email an Admin
        - SMS an Security Team (optional)
        - Slack/Teams Notification (optional)
        - Log-Entry in separatem Security-Log

        Args:
            tenant_id: Betroffener Tenant
            tenant_name: Name des Tenants
            invalid_entries: Anzahl manipulierter Einträge
            first_tampered_entry: ID des ersten manipulierten Eintrags
        """
        # Verhindere Spam (max 1 Alert pro Tenant pro Tag)
        if tenant_id in self.alerts_sent:
            last_alert = self.alerts_sent[tenant_id]
            if datetime.now(timezone.utc) - last_alert < timedelta(hours=24):
                self.logger.info(f"Alert suppressed for tenant {tenant_id} (already sent today)")
                return

        self.logger.critical(
            "SECURITY ALERT: Audit log tampering detected!",
            extra={
                "tenant_id": str(tenant_id),
                "tenant_name": tenant_name,
                "invalid_entries": invalid_entries,
                "first_tampered_entry": str(first_tampered_entry) if first_tampered_entry else None,
                "alert_type": "AUDIT_LOG_TAMPERING"
            }
        )

        # TODO: Email versenden
        # await self._send_email_alert(tenant_id, tenant_name, invalid_entries)

        # TODO: SMS versenden (optional, für kritische Vorfälle)
        # await self._send_sms_alert(tenant_id, tenant_name)

        # TODO: Slack/Teams Notification
        # await self._send_slack_alert(tenant_id, tenant_name, invalid_entries)

        # Merke Alert-Zeitpunkt
        self.alerts_sent[tenant_id] = datetime.now(timezone.utc)

        # Speichere Alert in separatem Security-Log
        await self._log_security_incident(
            tenant_id=tenant_id,
            incident_type="AUDIT_LOG_TAMPERING",
            severity="CRITICAL",
            details={
                "tenant_name": tenant_name,
                "invalid_entries": invalid_entries,
                "first_tampered_entry": str(first_tampered_entry) if first_tampered_entry else None,
                "detected_at": datetime.now(timezone.utc).isoformat()
            }
        )

    async def export_forensic_evidence(
        self,
        tenant_id: uuid.UUID,
        output_dir: Path
    ) -> Path:
        """
        Exportiert forensische Beweise für Gericht/Auditor

        Erstellt JSON-Export mit:
        - Komplette Audit-Log-Chain
        - Hash-Werte für jeden Eintrag
        - Integrity-Check-Ergebnisse
        - Timestamp des Exports
        - Digitale Signatur (optional)

        Args:
            tenant_id: Tenant für Export
            output_dir: Zielverzeichnis für Export

        Returns:
            Pfad zur Export-Datei
        """
        self.logger.info(f"Starting forensic export for tenant {tenant_id}")

        try:
            async with self._db() as session:
                # Hole Tenant-Info
                tenant_result = await session.execute(
                    text("SELECT name, slug FROM tenants WHERE id = :tenant_id"),
                    {"tenant_id": tenant_id},
                )
                tenant = tenant_result.mappings().first()

                # Hole komplette Audit-Chain
                entries_result = await session.execute(
                    text("""
                        SELECT
                            id,
                            sequence_number,
                            aktion,
                            entitaet_typ,
                            entitaet_id,
                            user_id,
                            timestamp,
                            previous_hash,
                            current_hash,
                            neuer_wert,
                            alt_wert,
                            ip_adresse,
                            user_agent
                        FROM audit_log
                        WHERE tenant_id = :tenant_id
                        ORDER BY sequence_number ASC
                    """),
                    {"tenant_id": tenant_id},
                )
                entries = entries_result.mappings().all()

                # Hole Integrity-Check-Ergebnisse
                integrity_result = await session.execute(
                    text("""
                        SELECT
                            entry_id,
                            sequence_num,
                            is_valid,
                            error_message,
                            timestamp
                        FROM verify_audit_log_integrity(:tenant_id)
                    """),
                    {"tenant_id": tenant_id},
                )
                integrity_check = integrity_result.mappings().all()

                # Health Check
                health_result = await session.execute(
                    text("SELECT * FROM audit_log_health_check(:tenant_id)"),
                    {"tenant_id": tenant_id},
                )
                health = health_result.mappings().first()

                # Erstelle Export-Daten
                export_data = {
                    "export_metadata": {
                        "export_timestamp": datetime.now(timezone.utc).isoformat(),
                        "tenant_id": str(tenant_id),
                        "tenant_name": tenant['name'],
                        "tenant_slug": tenant['slug'],
                        "purpose": "FORENSIC_EVIDENCE",
                        "export_version": "1.0"
                    },
                    "integrity_summary": {
                        "total_entries": health['total_entries'],
                        "valid_entries": health['valid_entries'],
                        "invalid_entries": health['invalid_entries'],
                        "integrity_percentage": float(health['integrity_percentage'])
                    },
                    "audit_log_chain": [
                        {
                            "id": str(row['id']),
                            "sequence_number": row['sequence_number'],
                            "aktion": row['aktion'],
                            "entitaet_typ": row['entitaet_typ'],
                            "entitaet_id": str(row['entitaet_id']),
                            "user_id": str(row['user_id']) if row['user_id'] else None,
                            "timestamp": row['timestamp'].isoformat(),
                            "previous_hash": row['previous_hash'],
                            "current_hash": row['current_hash'],
                            "neuer_wert": row['neuer_wert'],
                            "alt_wert": row['alt_wert'],
                            "ip_adresse": str(row['ip_adresse']) if row['ip_adresse'] else None,
                            "user_agent": row['user_agent']
                        }
                        for row in entries
                    ],
                    "integrity_verification": [
                        {
                            "entry_id": str(row['entry_id']),
                            "sequence_number": row['sequence_num'],
                            "is_valid": row['is_valid'],
                            "error_message": row['error_message'],
                            "timestamp": row['timestamp'].isoformat()
                        }
                        for row in integrity_check
                    ]
                }

                # Schreibe in Datei
                output_dir.mkdir(parents=True, exist_ok=True)
                filename = f"audit_log_forensic_{tenant['slug']}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
                output_path = output_dir / filename

                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, indent=2, ensure_ascii=False)

                self.logger.info(f"Forensic export completed: {output_path}")

                return output_path

        except Exception as e:
            self.logger.error(f"Error creating forensic export: {str(e)}", exc_info=True)
            raise

    async def _log_security_incident(
        self,
        tenant_id: uuid.UUID,
        incident_type: str,
        severity: str,
        details: Dict[str, Any]
    ):
        """
        Loggt Security-Incident in separatem Log

        Diese Einträge sind selbst Teil der Audit-Chain!
        """
        try:
            async with self._db() as session:
                await session.execute(
                    text("""
                        INSERT INTO audit_log (
                            tenant_id,
                            aktion,
                            entitaet_typ,
                            entitaet_id,
                            neuer_wert
                        ) VALUES (:tenant_id, :incident_type, :entitaet_typ, :entitaet_id, :details)
                    """),
                    {
                        "tenant_id": tenant_id,
                        "incident_type": incident_type,
                        "entitaet_typ": "security_incident",
                        "entitaet_id": tenant_id,
                        # jsonb encoder expects pre-serialized JSON text
                        "details": json.dumps(details),
                    },
                )
                await session.commit()

        except Exception as e:
            self.logger.error(f"Failed to log security incident: {str(e)}", exc_info=True)


# Singleton-Instanz
audit_monitor = AuditIntegrityMonitor()


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

async def run_daily_check():
    """
    Wrapper für Cronjob-Ausführung
    """
    return await audit_monitor.check_integrity_daily()


async def export_forensic_evidence_for_tenant(
    tenant_id: uuid.UUID,
    output_dir: Optional[Path] = None
) -> Path:
    """
    Export forensischer Beweise für einen Tenant

    Args:
        tenant_id: Tenant-ID
        output_dir: Zielverzeichnis (default: ./forensic_exports)

    Returns:
        Pfad zur Export-Datei
    """
    if output_dir is None:
        output_dir = Path(__file__).parent.parent.parent / "forensic_exports"

    return await audit_monitor.export_forensic_evidence(tenant_id, output_dir)
