"""
TimeStamps Backend - GDPR Export Service
Implementierung des Datenexport-Rechts gemäß Art. 15 DSGVO

WICHTIG: Dieser Service exportiert ALLE Personendaten eines Users.
Datensammlung läuft vollständig über SQLAlchemy async (app/repositories/gdpr_repo.py).
"""
from datetime import datetime, time, timezone
from decimal import Decimal
from typing import Optional, List, Dict
from uuid import UUID
import structlog

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.gdpr_repo import GDPRRepo
from app.services import gdpr_info
from app.models.gdpr_schemas import (
    GDPRUserData,
    GDPRStammdaten,
    GDPRZeiteintrag,
    GDPRAntrag,
    GDPRArbeitszeitkonto,
    GDPRUrlaubskonto,
    GDPRKontoBewegung,
    GDPRAuditLog,
    GDPRGPSConsent,
    GDPRDataCategory,
    GDPRDataUsageInfo,
)
from app.models.antrag import Antrag
from app.models.arbeitszeitkonto import Arbeitszeitkonto
from app.models.audit_log import AuditLog
from app.models.gps_consent import GPSConsent
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import KontoBewegung
from app.models.zeiteintrag import Zeiteintrag

logger = structlog.get_logger()


def _als_datetime(datum) -> datetime:
    """Date-Spalten (antrag.von_datum, arbeitszeitkonto.monat) als naive
    datetime liefern — das GDPR-Schema erwartet datetime, die DB liefert date.
    """
    if isinstance(datum, datetime):
        return datum
    return datetime.combine(datum, time.min)


def _als_float(wert: Optional[Decimal]) -> Optional[float]:
    """Numeric-Spalten (Decimal) nach float für die GDPR-Schemas casten."""
    return float(wert) if wert is not None else None


# =============================================================================
# GDPR EXPORT SERVICE - Main Class
# =============================================================================


class GDPRExportService:
    """
    GDPR Data Export Service

    Implementiert das Auskunftsrecht nach Art. 15 DSGVO:
    - Sammelt ALLE Personendaten eines Users
    - Exportiert in JSON, CSV oder PDF Format (Formatter: gdpr_exporters.py)

    DB-Fehler propagieren bewusst (kein stilles Schlucken): Ein Export,
    der bei kaputtem DB-Teil leer wirkt aber "erfolgreich" ist, wäre ein
    Compliance-Risiko — der Router übersetzt Ausnahmen in 500.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = GDPRRepo(db)

    async def collect_user_data(
        self,
        user_id: UUID,
        tenant_id: UUID,
        categories: Optional[List[GDPRDataCategory]] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> GDPRUserData:
        """
        Sammelt ALLE Personendaten eines Users aus der Datenbank

        Args:
            user_id: Mitarbeiter-ID (oder JWT-sub; wird aufgelöst)
            tenant_id: Tenant ID
            categories: Optionale Liste von Kategorien (default: alle)
            date_from: Start-Datum für Zeiteinträge (optional)
            date_to: End-Datum für Zeiteinträge (optional)

        Returns:
            GDPRUserData: Alle Personendaten strukturiert

        Raises:
            ValueError: Wenn kein Mitarbeiter-Profil existiert
        """
        logger.info(
            "gdpr_export_collecting_data",
            user_id=str(user_id),
            tenant_id=str(tenant_id),
            categories=[c.value for c in categories] if categories else None,
        )

        # get_current_user liefert bereits mitarbeiter.id; die Auflösung hier
        # ist ein Sicherheitsnetz für Aufrufer, die noch die JWT-sub reichen
        # (ohne sie lieferte der Export still leere Daten).
        mitarbeiter_id = await self.repo.resolve_mitarbeiter_id(
            user_id, tenant_id
        )
        if mitarbeiter_id is None:
            raise ValueError(
                f"Kein Mitarbeiter-Profil für User {user_id} im Mandanten {tenant_id}"
            )
        user_id = mitarbeiter_id

        # Wenn keine Kategorien angegeben, exportiere alle
        if not categories:
            categories = [
                GDPRDataCategory.STAMMDATEN,
                GDPRDataCategory.ZEITERFASSUNG,
                GDPRDataCategory.ANTRAEGE,
                GDPRDataCategory.ARBEITSZEITKONTO,
                GDPRDataCategory.URLAUBSKONTO,
                GDPRDataCategory.AUDIT_LOG,
                GDPRDataCategory.GPS_CONSENT,
            ]

        stammdaten = None
        zeiterfassung = []
        antraege = []
        arbeitszeitkonto = []
        urlaubskonto: List[GDPRUrlaubskonto] = []
        konto_bewegungen: List[GDPRKontoBewegung] = []
        audit_log = []
        gps_consents: List[GDPRGPSConsent] = []

        if GDPRDataCategory.STAMMDATEN in categories:
            stammdaten = await self._get_stammdaten(user_id, tenant_id)

        if GDPRDataCategory.ZEITERFASSUNG in categories:
            zeiterfassung = await self._get_zeiterfassung(
                user_id, tenant_id, date_from, date_to
            )

        if GDPRDataCategory.ANTRAEGE in categories:
            antraege = await self._get_antraege(user_id, tenant_id)

        include_azk = GDPRDataCategory.ARBEITSZEITKONTO in categories
        include_urlaub = GDPRDataCategory.URLAUBSKONTO in categories

        if include_azk:
            arbeitszeitkonto = await self._get_arbeitszeitkonto(
                user_id, tenant_id
            )

        if include_urlaub:
            urlaubskonto = await self._get_urlaubskonten(user_id, tenant_id)

        if include_azk and include_urlaub:
            konto_bewegungen = await self._get_konto_bewegungen(
                user_id, tenant_id, konto_typ=None
            )
        elif include_azk:
            konto_bewegungen = await self._get_konto_bewegungen(
                user_id, tenant_id, konto_typ="ueberstunden"
            )
        elif include_urlaub:
            konto_bewegungen = await self._get_konto_bewegungen(
                user_id, tenant_id, konto_typ="urlaub"
            )

        if GDPRDataCategory.AUDIT_LOG in categories:
            audit_log = await self._get_audit_log(user_id, tenant_id)

        if GDPRDataCategory.GPS_CONSENT in categories:
            gps_consents = await self._get_gps_consents(user_id, tenant_id)

        user_data = GDPRUserData(
            export_timestamp=datetime.now(timezone.utc),
            export_format="json",  # Default, wird vom Formatter überschrieben
            user_id=user_id,
            tenant_id=tenant_id,
            stammdaten=stammdaten,
            zeiterfassung=zeiterfassung,
            antraege=antraege,
            arbeitszeitkonto=arbeitszeitkonto,
            urlaubskonto=urlaubskonto,
            konto_bewegungen=konto_bewegungen,
            audit_log=audit_log,
            gps_consents=gps_consents,
            total_time_entries=len(zeiterfassung),
            total_leave_requests=len(antraege),
            total_audit_entries=len(audit_log),
            data_retention_info=self._get_retention_info(),
            legal_basis=self._get_legal_basis(),
        )

        logger.info(
            "gdpr_export_data_collected",
            user_id=str(user_id),
            time_entries=len(zeiterfassung),
            leave_requests=len(antraege),
            audit_entries=len(audit_log),
        )

        return user_data

    # =========================================================================
    # DATA COLLECTION (ORM-Zeilen -> GDPR-Schemas)
    # =========================================================================

    async def _get_stammdaten(
        self, user_id: UUID, tenant_id: UUID
    ) -> Optional[GDPRStammdaten]:
        """Stammdaten aus der Mitarbeiter-Zeile (kolonne via selectinload)."""
        m: Optional[Mitarbeiter] = await self.repo.get_mitarbeiter(
            user_id, tenant_id
        )
        if m is None:
            # Kann nur bei Race Conditions passieren (Resolve fand die Zeile
            # eben noch) — ehrlich melden statt leeres Objekt liefern.
            raise ValueError(
                f"Mitarbeiter {user_id} nicht im Mandanten {tenant_id} gefunden"
            )

        return GDPRStammdaten(
            user_id=m.id,
            tenant_id=m.tenant_id,
            personalnummer=m.personalnummer,
            # ORM-Spalten sind nullable, das GDPR-Schema verlangt str
            vorname=m.vorname or "",
            nachname=m.nachname or "",
            email=m.email,
            telefon=m.telefon,
            rolle=m.rolle or "",
            kolonne_id=m.kolonne_id,
            kolonne_name=m.kolonne.name if m.kolonne else None,
            aktiv=m.is_active,
            created_at=m.created_at,
            updated_at=m.updated_at,
        )

    async def _get_zeiterfassung(
        self,
        user_id: UUID,
        tenant_id: UUID,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> List[GDPRZeiteintrag]:
        rows: List[Zeiteintrag] = await self.repo.list_zeiteintraege(
            user_id, tenant_id, date_from, date_to
        )
        return [
            GDPRZeiteintrag(
                id=e.id,
                timestamp=e.timestamp,
                # timestamp_gerundet ist nullable; effective_timestamp
                # fällt auf den Rohzeitpunkt zurück (Modell-Property)
                timestamp_gerundet=e.effective_timestamp,
                typ=e.typ,
                notiz=e.notiz,
                auftrag_id=e.auftrag_id,
                auftrag_name=e.auftrag.name if e.auftrag else None,
                kolonne_id=e.kolonne_id,
                kolonne_name=e.kolonne.name if e.kolonne else None,
                gps_lat=_als_float(e.gps_lat),
                gps_lng=_als_float(e.gps_lng),
                # gps_consent/gps_zweck existieren nicht auf zeiteintrag
                # (nur im ClockIn-Request-Schema); es gibt nichts zu melden.
                gps_consent=None,
                gps_zweck=None,
                created_at=e.created_at,
            )
            for e in rows
        ]

    async def _get_antraege(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[GDPRAntrag]:
        rows: List[Antrag] = await self.repo.list_antraege(user_id, tenant_id)
        return [
            GDPRAntrag(
                id=a.id,
                typ=a.typ,
                von_datum=_als_datetime(a.von_datum),
                bis_datum=_als_datetime(a.bis_datum),
                anzahl_tage=_als_float(a.dauer_stunden) or 0.0,
                grund=a.grund,
                status=a.status,
                genehmigt_von_id=a.genehmigt_von,
                genehmigt_von_name=(
                    a.genehmiger.full_name if a.genehmiger else None
                ),
                genehmigt_am=a.genehmigt_am,
                ablehnungsgrund=a.ablehnungsgrund,
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a in rows
        ]

    async def _get_arbeitszeitkonto(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[GDPRArbeitszeitkonto]:
        rows: List[Arbeitszeitkonto] = await self.repo.list_arbeitszeitkonto(
            user_id, tenant_id
        )
        return [
            GDPRArbeitszeitkonto(
                id=k.id,
                monat=_als_datetime(k.monat),
                soll_stunden=_als_float(k.soll_stunden) or 0.0,
                ist_stunden=_als_float(k.ist_stunden) or 0.0,
                ueberstunden=_als_float(k.ueberstunden) or 0.0,
                # Kein DB-Feld: wird erst mit dem Ist-Abgleich (D1) berechnet
                ueberstunden_kumuliert=0.0,
                urlaub_genommen=_als_float(k.urlaub_stunden) or 0.0,
                krank_tage=_als_float(k.krank_stunden) or 0.0,
                created_at=k.created_at,
            )
            for k in rows
        ]

    async def _get_urlaubskonten(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[GDPRUrlaubskonto]:
        rows: List[Urlaubskonto] = await self.repo.list_urlaubskonten(
            user_id, tenant_id
        )
        return [
            GDPRUrlaubskonto(
                id=k.id,
                jahr=k.jahr,
                jahresanspruch_tage=_als_float(k.jahresanspruch_tage) or 0.0,
                uebertrag_tage=_als_float(k.uebertrag_tage) or 0.0,
                eintrittsdatum=_als_datetime(k.eintrittsdatum) if k.eintrittsdatum else None,
                austrittsdatum=_als_datetime(k.austrittsdatum) if k.austrittsdatum else None,
                verfallen_am=_als_datetime(k.verfallen_am),
                verreichte_tage_snapshot=_als_float(k.verreichte_tage_snapshot),
                vertreter_id=k.vertreter_id,
                notiz=k.notiz,
                created_at=k.created_at,
                updated_at=k.updated_at,
            )
            for k in rows
        ]

    async def _get_konto_bewegungen(
        self,
        user_id: UUID,
        tenant_id: UUID,
        konto_typ: Optional[str] = None,
    ) -> List[GDPRKontoBewegung]:
        rows: List[KontoBewegung] = await self.repo.list_konto_bewegungen(
            user_id, tenant_id, konto_typ=konto_typ
        )
        return [
            GDPRKontoBewegung(
                id=b.id,
                konto_typ=b.konto_typ,
                vorgangsart=b.vorgangsart,
                betrag=_als_float(b.betrag) or 0.0,
                periode_jahr=b.periode_jahr,
                periode_monat=b.periode_monat,
                gueltig_am=_als_datetime(b.gueltig_am),
                grund=b.grund,
                storniert_bewegung_id=b.storniert_bewegung_id,
                created_at=b.created_at,
            )
            for b in rows
        ]

    async def _get_audit_log(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[GDPRAuditLog]:
        rows: List[AuditLog] = await self.repo.list_audit_log(
            user_id, tenant_id
        )
        return [
            GDPRAuditLog(
                id=log.id,
                timestamp=log.timestamp,
                action=log.aktion,
                resource_type=log.entitaet_typ,
                resource_id=log.entitaet_id,
                details=log.neuer_wert,
                ip_address=str(log.ip_adresse) if log.ip_adresse else None,
                user_agent=log.user_agent,
            )
            for log in rows
        ]

    async def _get_gps_consents(
        self, user_id: UUID, tenant_id: UUID
    ) -> List[GDPRGPSConsent]:
        """GPS-Consent-Historie aus gps_consent (Art. 7-Abs. 1-Nachweis)."""
        rows: List[GPSConsent] = await self.repo.list_gps_consents(
            user_id, tenant_id
        )
        return [
            GDPRGPSConsent(
                id=c.id,
                consent_given=c.consent_given,
                zweck=c.zweck,
                timestamp=c.gegeben_am,
                revoked_at=c.widerrufen_am,
            )
            for c in rows
        ]

    # === DSGVO-Info (delegiert an gdpr_info.py) ===

    def _get_retention_info(self) -> Dict[str, str]:
        return gdpr_info.get_retention_info()

    def _get_legal_basis(self) -> Dict[str, str]:
        return gdpr_info.get_legal_basis()

    def get_data_usage_info(self) -> GDPRDataUsageInfo:
        return gdpr_info.get_data_usage_info()


# Kompatibilitaets-Re-Exports: Formatter leben in gdpr_exporters.py
from app.services.gdpr_exporters import (  # noqa: F401,E402 — public API of this module
    JSONExporter,
    CSVExporter,
    PDFExporter,
    GDPRExportFacade,
)
