"""
TimeStamps Backend - Export Service (Job-Lifecycle, GoBD/Betriebsprüfung)

Orchestriert Export-Jobs: Anlegen, Verarbeiten, Archivieren, Signieren.
Die Inhaltserzeugung (Daten/CSV/XML/Dateien/Prüfsummen) liegt in
export_generators.py (Single Responsibility).

Sicherheit: get_job/get_export_history sind tenant-scoped; die
export_*-Methoden werden nur nach Ownership-Check im Router aufgerufen.
"""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, List
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.export_models import ExportJob, ExportProtokoll, ArchivierterExport
from app.schemas.export import ArchivierterExportCreate
from app.services.export_generators import ExportGenerators

logger = logging.getLogger(__name__)

# Exporttyp -> (Template-Name, Generator-Methode)
EXPORT_TYPEN = {
    "SV_PRUEFUNG": ("sv_pruefung_template", "generate_sv_data"),
    "LOHNSTEUER": ("lohnsteuer_template", "generate_lohnsteuer_data"),
    "FKS_ZOLL": ("fks_zoll_template", "generate_fks_zoll_data"),
}


class ExportService:
    """Verwaltung von GoBD-konformen Exporten für Betriebsprüfungen."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.generators = ExportGenerators(db)

    # === Job-Lifecycle ===

    async def create_export_job(
        self, tenant_id: UUID, export_type: str,
        from_date: datetime, to_date: datetime, format: str,
    ) -> ExportJob:
        """Legt einen Export-Job (PENDING) an und protokolliert die Erstellung."""
        export_job = ExportJob(
            tenant_id=tenant_id,
            export_typ=export_type,
            zeitraum_von=from_date,
            zeitraum_bis=to_date,
            format=format,
        )
        self.db.add(export_job)
        await self.db.commit()
        await self.db.refresh(export_job)

        await self._log_export_action(
            export_job.id, "EXPORT_ERSTELLT",
            {"export_typ": export_type, "zeitraum": f"{from_date} - {to_date}", "format": format},
        )
        logger.info(f"Export-Job {export_job.id} erstellt für Tenant {tenant_id}")
        return export_job

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> Optional[ExportJob]:
        """Holt einen Export-Job strikt tenant-scoped (Cross-Tenant-IDOR-Schutz)."""
        result = await self.db.execute(
            select(ExportJob).where(
                ExportJob.id == job_id,
                ExportJob.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_export_history(self, tenant_id: UUID) -> List[ExportJob]:
        """Export-Historie des Mandanten (neueste zuerst)."""
        result = await self.db.execute(
            select(ExportJob)
            .where(ExportJob.tenant_id == tenant_id)
            .order_by(ExportJob.erstellt_am.desc())
        )
        return result.scalars().all()

    async def _run_export(self, job_id: UUID, export_typ: str) -> str:
        """Generiert Daten + Datei + Prüfsumme und protokolliert den Ausgang."""
        result = await self.db.execute(select(ExportJob).where(ExportJob.id == job_id))
        export_job = result.scalar_one_or_none()
        if not export_job:
            raise ValueError(f"Export-Job {job_id} nicht gefunden")

        await self._update_job_status(job_id, "PROCESSING")
        try:
            template, generator_name = EXPORT_TYPEN[export_typ]
            generator = getattr(self.generators, generator_name)
            data = await generator(
                export_job.tenant_id, export_job.zeitraum_von, export_job.zeitraum_bis
            )

            if export_job.format == "CSV":
                content = await self.generators.generate_csv(data, template)
                extension = ".csv"
            else:
                content = await self.generators.generate_xml(data, template)
                extension = ".xml"

            file_path = await self.generators.save_export_file(export_job, content, extension)
            checksum = await self.generators.calculate_checksum(file_path)

            export_job.datei_pfad = file_path
            export_job.pruefsumme_sha256 = checksum
            await self.db.commit()

            await self._log_export_action(
                job_id, f"{export_typ}_ABGESCHLOSSEN",
                {"datei": file_path, "pruefsumme": checksum},
            )
            logger.info(f"{export_typ} Export {job_id} abgeschlossen: {file_path}")
            return file_path
        except Exception as e:
            await self.db.rollback()
            await self._update_job_status(job_id, "FAILED")
            await self._log_export_action(job_id, f"{export_typ}_FEHLER", {"fehler": str(e)})
            logger.error(f"Fehler bei {export_typ} Export {job_id}: {e}")
            raise

    async def export_sv_pruefung(self, job_id: UUID) -> str:
        """SV-Prüfung Export für DRV (Deutsche Rentenversicherung)."""
        return await self._run_export(job_id, "SV_PRUEFUNG")

    async def export_lohnsteuer(self, job_id: UUID) -> str:
        """Lohnsteuer-Prüfung Export für Finanzamt."""
        return await self._run_export(job_id, "LOHNSTEUER")

    async def export_fks_zoll(self, job_id: UUID) -> str:
        """FKS/Zoll Export für Schwarzarbeitsprüfung."""
        return await self._run_export(job_id, "FKS_ZOLL")

    # === Archivierung / Signatur ===

    async def archive_export(self, job_id: UUID, filepath: str) -> ArchivierterExport:
        """Archiviert einen Export mit Aufbewahrungsfrist (10 Jahre, GoBD)."""
        aufbewahrungsfrist = datetime.now(timezone.utc) + timedelta(days=365 * 10)
        archiv_data = ArchivierterExportCreate(
            export_job_id=job_id,
            archiv_pfad=filepath,
            aufbewahrungsfrist_bis=aufbewahrungsfrist,
        )
        archiv = ArchivierterExport(**archiv_data.model_dump())
        self.db.add(archiv)
        await self.db.commit()
        await self.db.refresh(archiv)

        await self._update_job_status(job_id, "COMPLETED")
        await self._log_export_action(
            job_id, "EXPORT_ARCHIVIERT",
            {"archiv_pfad": filepath, "aufbewahrungsfrist_bis": aufbewahrungsfrist.isoformat()},
        )
        logger.info(f"Export {job_id} archiviert mit Aufbewahrungsfrist bis {aufbewahrungsfrist}")
        return archiv

    async def sign_export(self, job_id: UUID) -> str:
        """Prüfsummen-basierte 'Signatur' (vereinfacht; echte Signatur: BP-022 offen)."""
        result = await self.db.execute(select(ExportJob).where(ExportJob.id == job_id))
        export_job = result.scalar_one_or_none()
        if not export_job or not export_job.datei_pfad:
            raise ValueError(f"Export-Job {job_id} oder Datei nicht gefunden")

        file_checksum = await self.generators.calculate_checksum(export_job.datei_pfad)

        result = await self.db.execute(
            select(ArchivierterExport).where(ArchivierterExport.export_job_id == job_id)
        )
        archiv = result.scalar_one_or_none()
        if archiv:
            archiv.signatur = file_checksum
            archiv.signiert_am = datetime.now(timezone.utc)
            await self.db.commit()

        await self._log_export_action(job_id, "EXPORT_SIGNIERT", {"signatur": file_checksum})
        logger.info(f"Export {job_id} signiert")
        return file_checksum

    # === Kompatibilitäts-Delegaten (Tests/Bestandsaufrufer) ===

    async def generate_csv(self, data, template: str) -> bytes:
        return await self.generators.generate_csv(data, template)

    async def generate_xml(self, data, template: str) -> bytes:
        return await self.generators.generate_xml(data, template)

    async def calculate_checksum(self, data) -> str:
        return await self.generators.calculate_checksum(data)

    async def _save_export_file(self, export_job: ExportJob, content: bytes, extension: str) -> str:
        return await self.generators.save_export_file(export_job, content, extension)

    # === Private Hilfsmethoden ===

    async def _update_job_status(self, job_id: UUID, status: str):
        await self.db.execute(
            update(ExportJob).where(ExportJob.id == job_id).values(status=status)
        )
        await self.db.commit()

    async def _log_export_action(self, export_job_id: UUID, aktion: str, details: dict):
        protokoll = ExportProtokoll(
            export_job_id=export_job_id, aktion=aktion, details=details
        )
        self.db.add(protokoll)
        await self.db.commit()
