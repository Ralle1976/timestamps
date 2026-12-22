"""
TimeStamps Backend - MuSchG Service Unit Tests
Tests für Mutterschutzgesetz-Compliance
"""
import pytest
from datetime import date, time, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import uuid


def _scalar_one_or_none(value):
    res = MagicMock()
    res.scalar_one_or_none.return_value = value
    return res


def _scalars_all(values):
    res = MagicMock()
    res.scalars.return_value.all.return_value = values
    return res


class TestProtectionPeriodCalculation:
    """Tests für Schutzfristen-Berechnung nach MuSchG §3"""

    def test_calculate_protection_start_6_weeks(self):
        """Test: Schutzfrist beginnt 6 Wochen vor ET"""
        from app.services.muschg_service import MuSchGService

        expected_date = date(2025, 6, 15)
        start, end = MuSchGService.calculate_protection_periods(expected_date)

        # 6 Wochen = 42 Tage vor ET
        expected_start = expected_date - timedelta(days=42)
        assert start == expected_start

    def test_calculate_protection_end_8_weeks(self):
        """Test: Schutzfrist endet 8 Wochen nach ET"""
        from app.services.muschg_service import MuSchGService

        expected_date = date(2025, 6, 15)
        start, end = MuSchGService.calculate_protection_periods(expected_date)

        # 8 Wochen = 56 Tage nach ET
        expected_end = expected_date + timedelta(days=56)
        assert end == expected_end

    def test_protection_period_total_14_weeks(self):
        """Test: Gesamte Schutzfrist = 14 Wochen"""
        from app.services.muschg_service import MuSchGService

        expected_date = date(2025, 6, 15)
        start, end = MuSchGService.calculate_protection_periods(expected_date)

        total_days = (end - start).days
        # 6 + 8 Wochen = 98 Tage
        assert total_days == 98


class TestWorkHoursRestrictions:
    """Tests für Arbeitszeitbeschraenkungen nach MuSchG §4"""

    def test_max_daily_hours_8_5(self):
        """Test: Max 8.5h pro Tag fuer Schwangere"""
        from app.services.muschg_service import MuSchGService

        result = MuSchGService.check_daily_hours_limit(8.5)
        assert result is True

        result = MuSchGService.check_daily_hours_limit(9.0)
        assert result is False

    def test_max_biweekly_hours_90(self):
        """Test: Max 90h in 2 Wochen"""
        from app.services.muschg_service import MuSchGService

        result = MuSchGService.check_biweekly_hours_limit(89.0)
        assert result is True

        result = MuSchGService.check_biweekly_hours_limit(91.0)
        assert result is False


class TestNightWorkBan:
    """Tests für Nachtarbeitsverbot nach MuSchG §5"""

    def test_night_work_banned_after_8pm(self):
        """Test: Arbeit nach 20:00 ist verboten"""
        from app.services.muschg_service import MuSchGService

        result = MuSchGService.check_night_ban(time(20, 30))
        assert result is True  # Nachtarbeit erkannt

    def test_night_work_banned_before_6am(self):
        """Test: Arbeit vor 06:00 ist verboten"""
        from app.services.muschg_service import MuSchGService

        result = MuSchGService.check_night_ban(time(5, 30))
        assert result is True  # Nachtarbeit erkannt

    def test_day_work_allowed(self):
        """Test: Arbeit zwischen 06:00-20:00 ist erlaubt"""
        from app.services.muschg_service import MuSchGService

        result = MuSchGService.check_night_ban(time(14, 0))
        assert result is False  # Keine Nachtarbeit


class TestSundayWorkBan:
    """Tests für Sonntagsarbeitsverbot nach MuSchG §6"""

    def test_sunday_work_banned(self):
        """Test: Sonntagsarbeit ist verboten"""
        from app.services.muschg_service import MuSchGService

        # Finde naechsten Sonntag
        today = date.today()
        days_until_sunday = (6 - today.weekday()) % 7
        if days_until_sunday == 0:
            days_until_sunday = 7
        next_sunday = today + timedelta(days=days_until_sunday)

        result = MuSchGService.check_sunday_holiday_ban(next_sunday)
        assert result is True  # Sonntagsarbeit verboten

    def test_weekday_work_allowed(self):
        """Test: Werktage sind erlaubt"""
        from app.services.muschg_service import MuSchGService

        # Finde naechsten Dienstag
        today = date.today()
        days_until_tuesday = (1 - today.weekday()) % 7
        if days_until_tuesday == 0:
            days_until_tuesday = 7
        next_tuesday = today + timedelta(days=days_until_tuesday)

        result = MuSchGService.check_sunday_holiday_ban(next_tuesday)
        assert result is False


@pytest.mark.asyncio
class TestPregnancyRegistration:
    """Tests für Schwangerschaftsmeldung"""

    async def test_register_pregnancy_creates_profile(self):
        """Test: Schwangerschaftsmeldung erstellt Profil mit korrekten Schutzfristen"""
        from app.models.muschutz import MutterschutzStatus
        from app.services.muschg_service import MuSchGService

        employee_id = uuid.uuid4()
        tenant_id = uuid.uuid4()
        expected_date = date(2025, 8, 15)

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(
            side_effect=[
                _scalar_one_or_none(SimpleNamespace(id=employee_id, tenant_id=tenant_id)),
                _scalar_one_or_none(None),
            ]
        )
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        service = MuSchGService(mock_db)
        profile = await service.register_pregnancy(
            employee_id=employee_id,
            expected_date=expected_date,
            tenant_id=tenant_id,
        )

        assert profile.employee_id == employee_id
        assert profile.tenant_id == tenant_id
        assert profile.errechneter_entbindungstermin == expected_date
        assert profile.schutzfrist_beginn == expected_date - timedelta(weeks=6)
        assert profile.schutzfrist_ende == expected_date + timedelta(weeks=8)
        assert profile.status == MutterschutzStatus.AKTIV.value
        mock_db.add.assert_called_once_with(profile)
        mock_db.flush.assert_awaited_once()

    async def test_register_pregnancy_calculates_periods(self):
        """Test: Schutzfristen werden automatisch berechnet"""
        from app.services.muschg_service import MuSchGService

        expected_date = date(2025, 8, 15)

        # Verify dates are calculated correctly
        start, end = MuSchGService.calculate_protection_periods(expected_date)

        expected_start = expected_date - timedelta(days=42)  # 6 Wochen
        expected_end = expected_date + timedelta(days=56)    # 8 Wochen

        assert start == expected_start
        assert end == expected_end


@pytest.mark.asyncio
class TestNursingTime:
    """Tests für Stillzeit-Erfassung nach MuSchG §7"""

    async def test_record_nursing_time(self):
        """Test: Stillzeit wird gegen aktives Mutterschutzprofil erfasst"""
        from app.services.muschg_service import MuSchGService

        employee_id = uuid.uuid4()
        tenant_id = uuid.uuid4()
        profile_id = uuid.uuid4()
        today = date.today()
        minutes = 60  # 2x 30min Stillzeit

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(
            return_value=_scalar_one_or_none(SimpleNamespace(id=profile_id))
        )
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        service = MuSchGService(mock_db)
        result = await service.record_nursing_time(
            employee_id=employee_id,
            nursing_date=today,
            minutes=minutes,
            tenant_id=tenant_id,
        )

        assert result.employee_id == employee_id
        assert result.tenant_id == tenant_id
        assert result.mutterschutz_profil_id == profile_id
        assert result.datum == today
        assert result.dauer_minuten == minutes
        mock_db.add.assert_called_once_with(result)
        mock_db.flush.assert_awaited_once()

    async def test_nursing_time_min_30_minutes(self):
        """Test: Mindestens 30min Stillzeit erlaubt"""
        from app.services.muschg_service import MuSchGService

        # Stillzeit ist mindestens 30min zweimal taeglich
        assert MuSchGService.validate_nursing_time_duration(30) is True
        assert MuSchGService.validate_nursing_time_duration(60) is True
        assert MuSchGService.validate_nursing_time_duration(15) is False


@pytest.mark.asyncio
class TestRiskAssessment:
    """Tests für Gefaehrdungsbeurteilung nach MuSchG §10"""

    async def test_create_risk_assessment(self):
        """Test: Gefaehrdungsbeurteilung bewertet Faktoren und leitet Massnahmen ab"""
        from app.services.muschg_service import MuSchGService

        employee_id = uuid.uuid4()
        tenant_id = uuid.uuid4()
        profile_id = uuid.uuid4()
        factors = {
            "high_risk": [],
            "medium_risk": ["stehend", "heben_schwer"],
        }

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(
            return_value=_scalar_one_or_none(SimpleNamespace(id=profile_id))
        )
        mock_db.add = MagicMock()
        mock_db.flush = AsyncMock()

        service = MuSchGService(mock_db)
        result = await service.create_risk_assessment(
            employee_id=employee_id,
            factors=factors,
            tenant_id=tenant_id,
        )

        assert result.employee_id == employee_id
        assert result.tenant_id == tenant_id
        assert result.mutterschutz_profil_id == profile_id
        assert result.gefaehrdungsfaktoren == factors
        assert result.beurteilung_ergebnis == "EINSCHRAENKUNGEN"
        assert "Arbeitszeitreduzierung" in result.massnahmen
        assert result.naechste_beurteilung == date.today() + timedelta(weeks=4)
        mock_db.add.assert_called_once_with(result)
        mock_db.flush.assert_awaited_once()


@pytest.mark.asyncio
class TestComplianceStatus:
    """Tests für Compliance-Status"""

    async def test_green_status_no_issues(self):
        """Test: Compliant vor Schutzfrist ohne Beschaeftigungsverbot"""
        from app.services.muschg_service import MuSchGService

        employee_id = uuid.uuid4()
        tenant_id = uuid.uuid4()
        today = date.today()
        profile = SimpleNamespace(
            status="AKTIV",
            schutzfrist_beginn=today + timedelta(days=30),
            schutzfrist_ende=today + timedelta(days=128),
        )

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(
            side_effect=[
                _scalar_one_or_none(profile),  # get_compliance_status -> profile
                _scalar_one_or_none(profile),  # check_work_restrictions -> profile
                _scalars_all([]),              # check_work_restrictions -> bans
                _scalar_one_or_none(profile),  # check_work_hours -> profile
            ]
        )

        service = MuSchGService(mock_db)
        result = await service.get_compliance_status(employee_id, tenant_id=tenant_id)

        assert result.employee_id == employee_id
        assert result.is_compliant is True
        assert result.overall_status == "PRE_PROTECTION_PERIOD"
        assert result.violations == []
        assert result.restrictions == []

    async def test_red_status_in_protection_period(self):
        """Test: Status waehrend Schutzfrist meldet absolutes Beschaeftigungsverbot"""
        from app.services.muschg_service import MuSchGService

        employee_id = uuid.uuid4()
        tenant_id = uuid.uuid4()
        today = date.today()
        profile = SimpleNamespace(
            status="AKTIV",
            schutzfrist_beginn=today - timedelta(days=5),
            schutzfrist_ende=today + timedelta(days=50),
        )

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(
            side_effect=[
                _scalar_one_or_none(profile),  # get_compliance_status -> profile
                _scalar_one_or_none(profile),  # check_work_restrictions -> profile
                _scalars_all([]),              # check_work_restrictions -> bans
                _scalar_one_or_none(profile),  # check_work_hours -> profile
                _scalars_all([]),              # _stunden_je_tag -> zeiteintraege
            ]
        )

        service = MuSchGService(mock_db)
        result = await service.get_compliance_status(employee_id, tenant_id=tenant_id)

        assert result.is_compliant is False
        assert result.overall_status == "NON_COMPLIANT"
        assert "EMPLOYMENT_BAN_ACTIVE" in result.violations
        assert any(r.type == "ABSOLUTE_EMPLOYMENT_BAN" for r in result.restrictions)


@pytest.mark.asyncio
class TestAbsoluteBan:
    """Tests für absolutes Beschaeftigungsverbot"""

    async def test_absolute_ban_during_protection(self):
        """Test: Absolutes Verbot waehrend 6 Wochen vor ET"""
        from app.services.muschg_service import MuSchGService

        today = date.today()
        expected_date = today + timedelta(days=30)
        protection_start, protection_end = MuSchGService.calculate_protection_periods(expected_date)
        profile = SimpleNamespace(
            errechneter_entbindungstermin=expected_date,
            schutzfrist_beginn=protection_start,
            schutzfrist_ende=protection_end,
        )

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=_scalar_one_or_none(profile))

        service = MuSchGService(mock_db)
        result = await service.enforce_absolute_ban(uuid.uuid4(), today, tenant_id=uuid.uuid4())

        assert result is True

    async def test_no_ban_before_protection(self):
        """Test: Kein absolutes Verbot vor Schutzfrist ohne Einzelverbot"""
        from app.services.muschg_service import MuSchGService

        today = date.today()
        profile = SimpleNamespace(
            errechneter_entbindungstermin=today + timedelta(days=120),
            schutzfrist_beginn=today + timedelta(days=78),
            schutzfrist_ende=today + timedelta(days=176),
        )

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(
            side_effect=[
                _scalar_one_or_none(profile),  # profile lookup
                _scalar_one_or_none(None),     # no Beschaeftigungsverbot
            ]
        )

        service = MuSchGService(mock_db)
        result = await service.enforce_absolute_ban(uuid.uuid4(), today, tenant_id=uuid.uuid4())

        assert result is False


class TestWorkRestrictions:
    """Tests für Arbeitsbeschraenkungen"""

    def test_no_heavy_lifting(self):
        """Test: Keine schweren Lasten (>5kg regelmaessig, >10kg gelegentlich)"""
        from app.services.muschg_service import MuSchGService

        # Regelmaessiges Heben
        assert MuSchGService.check_heavy_lifting_allowed(4.0, regular=True) is True
        assert MuSchGService.check_heavy_lifting_allowed(6.0, regular=True) is False

        # Gelegentliches Heben
        assert MuSchGService.check_heavy_lifting_allowed(9.0, regular=False) is True
        assert MuSchGService.check_heavy_lifting_allowed(11.0, regular=False) is False

    def test_no_hazardous_substances(self):
        """Test: Keine Gefahrstoffe"""
        from app.services.muschg_service import MuSchGService

        hazardous_list = ["Blei", "Quecksilber", "Loesungsmittel"]
        result = MuSchGService.check_hazardous_substances_allowed(hazardous_list)
        assert result is False

        safe_list = []
        result = MuSchGService.check_hazardous_substances_allowed(safe_list)
        assert result is True
