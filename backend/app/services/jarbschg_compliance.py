"""
TimeStamps Backend - JArbSchG Compliance-Pruefungen (DB-gestuetzt, tenant-scoped)

Alle Queries filtern auf tenant_id — Jugendschutz-Daten (Geburtsdaten
Minderjaehriger) sind besonders schutzbeduerftig (Cross-Tenant-IDOR).
"""
import logging
from datetime import date, timedelta
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.arbeitszeitkalender import Feiertag
from app.models.jugendschutz import (
    JugendschutzProfil, JugendschutzRestriktion, JugendschutzVerstoss,
    VerstossTyp, Schweregrad,
)
from app.models.zeiteintrag import Zeiteintrag
from app.services import jarbschg_regeln as regeln
from app.services.feiertagskalender import bundesweite_feiertage_de
from app.services.ist_abgleich_tag import berechne_tag
from app.utils.rundung import RundungsTyp
from app.utils.schichtpaarung import (
    LOKALE_ZEITZONE,
    lokales_datum,
    paare_pausen,
    paare_schichten,
)
from app.utils.zeitfenster import lokale_mitternacht

logger = logging.getLogger(__name__)


class JArbSchGCompliance:
    """DB-gestuetzte Stunden-, Fenster-, Pausen- und Nachtarbeits-Pruefungen."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # === Datenzugriff (immer tenant-scoped) ===

    async def get_profil(
        self, employee_id: UUID, *, tenant_id: UUID
    ) -> Optional[JugendschutzProfil]:
        result = await self.db.execute(
            select(JugendschutzProfil).where(
                JugendschutzProfil.employee_id == employee_id,
                JugendschutzProfil.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_restriktion(
        self, employee_id: UUID, *, tenant_id: UUID
    ) -> Optional[JugendschutzRestriktion]:
        result = await self.db.execute(
            select(JugendschutzRestriktion).where(
                JugendschutzRestriktion.employee_id == employee_id,
                JugendschutzRestriktion.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def lade_feiertage(self, tenant_id: UUID, jahr: int) -> set[date]:
        """Mandanten-Feiertage (Voll-Feiertage); Fallback bundeseinheitliche DE-Feiertage."""
        rows = (
            await self.db.execute(
                select(Feiertag.datum).where(
                    and_(
                        Feiertag.tenant_id == tenant_id,
                        Feiertag.halber_tag.is_(False),
                        Feiertag.datum >= date(jahr, 1, 1),
                        Feiertag.datum <= date(jahr, 12, 31),
                    )
                )
            )
        ).scalars().all()
        if rows:
            return set(rows)
        return bundesweite_feiertage_de(jahr)

    async def _zeiteintraege(
        self, employee_id: UUID, von: date, bis: date, *, tenant_id: UUID
    ) -> List[Zeiteintrag]:
        """Rohdaten der lokalen Kalendertage [von, bis] (Europe/Berlin).

        Der UTC-Bereich ist bewusst weiter gefasst: ein Stempel kurz nach
        lokaler Mitternacht liegt UTC am Vortag.
        """
        start = lokale_mitternacht(von) - timedelta(days=1)
        ende = lokale_mitternacht(bis) + timedelta(days=2)
        result = await self.db.execute(
            select(Zeiteintrag).where(
                and_(
                    Zeiteintrag.user_id == employee_id,
                    Zeiteintrag.tenant_id == tenant_id,
                    Zeiteintrag.is_storniert.is_(False),
                    Zeiteintrag.timestamp >= start,
                    Zeiteintrag.timestamp < ende,
                )
            )
        )
        return list(result.scalars().all())

    @staticmethod
    def _netto_sek_je_tag(eintraege: List[Zeiteintrag]) -> Dict[date, int]:
        """Netto-Arbeitszeit je lokalem Tag aus kommen/gehen/pause-Events.

        Die Stempel-Zeile selbst trägt keine Dauer; nur die Paarung ergibt
        Arbeitsstunden. Gerundet wird hier nicht (JArbSchG-Grenzen sind
        Ist-Zeiten, keine Abrechnungswerte).
        """
        schichten, _ = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)
        je_tag: Dict[date, list] = {}
        for start, ende in schichten:
            je_tag.setdefault(lokales_datum(start), []).append((start, ende))
        return {
            tag: berechne_tag(
                schichten=tag_schichten, pausen=pausen, rundung=RundungsTyp.KEINE
            )["netto_sek"]
            for tag, tag_schichten in je_tag.items()
        }

    @staticmethod
    def _manuelle_stunden_je_tag(eintraege: List[Zeiteintrag]) -> Dict[date, float]:
        """Stunden aus explizit erfassten arbeitsbeginn/arbeitsende-Zeilen."""
        je_tag: Dict[date, float] = {}
        for eintrag in eintraege:
            if not (eintrag.arbeitsbeginn and eintrag.arbeitsende):
                continue
            tag = lokales_datum(eintrag.arbeitsbeginn)
            je_tag[tag] = je_tag.get(tag, 0.0) + (regeln.arbeitsstunden(eintrag) or 0.0)
        return je_tag

    async def tagesstunden(
        self, employee_id: UUID, tag: date, *, tenant_id: UUID
    ) -> float:
        eintraege = await self._zeiteintraege(employee_id, tag, tag, tenant_id=tenant_id)
        manuell = self._manuelle_stunden_je_tag(eintraege)
        if tag in manuell:
            return manuell[tag]
        return self._netto_sek_je_tag(eintraege).get(tag, 0) / 3600

    async def wochenstunden(
        self, employee_id: UUID, week_start: date, *, tenant_id: UUID
    ) -> float:
        week_end = week_start + timedelta(days=6)
        eintraege = await self._zeiteintraege(
            employee_id, week_start, week_end, tenant_id=tenant_id
        )
        manuell = self._manuelle_stunden_je_tag(eintraege)
        if manuell:
            return sum(
                stunden for tag, stunden in manuell.items()
                if week_start <= tag <= week_end
            )
        return sum(
            sek for tag, sek in self._netto_sek_je_tag(eintraege).items()
            if week_start <= tag <= week_end
        ) / 3600

    # === Validierung ===

    async def validate_daily_hours(
        self, employee_id: UUID, tag: date, *, tenant_id: UUID
    ) -> bool:
        """Tägliche Arbeitsstunden gemäß JArbSchG §8 (Restriktion beachten)."""
        profil = await self.get_profil(employee_id, tenant_id=tenant_id)
        if not profil or not profil.ist_jarbchg_relevant:
            return True

        restriktion = await self.get_restriktion(employee_id, tenant_id=tenant_id)
        if not restriktion:
            # Ohne eigene Restriktion gelten die gesetzlichen Standardwerte
            # (§8 Abs. 1: 8h/Tag). Ein fehlender Datensatz ist kein Verstoss.
            logger.warning(f"Keine Restriktionen für JArbSchG-relevanten Mitarbeiter {employee_id}")
            max_hours = regeln.STANDARD_MAX_TAGESARBEITSZEIT
        else:
            max_hours = float(restriktion.max_tagesarbeitszeit)

        total_hours = await self.tagesstunden(employee_id, tag, tenant_id=tenant_id)
        if total_hours > max_hours:
            logger.warning(
                f"Tägliche Arbeitszeit überschritten für Mitarbeiter {employee_id}: "
                f"{total_hours:.1f}h > {max_hours}h"
            )
            return False
        return True

    async def validate_weekly_hours(
        self, employee_id: UUID, week_start: date, *, tenant_id: UUID
    ) -> bool:
        """Wöchentliche Arbeitsstunden gemäß JArbSchG §8."""
        profil = await self.get_profil(employee_id, tenant_id=tenant_id)
        if not profil or not profil.ist_jarbchg_relevant:
            return True

        restriktion = await self.get_restriktion(employee_id, tenant_id=tenant_id)
        if not restriktion:
            logger.warning(f"Keine Restriktionen für JArbSchG-relevanten Mitarbeiter {employee_id}")
            max_hours = regeln.STANDARD_MAX_WOCHENARBEITSZEIT
        else:
            max_hours = float(restriktion.max_wochenarbeitszeit)

        total_hours = await self.wochenstunden(employee_id, week_start, tenant_id=tenant_id)
        if total_hours > max_hours:
            logger.warning(
                f"Wöchentliche Arbeitszeit überschritten für Mitarbeiter {employee_id}: "
                f"{total_hours:.1f}h > {max_hours}h"
            )
            return False
        return True

    async def generate_warning(
        self,
        employee_id: UUID,
        violation_type: VerstossTyp,
        *,
        tenant_id: UUID,
        datum: Optional[date] = None,
    ) -> JugendschutzVerstoss:
        """Erzeugt einen Jugendschutz-Verstoß (nur im eigenen Mandanten).

        `datum` ist der Tag des Verstosses, nicht der Tag der Pruefung -
        sonst steht im Verstossregister das Datum des Recalc-Laufs.
        """
        profil = await self.get_profil(employee_id, tenant_id=tenant_id)
        if not profil:
            raise ValueError(f"Kein Jugendschutz-Profil für Mitarbeiter {employee_id}")

        schweregrad_map = {
            VerstossTyp.MAX_TAGESARBEITSZEIT: Schweregrad.KRITISCH,
            VerstossTyp.MAX_WOCHENARBEITSZEIT: Schweregrad.KRITISCH,
            VerstossTyp.ARBEITSZEITFENSTER: Schweregrad.WARNUNG,
            VerstossTyp.NACHTARBEIT: Schweregrad.KRITISCH,
            VerstossTyp.SONNTAGSARBEIT: Schweregrad.WARNUNG,
            VerstossTyp.FEIERTAGSARBEIT: Schweregrad.WARNUNG,
            VerstossTyp.PAUSE_NICHT_EINGEHALTEN: Schweregrad.WARNUNG,
            VerstossTyp.KEINE_ERSATZRUHETAG: Schweregrad.KRITISCH,
            VerstossTyp.MIN_DESTFREIZEIT: Schweregrad.KRITISCH,
        }
        schweregrad = schweregrad_map.get(violation_type, Schweregrad.WARNUNG)

        descriptions = {
            VerstossTyp.MAX_TAGESARBEITSZEIT: "Überschreitung der maximalen täglichen Arbeitszeit",
            VerstossTyp.MAX_WOCHENARBEITSZEIT: "Überschreitung der maximalen wöchentlichen Arbeitszeit",
            VerstossTyp.ARBEITSZEITFENSTER: "Arbeit außerhalb der erlaubten Zeitfenster",
            VerstossTyp.NACHTARBEIT: "Nachtarbeit ohne erforderliche Genehmigung",
            VerstossTyp.SONNTAGSARBEIT: "Sonntagsarbeit ohne Ersatzruhetag",
            VerstossTyp.FEIERTAGSARBEIT: "Arbeit an gesetzlichen Feiertagen",
            VerstossTyp.PAUSE_NICHT_EINGEHALTEN: "Unzureichende Pausenzeit",
            VerstossTyp.KEINE_ERSATZRUHETAG: "Fehlender Ersatzruhetag nach Sonntagsarbeit",
            VerstossTyp.MIN_DESTFREIZEIT: "Unterschreitung der Mindestdestfreizeit",
        }
        beschreibung = descriptions.get(violation_type, f"JArbSchG-Verstoß: {violation_type.value}")

        verstoss = JugendschutzVerstoss(
            tenant_id=profil.tenant_id,
            employee_id=employee_id,
            profil_id=profil.id,
            datum=datum or date.today(),
            verstoss_typ=violation_type.value,
            schweregrad=schweregrad.value,
            beschreibung=beschreibung,
            system_benachrichtigung=True,
            blockierung_erfolgt=(schweregrad == Schweregrad.BLOCKIERUNG),
        )
        self.db.add(verstoss)
        await self.db.commit()
        await self.db.refresh(verstoss)

        logger.warning(
            f"JArbSchG-Verstoß erzeugt für Mitarbeiter {employee_id}: "
            f"{violation_type.value} ({schweregrad.value})"
        )
        return verstoss

    async def validate_employee_compliance(
        self, employee_id: UUID, check_date: date, *, tenant_id: UUID
    ) -> List[JugendschutzVerstoss]:
        """Vollständige Compliance-Validierung für einen Mitarbeiter an einem Datum."""
        violations: List[JugendschutzVerstoss] = []

        profil = await self.get_profil(employee_id, tenant_id=tenant_id)
        if not profil or not profil.ist_jarbchg_relevant:
            return violations

        if not await self.validate_daily_hours(employee_id, check_date, tenant_id=tenant_id):
            violations.append(
                await self.generate_warning(employee_id, VerstossTyp.MAX_TAGESARBEITSZEIT, tenant_id=tenant_id, datum=check_date)
            )

        # Wöchentliche Prüfung: am Montag die ABGELAUFENE Woche prüfen.
        # Vorher lief die Prüfung am Montag über Montag..Sonntag derselben
        # Woche - also über Tage, die noch keine Daten haben. Eine
        # Wochenüberschreitung wurde so nur erkannt, wenn der Montag
        # allein 40h überschritt.
        if check_date.weekday() == 0:
            letzte_woche = check_date - timedelta(days=7)
            if not await self.validate_weekly_hours(employee_id, letzte_woche, tenant_id=tenant_id):
                violations.append(
                    await self.generate_warning(employee_id, VerstossTyp.MAX_WOCHENARBEITSZEIT, tenant_id=tenant_id, datum=check_date)
                )

        zeiteintraege = await self._zeiteintraege(
            employee_id, check_date, check_date, tenant_id=tenant_id
        )
        zeiteintraege = [
            e for e in zeiteintraege if lokales_datum(e.timestamp) == check_date
        ]

        # Arbeitsbeginn/-ende werden nur bei manueller Tageserfassung
        # gesetzt; die Fenster-/Nachtpruefung laeuft deshalb zusaetzlich
        # ueber die gepaarten Stempel-Ereignisse des Tages.
        schichten, _ = paare_schichten(zeiteintraege)
        schichten = [
            (start, ende) for start, ende in schichten
            if lokales_datum(start) == check_date
        ]
        pausen = paare_pausen(zeiteintraege)
        tageswerte = berechne_tag(
            schichten=schichten, pausen=pausen, rundung=RundungsTyp.KEINE
        )

        for start, ende in schichten:
            if not regeln.check_work_window(start.astimezone(LOKALE_ZEITZONE).time()):
                violations.append(
                    await self.generate_warning(employee_id, VerstossTyp.ARBEITSZEITFENSTER, tenant_id=tenant_id, datum=check_date)
                )
                break
            if not regeln.check_work_window(ende.astimezone(LOKALE_ZEITZONE).time()):
                violations.append(
                    await self.generate_warning(employee_id, VerstossTyp.ARBEITSZEITFENSTER, tenant_id=tenant_id, datum=check_date)
                )
                break

        for start, ende in schichten:
            if regeln.check_night_work(
                start.astimezone(LOKALE_ZEITZONE).time(),
                ende.astimezone(LOKALE_ZEITZONE).time(),
            ):
                violations.append(
                    await self.generate_warning(employee_id, VerstossTyp.NACHTARBEIT, tenant_id=tenant_id, datum=check_date)
                )
                break

        # Pausenpflicht (§11 Abs. 1) auf Basis der gearbeiteten Netto-Zeit;
        # erfasste Pausen sind die Differenz brutto - netto.
        netto_stunden = tageswerte["netto_sek"] / 3600
        erforderliche_minuten = regeln.validate_breaks(netto_stunden)
        erfasste_minuten = tageswerte["pausen_sek"] / 60
        if erforderliche_minuten and erfasste_minuten < erforderliche_minuten:
            violations.append(
                await self.generate_warning(employee_id, VerstossTyp.PAUSE_NICHT_EINGEHALTEN, tenant_id=tenant_id, datum=check_date)
            )

        for eintrag in zeiteintraege:
            if eintrag.arbeitsbeginn:
                if not regeln.check_work_window(eintrag.arbeitsbeginn.astimezone(LOKALE_ZEITZONE).time()):
                    violations.append(
                        await self.generate_warning(employee_id, VerstossTyp.ARBEITSZEITFENSTER, tenant_id=tenant_id, datum=check_date)
                    )
                    break
            if eintrag.arbeitsende:
                if not regeln.check_work_window(eintrag.arbeitsende.astimezone(LOKALE_ZEITZONE).time()):
                    violations.append(
                        await self.generate_warning(employee_id, VerstossTyp.ARBEITSZEITFENSTER, tenant_id=tenant_id, datum=check_date)
                    )
                    break

            if eintrag.arbeitsbeginn and eintrag.arbeitsende:
                if regeln.check_night_work(
                    eintrag.arbeitsbeginn.astimezone(LOKALE_ZEITZONE).time(),
                    eintrag.arbeitsende.astimezone(LOKALE_ZEITZONE).time(),
                ):
                    violations.append(
                        await self.generate_warning(employee_id, VerstossTyp.NACHTARBEIT, tenant_id=tenant_id, datum=check_date)
                    )

            work_hours = regeln.arbeitsstunden(eintrag)
            if work_hours:
                required_break = regeln.validate_breaks(work_hours)
                # pause_dauer ist in Stunden gespeichert, required_break in Minuten;
                # NULL bedeutet "keine Pause erfasst" und ist 0, nicht "unklar".
                pause_hours = float(eintrag.pause_dauer) if eintrag.pause_dauer is not None else 0.0
                if pause_hours * 60 < required_break:
                    violations.append(
                        await self.generate_warning(employee_id, VerstossTyp.PAUSE_NICHT_EINGEHALTEN, tenant_id=tenant_id, datum=check_date)
                    )

        # Sonn- und Feiertagsarbeit (§17) nur werten, wenn gearbeitet wurde
        if tageswerte["netto_sek"] > 0:
            feiertage = await self.lade_feiertage(tenant_id, check_date.year)
            if regeln.is_holiday(check_date, feiertage):
                violations.append(
                    await self.generate_warning(
                        employee_id, VerstossTyp.FEIERTAGSARBEIT, tenant_id=tenant_id, datum=check_date
                    )
                )
            elif check_date.weekday() == 6:
                violations.append(
                    await self.generate_warning(
                        employee_id, VerstossTyp.SONNTAGSARBEIT, tenant_id=tenant_id, datum=check_date
                    )
                )

        return violations
