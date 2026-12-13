#!/usr/bin/env python3
"""
TimeStamps - Automatische Archivierung alter Daten
==================================================

RECHTLICHE GRUNDLAGE:
- HGB §257: Aufbewahrung von Unterlagen für 10 Jahre
- §283b HGB: Freiheitsstrafe bis 2 Jahre bei fehlender Archivierung
- DSGVO Art. 17: Recht auf Löschung nach Aufbewahrungsfrist

FUNKTIONALITÄT:
1. Archiviert Daten älter als 1 Jahr
2. Löscht Archive älter als 10 Jahre
3. Sendet Report an Admins
4. Erstellt Audit-Log

USAGE:
    python archive_old_data.py [--dry-run] [--tenant-id UUID]

CRONJOB:
    # Monatlich am 1. Tag des Monats um 2:00 AM
    0 2 1 * * /usr/bin/python3 /path/to/archive_old_data.py >> /var/log/timestamps/archive.log 2>&1
"""

import asyncio
import asyncpg
import argparse
import logging
import sys
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional
from pathlib import Path
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.getenv('ARCHIVE_LOG_FILE', './archive.log')),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Konfiguration
DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'postgresql://postgres:postgres@localhost:5432/zeiterfassung'
)
SMTP_SERVER = os.getenv('SMTP_SERVER', 'localhost')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER', '')
SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
FROM_EMAIL = os.getenv('FROM_EMAIL', 'noreply@example.com')


class ArchiveManager:
    """Verwaltet die Archivierung und Löschung alter Daten"""

    def __init__(self, db_url: str, dry_run: bool = False):
        self.db_url = db_url
        self.dry_run = dry_run
        self.conn: Optional[asyncpg.Connection] = None
        self.results: Dict = {
            'archived': {},
            'deleted': {},
            'errors': [],
            'start_time': datetime.now(),
            'end_time': None
        }

    async def connect(self):
        """Verbindung zur Datenbank herstellen"""
        try:
            self.conn = await asyncpg.connect(self.db_url)
            logger.info("Datenbankverbindung erfolgreich hergestellt")
        except Exception as e:
            logger.error(f"Fehler bei Datenbankverbindung: {e}")
            raise

    async def disconnect(self):
        """Verbindung zur Datenbank trennen"""
        if self.conn:
            await self.conn.close()
            logger.info("Datenbankverbindung geschlossen")

    async def get_active_tenants(self) -> List[Dict]:
        """Hole alle aktiven Tenants"""
        query = """
            SELECT id, name, slug
            FROM tenants
            WHERE is_active = true
            ORDER BY name
        """
        rows = await self.conn.fetch(query)
        return [dict(row) for row in rows]

    async def archive_tenant_data(self, tenant_id: str, cutoff_date: date) -> Dict:
        """
        Archiviert Daten für einen Tenant

        Args:
            tenant_id: UUID des Tenants
            cutoff_date: Datum - Daten älter als dieses Datum werden archiviert

        Returns:
            Dict mit Archivierungsergebnissen
        """
        logger.info(f"Starte Archivierung für Tenant {tenant_id} (cutoff: {cutoff_date})")

        if self.dry_run:
            logger.info("DRY RUN - Keine tatsächlichen Änderungen")
            return {
                'tenant_id': tenant_id,
                'status': 'dry_run',
                'tables': []
            }

        try:
            # Rufe Archive-Funktion auf
            query = """
                SELECT * FROM archive_old_data($1, $2)
            """
            results = await self.conn.fetch(query, tenant_id, cutoff_date)

            archive_results = []
            for row in results:
                result = {
                    'table_name': row['table_name'],
                    'archived_count': row['archived_count'],
                    'status': row['status'],
                    'error_message': row['error_message']
                }
                archive_results.append(result)

                if row['status'] == 'completed':
                    logger.info(
                        f"  ✓ {row['table_name']}: {row['archived_count']} Datensätze archiviert"
                    )
                else:
                    logger.error(
                        f"  ✗ {row['table_name']}: Fehler - {row['error_message']}"
                    )
                    self.results['errors'].append({
                        'tenant_id': tenant_id,
                        'table': row['table_name'],
                        'error': row['error_message']
                    })

            return {
                'tenant_id': tenant_id,
                'status': 'completed',
                'tables': archive_results
            }

        except Exception as e:
            logger.error(f"Fehler bei Archivierung für Tenant {tenant_id}: {e}")
            self.results['errors'].append({
                'tenant_id': tenant_id,
                'error': str(e)
            })
            return {
                'tenant_id': tenant_id,
                'status': 'failed',
                'error': str(e)
            }

    async def delete_old_archives(self, tenant_id: str, retention_years: int = 10) -> Dict:
        """
        Löscht Archive älter als retention_years (HGB §257)

        Args:
            tenant_id: UUID des Tenants
            retention_years: Anzahl Jahre (Standard: 10)

        Returns:
            Dict mit Löschergebnissen
        """
        logger.info(
            f"Starte 10-Jahres-Löschung für Tenant {tenant_id} (Retention: {retention_years} Jahre)"
        )

        if self.dry_run:
            logger.info("DRY RUN - Keine tatsächlichen Löschungen")
            return {
                'tenant_id': tenant_id,
                'status': 'dry_run',
                'tables': []
            }

        try:
            # Rufe Lösch-Funktion auf
            query = """
                SELECT * FROM delete_old_archived_data($1, $2)
            """
            results = await self.conn.fetch(query, tenant_id, retention_years)

            delete_results = []
            for row in results:
                result = {
                    'table_name': row['table_name'],
                    'deleted_count': row['deleted_count'],
                    'cutoff_date': row['cutoff_date'].isoformat()
                }
                delete_results.append(result)

                logger.info(
                    f"  ✓ {row['table_name']}: {row['deleted_count']} Datensätze gelöscht "
                    f"(älter als {row['cutoff_date']})"
                )

            return {
                'tenant_id': tenant_id,
                'status': 'completed',
                'tables': delete_results
            }

        except Exception as e:
            logger.error(f"Fehler bei 10-Jahres-Löschung für Tenant {tenant_id}: {e}")
            self.results['errors'].append({
                'tenant_id': tenant_id,
                'operation': 'deletion',
                'error': str(e)
            })
            return {
                'tenant_id': tenant_id,
                'status': 'failed',
                'error': str(e)
            }

    async def verify_archive_integrity(self, tenant_id: str) -> Dict:
        """
        Verifiziert Integrität der Archive via Checksumme

        Args:
            tenant_id: UUID des Tenants

        Returns:
            Dict mit Integritätsprüfungsergebnissen
        """
        try:
            query = """
                SELECT * FROM verify_archive_integrity($1, 'zeiteintrag')
            """
            result = await self.conn.fetchrow(query, tenant_id)

            if result['is_valid']:
                logger.info(f"  ✓ Archiv-Integrität für Tenant {tenant_id} bestätigt")
            else:
                logger.error(
                    f"  ✗ Archiv-Integrität FEHLER für Tenant {tenant_id}: {result['message']}"
                )
                self.results['errors'].append({
                    'tenant_id': tenant_id,
                    'operation': 'integrity_check',
                    'error': result['message']
                })

            return {
                'tenant_id': tenant_id,
                'is_valid': result['is_valid'],
                'message': result['message']
            }

        except Exception as e:
            logger.error(f"Fehler bei Integritätsprüfung für Tenant {tenant_id}: {e}")
            return {
                'tenant_id': tenant_id,
                'is_valid': False,
                'error': str(e)
            }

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

    async def send_report_email(self, tenant_id: str, tenant_name: str, results: Dict):
        """Sende Report-Email an Admins"""
        try:
            admin_emails = await self.get_admin_emails(tenant_id)
            if not admin_emails:
                logger.warning(f"Keine Admin-Emails für Tenant {tenant_id} gefunden")
                return

            # Email-Inhalt erstellen
            subject = f"TimeStamps Archivierungs-Report - {tenant_name}"
            body = self._create_email_body(tenant_name, results)

            msg = MIMEMultipart()
            msg['From'] = FROM_EMAIL
            msg['To'] = ', '.join(admin_emails)
            msg['Subject'] = subject

            msg.attach(MIMEText(body, 'html'))

            # Email senden
            if not self.dry_run:
                with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
                    if SMTP_USER and SMTP_PASSWORD:
                        server.starttls()
                        server.login(SMTP_USER, SMTP_PASSWORD)
                    server.send_message(msg)

                logger.info(f"Report-Email gesendet an: {', '.join(admin_emails)}")
            else:
                logger.info(f"DRY RUN - Email würde gesendet an: {', '.join(admin_emails)}")

        except Exception as e:
            logger.error(f"Fehler beim Senden der Report-Email: {e}")

    def _create_email_body(self, tenant_name: str, results: Dict) -> str:
        """Erstellt HTML-Email-Body"""
        archived_html = ""
        for table in results.get('archived', {}).get('tables', []):
            archived_html += f"""
                <tr>
                    <td>{table['table_name']}</td>
                    <td>{table['archived_count']}</td>
                    <td>{table['status']}</td>
                </tr>
            """

        deleted_html = ""
        for table in results.get('deleted', {}).get('tables', []):
            deleted_html += f"""
                <tr>
                    <td>{table['table_name']}</td>
                    <td>{table['deleted_count']}</td>
                    <td>{table['cutoff_date']}</td>
                </tr>
            """

        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #4CAF50; color: white; }}
                .success {{ color: green; }}
                .error {{ color: red; }}
            </style>
        </head>
        <body>
            <h1>TimeStamps Archivierungs-Report</h1>
            <p><strong>Tenant:</strong> {tenant_name}</p>
            <p><strong>Datum:</strong> {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}</p>

            <h2>Archivierte Daten (älter als 1 Jahr)</h2>
            <table>
                <tr>
                    <th>Tabelle</th>
                    <th>Anzahl Datensätze</th>
                    <th>Status</th>
                </tr>
                {archived_html}
            </table>

            <h2>Gelöschte Archive (älter als 10 Jahre - HGB §257)</h2>
            <table>
                <tr>
                    <th>Tabelle</th>
                    <th>Anzahl Datensätze</th>
                    <th>Cutoff-Datum</th>
                </tr>
                {deleted_html}
            </table>

            <hr>
            <p style="font-size: 12px; color: #666;">
                <strong>Rechtliche Hinweise:</strong><br>
                - HGB §257: Aufbewahrung von Unterlagen für 10 Jahre<br>
                - §283b HGB: Freiheitsstrafe bis 2 Jahre bei fehlender Archivierung<br>
                - DSGVO Art. 17: Recht auf Löschung nach Aufbewahrungsfrist
            </p>
        </body>
        </html>
        """
        return html

    async def run(self, tenant_id: Optional[str] = None):
        """
        Hauptfunktion: Führt Archivierung und Löschung durch

        Args:
            tenant_id: Optional - Nur diesen Tenant archivieren
        """
        await self.connect()

        try:
            # Hole Tenants
            if tenant_id:
                tenants = [{'id': tenant_id, 'name': 'Specified Tenant', 'slug': ''}]
            else:
                tenants = await self.get_active_tenants()

            logger.info(f"Starte Archivierung für {len(tenants)} Tenant(s)")

            # Cutoff-Datum: 1 Jahr alt
            cutoff_date = (datetime.now() - timedelta(days=365)).date()

            for tenant in tenants:
                tenant_id = tenant['id']
                tenant_name = tenant['name']

                logger.info(f"\n{'='*60}")
                logger.info(f"Tenant: {tenant_name} ({tenant_id})")
                logger.info(f"{'='*60}")

                # 1. Archivierung
                archived = await self.archive_tenant_data(tenant_id, cutoff_date)
                self.results['archived'][tenant_id] = archived

                # 2. 10-Jahres-Löschung
                deleted = await self.delete_old_archives(tenant_id, retention_years=10)
                self.results['deleted'][tenant_id] = deleted

                # 3. Integritätsprüfung
                await self.verify_archive_integrity(tenant_id)

                # 4. Report-Email senden
                await self.send_report_email(
                    tenant_id,
                    tenant_name,
                    {
                        'archived': archived,
                        'deleted': deleted
                    }
                )

            self.results['end_time'] = datetime.now()
            duration = self.results['end_time'] - self.results['start_time']

            logger.info(f"\n{'='*60}")
            logger.info(f"Archivierung abgeschlossen")
            logger.info(f"Dauer: {duration}")
            logger.info(f"Fehler: {len(self.results['errors'])}")
            logger.info(f"{'='*60}")

            # Ergebnisse speichern
            self._save_results()

        except Exception as e:
            logger.error(f"Kritischer Fehler bei Archivierung: {e}")
            raise

        finally:
            await self.disconnect()

    def _save_results(self):
        """Speichere Ergebnisse als JSON"""
        results_dir = Path('/var/log/timestamps/archive_results')
        results_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = results_dir / f"archive_results_{timestamp}.json"

        with open(filename, 'w') as f:
            json.dump(self.results, f, indent=2, default=str)

        logger.info(f"Ergebnisse gespeichert: {filename}")


async def main():
    """Main Entry Point"""
    parser = argparse.ArgumentParser(
        description='TimeStamps - Automatische Archivierung alter Daten'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Simuliere Archivierung ohne tatsächliche Änderungen'
    )
    parser.add_argument(
        '--tenant-id',
        type=str,
        help='Nur diesen Tenant archivieren (UUID)'
    )
    parser.add_argument(
        '--db-url',
        type=str,
        default=DATABASE_URL,
        help='Datenbank-URL (überschreibt Umgebungsvariable)'
    )

    args = parser.parse_args()

    manager = ArchiveManager(db_url=args.db_url, dry_run=args.dry_run)

    try:
        await manager.run(tenant_id=args.tenant_id)
    except Exception as e:
        logger.error(f"Archivierung fehlgeschlagen: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
