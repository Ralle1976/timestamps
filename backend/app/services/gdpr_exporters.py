"""
TimeStamps Backend - GDPR Export-Formatter (Art. 15 DSGVO)

JSON/CSV/PDF-Exporter + Facade, extrahiert aus gdpr_export.py
(Single Responsibility: dort sammelt der Service die Daten).
CSV-Zellen werden gegen Formula-Injection gehaertet.
"""
from typing import Optional, List
from datetime import datetime, timezone
from uuid import UUID
import json
import csv
import io
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gdpr_schemas import (
    GDPRUserData,
    GDPRExportFormat,
    GDPRDataCategory,
)
from app.services.export_generators import sanitize_csv_value

logger = structlog.get_logger()


# =============================================================================
# EXPORT FORMATTERS
# =============================================================================


class JSONExporter:
    """Exportiert GDPR-Daten als JSON"""

    @staticmethod
    def export(data: GDPRUserData) -> bytes:
        """
        Exportiert als JSON (maschinenlesbar)

        Returns:
            bytes: JSON als UTF-8 bytes
        """
        data.export_format = "json"
        json_str = json.dumps(
            data.model_dump(),
            indent=2,
            ensure_ascii=False,
            default=str,  # Handle UUID and datetime
        )
        return json_str.encode("utf-8")


class CSVExporter:
    """Exportiert GDPR-Daten als CSV (Excel-kompatibel)"""

    @staticmethod
    def export(data: GDPRUserData) -> bytes:
        """
        Exportiert als CSV

        Erstellt mehrere CSV-Sheets (in ZIP):
        - stammdaten.csv
        - zeiterfassung.csv
        - antraege.csv
        - arbeitszeitkonto.csv
        - audit_log.csv

        Returns:
            bytes: CSV als UTF-8 bytes
        """
        output = io.StringIO()

        # Für einfaches CSV: nur Zeiterfassung exportieren
        # (für Multi-Sheet würde man ein ZIP mit mehreren CSVs erstellen)
        writer = csv.writer(output, delimiter=";")

        # Header
        writer.writerow([
            "Kategorie",
            "Datum/Zeit",
            "Typ",
            "Details",
            "Zusatzinfo",
        ])

        # Zeiterfassung (notiz ist user-kontrolliert -> Formula-Injection-Schutz)
        for entry in data.zeiterfassung:
            writer.writerow([
                "Zeiterfassung",
                entry.timestamp.isoformat(),
                entry.typ,
                sanitize_csv_value(entry.notiz or ""),
                sanitize_csv_value(f"Auftrag: {entry.auftrag_name or 'N/A'}"),
            ])

        # Anträge
        for antrag in data.antraege:
            writer.writerow([
                "Antrag",
                antrag.created_at.isoformat(),
                antrag.typ,
                f"{antrag.von_datum.date()} - {antrag.bis_datum.date()}",
                f"Status: {antrag.status}, Tage: {antrag.anzahl_tage}",
            ])

        # Arbeitszeitkonto
        for konto in data.arbeitszeitkonto:
            writer.writerow([
                "Arbeitszeitkonto",
                konto.monat.isoformat(),
                "Monatsbilanz",
                f"Soll: {konto.soll_stunden}h, Ist: {konto.ist_stunden}h",
                f"Überstunden: {konto.ueberstunden}h",
            ])

        # Urlaubskonto
        for uk in data.urlaubskonto:
            writer.writerow([
                "Urlaubskonto",
                str(uk.jahr),
                "Jahreskonto",
                f"Anspruch: {uk.jahresanspruch_tage} Tage, Übertrag: {uk.uebertrag_tage} Tage",
                sanitize_csv_value(uk.notiz or ""),
            ])

        # Kontobewegungen (notiz/grund sind user-kontrolliert -> Formula-Injection-Schutz)
        for bew in data.konto_bewegungen:
            writer.writerow([
                "KontoBewegung",
                bew.gueltig_am.date().isoformat(),
                f"{bew.konto_typ}:{bew.vorgangsart}",
                f"Betrag: {bew.betrag} ({bew.periode_jahr}-{bew.periode_monat or 'all'})",
                sanitize_csv_value(bew.grund),
            ])

        csv_content = output.getvalue()
        output.close()

        return csv_content.encode("utf-8-sig")  # UTF-8 with BOM for Excel


class PDFExporter:
    """Exportiert GDPR-Daten als PDF (human-readable)"""

    @staticmethod
    def export(data: GDPRUserData) -> bytes:
        """
        Exportiert als PDF Report

        Erstellt ein strukturiertes PDF-Dokument mit:
        - Deckblatt
        - Stammdaten
        - Zeiterfassungs-Übersicht
        - Anträge
        - Arbeitszeitkonto
        - DSGVO-Informationen

        Returns:
            bytes: PDF als bytes
        """
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import cm
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
            from reportlab.lib import colors
            from reportlab.lib.enums import TA_CENTER
        except ImportError:
            # Fallback: wenn ReportLab nicht installiert, erstelle einfaches Text-PDF
            logger.warning("ReportLab not installed, creating simple text export")
            return PDFExporter._export_simple_text(data)

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)

        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1a56db'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        heading_style = styles['Heading2']
        normal_style = styles['Normal']

        # Story (Content)
        story = []

        # DECKBLATT
        story.append(Paragraph("DSGVO Datenexport", title_style))
        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph(f"Erstellt am: {data.export_timestamp.strftime('%d.%m.%Y %H:%M')} Uhr", normal_style))
        story.append(Paragraph("Format: PDF", normal_style))
        story.append(Spacer(1, 1*cm))

        # STAMMDATEN
        if data.stammdaten:
            story.append(Paragraph("1. Stammdaten", heading_style))
            story.append(Spacer(1, 0.3*cm))

            stammdaten_table = [
                ["Feld", "Wert"],
                ["Vorname", data.stammdaten.vorname],
                ["Nachname", data.stammdaten.nachname],
                ["Email", data.stammdaten.email],
                ["Personalnummer", data.stammdaten.personalnummer or "N/A"],
                ["Rolle", data.stammdaten.rolle],
                ["Kolonne", data.stammdaten.kolonne_name or "N/A"],
                ["Aktiv", "Ja" if data.stammdaten.aktiv else "Nein"],
            ]

            t = Table(stammdaten_table, colWidths=[5*cm, 10*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(t)
            story.append(Spacer(1, 1*cm))

        # ZEITERFASSUNG
        story.append(Paragraph(f"2. Zeiterfassung ({data.total_time_entries} Einträge)", heading_style))
        story.append(Spacer(1, 0.3*cm))
        story.append(Paragraph(f"Zeitraum: {min([e.timestamp for e in data.zeiterfassung]).strftime('%d.%m.%Y') if data.zeiterfassung else 'N/A'} - {max([e.timestamp for e in data.zeiterfassung]).strftime('%d.%m.%Y') if data.zeiterfassung else 'N/A'}", normal_style))
        story.append(Spacer(1, 0.5*cm))

        # ANTRÄGE
        story.append(Paragraph(f"3. Anträge ({data.total_leave_requests} Anträge)", heading_style))
        story.append(Spacer(1, 0.3*cm))
        if data.antraege:
            antraege_summary = f"Urlaub: {sum(1 for a in data.antraege if a.typ == 'urlaub')}, Krankheit: {sum(1 for a in data.antraege if a.typ == 'krank')}"
            story.append(Paragraph(antraege_summary, normal_style))
        story.append(Spacer(1, 1*cm))

        # ARBEITSZEITKONTO
        story.append(Paragraph(f"4. Arbeitszeitkonto ({len(data.arbeitszeitkonto)} Monate)", heading_style))
        story.append(Spacer(1, 0.3*cm))
        if data.arbeitszeitkonto:
            latest = data.arbeitszeitkonto[0]
            story.append(Paragraph(f"Aktuelle Überstunden (kumuliert): {latest.ueberstunden_kumuliert} Stunden", normal_style))
        story.append(Spacer(1, 0.5*cm))

        # URLAUBSKONTO & KONTOBEWEGUNGEN
        story.append(Paragraph(f"5. Urlaubskonto ({len(data.urlaubskonto)} Jahre) & Kontobewegungen ({len(data.konto_bewegungen)} Einträge)", heading_style))
        story.append(Spacer(1, 0.3*cm))
        if data.urlaubskonto:
            years = ", ".join(str(uk.jahr) for uk in data.urlaubskonto)
            story.append(Paragraph(f"Jahreskonten: {years}", normal_style))
        story.append(Spacer(1, 1*cm))

        # DSGVO INFORMATIONEN
        story.append(PageBreak())
        story.append(Paragraph("6. DSGVO Informationen", heading_style))
        story.append(Spacer(1, 0.3*cm))

        story.append(Paragraph("<b>Aufbewahrungsfristen:</b>", normal_style))
        if data.data_retention_info:
            for category, period in data.data_retention_info.items():
                story.append(Paragraph(f"• {category}: {period}", normal_style))

        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph("<b>Ihre Rechte:</b>", normal_style))
        rights = [
            "Recht auf Auskunft (Art. 15 DSGVO)",
            "Recht auf Berichtigung (Art. 16 DSGVO)",
            "Recht auf Löschung (Art. 17 DSGVO)",
            "Recht auf Datenübertragbarkeit (Art. 20 DSGVO)",
        ]
        for right in rights:
            story.append(Paragraph(f"• {right}", normal_style))

        # Build PDF
        doc.build(story)

        pdf_bytes = buffer.getvalue()
        buffer.close()

        return pdf_bytes

    @staticmethod
    def _export_simple_text(data: GDPRUserData) -> bytes:
        """Fallback: Simple text export if ReportLab not available"""
        text = f"""
DSGVO DATENEXPORT
=================

Erstellt am: {data.export_timestamp.isoformat()}
User ID: {data.user_id}
Tenant ID: {data.tenant_id}

STAMMDATEN
----------
Vorname: {data.stammdaten.vorname if data.stammdaten else 'N/A'}
Nachname: {data.stammdaten.nachname if data.stammdaten else 'N/A'}
Email: {data.stammdaten.email if data.stammdaten else 'N/A'}

STATISTIK
---------
Zeiteinträge: {data.total_time_entries}
Anträge: {data.total_leave_requests}
Audit Einträge: {data.total_audit_entries}

Hinweis: Für vollständigen PDF-Export installieren Sie 'reportlab'
"""
        return text.encode("utf-8")


# =============================================================================
# EXPORT SERVICE FACADE
# =============================================================================


class GDPRExportFacade:
    """
    Facade für einfachen Export
    """

    @staticmethod
    async def export_user_data(
        user_id: UUID,
        tenant_id: UUID,
        format: GDPRExportFormat = GDPRExportFormat.JSON,
        categories: Optional[List[GDPRDataCategory]] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        *,
        db: AsyncSession,
    ) -> tuple[bytes, str, str]:
        """
        Exportiert User-Daten in gewünschtem Format

        Args:
            user_id: User ID
            tenant_id: Tenant ID
            format: Export-Format (json, csv, pdf)
            categories: Kategorien zum Exportieren
            date_from: Start-Datum
            date_to: End-Datum
            db: AsyncSession (wird an den Service durchgereicht)

        Returns:
            tuple: (file_content, filename, content_type)
        """
        # Sammle Daten (lazy import vermeidet Zyklus mit gdpr_export)
        from app.services.gdpr_export import GDPRExportService
        service = GDPRExportService(db)
        user_data = await service.collect_user_data(
            user_id, tenant_id, categories, date_from, date_to
        )

        # Exportiere in gewünschtem Format
        if format == GDPRExportFormat.JSON:
            content = JSONExporter.export(user_data)
            filename = f"gdpr-export-{user_id}-{datetime.now(timezone.utc).strftime('%Y%m%d')}.json"
            content_type = "application/json"

        elif format == GDPRExportFormat.CSV:
            content = CSVExporter.export(user_data)
            filename = f"gdpr-export-{user_id}-{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
            content_type = "text/csv"

        elif format == GDPRExportFormat.PDF:
            content = PDFExporter.export(user_data)
            filename = f"gdpr-export-{user_id}-{datetime.now(timezone.utc).strftime('%Y%m%d')}.pdf"
            content_type = "application/pdf"

        else:
            raise ValueError(f"Unsupported export format: {format}")

        logger.info(
            "gdpr_export_completed",
            user_id=str(user_id),
            format=format,
            size_bytes=len(content),
        )

        return content, filename, content_type
