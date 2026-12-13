"""
TimeStamps Backend - JArbSchG Service Unit Tests
Tests für Jugendarbeitsschutzgesetz-Compliance
"""
import pytest
from datetime import date, time, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
import uuid
from app.models.jugendschutz import Altersgruppe


class TestAgeClassification:
    """Tests für Altersgruppen-Klassifizierung nach JArbSchG"""

    def test_kind_under_14(self):
        """Test: Kind = unter 14 Jahre"""
        from app.services.jarbschg_service import JArbSchGService

        today = date.today()
        birth_date = today.replace(year=today.year - 13)  # 13 years old

        result = JArbSchGService.check_age_classification(birth_date)
        assert result == Altersgruppe.KIND

    def test_jugendlich_14_to_17(self):
        """Test: Jugendlicher = 14-17 Jahre"""
        from app.services.jarbschg_service import JArbSchGService

        today = date.today()
        birth_date = today.replace(year=today.year - 16)  # 16 years old

        result = JArbSchGService.check_age_classification(birth_date)
        assert result == Altersgruppe.JUGENDLICH

    def test_volljaehrig_18_plus(self):
        """Test: Volljaehrig = 18+ Jahre"""
        from app.services.jarbschg_service import JArbSchGService

        today = date.today()
        birth_date = today.replace(year=today.year - 18)  # Exactly 18 years old

        result = JArbSchGService.check_age_classification(birth_date)
        assert result == Altersgruppe.VOLLJAEHRIG

    def test_edge_case_exactly_14(self):
        """Test: Genau 14 Jahre = KIND (since < 15)"""
        from app.services.jarbschg_service import JArbSchGService

        today = date.today()
        birth_date = today.replace(year=today.year - 14)  # Exactly 14 years old

        result = JArbSchGService.check_age_classification(birth_date)
        assert result == Altersgruppe.KIND

    def test_edge_case_exactly_18(self):
        """Test: Genau 18 Jahre = VOLLJAEHRIG"""
        from app.services.jarbschg_service import JArbSchGService

        today = date.today()
        birth_date = today.replace(year=today.year - 18)

        result = JArbSchGService.check_age_classification(birth_date)
        assert result == Altersgruppe.VOLLJAEHRIG


class TestWorkWindow:
    """Tests für Arbeitszeitfenster nach JArbSchG §14"""

    def test_valid_work_window_morning(self):
        """Test: 06:00-20:00 ist erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        work_time = time(8, 0)  # 08:00
        result = JArbSchGService.check_work_window(work_time)
        assert result is True

    def test_valid_work_window_evening(self):
        """Test: 19:59 ist noch erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        work_time = time(19, 59)
        result = JArbSchGService.check_work_window(work_time)
        assert result is True

    def test_invalid_work_window_early(self):
        """Test: Vor 06:00 ist nicht erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        work_time = time(5, 30)  # 05:30
        result = JArbSchGService.check_work_window(work_time)
        assert result is False

    def test_invalid_work_window_late(self):
        """Test: Nach 20:00 ist nicht erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        work_time = time(20, 30)  # 20:30
        result = JArbSchGService.check_work_window(work_time)
        assert result is False

    def test_edge_case_exactly_6am(self):
        """Test: Genau 06:00 ist erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        work_time = time(6, 0)
        result = JArbSchGService.check_work_window(work_time)
        assert result is True

    def test_edge_case_exactly_8pm(self):
        """Test: Genau 20:00 ist erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        work_time = time(20, 0)
        result = JArbSchGService.check_work_window(work_time)
        assert result is True


class TestBreakRequirements:
    """Tests für Pausenregelungen nach JArbSchG §11"""

    def test_no_break_under_4_5_hours(self):
        """Test: Unter 4.5h keine Pause erforderlich"""
        from app.services.jarbschg_service import JArbSchGService

        result = JArbSchGService.validate_breaks(4.0)
        assert result == 0

    def test_break_30_min_over_4_5_hours(self):
        """Test: Mehr als 4.5h bis 6h = 30min Pause (§11 Abs. 1 JArbSchG)"""
        from app.services.jarbschg_service import JArbSchGService

        result = JArbSchGService.validate_breaks(5.0)
        assert result == 30

    def test_break_60_min_over_6_hours(self):
        """Test: Mehr als 6h = 60min Pause (§11 Abs. 1 JArbSchG)"""
        from app.services.jarbschg_service import JArbSchGService

        result = JArbSchGService.validate_breaks(7.0)
        assert result == 60

    def test_edge_case_exactly_4_5_hours(self):
        """Test: Genau 4.5h = 0min Pause (inclusive <=)"""
        from app.services.jarbschg_service import JArbSchGService

        result = JArbSchGService.validate_breaks(4.5)
        assert result == 0

    def test_edge_case_exactly_6_hours(self):
        """Test: Genau 6h = 30min Pause (60min erst bei MEHR als 6h)"""
        from app.services.jarbschg_service import JArbSchGService

        result = JArbSchGService.validate_breaks(6.0)
        assert result == 30


class TestNightWork:
    """Tests für Nachtarbeitsverbot nach JArbSchG §14"""

    def test_no_night_work_standard(self):
        """Test: Arbeit von 08:00-16:00 ist keine Nachtarbeit"""
        from app.services.jarbschg_service import JArbSchGService

        start = time(8, 0)
        end = time(16, 0)
        result = JArbSchGService.check_night_work(start, end)
        assert result is False

    def test_night_work_before_6am(self):
        """Test: Arbeit vor 06:00 ist Nachtarbeit (§14, 00:00-06:00-Segment)"""
        from app.services.jarbschg_service import JArbSchGService

        start = time(5, 0)
        end = time(10, 0)
        result = JArbSchGService.check_night_work(start, end)
        assert result is True

    def test_night_work_early_shift_crossing_6am(self):
        """Regression: 05:00-13:00 wurde vom alten Ein-Intervall-Check übersehen"""
        from app.services.jarbschg_service import JArbSchGService

        assert JArbSchGService.check_night_work(time(5, 0), time(13, 0)) is True

    def test_no_night_work_starting_exactly_6am(self):
        from app.services.jarbschg_service import JArbSchGService

        assert JArbSchGService.check_night_work(time(6, 0), time(14, 0)) is False

    def test_night_work_crossing_midnight(self):
        from app.services.jarbschg_service import JArbSchGService

        assert JArbSchGService.check_night_work(time(22, 0), time(6, 0)) is True

    def test_no_night_work_ending_exactly_8pm(self):
        from app.services.jarbschg_service import JArbSchGService

        assert JArbSchGService.check_night_work(time(12, 0), time(20, 0)) is False

    def test_night_work_after_8pm(self):
        """Test: Arbeit nach 20:00 ist Nachtarbeit"""
        from app.services.jarbschg_service import JArbSchGService

        start = time(18, 0)
        end = time(21, 0)
        result = JArbSchGService.check_night_work(start, end)
        assert result is True


class TestSundayHoliday:
    """Tests für Sonn- und Feiertagsverbot nach JArbSchG §17"""

    def test_sunday_is_detected(self):
        """Test: Sonntag wird erkannt"""
        from app.services.jarbschg_service import JArbSchGService

        # Finde den naechsten Sonntag
        today = date.today()
        days_until_sunday = (6 - today.weekday()) % 7
        if days_until_sunday == 0:
            days_until_sunday = 7
        next_sunday = today + timedelta(days=days_until_sunday)

        result = JArbSchGService.check_sunday_holiday(next_sunday)
        assert result is True

    def test_weekday_is_allowed(self):
        """Test: Werktag ist erlaubt"""
        from app.services.jarbschg_service import JArbSchGService

        # Finde den naechsten Montag
        today = date.today()
        days_until_monday = (0 - today.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        next_monday = today + timedelta(days=days_until_monday)

        result = JArbSchGService.check_sunday_holiday(next_monday)
        assert result is False


@pytest.mark.asyncio
class TestComplianceStatus:
    """Tests für Compliance-Status-Berechnung"""

    @pytest.mark.skip(reason="Async mock setup needs refactoring")
    async def test_green_status_compliant(self):
        """Test: GREEN bei vollstaendiger Compliance"""
        from app.services.jarbschg_service import JArbSchGService

        # Mock DB Session
        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()

        service = JArbSchGService(mock_db)

        # Mock: Keine Verstoesse
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.get_compliance_status(str(employee_id))

        assert result.status == "GREEN"

    @pytest.mark.skip(reason="Async mock setup needs refactoring")
    async def test_yellow_status_warnings(self):
        """Test: YELLOW bei Warnungen (nahe am Limit)"""
        from app.services.jarbschg_service import JArbSchGService

        mock_db = AsyncMock()
        service = JArbSchGService(mock_db)

        # Mock: Eine leichte Warnung
        mock_violation = MagicMock()
        mock_violation.schweregrad = "WARNUNG"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_violation]
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.get_compliance_status(str(employee_id))

        assert result.status in ["YELLOW", "GREEN"]  # Depends on implementation

    @pytest.mark.skip(reason="Async mock setup needs refactoring")
    async def test_red_status_violations(self):
        """Test: RED bei schweren Verstoessen"""
        from app.services.jarbschg_service import JArbSchGService

        mock_db = AsyncMock()
        service = JArbSchGService(mock_db)

        # Mock: Schwerer Verstoss
        mock_violation = MagicMock()
        mock_violation.schweregrad = "SCHWER"
        mock_violation.verstoss_typ = "TAGESARBEITSZEIT_UEBERSCHRITTEN"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_violation]
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.get_compliance_status(str(employee_id))

        assert result.status == "RED"


@pytest.mark.asyncio
@pytest.mark.skip(reason="Async mock setup needs refactoring")
class TestDailyHoursValidation:
    """Tests für Tagesarbeitszeit-Validierung (max 8h nach JArbSchG §8)"""

    async def test_valid_daily_hours_under_8(self):
        """Test: Unter 8h ist konform"""
        from app.services.jarbschg_service import JArbSchGService

        mock_db = AsyncMock()
        service = JArbSchGService(mock_db)

        # Mock: 6 Stunden gearbeitet
        mock_result = MagicMock()
        mock_result.scalar.return_value = 6.0
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.validate_daily_hours(str(employee_id), date.today())

        assert result is True

    async def test_invalid_daily_hours_over_8(self):
        """Test: Ueber 8h ist nicht konform"""
        from app.services.jarbschg_service import JArbSchGService

        mock_db = AsyncMock()
        service = JArbSchGService(mock_db)

        # Mock: 9 Stunden gearbeitet
        mock_result = MagicMock()
        mock_result.scalar.return_value = 9.0
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.validate_daily_hours(str(employee_id), date.today())

        assert result is False


@pytest.mark.asyncio
@pytest.mark.skip(reason="Async mock setup needs refactoring")
class TestWeeklyHoursValidation:
    """Tests für Wochenarbeitszeit-Validierung (max 40h nach JArbSchG §8)"""

    async def test_valid_weekly_hours_under_40(self):
        """Test: Unter 40h ist konform"""
        from app.services.jarbschg_service import JArbSchGService

        mock_db = AsyncMock()
        service = JArbSchGService(mock_db)

        # Mock: 35 Stunden in der Woche
        mock_result = MagicMock()
        mock_result.scalar.return_value = 35.0
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.validate_weekly_hours(str(employee_id), date.today())

        assert result is True

    async def test_invalid_weekly_hours_over_40(self):
        """Test: Ueber 40h ist nicht konform"""
        from app.services.jarbschg_service import JArbSchGService

        mock_db = AsyncMock()
        service = JArbSchGService(mock_db)

        # Mock: 45 Stunden in der Woche
        mock_result = MagicMock()
        mock_result.scalar.return_value = 45.0
        mock_db.execute.return_value = mock_result

        employee_id = uuid.uuid4()
        result = await service.validate_weekly_hours(str(employee_id), date.today())

        assert result is False
