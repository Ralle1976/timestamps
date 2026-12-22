"""Unit, RBAC, Kontrast- und Audit-Tests für Mandanten-Branding & Theme-Presets."""
from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.db.database import get_db
from app.main import app
from app.models.tenant import TenantSettings
from app.schemas.settings import BrandingSettingsPutRequest, ThemePreset, UiVariant
from app.services import branding_service
from app.services.auth_service import build_token_pair
from app.services.branding_service import (
    DEFAULT_ACCENT_LIGHT,
    DEFAULT_BRAND_NAME,
    DEFAULT_THEME_PRESET,
    MIN_CONTRAST_AA,
    THEME_PRESETS,
    BrandingSettingsInvalid,
    contrast_ratio,
    lese_branding,
    normalize_brand_name,
    normalize_hex,
    setze_branding,
)

TENANT = uuid.uuid4()


def _konto(rolle: str) -> SimpleNamespace:
    uid = uuid.uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            id=uid,
            tenant_id=TENANT,
            email=f"{rolle}@demo.local",
            rolle=rolle,
            is_active=True,
        ),
    )


ADMIN = _konto("admin")
MITARBEITER = _konto("mitarbeiter")
KOLONNENFUEHRER = _konto("kolonnenführer")
DISPONENT = _konto("disponent")
PRUEFER = _konto("pruefer_readonly")


def _auth_headers(konto: SimpleNamespace) -> dict[str, str]:
    token = build_token_pair(
        SimpleNamespace(
            id=konto.user_id,
            tenant_id=TENANT,
            email=konto.email,
            rolle=konto.mitarbeiter.rolle,
            token_version=0,
        )
    )["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def branding_harness(monkeypatch):
    limiter.reset()
    row = TenantSettings(
        id=uuid.uuid4(),
        tenant_id=TENANT,
        theme_preset="buero_smaragd",
        brand_accent_hex=None,
        brand_name_override=None,
    )
    session = AsyncMock()
    repo = SimpleNamespace(
        get=AsyncMock(return_value=row),
        get_or_create=AsyncMock(return_value=row),
    )
    audit = SimpleNamespace(log=AsyncMock())
    monkeypatch.setattr(branding_service, "TenantSettingsRepo", lambda db: repo)
    monkeypatch.setattr(branding_service, "AuditRepo", lambda db: audit)

    def _db():
        yield session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    app.dependency_overrides[get_current_user] = lambda: ADMIN

    yield SimpleNamespace(
        row=row,
        session=session,
        repo=repo,
        audit=audit,
        admin_client=TestClient(app, headers=_auth_headers(ADMIN)),
        anonym_client=TestClient(app),
    )
    app.dependency_overrides.clear()
    limiter.reset()


def test_all_five_presets_exist_and_meet_wcag_aa_contrast():
    expected_keys = {
        "bau_orange",
        "industrie_blau",
        "buero_smaragd",
        "obsidian_gold",
        "alpin_graphit",
    }
    assert set(THEME_PRESETS.keys()) == expected_keys
    for key, preset in THEME_PRESETS.items():
        ratio = contrast_ratio(preset.accent_light, "#FFFFFF")
        assert ratio >= MIN_CONTRAST_AA, f"{key} ({preset.accent_light}) contrast={ratio:.2f}"
        assert preset.contrast_on_white >= MIN_CONTRAST_AA


def test_contrast_ratio_known_wcag_values():
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, rel=1e-4)
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0, rel=1e-4)
    assert contrast_ratio("#C2410C", "#FFFFFF") == pytest.approx(
        contrast_ratio("#FFFFFF", "#c2410c"), rel=1e-6
    )
    assert contrast_ratio("#767676", "#FFFFFF") >= 4.5
    assert contrast_ratio("#777777", "#FFFFFF") < 4.5


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, None),
        ("", None),
        ("   ", None),
        ("#c2410c", "#C2410C"),
        ("  #1d4ed8  ", "#1D4ED8"),
        ("#047857", "#047857"),
    ],
)
def test_normalize_hex_valid(raw, expected):
    assert normalize_hex(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "C2410C",
        "#FFF",
        "#12345",
        "#1234567",
        "#GGGGGG",
        "orange",
        "#C2410C;",
    ],
)
def test_normalize_hex_rejects_invalid(raw):
    with pytest.raises(BrandingSettingsInvalid):
        normalize_hex(raw)


@pytest.mark.parametrize("low_contrast_hex", ["#FFFF00", "#FBBF24", "#9CA3AF", "#E5E7EB"])
async def test_low_contrast_hex_rejected_in_service(branding_harness, low_contrast_hex):
    data = BrandingSettingsPutRequest(
        theme_preset=ThemePreset.BAU_ORANGE,
        brand_accent_hex=low_contrast_hex,
    )
    with pytest.raises(BrandingSettingsInvalid) as exc:
        await setze_branding(
            branding_harness.session,
            tenant_id=TENANT,
            user_id=ADMIN.user_id,
            data=data,
        )
    assert "4,5:1" in exc.value.message
    branding_harness.repo.get_or_create.assert_not_awaited()
    branding_harness.audit.log.assert_not_awaited()


@pytest.mark.parametrize("low_contrast_hex", ["#FFFF00", "#FBBF24"])
def test_low_contrast_hex_rejected_with_422_over_http(branding_harness, low_contrast_hex):
    resp = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={
            "theme_preset": "industrie_blau",
            "brand_accent_hex": low_contrast_hex,
        },
    )
    assert resp.status_code == 422
    assert "4,5:1" in resp.json()["detail"]["message"]
    branding_harness.session.rollback.assert_awaited_once()
    branding_harness.session.commit.assert_not_awaited()


def test_invalid_hex_rejected_with_422_over_http(branding_harness):
    resp = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={
            "theme_preset": "bau_orange",
            "brand_accent_hex": "not-a-hex",
        },
    )
    assert resp.status_code == 422
    msg = resp.json()["detail"]["message"]
    assert DEFAULT_ACCENT_LIGHT in msg
    assert "#C2410C" not in msg.upper()
    assert "#EA580C" not in msg.upper()
    branding_harness.session.rollback.assert_awaited_once()
    branding_harness.session.commit.assert_not_awaited()


def test_no_stale_bau_orange_hex_outside_preset_definition():
    from pathlib import Path

    assert DEFAULT_ACCENT_LIGHT == THEME_PRESETS[DEFAULT_THEME_PRESET.value].accent_light
    source = Path(branding_service.__file__).read_text(encoding="utf-8")
    # Strip the single explicit ThemePreset.BAU_ORANGE preset definition block before scanning.
    start = source.index("ThemePreset.BAU_ORANGE.value: _preset_info(")
    end = source.index("),", start) + 2
    outside = source[:start] + source[end:]
    assert "#C2410C" not in outside.upper()
    assert "#EA580C" not in outside.upper()


def test_brand_name_override_trimming_and_validation(branding_harness):
    assert normalize_brand_name("  Musterbau GmbH  ") == "Musterbau GmbH"
    assert normalize_brand_name("   ") is None
    assert normalize_brand_name(None) is None

    with pytest.raises(BrandingSettingsInvalid):
        normalize_brand_name("Firma\nBöse")
    with pytest.raises(BrandingSettingsInvalid):
        normalize_brand_name("A" * 65)

    # Whitespace-only override resets to default effective brand name "TimeStamps"
    resp_clear = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={
            "theme_preset": "alpin_graphit",
            "brand_accent_hex": "",
            "brand_name_override": "   ",
        },
    )
    assert resp_clear.status_code == 200
    body_clear = resp_clear.json()
    assert body_clear["brand_accent_hex"] is None
    assert body_clear["brand_name_override"] is None
    assert body_clear["effective_brand_name"] == DEFAULT_BRAND_NAME
    assert body_clear["effective_accent_hex"] == "#334155"

    # > 64 chars rejected by Pydantic with 422
    resp_too_long = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={
            "theme_preset": "bau_orange",
            "brand_name_override": "X" * 65,
        },
    )
    assert resp_too_long.status_code == 422

    # Control characters rejected with 422
    resp_ctrl = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={
            "theme_preset": "bau_orange",
            "brand_name_override": "Test\x00Firma",
        },
    )
    assert resp_ctrl.status_code == 422


async def test_lese_branding_without_settings_row_returns_defaults(branding_harness):
    branding_harness.repo.get.return_value = None

    view = await lese_branding(branding_harness.session, TENANT)

    assert view.theme_preset == ThemePreset.BUERO_SMARAGD
    assert view.brand_accent_hex is None
    assert view.brand_name_override is None
    assert view.effective_accent_hex == "#047857"
    assert view.ui_variant == UiVariant.SAAS_MODERN
    assert view.effective_brand_name == "TimeStamps"
    assert view.contrast_on_white >= 4.5
    assert len(view.presets) == 5
    branding_harness.repo.get_or_create.assert_not_awaited()


def test_put_empty_body_rejected_with_422_for_openapi_sweep(branding_harness):
    resp = branding_harness.admin_client.put("/api/v1/settings/branding", json={})
    assert resp.status_code == 422


def test_unauthenticated_requests_return_401(branding_harness):
    assert branding_harness.anonym_client.get("/api/v1/branding").status_code == 401
    assert branding_harness.anonym_client.get("/api/v1/settings/branding").status_code == 401
    assert (
        branding_harness.anonym_client.put(
            "/api/v1/settings/branding", json={"theme_preset": "bau_orange"}
        ).status_code
        == 401
    )


@pytest.mark.parametrize("konto", [MITARBEITER, KOLONNENFUEHRER, DISPONENT, PRUEFER, ADMIN])
def test_get_branding_accessible_by_all_authenticated_roles(branding_harness, konto):
    app.dependency_overrides[get_current_user] = lambda: konto
    client = TestClient(app, headers=_auth_headers(konto))

    resp = client.get("/api/v1/branding")

    assert resp.status_code == 200
    body = resp.json()
    assert body["theme_preset"] == "buero_smaragd"
    assert body["effective_brand_name"] == "TimeStamps"
    assert body["contrast_on_white"] >= 4.5
    assert len(body["presets"]) == 5


@pytest.mark.parametrize("konto", [MITARBEITER, KOLONNENFUEHRER, DISPONENT, PRUEFER])
def test_settings_branding_forbidden_for_non_admins(branding_harness, konto):
    app.dependency_overrides[get_current_user] = lambda: konto
    client = TestClient(app, headers=_auth_headers(konto))

    assert client.get("/api/v1/settings/branding").status_code == 403
    assert (
        client.put(
            "/api/v1/settings/branding",
            json={"theme_preset": "industrie_blau"},
        ).status_code
        == 403
    )
    branding_harness.audit.log.assert_not_awaited()
    branding_harness.session.commit.assert_not_awaited()


def test_admin_get_settings_branding_returns_200(branding_harness):
    resp = branding_harness.admin_client.get("/api/v1/settings/branding")

    assert resp.status_code == 200
    body = resp.json()
    assert body["theme_preset"] == "buero_smaragd"
    assert body["effective_accent_hex"] == "#047857"
    assert body["effective_brand_name"] == DEFAULT_BRAND_NAME
    assert body["contrast_on_white"] >= MIN_CONTRAST_AA
    assert len(body["presets"]) == 5


def test_unknown_theme_preset_rejected_with_422_over_http(branding_harness):
    resp = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={"theme_preset": "nicht_vorhanden"},
    )
    assert resp.status_code == 422
    branding_harness.session.commit.assert_not_awaited()


def test_admin_put_branding_succeeds_and_writes_audit_log(branding_harness):
    resp = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={
            "theme_preset": "industrie_blau",
            "brand_accent_hex": "  #0f766e ",
            "brand_name_override": "  Müller Bau GmbH  ",
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["theme_preset"] == "industrie_blau"
    assert body["brand_accent_hex"] == "#0F766E"
    assert body["brand_name_override"] == "Müller Bau GmbH"
    assert body["effective_accent_hex"] == "#0F766E"
    assert body["effective_brand_name"] == "Müller Bau GmbH"
    assert body["contrast_on_white"] >= 4.5

    assert branding_harness.row.theme_preset == "industrie_blau"
    assert branding_harness.row.brand_accent_hex == "#0F766E"
    assert branding_harness.row.brand_name_override == "Müller Bau GmbH"

    branding_harness.session.flush.assert_awaited_once()
    branding_harness.session.commit.assert_awaited_once()
    branding_harness.audit.log.assert_awaited_once()

    audit_kwargs = branding_harness.audit.log.await_args.kwargs
    assert audit_kwargs["tenant_id"] == TENANT
    assert audit_kwargs["user_id"] == ADMIN.user_id
    assert audit_kwargs["aktion"] == "branding_aktualisiert"
    assert audit_kwargs["entitaet_typ"] == "tenant_settings"
    assert audit_kwargs["entitaet_id"] == TENANT
    assert audit_kwargs["alt_wert"] == {
        "theme_preset": "buero_smaragd",
        "brand_accent_hex": None,
        "brand_name_override": None,
        "ui_variant": "saas_modern",
    }
    assert audit_kwargs["neuer_wert"] == {
        "theme_preset": "industrie_blau",
        "brand_accent_hex": "#0F766E",
        "brand_name_override": "Müller Bau GmbH",
        "ui_variant": "saas_modern",
    }
    assert audit_kwargs["ip_adresse"] == "testclient"
    assert audit_kwargs["user_agent"]


def test_admin_put_branding_accepts_ui_variants_and_rejects_unknown(branding_harness):
    bad = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={"theme_preset": "bau_orange", "ui_variant": "ungueltig_stil"},
    )
    assert bad.status_code == 422

    ok = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={"theme_preset": "industrie_blau", "ui_variant": "saas_modern"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["ui_variant"] == "saas_modern"
    assert {v["key"] for v in body["variants"]} == {
        "werkbank_klar",
        "saas_modern",
        "leitstand_kompakt",
        "kontrast_barrierefrei",
        "brushed_graphite",
    }

    # 5th variant passes validation and is written to the row (repo is mocked here;
    # enum, catalogue and CHECK constraint are kept in sync by test_ui_variant_guard.py)
    graphite = branding_harness.admin_client.put(
        "/api/v1/settings/branding",
        json={"theme_preset": "bau_orange", "ui_variant": "brushed_graphite"},
    )
    assert graphite.status_code == 200
    assert graphite.json()["ui_variant"] == "brushed_graphite"
    assert branding_harness.row.ui_variant == "brushed_graphite"


def test_tenant_settings_model_columns_and_constraints():
    columns = set(TenantSettings.__table__.columns.keys())
    assert {"theme_preset", "brand_accent_hex", "brand_name_override", "ui_variant"} <= columns
    constraints = {c.name for c in TenantSettings.__table__.constraints if getattr(c, "name", None)}
    assert {
        "check_theme_preset_values",
        "check_brand_accent_hex_format",
        "check_brand_name_override_len",
        "check_ui_variant_values",
    } <= constraints
