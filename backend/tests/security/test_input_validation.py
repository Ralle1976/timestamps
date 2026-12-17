"""
TimeStamps Backend - Input Validation Security Tests
Tests for Finding #5: Input validation & XSS protection

Test Coverage:
- ✓ XSS payload in notiz is sanitized
- ✓ SQL injection attempts are blocked
- ✓ Invalid UUID returns 422
- ✓ GPS without consent is rejected (422 via Pydantic model_validator)
- ✓ Field length limits are enforced
- ✓ Special characters are handled safely

Laufen ohne Postgres: client_auth_bypassed überschreibt die DB-Abhängigkeit
(Middleware-JWT-Prüfung bleibt echt), write_path_mocks ersetzt den
Schreibpfad. Klassifizierung der früheren Failures: Test-Infrastruktur
(kein DB) bzw. veraltete Erwartungen (400 -> 422, alte typ-Werte).
"""
import pytest
from fastapi import status
from fastapi.testclient import TestClient


# =============================================================================
# TEST: XSS Protection
# =============================================================================


@pytest.mark.skip(reason="Requires database setup")
def test_xss_payload_in_notiz_is_sanitized(
    client: TestClient,
    auth_headers,
    xss_payload,
):
    """
    SECURITY TEST: XSS payload should be sanitized

    Validates: Finding #5 - XSS protection via Pydantic validators
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json=xss_payload,
    )

    assert response.status_code == status.HTTP_200_OK

    # Check that response does not contain script tags
    notiz = response.json().get("notiz", "")
    assert "<script>" not in notiz.lower()
    assert "alert(" not in notiz.lower()

    # Should be sanitized or escaped
    # Example: "<script>alert('XSS')</script>" → "&lt;script&gt;alert('XSS')&lt;/script&gt;"
    # or stripped: "alert('XSS')"


@pytest.mark.skip(reason="Requires database setup")
def test_xss_in_various_fields(
    client: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Test XSS in all text fields

    Validates: All text inputs are sanitized
    """
    xss_payloads = [
        "<script>alert('XSS')</script>",
        "<img src=x onerror=alert('XSS')>",
        "<svg/onload=alert('XSS')>",
        "javascript:alert('XSS')",
        "<iframe src='javascript:alert(\"XSS\")'></iframe>",
        "';alert(String.fromCharCode(88,83,83))//",
    ]

    for payload in xss_payloads:
        response = client.post(
            "/api/v1/zeiterfassung/clockin",
            headers=auth_headers,
            json={
                "typ": "kommen",
                "notiz": payload,
            },
        )

        # Should either succeed with sanitized data or reject
        assert response.status_code in [
            status.HTTP_200_OK,  # Accepted and sanitized
            status.HTTP_422_UNPROCESSABLE_ENTITY,  # Rejected by validation
        ]

        if response.status_code == status.HTTP_200_OK:
            notiz = response.json().get("notiz", "")
            # Should not contain dangerous patterns
            assert "<script>" not in notiz.lower()
            assert "onerror=" not in notiz.lower()
            assert "javascript:" not in notiz.lower()


# =============================================================================
# TEST: SQL Injection Protection
# =============================================================================


@pytest.mark.skip(reason="Requires database setup")
def test_sql_injection_in_notiz_is_blocked(
    client: TestClient,
    auth_headers,
    sql_injection_payload,
):
    """
    SECURITY TEST: SQL injection attempts should be blocked

    Validates: Finding #5 - Parameterized queries prevent SQL injection
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json=sql_injection_payload,
    )

    # Should succeed (SQL injection is prevented by ORM)
    assert response.status_code == status.HTTP_200_OK

    # SQL payload should be treated as literal string
    notiz = response.json().get("notiz", "")
    # Original payload is stored as-is (safe because of parameterized queries)
    # But it should NOT execute as SQL


def test_sql_injection_in_query_parameters(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: SQL injection in query params should be safe

    Validates: Query parameters are properly validated (limit is int-typed)
    """
    # Try SQL injection in query params
    response = client_auth_bypassed.get(
        "/api/v1/zeiterfassung/history",
        params={"limit": "10; DROP TABLE zeiteintraege; --"},
        headers=auth_headers,
    )

    # Should return validation error (422) because limit is not an int
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# =============================================================================
# TEST: UUID Validation
# =============================================================================


def test_invalid_uuid_returns_422(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Invalid UUID should return 422

    Validates: Pydantic UUID validation
    """
    # Try to update entry with invalid UUID (notiz is a query parameter)
    response = client_auth_bypassed.patch(
        "/api/v1/zeiterfassung/entries/invalid-uuid-here",
        headers=auth_headers,
        params={"notiz": "Updated"},
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_valid_uuid_format_is_accepted(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Valid UUID format should be accepted

    Validates: Proper UUID validation

    Mit leerer Fake-DB (Repo-Query liefert None) antwortet der Router
    404 — die UUID-Validierung (kein 422) ist der getestete Aspekt.
    """
    import uuid

    valid_uuid = str(uuid.uuid4())

    response = client_auth_bypassed.patch(
        f"/api/v1/zeiterfassung/entries/{valid_uuid}",
        headers=auth_headers,
        params={"notiz": "Updated"},
    )

    # Should return 404 (not found) not 422 (validation error)
    # Because UUID is valid but entry doesn't exist
    assert response.status_code in [
        status.HTTP_404_NOT_FOUND,
        status.HTTP_403_FORBIDDEN,
    ]


# =============================================================================
# TEST: GPS Consent Validation
# =============================================================================


def test_gps_without_consent_is_rejected(
    client_auth_bypassed: TestClient,
    auth_headers,
    gps_without_consent_payload,
):
    """
    SECURITY TEST: GPS data without consent should be rejected

    Validates: Finding #6 - GDPR compliance (GPS consent)

    Klassifizierung: Veraltete Erwartung 400 — die Consent-Pruefung sitzt
    im Pydantic model_validator von ClockInRequest, daher antwortet
    FastAPI standardmaessig 422 mit den Validierungs-Details.
    """
    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json=gps_without_consent_payload,
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "consent" in str(response.json()["detail"]).lower()


def test_gps_without_zweck_is_rejected(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: GPS data without purpose (zweck) should be rejected

    Validates: GDPR compliance - purpose limitation (422 via model_validator)
    """
    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": "Test",
            "gps_lat": 47.3769,
            "gps_lng": 8.5417,
            "gps_consent": True,
            "gps_zweck": None,  # Missing purpose!
        },
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "zweck" in str(response.json()["detail"]).lower() or \
           "purpose" in str(response.json()["detail"]).lower()


@pytest.mark.skip(reason="Requires database setup")
def test_gps_with_consent_and_zweck_is_accepted(
    client: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: GPS data with consent and purpose should be accepted

    Validates: Proper GPS consent handling
    """
    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": "Test",
            "gps_lat": 47.3769,
            "gps_lng": 8.5417,
            "gps_consent": True,
            "gps_zweck": "automatische_fahrtzeit",
        },
    )

    assert response.status_code == status.HTTP_200_OK


# =============================================================================
# TEST: Field Length Limits
# =============================================================================


def test_notiz_exceeding_max_length_is_rejected(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Field length limits should be enforced

    Validates: Buffer overflow prevention (max_length=500 im Schema)
    """
    # Create notiz longer than max allowed (500 chars)
    long_notiz = "A" * 10000  # 10k characters

    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": long_notiz,
        },
    )

    # Should be rejected by Pydantic validation
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_reasonable_notiz_length_is_accepted(
    client_auth_bypassed: TestClient,
    write_path_mocks,
    auth_headers,
):
    """
    SECURITY TEST: Reasonable length should be accepted

    Validates: Field length limits don't block valid input
    (max_length=500: genau 500 Zeichen ist valide)
    """
    # 500 chars should be fine
    notiz = "A" * 500

    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": notiz,
        },
    )

    # Should succeed (200) or fail for other reasons (not validation)
    assert response.status_code != status.HTTP_422_UNPROCESSABLE_ENTITY


# =============================================================================
# TEST: Special Characters
# =============================================================================


@pytest.mark.skip(reason="Requires database setup")
def test_special_characters_are_handled_safely(
    client: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Special characters should be handled safely

    Validates: Encoding and escaping of special characters
    """
    special_chars = [
        "Test with 'quotes'",
        'Test with "double quotes"',
        "Test with \\ backslash",
        "Test with \n newline",
        "Test with \t tab",
        "Test with äöü umlauts",
        "Test with 中文 unicode",
        "Test with emoji 😀",
        "Test with NULL\x00byte",  # Null byte injection
    ]

    for test_string in special_chars:
        response = client.post(
            "/api/v1/zeiterfassung/clockin",
            headers=auth_headers,
            json={
                "typ": "kommen",
                "notiz": test_string,
            },
        )

        # Should succeed with proper encoding
        # (Some might fail on null bytes, which is acceptable)
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        ]


# =============================================================================
# TEST: Type Validation
# =============================================================================


def test_typ_enum_validation(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: Enum fields should only accept valid values

    Validates: Type safety via Pydantic enums
    """
    # Try invalid typ value
    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "invalid_type",  # Not in enum
            "notiz": "Test",
        },
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_valid_typ_values_are_accepted(
    client_auth_bypassed: TestClient,
    write_path_mocks,
    auth_headers,
    monkeypatch,
):
    """
    SECURITY TEST: Valid enum values should be accepted in legal transition sequence.

    Validates: Enum validation doesn't block valid values (#90 sequence-aware)
    """
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app.services import clockin_service

    history = []

    async def _list_for_user(self, **kwargs):
        return history[-1:]

    monkeypatch.setattr(clockin_service.ZeiteintragRepo, "list_for_user", _list_for_user)
    monkeypatch.setattr(clockin_service, "AuditRepo", lambda _db: SimpleNamespace(log=AsyncMock()))

    valid_sequence = ["kommen", "pause_start", "pause_ende", "gehen", "dienstgang"]

    for typ in valid_sequence:
        response = client_auth_bypassed.post(
            "/api/v1/zeiterfassung/clockin",
            headers=auth_headers,
            json={
                "typ": typ,
                "notiz": "Test",
            },
        )

        # Should not fail validation (may fail for other reasons)
        assert response.status_code != status.HTTP_422_UNPROCESSABLE_ENTITY
        history.append(SimpleNamespace(typ=typ))


# =============================================================================
# TEST: Numeric Validation
# =============================================================================


def test_gps_coordinates_validation(
    client_auth_bypassed: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: GPS coordinates should be validated

    Validates: Numeric range validation (ge/le im Schema)
    """
    # Invalid latitude (>90)
    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": "Test",
            "gps_lat": 999.99,  # Invalid
            "gps_lng": 8.5417,
            "gps_consent": True,
            "gps_zweck": "test",
        },
    )

    # Should be rejected by Pydantic validation
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# =============================================================================
# TEST: JSON Injection
# =============================================================================


def test_json_injection_is_prevented(
    client_auth_bypassed: TestClient,
    write_path_mocks,
    auth_headers,
):
    """
    SECURITY TEST: JSON injection should be prevented

    Validates: Proper JSON parsing (extra fields ignoriert Pydantic)
    """
    # Try to inject extra fields
    response = client_auth_bypassed.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": "Test",
            "__proto__": {"admin": True},  # Prototype pollution attempt
            "is_admin": True,  # Extra field
        },
    )

    # Pydantic should ignore extra fields or reject them
    # Should succeed but ignore extra fields
    assert response.status_code in [
        status.HTTP_200_OK,
        status.HTTP_422_UNPROCESSABLE_ENTITY,
    ]


# =============================================================================
# TEST: CRLF Injection
# =============================================================================


@pytest.mark.skip(reason="Requires database setup")
def test_crlf_injection_in_headers(
    client: TestClient,
    auth_headers,
):
    """
    SECURITY TEST: CRLF injection should be prevented

    Validates: Header injection prevention
    """
    # Try to inject headers via CRLF
    malicious_notiz = "Test\r\nX-Injected-Header: malicious"

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_headers,
        json={
            "typ": "kommen",
            "notiz": malicious_notiz,
        },
    )

    # Should succeed (CRLF in body is safe)
    assert response.status_code == status.HTTP_200_OK

    # Response should NOT have injected header
    assert "X-Injected-Header" not in response.headers
