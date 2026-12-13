#!/usr/bin/env python3
"""
TimeStamps - Audit Log Integrity Check Cronjob
Läuft täglich um 3:00 AM und prüft die Integrität der Audit-Logs

Usage:
    # Täglicher Check (alle Tenants)
    python audit_integrity_check.py

    # Check für bestimmten Tenant
    python audit_integrity_check.py --tenant-id=abc-123

    # Forensischer Export
    python audit_integrity_check.py --export --tenant-id=abc-123

    # Dry-run (keine Alerts senden)
    python audit_integrity_check.py --dry-run

Setup Cronjob:
    # Täglich um 3:00 AM
    0 3 * * * /usr/bin/python3 /path/to/audit_integrity_check.py >> /var/log/timestamps/audit_check.log 2>&1
"""
import asyncio
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.services.audit_monitoring import audit_monitor, export_forensic_evidence_for_tenant
from app.core.database import get_db_connection
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('/var/log/timestamps/audit_integrity_check.log')
    ]
)
logger = logging.getLogger(__name__)


async def check_single_tenant(tenant_id: str) -> dict:
    """
    Prüft Integrität für einen einzelnen Tenant

    Args:
        tenant_id: UUID des Tenants

    Returns:
        Dict mit Ergebnis
    """
    logger.info(f"Checking integrity for tenant: {tenant_id}")

    async with get_db_connection() as conn:
        # Get tenant info
        tenant = await conn.fetchrow("""
            SELECT name, slug FROM tenants WHERE id = $1
        """, tenant_id)

        if not tenant:
            logger.error(f"Tenant {tenant_id} not found")
            return {
                "tenant_id": tenant_id,
                "status": "ERROR",
                "error": "Tenant not found"
            }

        # Run health check
        health = await conn.fetchrow("""
            SELECT * FROM audit_log_health_check($1)
        """, tenant_id)

        result = {
            "tenant_id": tenant_id,
            "tenant_name": tenant['name'],
            "tenant_slug": tenant['slug'],
            "total_entries": health['total_entries'],
            "valid_entries": health['valid_entries'],
            "invalid_entries": health['invalid_entries'],
            "integrity_percentage": float(health['integrity_percentage'])
        }

        if health['invalid_entries'] > 0:
            # TAMPERING DETECTED!
            first_tampered = await conn.fetchval("""
                SELECT find_first_tampered_entry($1)
            """, tenant_id)

            result["status"] = "CRITICAL"
            result["first_tampered_entry"] = str(first_tampered)

            logger.critical(
                f"🚨 TAMPERING DETECTED for tenant {tenant['name']}!",
                extra={
                    "tenant_id": tenant_id,
                    "invalid_entries": health['invalid_entries'],
                    "first_tampered": str(first_tampered)
                }
            )

            # Send alert (unless dry-run)
            if not args.dry_run:
                await audit_monitor.alert_on_tampering(
                    tenant_id=tenant_id,
                    tenant_name=tenant['name'],
                    invalid_entries=health['invalid_entries'],
                    first_tampered_entry=first_tampered
                )
        else:
            result["status"] = "OK"
            logger.info(
                f"✅ Audit log integrity OK for tenant {tenant['name']} "
                f"({health['total_entries']} entries)"
            )

        return result


async def check_all_tenants() -> dict:
    """
    Prüft Integrität für alle aktiven Tenants

    Returns:
        Summary-Dict
    """
    logger.info("Starting audit log integrity check for all tenants...")

    result = await audit_monitor.check_integrity_daily()

    # Log summary
    logger.info(
        f"✅ Daily integrity check completed: "
        f"{result['tenants_ok']}/{result['tenants_checked']} OK"
    )

    if result['tenants_with_issues'] > 0:
        logger.critical(
            f"🚨 {result['tenants_with_issues']} tenant(s) with integrity issues!"
        )

    return result


async def export_forensic(tenant_id: str, output_dir: Optional[Path] = None):
    """
    Erstellt forensischen Export für einen Tenant

    Args:
        tenant_id: UUID des Tenants
        output_dir: Zielverzeichnis (default: ./forensic_exports)
    """
    logger.info(f"Creating forensic export for tenant: {tenant_id}")

    if output_dir is None:
        output_dir = Path(__file__).parent.parent / "forensic_exports"

    try:
        export_path = await export_forensic_evidence_for_tenant(
            tenant_id=tenant_id,
            output_dir=output_dir
        )

        logger.info(f"✅ Forensic export created: {export_path}")
        print(f"\nForensic export created: {export_path}")

        return {
            "status": "OK",
            "export_path": str(export_path)
        }

    except Exception as e:
        logger.error(f"❌ Forensic export failed: {str(e)}", exc_info=True)
        return {
            "status": "ERROR",
            "error": str(e)
        }


async def main():
    """Main function"""
    start_time = datetime.utcnow()

    logger.info("=" * 80)
    logger.info("TIMESTAMPS - AUDIT LOG INTEGRITY CHECK")
    logger.info(f"Started at: {start_time.isoformat()}")
    logger.info("=" * 80)

    try:
        if args.export:
            # Forensic export mode
            if not args.tenant_id:
                logger.error("--tenant-id required for forensic export")
                sys.exit(1)

            result = await export_forensic(
                tenant_id=args.tenant_id,
                output_dir=Path(args.output_dir) if args.output_dir else None
            )

        elif args.tenant_id:
            # Single tenant check
            result = await check_single_tenant(args.tenant_id)

        else:
            # Check all tenants (default)
            result = await check_all_tenants()

        # Save result to JSON
        result_file = Path(__file__).parent.parent / "logs" / f"audit_check_{start_time.strftime('%Y%m%d_%H%M%S')}.json"
        result_file.parent.mkdir(parents=True, exist_ok=True)

        with open(result_file, 'w') as f:
            json.dump(result, f, indent=2, default=str)

        logger.info(f"Result saved to: {result_file}")

        # Print summary
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        print(json.dumps(result, indent=2, default=str))
        print("=" * 80)

        # Exit code
        if isinstance(result, dict):
            if result.get('status') == 'CRITICAL':
                sys.exit(1)  # Non-zero exit code for critical issues
            elif result.get('tenants_with_issues', 0) > 0:
                sys.exit(1)

        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ Audit integrity check failed: {str(e)}", exc_info=True)
        sys.exit(1)

    finally:
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        logger.info(f"Completed in {duration:.2f} seconds")
        logger.info("=" * 80)


if __name__ == "__main__":
    # Parse arguments
    parser = argparse.ArgumentParser(
        description="TimeStamps Audit Log Integrity Check",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        '--tenant-id',
        type=str,
        help='Check specific tenant only (UUID)'
    )

    parser.add_argument(
        '--export',
        action='store_true',
        help='Create forensic export (requires --tenant-id)'
    )

    parser.add_argument(
        '--output-dir',
        type=str,
        help='Output directory for forensic export (default: ./forensic_exports)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Dry-run mode (no alerts sent)'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Verbose logging'
    )

    args = parser.parse_args()

    # Set log level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Run main
    asyncio.run(main())
