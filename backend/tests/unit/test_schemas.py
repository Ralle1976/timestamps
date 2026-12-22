"""
Unit Tests for Pydantic Input Validation
Tests XSS sanitization, UUID validation, GPS consent, and other security features
"""
import pytest
from pydantic import ValidationError
from datetime import date
import uuid

from app.models.schemas import (
    ClockInRequest,
    ZeitTyp,
    AntragCreateRequest,
    AntragTyp,
    AntragApprovalRequest,
    AntragStatus,
    KolonneCreateRequest,
    AuftragCreateRequest,
    ZeitHistoryRequest,
)


# =============================================================================
# CLOCKIN REQUEST TESTS
# =============================================================================


class TestClockInRequest:
    """Test ClockInRequest validation and sanitization"""

    def test_valid_clockin(self):
        """Test valid clock-in request"""
        data = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            notiz="Normale Notiz",
        )
        assert data.typ == ZeitTyp.KOMMEN
        assert data.notiz == "Normale Notiz"

    def test_xss_payload_sanitization(self):
        """Test that XSS payloads are sanitized"""
        xss_payloads = [
            "<script>alert('XSS')</script>",
            "<img src=x onerror=alert('XSS')>",
            "Normal text <b>bold</b> text",
            "Test & <script>evil()</script>",
            '<a href="javascript:alert(\'XSS\')">Click</a>',
        ]

        for payload in xss_payloads:
            data = ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                notiz=payload,
            )
            # Should remove all HTML tags and dangerous characters
            assert "<" not in data.notiz
            assert ">" not in data.notiz
            assert "script" not in data.notiz.lower() or "alert" not in data.notiz.lower()

    def test_xss_payload_in_notiz(self):
        """Test specific XSS payload sanitization in notiz field"""
        data = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            notiz="<script>alert('XSS')</script>Test",
        )
        # Should be sanitized - no angle brackets or quotes
        assert data.notiz == "alertXSSTest" or "script" not in data.notiz

    def test_invalid_uuid(self):
        """Test that invalid UUID is rejected"""
        with pytest.raises(ValidationError) as exc_info:
            ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                auftrag_id="not-a-valid-uuid",
            )
        errors = exc_info.value.errors()
        assert any("uuid" in str(error).lower() for error in errors)

    def test_valid_uuid(self):
        """Test that valid UUID is accepted"""
        valid_uuid = uuid.uuid4()
        data = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            auftrag_id=valid_uuid,
        )
        assert data.auftrag_id == valid_uuid

    def test_gps_without_consent(self):
        """Test that GPS data without consent is rejected"""
        with pytest.raises(ValidationError) as exc_info:
            ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                gps_lat=52.5200,
                gps_lng=13.4050,
                gps_consent=False,
            )
        errors = exc_info.value.errors()
        assert any("consent" in str(error).lower() for error in errors)

    def test_gps_without_zweck(self):
        """Test that GPS data without purpose (zweck) is rejected"""
        with pytest.raises(ValidationError) as exc_info:
            ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                gps_lat=52.5200,
                gps_lng=13.4050,
                gps_consent=True,
                # Missing gps_zweck
            )
        errors = exc_info.value.errors()
        assert any("zweck" in str(error).lower() for error in errors)

    def test_gps_with_consent_and_zweck(self):
        """Test that GPS data with consent and purpose is accepted"""
        data = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            gps_lat=52.5200,
            gps_lng=13.4050,
            gps_consent=True,
            gps_zweck="Automatische Standorterfassung für Zeiterfassung",
        )
        assert data.gps_lat == 52.5200
        assert data.gps_lng == 13.4050
        assert data.gps_consent is True

    def test_gps_lat_out_of_range(self):
        """Test that GPS latitude out of range is rejected"""
        with pytest.raises(ValidationError):
            ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                gps_lat=100.0,  # Invalid: must be -90 to 90
                gps_lng=13.4050,
                gps_consent=True,
                gps_zweck="Test",
            )

    def test_gps_lng_out_of_range(self):
        """Test that GPS longitude out of range is rejected"""
        with pytest.raises(ValidationError):
            ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                gps_lat=52.5200,
                gps_lng=200.0,  # Invalid: must be -180 to 180
                gps_consent=True,
                gps_zweck="Test",
            )

    def test_notiz_max_length(self):
        """Test that notiz max length is enforced"""
        # Should accept up to 500 characters
        data = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            notiz="x" * 500,
        )
        assert len(data.notiz) <= 500

        # Should reject more than 500 characters
        with pytest.raises(ValidationError):
            ClockInRequest(
                typ=ZeitTyp.KOMMEN,
                notiz="x" * 501,
            )


# =============================================================================
# ANTRAG REQUEST TESTS
# =============================================================================


class TestAntragCreateRequest:
    """Test AntragCreateRequest validation"""

    def test_valid_antrag(self):
        """Test valid leave request"""
        data = AntragCreateRequest(
            typ=AntragTyp.URLAUB,
            von_datum=date(2025, 1, 1),
            bis_datum=date(2025, 1, 5),
            grund="Urlaub",
        )
        assert data.typ == AntragTyp.URLAUB

    def test_bis_datum_before_von_datum(self):
        """Test that bis_datum before von_datum is rejected"""
        with pytest.raises(ValidationError) as exc_info:
            AntragCreateRequest(
                typ=AntragTyp.URLAUB,
                von_datum=date(2025, 1, 5),
                bis_datum=date(2025, 1, 1),  # Before von_datum!
            )
        errors = exc_info.value.errors()
        assert any("after" in str(error).lower() for error in errors)

    def test_request_too_far_in_past(self):
        """Test that requests >30 days in past are rejected"""
        with pytest.raises(ValidationError) as exc_info:
            AntragCreateRequest(
                typ=AntragTyp.URLAUB,
                von_datum=date(2020, 1, 1),  # Way in the past
                bis_datum=date(2020, 1, 5),
            )
        errors = exc_info.value.errors()
        assert any("past" in str(error).lower() for error in errors)

    def test_xss_in_grund(self):
        """Test that XSS in grund is sanitized"""
        data = AntragCreateRequest(
            typ=AntragTyp.URLAUB,
            von_datum=date(2025, 1, 1),
            bis_datum=date(2025, 1, 5),
            grund="<script>alert('XSS')</script>Urlaub",
        )
        # Should be sanitized
        assert "<" not in data.grund
        assert ">" not in data.grund


class TestAntragApprovalRequest:
    """Test AntragApprovalRequest validation"""

    def test_rejection_requires_reason(self):
        """Test that rejection requires ablehnungsgrund"""
        with pytest.raises(ValidationError) as exc_info:
            AntragApprovalRequest(
                status=AntragStatus.ABGELEHNT,
                # Missing ablehnungsgrund
            )
        errors = exc_info.value.errors()
        assert any("ablehnungsgrund" in str(error).lower() for error in errors)

    def test_approval_without_reason(self):
        """Test that approval doesn't require reason"""
        data = AntragApprovalRequest(
            status=AntragStatus.GENEHMIGT,
            # No ablehnungsgrund needed
        )
        assert data.status == AntragStatus.GENEHMIGT


class TestAntragStatusAnzeige:
    """Test krank = Anzeige (§5 EFZG) status handling"""

    def test_status_angezeigt_value(self):
        """Test that the new status 'angezeigt' exists with the exact string value"""
        assert AntragStatus.ANGEZEIGT.value == "angezeigt"

    def test_all_status_values(self):
        """Test that all seven status values (including gegenvorschlag & storniert) are available"""
        assert {s.value for s in AntragStatus} == {
            "offen",
            "gegenvorschlag",
            "genehmigt",
            "abgelehnt",
            "zurückgezogen",
            "storniert",
            "angezeigt",
        }

    def test_krank_valid_without_grund(self):
        """Test that a sick report is valid without a reason"""
        data = AntragCreateRequest(
            typ=AntragTyp.KRANK,
            von_datum=date.today(),
            bis_datum=date.today(),
        )
        assert data.typ == AntragTyp.KRANK
        assert data.grund is None


# =============================================================================
# KOLONNE REQUEST TESTS
# =============================================================================


class TestKolonneCreateRequest:
    """Test KolonneCreateRequest validation"""

    def test_valid_kolonne(self):
        """Test valid kolonne creation"""
        data = KolonneCreateRequest(
            name="Kolonne A",
            beschreibung="Test",
        )
        assert data.name == "Kolonne A"

    def test_name_with_special_chars_rejected(self):
        """Test that name with special characters is rejected"""
        with pytest.raises(ValidationError) as exc_info:
            KolonneCreateRequest(
                name="Kolonne <script>",  # Invalid characters
            )
        errors = exc_info.value.errors()
        assert any("alphanumeric" in str(error).lower() for error in errors)

    def test_name_alphanumeric(self):
        """Test that alphanumeric names are accepted"""
        valid_names = [
            "Kolonne A",
            "Team-1",
            "Crew_Alpha",
            "Group 123",
        ]
        for name in valid_names:
            data = KolonneCreateRequest(name=name)
            assert data.name.strip() == name.strip()

    def test_name_whitespace_trimmed(self):
        """Test that whitespace is trimmed from name"""
        data = KolonneCreateRequest(
            name="  Kolonne A  ",
        )
        assert data.name == "Kolonne A"


# =============================================================================
# AUFTRAG REQUEST TESTS
# =============================================================================


class TestAuftragCreateRequest:
    """Test AuftragCreateRequest validation"""

    def test_valid_auftrag(self):
        """Test valid auftrag creation"""
        data = AuftragCreateRequest(
            name="Projekt Alpha",
            nummer="PRJ-001",
        )
        assert data.name == "Projekt Alpha"
        assert data.nummer == "PRJ-001"

    def test_xss_in_name(self):
        """Test that XSS in name is sanitized"""
        data = AuftragCreateRequest(
            name="<b>Projekt</b> <script>alert()</script>",
        )
        assert "<" not in data.name
        assert ">" not in data.name

    def test_nummer_alphanumeric(self):
        """Test that nummer must be alphanumeric"""
        with pytest.raises(ValidationError) as exc_info:
            AuftragCreateRequest(
                name="Projekt",
                nummer="PRJ/<script>",  # Invalid characters
            )
        errors = exc_info.value.errors()
        assert any("alphanumeric" in str(error).lower() or "only contain" in str(error).lower() for error in errors)

    def test_budget_stunden_negative(self):
        """Test that negative budget hours are rejected"""
        with pytest.raises(ValidationError):
            AuftragCreateRequest(
                name="Projekt",
                budget_stunden=-10.0,  # Invalid: must be >= 0
            )


# =============================================================================
# HISTORY REQUEST TESTS
# =============================================================================


class TestZeitHistoryRequest:
    """Test ZeitHistoryRequest validation"""

    def test_valid_history_request(self):
        """Test valid history request"""
        data = ZeitHistoryRequest(
            von_datum=date(2025, 1, 1),
            bis_datum=date(2025, 1, 31),
            limit=50,
        )
        assert data.limit == 50

    def test_bis_datum_before_von_datum(self):
        """Test that bis_datum before von_datum is rejected"""
        with pytest.raises(ValidationError) as exc_info:
            ZeitHistoryRequest(
                von_datum=date(2025, 1, 31),
                bis_datum=date(2025, 1, 1),  # Before von_datum!
            )
        errors = exc_info.value.errors()
        assert any("after" in str(error).lower() for error in errors)

    def test_limit_boundaries(self):
        """Test that limit is within boundaries"""
        # Should accept 1-1000
        data = ZeitHistoryRequest(limit=1)
        assert data.limit == 1

        data = ZeitHistoryRequest(limit=1000)
        assert data.limit == 1000

        # Should reject < 1
        with pytest.raises(ValidationError):
            ZeitHistoryRequest(limit=0)

        # Should reject > 1000
        with pytest.raises(ValidationError):
            ZeitHistoryRequest(limit=1001)

    def test_offset_non_negative(self):
        """Test that offset must be non-negative"""
        data = ZeitHistoryRequest(offset=0)
        assert data.offset == 0

        data = ZeitHistoryRequest(offset=100)
        assert data.offset == 100

        # Should reject negative offset
        with pytest.raises(ValidationError):
            ZeitHistoryRequest(offset=-1)


# =============================================================================
# INTEGRATION TESTS
# =============================================================================


class TestSchemasIntegration:
    """Integration tests for multiple schemas"""

    def test_complete_clockin_workflow(self):
        """Test complete clock-in with all features"""
        # Create clock-in with GPS and notiz
        data = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            auftrag_id=uuid.uuid4(),
            kolonne_id=uuid.uuid4(),
            notiz="Arrived at construction site - cleaned up before starting",
            gps_lat=52.5200,
            gps_lng=13.4050,
            gps_consent=True,
            gps_zweck="Zeiterfassung am Bauplatz",
        )

        assert data.typ == ZeitTyp.KOMMEN
        assert data.auftrag_id is not None
        assert data.kolonne_id is not None
        assert data.gps_lat == 52.5200
        assert data.gps_consent is True

    def test_malicious_input_across_schemas(self):
        """Test that malicious input is sanitized across all schemas"""
        xss_payload = "<script>alert('XSS')</script>"

        # ClockInRequest
        clockin = ClockInRequest(
            typ=ZeitTyp.KOMMEN,
            notiz=xss_payload,
        )
        assert "<" not in clockin.notiz

        # AntragCreateRequest
        antrag = AntragCreateRequest(
            typ=AntragTyp.URLAUB,
            von_datum=date.today(),
            bis_datum=date.today(),
            grund=xss_payload,
        )
        assert "<" not in antrag.grund

        # AuftragCreateRequest
        auftrag = AuftragCreateRequest(
            name=xss_payload,
        )
        assert "<" not in auftrag.name


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
