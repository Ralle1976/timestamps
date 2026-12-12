"""
TimeStamps Backend - MuSchG Service
Service for Mutterschutzgesetz (Maternity Protection Act) compliance
Implements MuSchG §3-§7 regulations
"""

from datetime import datetime, date, timedelta, time
from typing import List, Optional, Tuple, Dict, Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.muschutz import (
    MutterschutzProfil,
    Beschaeftigungsverbot,
    Stillzeit,
    Gefaehrdungsbeurteilung,
    MutterschutzStatus,
    BeschaeftigungsverbotTyp
)
from app.models.mitarbeiter import Mitarbeiter
from app.schemas.muschutz import (
    Restriction,
    ComplianceStatus
)
from app.exceptions import ValidationError, NotFoundError
from app.models.zeiteintrag import Zeiteintrag
from app.services.ist_abgleich_tag import berechne_tag
from app.utils.rundung import RundungsTyp
from app.utils.schichtpaarung import (
    lokales_datum,
    paare_pausen,
    paare_schichten,
)
from app.utils.zeitfenster import lokale_mitternacht

# MuSchG §5 Abs. 2: 8,5 Stunden taeglich, 90 Stunden in zwei Wochen
MAX_TAGESSTUNDEN_MUSCHG = 8.5
MAX_ZWEIWOHCHENSTUNDEN_MUSCHG = 90.0


class MuSchGService:
    """
    Service for managing maternity protection according to MuSchG regulations.
    Implements German Maternity Protection Act (Mutterschutzgesetz) requirements.
    """
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def register_pregnancy(
        self, 
        employee_id: UUID, 
        expected_date: date,
        tenant_id: UUID
    ) -> MutterschutzProfil:
        """
        Register a pregnancy and create maternity protection profile.
        
        Args:
            employee_id: UUID of the pregnant employee
            expected_date: Expected delivery date (ET)
            tenant_id: Tenant ID for multi-tenancy
            
        Returns:
            Created MutterschutzProfil
            
        Raises:
            ValidationError: If employee already has active pregnancy
            NotFoundError: If employee not found
        """
        # Check if employee exists inside caller's tenant
        emp_res = await self.db.execute(
            select(Mitarbeiter).where(
                Mitarbeiter.id == employee_id,
                Mitarbeiter.tenant_id == tenant_id,
            )
        )
        employee = emp_res.scalar_one_or_none()
        if not employee:
            raise NotFoundError(f"Employee with ID {employee_id} not found")
        
        # Check for existing active pregnancy within tenant
        existing_profile = await self.db.execute(
            select(MutterschutzProfil).where(
                and_(
                    MutterschutzProfil.tenant_id == tenant_id,
                    MutterschutzProfil.employee_id == employee_id,
                    MutterschutzProfil.status == MutterschutzStatus.AKTIV.value
                )
            )
        )
        if existing_profile.scalar_one_or_none():
            raise ValidationError("Employee already has an active pregnancy registration")
        
        # Calculate protection periods according to MuSchG §3
        schutzfrist_beginn, schutzfrist_ende = self.calculate_protection_periods(expected_date)
        
        # Create new profile
        profile = MutterschutzProfil(
            tenant_id=tenant_id,
            employee_id=employee_id,
            schwangerschaft_gemeldet_am=date.today(),
            errechneter_entbindungstermin=expected_date,
            schutzfrist_beginn=schutzfrist_beginn,
            schutzfrist_ende=schutzfrist_ende,
            status=MutterschutzStatus.AKTIV.value
        )
        
        self.db.add(profile)
        await self.db.flush()
        
        return profile
    
    @staticmethod
    def calculate_protection_periods(expected_date: date) -> Tuple[date, date]:
        """
        Calculate protection periods according to MuSchG §3.
        
        Protection period starts 6 weeks before expected delivery
        and ends 8 weeks after delivery (12 weeks for premature/multiple births).
        
        Args:
            expected_date: Expected delivery date
            
        Returns:
            Tuple of (start_date, end_date) for protection period
        """
        # MuSchG §3: Protection period starts 6 weeks before expected delivery
        start_date = expected_date - timedelta(weeks=6)
        
        # MuSchG §3: Protection period ends 8 weeks after delivery
        # Default to 8 weeks, can be extended to 12 weeks for special cases
        end_date = expected_date + timedelta(weeks=8)
        
        return start_date, end_date
    
    async def get_profile(
        self, employee_id: UUID, tenant_id: UUID
    ) -> Optional[MutterschutzProfil]:
        """Load active maternity protection profile strictly scoped by tenant_id."""
        res = await self.db.execute(
            select(MutterschutzProfil).where(
                MutterschutzProfil.tenant_id == tenant_id,
                MutterschutzProfil.employee_id == employee_id,
                MutterschutzProfil.status == MutterschutzStatus.AKTIV.value,
            )
        )
        return res.scalar_one_or_none()

    async def check_work_restrictions(
        self, employee_id: UUID, tenant_id: Optional[UUID] = None
    ) -> List[Restriction]:
        """Check current work restrictions for pregnant employee."""
        restrictions = []
        today = date.today()
        
        # Get active maternity profile
        profile_filters = [
            MutterschutzProfil.employee_id == employee_id,
            MutterschutzProfil.status == MutterschutzStatus.AKTIV.value,
        ]
        if tenant_id is not None:
            profile_filters.append(MutterschutzProfil.tenant_id == tenant_id)
        profile_result = await self.db.execute(
            select(MutterschutzProfil).where(and_(*profile_filters))
        )
        profile = profile_result.scalar_one_or_none()
        
        if not profile:
            return restrictions
        
        # Check if in protection period
        if profile.schutzfrist_beginn <= today <= profile.schutzfrist_ende:
            restrictions.append(
                Restriction(
                    type="ABSOLUTE_EMPLOYMENT_BAN",
                    description="Absolute employment ban during protection period (MuSchG §3)",
                    start_date=profile.schutzfrist_beginn,
                    end_date=profile.schutzfrist_ende,
                    severity="CRITICAL"
                )
            )
        
        # Check for active employment bans
        ban_filters = [
            Beschaeftigungsverbot.employee_id == employee_id,
            Beschaeftigungsverbot.von_datum <= today,
            Beschaeftigungsverbot.bis_datum >= today,
        ]
        if tenant_id is not None:
            ban_filters.append(Beschaeftigungsverbot.tenant_id == tenant_id)
        bans_result = await self.db.execute(
            select(Beschaeftigungsverbot).where(and_(*ban_filters))
        )
        active_bans = bans_result.scalars().all()
        
        for ban in active_bans:
            restriction_type = f"EMPLOYMENT_BAN_{ban.typ}"
            restrictions.append(
                Restriction(
                    type=restriction_type,
                    description=f"Employment ban: {ban.begruendung}",
                    start_date=ban.von_datum,
                    end_date=ban.bis_datum,
                    severity="CRITICAL" if ban.typ == BeschaeftigungsverbotTyp.ABSOLUT.value else "HIGH"
                )
            )
        
        # Check for work hour restrictions (MuSchG §5)
        if profile.schutzfrist_beginn <= today:
            restrictions.append(
                Restriction(
                    type="WORK_HOUR_LIMITS",
                    description="Maximum 8.5 hours/day, 90 hours/2 weeks (MuSchG §5)",
                    start_date=profile.schutzfrist_beginn,
                    end_date=profile.schutzfrist_ende,
                    severity="HIGH"
                )
            )
            
            # Night work ban (MuSchG §6)
            restrictions.append(
                Restriction(
                    type="NIGHT_WORK_BAN",
                    description="Night work prohibited between 20:00-06:00 (MuSchG §6)",
                    start_date=profile.schutzfrist_beginn,
                    end_date=profile.schutzfrist_ende,
                    severity="CRITICAL"
                )
            )
        
        return restrictions
    
    async def enforce_absolute_ban(
        self, employee_id: UUID, check_date: date, tenant_id: Optional[UUID] = None
    ) -> bool:
        """Check if absolute employment ban applies on given date."""
        profile_filters = [
            MutterschutzProfil.employee_id == employee_id,
            MutterschutzProfil.status == MutterschutzStatus.AKTIV.value,
        ]
        if tenant_id is not None:
            profile_filters.append(MutterschutzProfil.tenant_id == tenant_id)
        profile_result = await self.db.execute(
            select(MutterschutzProfil).where(and_(*profile_filters))
        )
        profile = profile_result.scalar_one_or_none()
        
        if not profile:
            return False
        
        # Check if date falls within protection period
        if profile.schutzfrist_beginn <= check_date <= profile.schutzfrist_ende:
            return True
        
        # Check for absolute employment bans
        ban_filters = [
            Beschaeftigungsverbot.employee_id == employee_id,
            Beschaeftigungsverbot.typ == BeschaeftigungsverbotTyp.ABSOLUT.value,
            Beschaeftigungsverbot.von_datum <= check_date,
            Beschaeftigungsverbot.bis_datum >= check_date,
        ]
        if tenant_id is not None:
            ban_filters.append(Beschaeftigungsverbot.tenant_id == tenant_id)
        ban_result = await self.db.execute(
            select(Beschaeftigungsverbot).where(and_(*ban_filters))
        )
        
        return ban_result.scalar_one_or_none() is not None
    
    async def record_nursing_time(
        self, 
        employee_id: UUID, 
        nursing_date: date, 
        minutes: int,
        tenant_id: UUID
    ) -> Stillzeit:
        """
        Record breastfeeding time for nursing mother.
        
        Args:
            employee_id: UUID of the nursing mother
            nursing_date: Date of breastfeeding
            minutes: Duration in minutes (max 120)
            tenant_id: Tenant ID for multi-tenancy
            
        Returns:
            Created Stillzeit record
            
        Raises:
            ValidationError: If minutes > 120 or no active maternity profile
        """
        if minutes > 120:
            raise ValidationError("Breastfeeding time cannot exceed 120 minutes per session")
        
        if minutes <= 0:
            raise ValidationError("Breastfeeding time must be positive")
        
        # Get active maternity profile within tenant
        profile_result = await self.db.execute(
            select(MutterschutzProfil).where(
                and_(
                    MutterschutzProfil.tenant_id == tenant_id,
                    MutterschutzProfil.employee_id == employee_id,
                    MutterschutzProfil.status == MutterschutzStatus.AKTIV.value
                )
            )
        )
        profile = profile_result.scalar_one_or_none()
        
        if not profile:
            raise ValidationError("No active maternity protection profile found for employee")
        
        # Create nursing time record
        stillzeit = Stillzeit(
            tenant_id=tenant_id,
            employee_id=employee_id,
            mutterschutz_profil_id=profile.id,
            datum=nursing_date,
            dauer_minuten=minutes
        )
        
        self.db.add(stillzeit)
        await self.db.flush()
        
        return stillzeit

    async def get_nursing_times(
        self,
        employee_id: UUID,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        tenant_id: Optional[UUID] = None,
    ) -> List[Stillzeit]:
        """Load recorded nursing times scoped by employee and tenant."""
        filters = [Stillzeit.employee_id == employee_id]
        if tenant_id is not None:
            filters.append(Stillzeit.tenant_id == tenant_id)
        if from_date is not None:
            filters.append(Stillzeit.datum >= from_date)
        if to_date is not None:
            filters.append(Stillzeit.datum <= to_date)
        res = await self.db.execute(
            select(Stillzeit).where(and_(*filters)).order_by(Stillzeit.datum.desc())
        )
        return list(res.scalars().all())
    
    async def _stunden_je_tag(
        self, employee_id: UUID, von: date, bis: date, tenant_id: Optional[UUID] = None
    ) -> Dict[date, float]:
        """Netto-Arbeitsstunden je lokalem Tag (Europe/Berlin) aus den Stempeln."""
        filters = [
            Zeiteintrag.user_id == employee_id,
            Zeiteintrag.is_storniert.is_(False),
            Zeiteintrag.timestamp >= lokale_mitternacht(von) - timedelta(days=1),
            Zeiteintrag.timestamp < lokale_mitternacht(bis) + timedelta(days=2),
        ]
        if tenant_id is not None:
            filters.append(Zeiteintrag.tenant_id == tenant_id)
        result = await self.db.execute(select(Zeiteintrag).where(and_(*filters)))
        eintraege = list(result.scalars().all())
        schichten, _ = paare_schichten(eintraege)
        pausen = paare_pausen(eintraege)
        je_tag: Dict[date, list] = {}
        for start, ende in schichten:
            tag = lokales_datum(start)
            if von <= tag <= bis:
                je_tag.setdefault(tag, []).append((start, ende))
        return {
            tag: berechne_tag(
                schichten=tag_schichten, pausen=pausen, rundung=RundungsTyp.KEINE
            )["netto_sek"] / 3600
            for tag, tag_schichten in je_tag.items()
        }

    async def check_work_hours(
        self, employee_id: UUID, tenant_id: Optional[UUID] = None
    ) -> bool:
        """
        Check if work hours comply with MuSchG §5 restrictions.

        Maximum 8.5 hours per day and 90 hours per 2 weeks.
        """
        today = date.today()

        # Get active maternity profile
        profile_filters = [
            MutterschutzProfil.employee_id == employee_id,
            MutterschutzProfil.status == MutterschutzStatus.AKTIV.value,
        ]
        if tenant_id is not None:
            profile_filters.append(MutterschutzProfil.tenant_id == tenant_id)
        profile_result = await self.db.execute(
            select(MutterschutzProfil).where(and_(*profile_filters))
        )
        profile = profile_result.scalar_one_or_none()

        if not profile or today < profile.schutzfrist_beginn:
            return True  # No restrictions apply yet

        von = today - timedelta(days=13)
        if tenant_id is not None:
            stunden = await self._stunden_je_tag(employee_id, von, today, tenant_id=tenant_id)
        else:
            stunden = await self._stunden_je_tag(employee_id, von, today)

        if stunden.get(today, 0.0) > MAX_TAGESSTUNDEN_MUSCHG:
            return False
        if sum(stunden.values()) > MAX_ZWEIWOHCHENSTUNDEN_MUSCHG:
            return False
        return True
    
    @staticmethod
    def check_night_ban(work_time) -> bool:
        """
        Check if work time falls under night work ban (MuSchG §6).
        
        Night work is prohibited between 20:00 and 06:00.
        
        Args:
            work_time: DateTime or time to check
            
        Returns:
            True if work is prohibited (night time), False otherwise
        """
        # MuSchG §6: Night work ban between 20:00 and 06:00
        night_start = time(20, 0)  # 20:00
        night_end = time(6, 0)     # 06:00
        
        # Handle both datetime and time objects
        if isinstance(work_time, datetime):
            work_time_only = work_time.time()
        else:
            work_time_only = work_time  # Already a time object
        
        # Check if time falls in night period
        if night_start <= work_time_only or work_time_only < night_end:
            return True  # Night work - prohibited
        
        return False  # Day work - allowed
    
    async def create_risk_assessment(
        self,
        employee_id: UUID,
        factors: Dict[str, Any],
        tenant_id: UUID
    ) -> Gefaehrdungsbeurteilung:
        """
        Create risk assessment for pregnant employee.
        
        Args:
            employee_id: UUID of the pregnant employee
            factors: Dictionary with risk factors
            tenant_id: Tenant ID for multi-tenancy
            
        Returns:
            Created Gefaehrdungsbeurteilung
            
        Raises:
            ValidationError: If no active maternity profile exists
        """
        # Get active maternity profile within tenant
        profile_result = await self.db.execute(
            select(MutterschutzProfil).where(
                and_(
                    MutterschutzProfil.tenant_id == tenant_id,
                    MutterschutzProfil.employee_id == employee_id,
                    MutterschutzProfil.status == MutterschutzStatus.AKTIV.value
                )
            )
        )
        profile = profile_result.scalar_one_or_none()
        
        if not profile:
            raise ValidationError("No active maternity protection profile found for employee")
        
        # Determine assessment result based on factors
        result = self._assess_risk_factors(factors)
        
        # Calculate next assessment date
        next_assessment = date.today() + timedelta(weeks=4)  # Monthly assessments
        
        # Create risk assessment
        assessment = Gefaehrdungsbeurteilung(
            tenant_id=tenant_id,
            employee_id=employee_id,
            mutterschutz_profil_id=profile.id,
            datum=date.today(),
            gefaehrdungsfaktoren=factors,
            massnahmen=self._generate_measures(factors, result),
            beurteilung_ergebnis=result,
            naechste_beurteilung=next_assessment
        )
        
        self.db.add(assessment)
        await self.db.flush()
        
        return assessment
    
    def _assess_risk_factors(self, factors: Dict[str, Any]) -> str:
        """
        Assess risk factors and determine result category.
        
        Args:
            factors: Dictionary with risk factors
            
        Returns:
            Assessment result: UNBEDENKLICH, EINSCHRAENKUNGEN, or BESCHAEFTIGUNGSVERBOT
        """
        # Simplified risk assessment logic
        # In real implementation, this would be more sophisticated
        
        high_risk_factors = factors.get("high_risk", [])
        medium_risk_factors = factors.get("medium_risk", [])
        
        if high_risk_factors:
            return "BESCHAEFTIGUNGSVERBOT"
        elif medium_risk_factors:
            return "EINSCHRAENKUNGEN"
        else:
            return "UNBEDENKLICH"
    
    def _generate_measures(self, factors: Dict[str, Any], result: str) -> str:
        """
        Generate recommended measures based on risk factors.
        
        Args:
            factors: Dictionary with risk factors
            result: Assessment result
            
        Returns:
            Recommended measures text
        """
        measures = []
        
        if result == "BESCHAEFTIGUNGSVERBOT":
            measures.append("Sofortiges Beschäftigungsverbot gemäß MuSchG §4")
            measures.append("Ärztliche Untersuchung erforderlich")
        elif result == "EINSCHRAENKUNGEN":
            measures.append("Arbeitszeitreduzierung auf 6 Stunden täglich")
            measures.append("Verlegung auf risikoarmen Arbeitsplatz")
            measures.append("Verstärkte Pausengestaltung")
        else:
            measures.append("Weitere Beobachtung und regelmäßige Kontrollen")
            measures.append("Arbeitsplatz ergonomisch optimieren")
        
        return "; ".join(measures)
    
    async def get_compliance_status(
        self, employee_id: UUID, tenant_id: Optional[UUID] = None
    ) -> ComplianceStatus:
        """Get overall compliance status for pregnant employee."""
        today = date.today()
        
        # Get active maternity profile
        profile_filters = [
            MutterschutzProfil.employee_id == employee_id,
            MutterschutzProfil.status == MutterschutzStatus.AKTIV.value,
        ]
        if tenant_id is not None:
            profile_filters.append(MutterschutzProfil.tenant_id == tenant_id)
        profile_result = await self.db.execute(
            select(MutterschutzProfil).where(and_(*profile_filters))
        )
        profile = profile_result.scalar_one_or_none()
        
        if not profile:
            return ComplianceStatus(
                employee_id=employee_id,
                is_compliant=True,
                overall_status="NO_MATERNITY_PROTECTION",
                violations=[],
                restrictions=[]
            )
        
        violations = []
        
        # Check work restrictions
        restrictions = await self.check_work_restrictions(employee_id, tenant_id=tenant_id)
        
        # Check work hours compliance
        if not await self.check_work_hours(employee_id, tenant_id=tenant_id):
            violations.append("WORK_HOURS_EXCEEDED")
        
        # Check for active employment bans
        active_bans = [r for r in restrictions if r.type.endswith("EMPLOYMENT_BAN")]
        if active_bans:
            violations.append("EMPLOYMENT_BAN_ACTIVE")
        
        # Determine overall status
        if violations:
            overall_status = "NON_COMPLIANT"
        elif profile.schutzfrist_beginn <= today <= profile.schutzfrist_ende:
            overall_status = "PROTECTION_PERIOD_ACTIVE"
        elif today < profile.schutzfrist_beginn:
            overall_status = "PRE_PROTECTION_PERIOD"
        else:
            overall_status = "POST_PROTECTION_PERIOD"
        
        return ComplianceStatus(
            employee_id=employee_id,
            is_compliant=len(violations) == 0,
            overall_status=overall_status,
            violations=violations,
            restrictions=restrictions
        )
    
    # =============================================================================
    # STATIC METHODS FOR VALIDATION (can be used without db session)
    # =============================================================================
    
    @staticmethod
    def check_daily_hours_limit(hours: float) -> bool:
        """
        Check if daily hours comply with MuSchG §5 limit.
        
        Maximum 8.5 hours per day for pregnant employees.
        
        Args:
            hours: Number of hours worked
            
        Returns:
            True if within limit, False otherwise
        """
        return hours <= 8.5
    
    @staticmethod
    def check_biweekly_hours_limit(hours: float) -> bool:
        """
        Check if biweekly hours comply with MuSchG §5 limit.
        
        Maximum 90 hours per 2 weeks for pregnant employees.
        
        Args:
            hours: Number of hours worked in 2 weeks
            
        Returns:
            True if within limit, False otherwise
        """
        return hours <= 90.0
    
    @staticmethod
    def check_sunday_holiday_ban(work_date: date) -> bool:
        """
        Check if work is allowed on given date (MuSchG §6).
        
        Sundays and public holidays are generally prohibited.
        
        Args:
            work_date: Date to check
            
        Returns:
            True if work is prohibited (Sunday/holiday), False otherwise
        """
        # MuSchG §6: No work on Sundays
        # 0 = Monday, 6 = Sunday
        if work_date.weekday() == 6:
            return True
        
        # List of German public holidays (simplified)
        # In production, use a proper holiday library
        holiday_dates = [
            # New Year's Day
            date(work_date.year, 1, 1),
            # German Unity Day
            date(work_date.year, 10, 3),
            # Christmas
            date(work_date.year, 12, 25),
            date(work_date.year, 12, 26),
        ]
        
        if work_date in holiday_dates:
            return True
        
        return False
    
    @staticmethod
    def validate_nursing_time_duration(minutes: int) -> bool:
        """
        Validate breastfeeding time duration (MuSchG §7).
        
        Minimum 30 minutes per session, maximum 120 minutes.
        
        Args:
            minutes: Duration in minutes
            
        Returns:
            True if valid, False otherwise
        """
        return 30 <= minutes <= 120
    
    @staticmethod
    def check_heavy_lifting_allowed(weight_kg: float, regular: bool = False) -> bool:
        """
        Check if heavy lifting is allowed (MuSchG §4).
        
        - Regular lifting: max 5kg for pregnant women
        - Occasional lifting: max 10kg for pregnant women
        
        Args:
            weight_kg: Weight in kilograms
            regular: True if regular lifting, False if occasional
            
        Returns:
            True if allowed, False if prohibited
        """
        if regular:
            return weight_kg <= 5.0
        else:
            return weight_kg <= 10.0
    
    @staticmethod
    def check_hazardous_substances_allowed(substances: List[str]) -> bool:
        """
        Check if work with hazardous substances is allowed (MuSchG §4).
        
        Pregnant women must not work with certain hazardous substances.
        
        Args:
            substances: List of substances encountered
            
        Returns:
            True if allowed (no hazardous substances), False if prohibited
        """
        # List of prohibited substances for pregnant women
        prohibited = [
            "blei", "quecksilber", "lösungsmittel", "chrom", "asbest",
            "benzol", "formaldehyd", "nitrosamine", "pestizide"
        ]
        
        for substance in substances:
            if substance.lower() in prohibited:
                return False
        
        return True