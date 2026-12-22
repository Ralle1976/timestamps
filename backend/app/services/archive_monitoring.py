"""
TimeStamps - Archive Monitoring & Alerts Service

Funktionalität:
- Überwachung des Archivierungsstatus
- Automatische Alerts bei Problemen
- Integritätsprüfung der Archive
- Email-Benachrichtigungen

Verwendung:
    monitor = ArchiveMonitor(db_url="postgresql://...")
    await monitor.check_all_tenants()
"""
import asyncpg
from datetime import datetime, date
from zoneinfo import ZoneInfo
from typing import Dict, List, Optional
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging
import os

logger = logging.getLogger(__name__)


class ArchiveMonitor:
    """
    Überwacht Archivierungsstatus und sendet Alerts

    Beispiel:
        monitor = ArchiveMonitor(db_url="postgresql://...")
        status = await monitor.check_archiving_status(tenant_id)
        if not status['is_current']:
            await monitor.alert_if_missing(tenant_id)
    """

    def __init__(
        self,
        db_url: str,
        smtp_server: str = None,
        smtp_port: int = 587,
        smtp_user: str = None,
        smtp_password: str = None,
        from_email: str = "noreply@example.com"
    ):
        self.db_url = db_url
        self.smtp_server = smtp_server or os.getenv('SMTP_SERVER', 'localhost')
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user or os.getenv('SMTP_USER', '')
        self.smtp_password = smtp_password or os.getenv('SMTP_PASSWORD', '')
        self.from_email = from_email
        self.conn: Optional[asyncpg.Connection] = None

    async def connect(self):
        """Stelle Datenbankverbindung her"""
        if not self.conn or self.conn.is_closed():
            self.conn = await asyncpg.connect(self.db_url)
            logger.info("Archive Monitor: Datenbankverbindung hergestellt")

    async def disconnect(self):
        """Trenne Datenbankverbindung"""
        if self.conn and not self.conn.is_closed():
            await self.conn.close()
            logger.info("Archive Monitor: Datenbankverbindung getrennt")

    # =========================================================================
    # ARCHIVIERUNGS-STATUS PRÜFUNG
    # =========================================================================

    async def check_archiving_status(self, tenant_id: str) -> Dict:
        """
        Prüft ob Archivierung für Tenant aktuell ist

        Args:
            tenant_id: UUID des Tenants

        Returns:
            Dict mit Status-Informationen:
            {
                'is_current': bool,
                'last_archive_date': date,
                'days_overdue': int,
                'tables': {
                    'zeiteintrag': {'last_archived': date, 'record_count': int},
                    'antrag': {...},
                    'arbeitszeitkonto': {...}
                }
            }
        """
        await self.connect()

        try:
            # Hole letzte Archivierungs-Metadaten
            query = """
                SELECT
                    table_name,
                    archive_date,
                    record_count,
                    status
                FROM archive_metadata
                WHERE tenant_id = $1
                ORDER BY archive_date DESC
            """
            rows = await self.conn.fetch(query, tenant_id)

            # Gruppiere nach Tabelle
            tables = {}
            last_archive_date = None

            for row in rows:
                if row['table_name'] not in tables:
                    tables[row['table_name']] = {
                        'last_archived': row['archive_date'],
                        'record_count': row['record_count'],
                        'status': row['status']
                    }

                if last_archive_date is None or row['archive_date'] > last_archive_date:
                    last_archive_date = row['archive_date']

            # Berechne ob überfällig
            is_current = True
            days_overdue = 0

            if last_archive_date:
                days_since = (date.today() - last_archive_date).days

                # Wenn letzte Archivierung >45 Tage her → überfällig
                if days_since > 45:
                    is_current = False
                    days_overdue = days_since - 30  # Sollte monatlich sein
            else:
                # Keine Archivierung gefunden
                is_current = False
                days_overdue = 999  # Unbekannt

            return {
                'tenant_id': tenant_id,
                'is_current': is_current,
                'last_archive_date': last_archive_date,
                'days_overdue': days_overdue,
                'tables': tables
            }

        except Exception as e:
            logger.error(f"Fehler bei Archivierungs-Status-Prüfung: {e}")
            return {
                'tenant_id': tenant_id,
                'is_current': False,
                'error': str(e)
            }

    async def alert_if_missing(
        self,
        tenant_id: str,
        threshold_days: int = 30
    ) -> bool:
        """
        Sendet Alert wenn Archivierung überfällig

        Args:
            tenant_id: UUID des Tenants
            threshold_days: Alert wenn Archivierung >X Tage überfällig

        Returns:
            True wenn Alert gesendet wurde, False sonst
        """
        status = await self.check_archiving_status(tenant_id)

        if not status['is_current'] and status['days_overdue'] > threshold_days:
            # Hole Tenant-Info
            tenant = await self.conn.fetchrow(
                "SELECT name, slug FROM tenants WHERE id = $1",
                tenant_id
            )

            # Hole Admin-Emails
            admin_emails = await self.get_admin_emails(tenant_id)

            if not admin_emails:
                logger.warning(
                    f"Keine Admin-Emails für Tenant {tenant_id} gefunden"
                )
                return False

            # Sende Email
            subject = f"⚠️ Archivierung überfällig - {tenant['name']}"
            body = self._create_alert_email(
                tenant_name=tenant['name'],
                days_overdue=status['days_overdue'],
                last_archive_date=status['last_archive_date']
            )

            self._send_email(
                to_emails=admin_emails,
                subject=subject,
                body=body
            )

            logger.warning(
                f"Archivierungs-Alert gesendet für Tenant {tenant_id}: "
                f"{status['days_overdue']} Tage überfällig"
            )

            return True

        return False

    # =========================================================================
    # INTEGRITÄTSPRÜFUNG
    # =========================================================================

    async def verify_archive_integrity(self, tenant_id: str) -> Dict:
        """
        Verifiziert Integrität aller Archive via Checksummen

        Args:
            tenant_id: UUID des Tenants

        Returns:
            Dict mit Integritätsstatus für alle Archive-Tabellen
        """
        await self.connect()

        results = {}

        for table_name in ['zeiteintrag', 'antrag', 'arbeitszeitkonto']:
            try:
                query = """
                    SELECT * FROM verify_archive_integrity($1, $2)
                """
                result = await self.conn.fetchrow(query, tenant_id, table_name)

                results[table_name] = {
                    'is_valid': result['is_valid'],
                    'expected_checksum': result['expected_checksum'],
                    'actual_checksum': result['actual_checksum'],
                    'message': result['message']
                }

                if not result['is_valid']:
                    logger.error(
                        f"INTEGRITÄTSFEHLER für Tenant {tenant_id}, "
                        f"Tabelle {table_name}: {result['message']}"
                    )

                    # CRITICAL Alert senden
                    await self.alert_integrity_failure(tenant_id, table_name, result)

            except Exception as e:
                logger.error(
                    f"Fehler bei Integritätsprüfung für {table_name}: {e}"
                )
                results[table_name] = {
                    'is_valid': False,
                    'error': str(e)
                }

        return results

    async def alert_integrity_failure(
        self,
        tenant_id: str,
        table_name: str,
        integrity_result: Dict
    ):
        """
        Sendet CRITICAL Alert bei Integritätsfehler

        Args:
            tenant_id: UUID des Tenants
            table_name: Betroffene Tabelle
            integrity_result: Ergebnis der Integritätsprüfung
        """
        # Hole Tenant-Info
        tenant = await self.conn.fetchrow(
            "SELECT name FROM tenants WHERE id = $1",
            tenant_id
        )

        # Hole Admin-Emails
        admin_emails = await self.get_admin_emails(tenant_id)

        if not admin_emails:
            logger.error(
                "CRITICAL: Integritätsfehler aber keine Admin-Emails gefunden!"
            )
            return

        # Sende CRITICAL Email
        subject = f"🚨 CRITICAL: Archiv-Integrität fehlgeschlagen - {tenant['name']}"
        body = f"""
        <html>
        <body>
            <h1 style="color: red;">🚨 CRITICAL: Archiv-Integritätsfehler</h1>

            <p><strong>Tenant:</strong> {tenant['name']}</p>
            <p><strong>Tabelle:</strong> {table_name}_archive</p>
            <p><strong>Datum:</strong> {datetime.now(ZoneInfo("Europe/Berlin")).strftime('%d.%m.%Y %H:%M:%S %Z')}</p>

            <h2>Details:</h2>
            <ul>
                <li><strong>Erwartete Checksumme:</strong> {integrity_result['expected_checksum']}</li>
                <li><strong>Tatsächliche Checksumme:</strong> {integrity_result['actual_checksum']}</li>
                <li><strong>Nachricht:</strong> {integrity_result['message']}</li>
            </ul>

            <h2>Sofortmaßnahmen:</h2>
            <ol>
                <li>Restore aus letztem Backup prüfen</li>
                <li>Datenbank-Logs prüfen</li>
                <li>Security-Incident melden</li>
                <li>HGB §257 Compliance gefährdet!</li>
            </ol>

            <p style="color: red; font-weight: bold;">
                ⚠️ DIESE MELDUNG ERFORDERT SOFORTIGE AUFMERKSAMKEIT! ⚠️
            </p>

            <hr>
            <p style="font-size: 12px; color: #666;">
                Rechtliche Hinweise:<br>
                - HGB §257: Aufbewahrung von Unterlagen für 10 Jahre<br>
                - §283b HGB: Freiheitsstrafe bis 2 Jahre bei fehlender Archivierung
            </p>
        </body>
        </html>
        """

        self._send_email(
            to_emails=admin_emails,
            subject=subject,
            body=body,
            is_critical=True
        )

        logger.critical(
            f"CRITICAL Alert gesendet: Integritätsfehler für Tenant {tenant_id}, "
            f"Tabelle {table_name}"
        )

    # =========================================================================
    # BATCH-CHECKS
    # =========================================================================

    async def check_all_tenants(self) -> Dict:
        """
        Prüft Archivierungsstatus für alle aktiven Tenants

        Returns:
            Dict mit Zusammenfassung:
            {
                'total_tenants': int,
                'current': int,
                'overdue': int,
                'alerts_sent': int,
                'integrity_failures': int,
                'tenants': [...]
            }
        """
        await self.connect()

        # Hole alle aktiven Tenants
        tenants = await self.conn.fetch(
            "SELECT id, name FROM tenants WHERE is_active = true"
        )

        results = {
            'total_tenants': len(tenants),
            'current': 0,
            'overdue': 0,
            'alerts_sent': 0,
            'integrity_failures': 0,
            'tenants': []
        }

        for tenant in tenants:
            tenant_id = str(tenant['id'])

            # Prüfe Status
            status = await self.check_archiving_status(tenant_id)

            if status['is_current']:
                results['current'] += 1
            else:
                results['overdue'] += 1

                # Alert senden wenn überfällig
                if await self.alert_if_missing(tenant_id):
                    results['alerts_sent'] += 1

            # Integritätsprüfung
            integrity = await self.verify_archive_integrity(tenant_id)
            for table, result in integrity.items():
                if not result.get('is_valid', False):
                    results['integrity_failures'] += 1

            results['tenants'].append({
                'tenant_id': tenant_id,
                'tenant_name': tenant['name'],
                'status': status,
                'integrity': integrity
            })

        logger.info(
            f"Archiv-Monitoring abgeschlossen: {results['current']}/{results['total_tenants']} aktuell, "
            f"{results['overdue']} überfällig, {results['alerts_sent']} Alerts gesendet"
        )

        return results

    # =========================================================================
    # STATISTIKEN
    # =========================================================================

    async def get_archive_statistics(self, tenant_id: str) -> Dict:
        """
        Holt detaillierte Statistiken über Archive

        Args:
            tenant_id: UUID des Tenants

        Returns:
            Dict mit Statistiken
        """
        await self.connect()

        stats = {}

        # Zeiteinträge
        stats['zeiteintrag'] = await self.conn.fetchrow(
            """
            SELECT
                COUNT(*) as total_count,
                MIN(timestamp) as oldest_entry,
                MAX(timestamp) as newest_entry,
                COUNT(DISTINCT user_id) as unique_users
            FROM zeiteintrag_archive
            WHERE tenant_id = $1
            """,
            tenant_id
        )

        # Anträge
        stats['antrag'] = await self.conn.fetchrow(
            """
            SELECT
                COUNT(*) as total_count,
                MIN(von_datum) as oldest_entry,
                MAX(bis_datum) as newest_entry,
                COUNT(DISTINCT user_id) as unique_users
            FROM antrag_archive
            WHERE tenant_id = $1
            """,
            tenant_id
        )

        # Arbeitszeitkonten
        stats['arbeitszeitkonto'] = await self.conn.fetchrow(
            """
            SELECT
                COUNT(*) as total_count,
                MIN(monat) as oldest_entry,
                MAX(monat) as newest_entry,
                COUNT(DISTINCT user_id) as unique_users,
                SUM(überstunden) as total_überstunden
            FROM arbeitszeitkonto_archive
            WHERE tenant_id = $1
            """,
            tenant_id
        )

        # Archivierungs-Historie
        stats['archiving_history'] = await self.conn.fetch(
            """
            SELECT
                archive_date,
                table_name,
                record_count,
                status
            FROM archive_metadata
            WHERE tenant_id = $1
            ORDER BY archive_date DESC
            LIMIT 12
            """,
            tenant_id
        )

        return stats

    # =========================================================================
    # HELPER FUNCTIONS
    # =========================================================================

    async def get_admin_emails(self, tenant_id: str) -> List[str]:
        """Hole Email-Adressen aller Admins eines Tenants"""
        query = """
            SELECT email
            FROM mitarbeiter
            WHERE tenant_id = $1
              AND rolle = 'admin'
              AND is_active = true
        """
        rows = await self.conn.fetch(query, tenant_id)
        return [row['email'] for row in rows]

    def _send_email(
        self,
        to_emails: List[str],
        subject: str,
        body: str,
        is_critical: bool = False
    ):
        """
        Sendet Email

        Args:
            to_emails: Liste von Email-Adressen
            subject: Email-Betreff
            body: Email-Body (HTML)
            is_critical: Wenn True, wird Email mit hoher Priorität gesendet
        """
        try:
            msg = MIMEMultipart()
            msg['From'] = self.from_email
            msg['To'] = ', '.join(to_emails)
            msg['Subject'] = subject

            if is_critical:
                msg['X-Priority'] = '1'
                msg['Importance'] = 'high'

            msg.attach(MIMEText(body, 'html'))

            # Email senden
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                if self.smtp_user and self.smtp_password:
                    server.starttls()
                    server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)

            logger.info(f"Email gesendet an: {', '.join(to_emails)}")

        except Exception as e:
            logger.error(f"Fehler beim Senden der Email: {e}")

    def _create_alert_email(
        self,
        tenant_name: str,
        days_overdue: int,
        last_archive_date: Optional[date]
    ) -> str:
        """Erstellt HTML für Archivierungs-Alert Email"""
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                .warning {{ color: orange; font-weight: bold; }}
                .info {{ background-color: #f0f0f0; padding: 10px; margin: 10px 0; }}
            </style>
        </head>
        <body>
            <h1 class="warning">⚠️ Archivierung überfällig</h1>

            <p><strong>Tenant:</strong> {tenant_name}</p>
            <p><strong>Datum:</strong> {datetime.now(ZoneInfo("Europe/Berlin")).strftime('%d.%m.%Y %H:%M:%S %Z')}</p>

            <div class="info">
                <h2>Status:</h2>
                <ul>
                    <li><strong>Tage überfällig:</strong> {days_overdue}</li>
                    <li><strong>Letzte Archivierung:</strong> {last_archive_date or 'Unbekannt'}</li>
                </ul>
            </div>

            <h2>Handlungsempfehlung:</h2>
            <ol>
                <li>Prüfen Sie die Cron-Job Konfiguration</li>
                <li>Führen Sie manuelle Archivierung durch wenn nötig</li>
                <li>Kontaktieren Sie DevOps wenn Problem weiterhin besteht</li>
            </ol>

            <p>
                Automatische Archivierung sollte monatlich laufen.
                Wenn dies nicht der Fall ist, kann dies zu <strong>HGB §257 Compliance-Problemen</strong> führen.
            </p>

            <hr>
            <p style="font-size: 12px; color: #666;">
                Rechtliche Hinweise:<br>
                - HGB §257: Aufbewahrung von Unterlagen für 10 Jahre<br>
                - §283b HGB: Freiheitsstrafe bis 2 Jahre bei fehlender Archivierung
            </p>
        </body>
        </html>
        """
        return html


# =============================================================================
# CLI für manuelle Checks
# =============================================================================

async def main():
    """CLI Entry Point für manuelle Monitoring-Checks"""
    import argparse
    import sys
    from pprint import pprint

    parser = argparse.ArgumentParser(
        description='TimeStamps Archive Monitoring'
    )
    parser.add_argument(
        '--db-url',
        type=str,
        required=True,
        help='Datenbank-URL'
    )
    parser.add_argument(
        '--tenant-id',
        type=str,
        help='Nur diesen Tenant prüfen (UUID)'
    )
    parser.add_argument(
        '--check-integrity',
        action='store_true',
        help='Integritätsprüfung durchführen'
    )

    args = parser.parse_args()

    monitor = ArchiveMonitor(db_url=args.db_url)

    try:
        await monitor.connect()

        if args.tenant_id:
            # Single tenant check
            print(f"\nPrüfe Tenant: {args.tenant_id}\n")

            status = await monitor.check_archiving_status(args.tenant_id)
            print("Status:")
            pprint(status)

            if args.check_integrity:
                print("\nIntegritätsprüfung:")
                integrity = await monitor.verify_archive_integrity(args.tenant_id)
                pprint(integrity)

        else:
            # All tenants check
            print("\nPrüfe alle Tenants...\n")
            results = await monitor.check_all_tenants()

            print("\n" + "="*60)
            print("ZUSAMMENFASSUNG")
            print("="*60)
            print(f"Gesamt Tenants: {results['total_tenants']}")
            print(f"Aktuell: {results['current']}")
            print(f"Überfällig: {results['overdue']}")
            print(f"Alerts gesendet: {results['alerts_sent']}")
            print(f"Integritätsfehler: {results['integrity_failures']}")
            print("="*60)

    except Exception as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        sys.exit(1)

    finally:
        await monitor.disconnect()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
