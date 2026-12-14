"""
TimeStamps Backend - JArbSchG Service (API-Operationen, tenant-scoped)

Fassade fuer den JArbSchG-Router. Aufgeteilt nach Single Responsibility:
- jarbschg_regeln.py:     reine Regel-Funktionen (ohne DB)
- jarbschg_compliance.py: DB-gestuetzte Compliance-Pruefungen
- diese Datei:            API-Operationen + Response-Mapping

Alle oeffentlichen Methoden verlangen tenant_id (Cross-Tenant-IDOR-Schutz).
Die reinen Regel-Pruefungen bleiben als statische Delegaten erhalten
(API-Kompatibilitaet fuer Tests und bestehende Aufrufer).
"""
import logging
from datetime import date, time, timedelta
from enum import Enum
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.models.jugendschutz import (
    JugendschutzProfil, JugendschutzRestriktion, JugendschutzVerstoss,
    Altersgruppe, VerstossTyp, Schweregrad,
)
from app.models.mitarbeiter import Mitarbeiter
from app.schemas.jarbschg import (
    ComplianceStatusEnum,
    ComplianceStatusResponse,
    JugendschutzRestriktionResponse,
    JugendschutzVerstossResponse,
    ValidateWorkTimeResponse,
)
from app.services import jarbschg_regeln as regeln
from app.services.feiertagskalender import bundesweite_feiertage_de
from app.services.jarbschg_compliance import JArbSchGCompliance
from app.services.jarbschg_regeln import (
    STANDARD_MAX_TAGESARBEITSZEIT,
    STANDARD_MAX_WOCHENARBEITSZEIT,
    STANDARD_FENSTER_START,
    STANDARD_FENSTER_ENDE,
)

logger = logging.getLogger(__name__)


class ComplianceStatus(Enum):
    """Compliance status for youth protection"""
    GREEN = "GREEN"      # Vollständig compliant
    YELLOW = "YELLOW"    # Warnung, leichte Verletzung
    RED = "RED"          # Kritische Verletzung, Handlung erforderlich


class JArbSchGService:
    """Service fuer JArbSchG-Compliance (Jugendarbeitsschutzgesetz)."""

    # Reine Regel-Pruefungen (Delegaten an jarbschg_regeln)
    check_age_classification = staticmethod(regeln.check_age_classification)
    check_work_window = staticmethod(regeln.check_work_window)
    validate_breaks = staticmethod(regeln.validate_breaks)
    check_night_work = staticmethod(regeln.check_night_work)
    check_sunday_holiday = staticmethod(regeln.check_sunday_holiday)
    _arbeitsstunden = staticmethod(regeln.arbeitsstunden)
    _zeitdauer_stunden = staticmethod(regeln.zeitdauer_stunden)
    _as_time = staticmethod(regeln.as_time)

    def __init__(self, db: AsyncSession):
        self.db = db
        self.compliance = JArbSchGCompliance(db)

    # === Delegaten an die Compliance-Pruefungen ===

    async def validate_daily_hours(self, employee_id: UUID, tag: date, *, tenant_id: UUID) -> bool:
        return await self.compliance.validate_daily_hours(employee_id, tag, tenant_id=tenant_id)

    async def validate_weekly_hours(self, employee_id: UUID, week_start: date, *, tenant_id: UUID) -> bool:
        return await self.compliance.validate_weekly_hours(employee_id, week_start, tenant_id=tenant_id)

    async def generate_warning(self, employee_id: UUID, violation_type, *, tenant_id: UUID):
        return await self.compliance.generate_warning(employee_id, violation_type, tenant_id=tenant_id)

    async def validate_employee_compliance(self, employee_id: UUID, check_date: date, *, tenant_id: UUID):
        return await self.compliance.validate_employee_compliance(employee_id, check_date, tenant_id=tenant_id)

    # === API-Operationen (werden von app/routers/jarbschg.py aufgerufen) ===

    async def create_profile(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        geburtsdatum: date,
        vollzeitschulpflicht: bool = False,
        berufsschultage: Optional[int] = None,
    ) -> JugendschutzProfil:
        """
        Legt ein Jugendschutz-Profil samt Standard-Restriktion an.

        Raises:
            NotFoundError: wenn der Mitarbeiter nicht im eigenen Mandanten existiert
            ValueError: wenn bereits ein Profil existiert
        """
        mitarbeiter = await self.db.get(Mitarbeiter, employee_id)
        if not mitarbeiter or mitarbeiter.tenant_id != tenant_id:
            # Kein Existenz-Leak ueber Mandantengrenzen hinweg
            raise NotFoundError(f"Mitarbeiter {employee_id} nicht gefunden")

        if await self.compliance.get_profil(employee_id, tenant_id=tenant_id):
            raise ValueError(
                f"Jugendschutz-Profil für Mitarbeiter {employee_id} existiert bereits"
            )

        altersgruppe = regeln.check_age_classification(geburtsdatum)

        profil = JugendschutzProfil(
            tenant_id=tenant_id,
            employee_id=employee_id,
            geburtsdatum=geburtsdatum,
            altersgruppe=altersgruppe.value,
            vollzeitschulpflicht=vollzeitschulpflicht,
            berufsschultage=berufsschultage,
        )
        self.db.add(profil)
        await self.db.flush()

        # Ohne Restriktion schlagen die Stunden-Checks und get_restrictions
        # dauerhaft fehl, deshalb wird sie zusammen mit dem Profil angelegt.
        self.db.add(
            JugendschutzRestriktion(
                tenant_id=tenant_id,
                employee_id=employee_id,
                profil_id=profil.id,
            )
        )
        await self.db.commit()
        await self.db.refresh(profil)

        logger.info(
            f"Jugendschutz-Profil angelegt für Mitarbeiter {employee_id} "
            f"({altersgruppe.value})"
        )
        return profil

    async def get_profile(
        self, employee_id: UUID, *, tenant_id: UUID
    ) -> Optional[JugendschutzProfil]:
        """Ruft das Jugendschutz-Profil eines Mitarbeiters ab (tenant-scoped)."""
        return await self.compliance.get_profil(employee_id, tenant_id=tenant_id)

    async def get_compliance_status(
        self, employee_id: UUID, *, tenant_id: UUID
    ) -> ComplianceStatusResponse:
        """
        GREEN: vollstaendig compliant, YELLOW: mehr als 2 Warnungen in 30 Tagen,
        RED: mindestens ein kritischer Verstoss in 30 Tagen. Ohne
        JArbSchG-relevantes Profil ist der Status GREEN.
        """
        profil = await self.compliance.get_profil(employee_id, tenant_id=tenant_id)
        altersgruppe = profil.altersgruppe if profil else Altersgruppe.VOLLJAEHRIG.value

        if not profil or not profil.ist_jarbchg_relevant:
            return ComplianceStatusResponse(
                employee_id=employee_id,
                status=ComplianceStatusEnum.GREEN,
                altersgruppe=altersgruppe,
                ist_jarbchg_relevant=False,
                aktive_verstoesse=0,
                warnungen_30_tage=0,
                kritische_verstoesse_30_tage=0,
            )

        result = await self.db.execute(
            select(JugendschutzVerstoss).where(
                JugendschutzVerstoss.employee_id == employee_id,
                JugendschutzVerstoss.tenant_id == tenant_id,
            )
        )
        verstoesse = result.scalars().all()

        thirty_days_ago = date.today() - timedelta(days=30)
        aktive_verstoesse = sum(1 for v in verstoesse if not v.abgeschlossen)
        warnungen = sum(
            1 for v in verstoesse
            if v.datum >= thirty_days_ago and v.schweregrad == Schweregrad.WARNUNG.value
        )
        kritische = sum(
            1 for v in verstoesse
            if v.datum >= thirty_days_ago
            and v.schweregrad in (Schweregrad.KRITISCH.value, Schweregrad.BLOCKIERUNG.value)
        )

        if kritische > 0:
            status = ComplianceStatus.RED
        elif warnungen > 2:
            status = ComplianceStatus.YELLOW
        else:
            status = ComplianceStatus.GREEN

        return ComplianceStatusResponse(
            employee_id=employee_id,
            status=ComplianceStatusEnum(status.value),
            altersgruppe=altersgruppe,
            ist_jarbchg_relevant=True,
            aktive_verstoesse=aktive_verstoesse,
            warnungen_30_tage=warnungen,
            kritische_verstoesse_30_tage=kritische,
        )

    async def validate_work_time(
        self,
        employee_id: UUID,
        datum: date,
        arbeitsbeginn: time,
        arbeitsende: time,
        geplante_pause: int = 0,
        *,
        tenant_id: UUID,
    ) -> ValidateWorkTimeResponse:
        """
        Validiert eine geplante Arbeitszeit gegen §8, §11, §14 und §17.

        remaining_* melden das verbleibende Budget gegen die anwendbaren
        Grenzen (Restriktion bzw. Standard 8h/40h).
        """
        warnings: List[str] = []
        violations: List[str] = []

        # §8 begrenzt die ARBEITSZEIT, nicht die Anwesenheit: eine
        # geplante Pause zaehlt nicht mit. 08:00-17:00 mit 60 min Pause
        # sind 8h Arbeit und damit zulaessig.
        dauer_stunden = regeln.zeitdauer_stunden(arbeitsbeginn, arbeitsende)
        netto_stunden = max(dauer_stunden - max(geplante_pause, 0) / 60, 0.0)
        required_break_minutes = regeln.validate_breaks(netto_stunden)
        night_work_detected = regeln.check_night_work(arbeitsbeginn, arbeitsende)

        profil = await self.compliance.get_profil(employee_id, tenant_id=tenant_id)
        restriktion = await self.compliance.get_restriktion(employee_id, tenant_id=tenant_id)

        max_tag = (
            float(restriktion.max_tagesarbeitszeit)
            if restriktion else STANDARD_MAX_TAGESARBEITSZEIT
        )
        max_woche = (
            float(restriktion.max_wochenarbeitszeit)
            if restriktion else STANDARD_MAX_WOCHENARBEITSZEIT
        )
        fenster_start = (
            regeln.as_time(restriktion.arbeitszeitfenster_start)
            if restriktion else STANDARD_FENSTER_START
        )
        fenster_ende = (
            regeln.as_time(restriktion.arbeitszeitfenster_ende)
            if restriktion else STANDARD_FENSTER_ENDE
        )

        work_window_valid = regeln.check_work_window(
            arbeitsbeginn, fenster_start, fenster_ende
        ) and regeln.check_work_window(arbeitsende, fenster_start, fenster_ende)

        bereits_heute = await self.compliance.tagesstunden(employee_id, datum, tenant_id=tenant_id)
        week_start = datum - timedelta(days=datum.weekday())
        bereits_woche = await self.compliance.wochenstunden(employee_id, week_start, tenant_id=tenant_id)

        remaining_daily_hours = max(0.0, max_tag - bereits_heute - netto_stunden)
        remaining_weekly_hours = max(0.0, max_woche - bereits_woche - netto_stunden)

        if not profil or not profil.ist_jarbchg_relevant:
            warnings.append(
                "Keine JArbSchG-Relevanz – Jugendschutz-Beschränkungen greifen nicht."
            )
            return ValidateWorkTimeResponse(
                is_valid=True,
                violations=violations,
                warnings=warnings,
                required_break_minutes=required_break_minutes,
                remaining_daily_hours=remaining_daily_hours,
                remaining_weekly_hours=remaining_weekly_hours,
                work_window_valid=work_window_valid,
                night_work_detected=night_work_detected,
            )

        if not restriktion:
            warnings.append(
                "Keine Jugendschutz-Restriktion hinterlegt – Standardwerte "
                "(8h/Tag, 40h/Woche, 06:00-20:00) verwendet."
            )

        # §8 Maximale Arbeitszeiten
        if bereits_heute + netto_stunden > max_tag:
            violations.append(VerstossTyp.MAX_TAGESARBEITSZEIT.value)
        if bereits_woche + netto_stunden > max_woche:
            violations.append(VerstossTyp.MAX_WOCHENARBEITSZEIT.value)

        # §14 Arbeitszeitfenster
        if not work_window_valid:
            violations.append(VerstossTyp.ARBEITSZEITFENSTER.value)

        # §14 Nachtarbeit
        if night_work_detected:
            if restriktion and not restriktion.nachtarbeitsverbot:
                warnings.append(
                    "Nachtarbeit festgestellt – kein Nachtarbeitsverbot hinterlegt, "
                    "bitte dokumentieren."
                )
            else:
                violations.append(VerstossTyp.NACHTARBEIT.value)

        # §11 Pausen
        if geplante_pause < required_break_minutes:
            violations.append(VerstossTyp.PAUSE_NICHT_EINGEHALTEN.value)

        # §17 Sonn- und Feiertagsarbeit
        loader = getattr(self.compliance, "lade_feiertage", None)
        feiertage = (
            await loader(tenant_id, datum.year)
            if callable(loader)
            else bundesweite_feiertage_de(datum.year)
        )
        ist_feiertag = regeln.is_holiday(datum, feiertage)
        ist_sonntag = datum.weekday() == 6
        if ist_feiertag or ist_sonntag:
            verstoss_typ = (
                VerstossTyp.FEIERTAGSARBEIT if ist_feiertag else VerstossTyp.SONNTAGSARBEIT
            )
            label = "Feiertagsarbeit" if ist_feiertag else "Sonntagsarbeit"
            if restriktion and not restriktion.sonntagsarbeitsverbot:
                warnings.append(
                    f"{label} festgestellt – kein Sonn-/Feiertagsverbot hinterlegt, "
                    "bitte dokumentieren."
                )
            else:
                violations.append(verstoss_typ.value)

        # §5 Vollzeitschulpflicht
        if profil.vollzeitschulpflicht:
            warnings.append(
                "Vollzeitschulpflichtig – Beschäftigung nur außerhalb der Schule "
                "zulässig (JArbSchG §5)."
            )

        return ValidateWorkTimeResponse(
            is_valid=not violations,
            violations=violations,
            warnings=warnings,
            required_break_minutes=required_break_minutes,
            remaining_daily_hours=remaining_daily_hours,
            remaining_weekly_hours=remaining_weekly_hours,
            work_window_valid=work_window_valid,
            night_work_detected=night_work_detected,
        )

    async def get_violations(
        self, employee_id: UUID, days: int = 30, *, tenant_id: UUID
    ) -> List[JugendschutzVerstossResponse]:
        """Ruft alle Verstöße für einen Mitarbeiter im Zeitraum ab (tenant-scoped)."""
        since = date.today() - timedelta(days=days)
        result = await self.db.execute(
            select(JugendschutzVerstoss)
            .where(
                JugendschutzVerstoss.employee_id == employee_id,
                JugendschutzVerstoss.tenant_id == tenant_id,
                JugendschutzVerstoss.datum >= since,
            )
            .order_by(JugendschutzVerstoss.datum.desc())
        )
        return [self._verstoss_response(v) for v in result.scalars().all()]

    async def get_restrictions(
        self, employee_id: UUID, *, tenant_id: UUID
    ) -> Optional[JugendschutzRestriktionResponse]:
        """Ruft die aktuellen Restriktionen eines jugendlichen Mitarbeiters ab."""
        restriktion = await self.compliance.get_restriktion(employee_id, tenant_id=tenant_id)
        if not restriktion:
            return None
        return self._restriktion_response(restriktion)

    # === Response-Mapping ===

    @staticmethod
    def _verstoss_response(v: JugendschutzVerstoss) -> JugendschutzVerstossResponse:
        return JugendschutzVerstossResponse(
            id=v.id,
            employee_id=v.employee_id,
            datum=v.datum,
            verstoss_typ=v.verstoss_typ,
            schweregrad=v.schweregrad,
            beschreibung=v.beschreibung,
            behoben=v.abgeschlossen,
            created_at=v.created_at,
        )

    @classmethod
    def _restriktion_response(cls, r: JugendschutzRestriktion) -> JugendschutzRestriktionResponse:
        return JugendschutzRestriktionResponse(
            id=r.id,
            employee_id=r.employee_id,
            max_tagesarbeitszeit=float(r.max_tagesarbeitszeit),
            max_wochenarbeitszeit=float(r.max_wochenarbeitszeit),
            arbeitszeitfenster_start=regeln.as_time(r.arbeitszeitfenster_start),
            arbeitszeitfenster_ende=regeln.as_time(r.arbeitszeitfenster_ende),
            nachtarbeitsverbot=r.nachtarbeitsverbot,
            sonntagsarbeitsverbot=r.sonntagsarbeitsverbot,
        )
