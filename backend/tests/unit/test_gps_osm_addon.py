"""Unit & Security Tests fuer das modulare GPS- & OpenStreetMap-Add-on."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

import app.routers.gps as gps_router_mod
import app.routers.zeitbuchungen as zb_router_mod
import app.routers.zeiterfassung_secure as ze_router_mod
import app.services.clockin_service as clockin_service
import app.services.geocoding_service as geocode_mod
import app.services.gps_service as gps_service_mod
from app.core.abteilung_rbac import DepartmentScope
from app.main import app as fastapi_app
from app.models.buchung_schemas import ZeitbuchungUmstempelnRequest
from app.models.schemas import ClockInRequest
from app.repositories.auftrag_standort_repo import AuftragStandortRepo
from app.schemas.gps import (
    AuftragStandortCreateRequest,
    AuftragStandortUpdateRequest,
    GpsSettingsPutRequest,
)
from app.services.gdpr_deletion import GDPRDeletionService
from app.services.geocoding_service import GeocodingService, GeocodingUnavailableError
from app.services.gps_service import (
    GpsService,
    classify_gps_capture,
    evaluate_geofence_zone,
    haversine_distance_m,
    resolve_gps_visibility,
)
from app.services.gps_settings_service import GpsSettingsService

TENANT = uuid4()
USER_EMP = uuid4()
USER_MGR = uuid4()
USER_OTHER = uuid4()
AUFTRAG_A = uuid4()
AUFTRAG_B = uuid4()
NOW = datetime(2026, 12, 12, 8, 30, tzinfo=timezone.utc)


def _req(path: str = "/api/v1/gps/schicht-auswertung", method: str = "GET") -> Request:
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": [(b"user-agent", b"pytest-gps")],
        "client": ("127.0.0.1", 12345),
        "query_string": b"",
        "server": ("testserver", 80),
        "scheme": "http",
    }
    return Request(scope)


def _token(role: str, user_id=None, abteilung=None, kolonne_id=None):
    uid = user_id or uuid4()
    return SimpleNamespace(
        user_id=uid,
        tenant_id=TENANT,
        mitarbeiter=SimpleNamespace(
            id=uid,
            rolle=role,
            abteilung=abteilung,
            kolonne_id=kolonne_id,
            email=f"{role}@example.com",
            vorname="Alex",
            nachname=role.capitalize(),
            name=f"Alex {role.capitalize()}",
        ),
    )


def _standort(
    *,
    sid=None,
    auftrag_id=AUFTRAG_A,
    name="Haupteingang",
    lat=52.5200,
    lng=13.4050,
    green=100,
    yellow=300,
    is_primary=True,
    is_active=True,
):
    return SimpleNamespace(
        id=sid or uuid4(),
        tenant_id=TENANT,
        auftrag_id=auftrag_id,
        name=name,
        adresse="Alexanderplatz 1, Berlin",
        lat=lat,
        lng=lng,
        radius_green_m=green,
        radius_yellow_m=yellow,
        is_primary=is_primary,
        is_active=is_active,
        created_at=NOW,
    )


def _settings_row(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        gps_addon_aktiv=True,
        gps_modus="optional",
        gps_default_radius_green_m=100,
        gps_default_radius_yellow_m=300,
        gps_max_accuracy_m=150,
        gps_retention_days=90,
        gps_sichtbar_admin=True,
        gps_sichtbar_zentral_hr=True,
        gps_sichtbar_abteilungsleiter=True,
        gps_sichtbar_mitarbeiter_eigene=True,
        updated_at=NOW,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _scalar_result(val):
    res = MagicMock()
    res.scalar_one_or_none.return_value = val
    return res


def _scalars_result(items):
    res = MagicMock()
    scalars = MagicMock()
    scalars.all.return_value = items
    res.scalars.return_value = scalars
    return res


def _rows_result(rows):
    res = MagicMock()
    res.all.return_value = rows
    return res


# === 1. Geo-Math, W3C/Fused Classification & Geofence Anti-False-Red ===


def test_haversine_distance_berlin_precision():
    assert haversine_distance_m(52.5200, 13.4050, 52.5200, 13.4050) == 0.0
    # 0.001 deg lat ~ 111.19 m
    dist = haversine_distance_m(52.5200, 13.4050, 52.5210, 13.4050)
    assert 105.0 <= dist <= 115.0


@pytest.mark.parametrize(
    "raw_status",
    [
        "permission_denied",
        "signal_unavailable",
        "timeout",
        "not_supported",
        "skipped_by_user",
        "disabled_by_policy",
    ],
)
def test_classify_gps_non_coordinate_statuses(raw_status):
    lat, lng, acc, status_val, hint, plat = classify_gps_capture(
        lat=None,
        lng=None,
        accuracy_m=None,
        raw_status=raw_status,
        raw_source_hint=None,
        platform="ios",
    )
    assert lat is None and lng is None
    assert status_val == raw_status
    assert hint == "unavailable"
    assert plat == "ios"


def test_classify_gps_android_fused_vs_gnss():
    # Android GNSS candidate (accuracy <= 65m and no fused hint)
    _, _, _, st1, hint1, _ = classify_gps_capture(
        lat=52.52,
        lng=13.405,
        accuracy_m=14.0,
        raw_status=None,
        raw_source_hint=None,
        platform="android",
        max_accuracy_m=150,
    )
    assert st1 == "captured_high_accuracy"
    assert hint1 == "gnss_candidate"

    # Android Fused / coarse (> 65m mobile threshold)
    _, _, _, st2, hint2, _ = classify_gps_capture(
        lat=52.52,
        lng=13.405,
        accuracy_m=140.0,
        raw_status=None,
        raw_source_hint=None,
        platform="android",
        max_accuracy_m=150,
    )
    assert st2 == "captured_coarse_or_fused"
    assert hint2 == "fused_or_network_possible"

    # Desktop IP/WiFi fix at 45m exceeds Desktop threshold (25m) -> coarse_or_fused
    _, _, _, st3, hint3, _ = classify_gps_capture(
        lat=52.52,
        lng=13.405,
        accuracy_m=45.0,
        raw_status=None,
        raw_source_hint=None,
        platform="desktop",
        max_accuracy_m=150,
    )
    assert st3 == "captured_coarse_or_fused"
    assert hint3 == "fused_or_network_possible"


def test_schema_location_platform_alias_and_gdpr_validation():
    req = ClockInRequest(
        typ="kommen",
        gps_lat=52.52,
        gps_lng=13.405,
        gps_accuracy_m=12.0,
        location_platform="android",
        gps_consent=True,
        gps_zweck="Anwesenheitsnachweis",
    )
    assert req.gps_platform == "android"

    with pytest.raises(ValidationError):
        ClockInRequest(
            typ="kommen",
            gps_lat=52.52,
            gps_lng=13.405,
            gps_consent=False,
            gps_zweck="Anwesenheit",
        )


def test_geofence_green_yellow_red_multipin_and_anti_false_red():
    s_front = _standort(name="Vordereingang", lat=52.5200, lng=13.4050, green=100, yellow=300, is_primary=True)
    # ~1.0 km east: Hinterhof Liefertuer
    s_back = _standort(name="Hinterhof", lat=52.5200, lng=13.4200, green=80, yellow=200, is_primary=False)

    # 1) Directly at Hinterhof -> picks closest active pin -> green
    zone, dist, matched = evaluate_geofence_zone(
        lat=52.5200, lng=13.4200, accuracy_m=10.0, standorte=[s_front, s_back]
    )
    assert zone == "green"
    assert matched == s_back.id
    assert dist == 0.0

    # 2) ~220m north of Vordereingang with crisp 15m GNSS -> yellow
    zone_y, dist_y, matched_y = evaluate_geofence_zone(
        lat=52.5220, lng=13.4050, accuracy_m=15.0, standorte=[s_front]
    )
    assert zone_y == "yellow"
    assert 200.0 <= dist_y <= 240.0
    assert matched_y == s_front.id

    # 3) ~340m away (outside yellow 300m) with crisp 15m -> red
    zone_r, _, _ = evaluate_geofence_zone(
        lat=52.5231, lng=13.4050, accuracy_m=15.0, standorte=[s_front]
    )
    assert zone_r == "red"

    # 4) Anti-False-Red Guard A: ~340m away with 90m Fused accuracy circle (340 - 90 = 250 <= 300)
    zone_guard_a, _, _ = evaluate_geofence_zone(
        lat=52.5231, lng=13.4050, accuracy_m=90.0, standorte=[s_front], max_accuracy_m=150
    )
    assert zone_guard_a == "uncertain_accuracy"

    # 5) Anti-False-Red Guard B: accuracy_m exceeds max_accuracy_m (e.g. 420m Android cell fix)
    zone_guard_b, _, _ = evaluate_geofence_zone(
        lat=52.5200, lng=13.4050, accuracy_m=420.0, standorte=[s_front], max_accuracy_m=150
    )
    assert zone_guard_b == "uncertain_accuracy"

    # 6) Empty/inactive standorte -> unknown
    s_inactive = _standort(is_active=False)
    zone_u, dist_u, matched_u = evaluate_geofence_zone(
        lat=52.5200, lng=13.4050, accuracy_m=10.0, standorte=[s_inactive]
    )
    assert zone_u == "unknown" and dist_u is None and matched_u is None


# === 2. Admin GPS Settings Validation & AuditLog ===


async def test_gps_settings_validation_and_audit():
    with pytest.raises(ValidationError):
        GpsSettingsPutRequest(
            gps_addon_aktiv=True,
            gps_default_radius_green_m=300,
            gps_default_radius_yellow_m=300,
        )

    session = MagicMock()
    session.flush = AsyncMock()
    row = _settings_row(gps_addon_aktiv=False, gps_modus="aus")
    service = GpsSettingsService(session)
    service.repo = SimpleNamespace(get=AsyncMock(return_value=row), get_or_create=AsyncMock(return_value=row))
    service.audit = SimpleNamespace(log=AsyncMock())

    resp = await service.save(
        tenant_id=TENANT,
        user_id=USER_EMP,
        data=GpsSettingsPutRequest(
            gps_addon_aktiv=True,
            gps_modus="aussendienst_pflicht",
            gps_default_radius_green_m=80,
            gps_default_radius_yellow_m=240,
            gps_max_accuracy_m=120,
            gps_retention_days=60,
            gps_sichtbar_admin=True,
            gps_sichtbar_zentral_hr=False,
            gps_sichtbar_abteilungsleiter=True,
            gps_sichtbar_mitarbeiter_eigene=False,
        ),
    )
    assert resp.gps_addon_aktiv is True
    assert resp.gps_default_radius_green_m == 80
    assert resp.gps_sichtbar_mitarbeiter_eigene is False
    service.audit.log.assert_awaited_once()
    assert service.audit.log.call_args.kwargs["aktion"] == "gps_settings_update"


# === 3. Router Security, Route Priority & Multi-Pin CRUD ===


def test_geocode_route_registered_before_dynamic_auftrag_id():
    paths = list(fastapi_app.openapi()["paths"].keys())
    idx_geo = paths.index("/api/v1/auftraege/geocode")
    idx_dyn = paths.index("/api/v1/auftraege/{auftrag_id}")
    assert idx_geo < idx_dyn


async def test_geocode_endpoint_rbac_and_resilient_fallback(monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await gps_router_mod.geocode_adresse(
            _req("/api/v1/auftraege/geocode"),
            q="Alexanderplatz Berlin",
            limit=5,
            current_user=_token("mitarbeiter"),
        )
    assert exc.value.status_code == 403

    async def fail_search(self, query: str, *, limit: int = 5):
        raise GeocodingUnavailableError("offline")

    monkeypatch.setattr(gps_router_mod.GeocodingService, "search", fail_search)
    resp = await gps_router_mod.geocode_adresse(
        _req("/api/v1/auftraege/geocode"),
        q="Alexanderplatz Berlin",
        limit=5,
        current_user=_token("admin"),
    )
    assert resp.service_reachable is False
    assert resp.results == []


async def test_geocoding_service_parses_nominatim_and_handles_http_error(monkeypatch):
    class FakeResp:
        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    class FakeClient:
        def __init__(self, fail: bool = False):
            self.fail = fail

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, headers=None):
            assert url == geocode_mod.NOMINATIM_SEARCH_URL
            if self.fail:
                raise httpx.ConnectError("down")
            return FakeResp([
                {
                    "display_name": "Alexanderplatz, Berlin, Germany",
                    "lat": "52.5219184",
                    "lon": "13.4132147",
                    "osm_type": "node",
                    "osm_id": 12345,
                }
            ])

    monkeypatch.setattr(geocode_mod.httpx, "AsyncClient", lambda **kwargs: FakeClient(False))
    res = await GeocodingService().search("Alexanderplatz Berlin", limit=3)
    assert len(res) == 1 and res[0].lat == pytest.approx(52.5219184)

    monkeypatch.setattr(geocode_mod.httpx, "AsyncClient", lambda **kwargs: FakeClient(True))
    with pytest.raises(GeocodingUnavailableError):
        await GeocodingService().search("Alexanderplatz Berlin", limit=3)


async def test_standorte_crud_rbac_isolation_and_primary_switching(monkeypatch):
    auftrag = SimpleNamespace(id=AUFTRAG_A, tenant_id=TENANT, kolonne_id=uuid4())
    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    monkeypatch.setattr(
        gps_router_mod,
        "AuftragRepo",
        MagicMock(return_value=SimpleNamespace(get=AsyncMock(return_value=auftrag))),
    )
    monkeypatch.setattr(
        gps_router_mod,
        "resolve_department_scope",
        AsyncMock(
            return_value=DepartmentScope(
                tenant_id=TENANT,
                user_id=USER_MGR,
                role="disponent",
                abteilung="Montage",
                kolonne_ids=frozenset(),
            )
        ),
    )
    monkeypatch.setattr(
        gps_router_mod,
        "load_allowed_kolonne_ids",
        AsyncMock(return_value=frozenset()),
    )

    # Employee cannot write site pins -> 403
    with pytest.raises(HTTPException) as exc_emp:
        await gps_router_mod.create_auftrag_standort(
            _req(method="POST"),
            auftrag_id=AUFTRAG_A,
            data=AuftragStandortCreateRequest(name="Tor 2", lat=52.52, lng=13.40),
            current_user=_token("mitarbeiter", user_id=USER_EMP),
            tenant_id=TENANT,
            db=db,
        )
    assert exc_emp.value.status_code == 403

    # Cross-department disponent -> 403
    with pytest.raises(HTTPException) as exc_disp:
        await gps_router_mod.create_auftrag_standort(
            _req(method="POST"),
            auftrag_id=AUFTRAG_A,
            data=AuftragStandortCreateRequest(name="Tor 2", lat=52.52, lng=13.40),
            current_user=_token("disponent", user_id=USER_MGR, abteilung="Montage"),
            tenant_id=TENANT,
            db=db,
        )
    assert exc_disp.value.status_code == 403

    # Tenant isolation (Auftrag not found for tenant) -> 404
    monkeypatch.setattr(
        gps_router_mod,
        "AuftragRepo",
        MagicMock(return_value=SimpleNamespace(get=AsyncMock(return_value=None))),
    )
    with pytest.raises(HTTPException) as exc_404:
        await gps_router_mod.list_auftrag_standorte(
            _req(),
            auftrag_id=AUFTRAG_A,
            current_user=_token("admin"),
            tenant_id=uuid4(),
            db=db,
        )
    assert exc_404.value.status_code == 404

    # Repository primary switching clears existing primaries before insert
    db_repo = MagicMock()
    db_repo.execute = AsyncMock(side_effect=[_scalars_result([]), MagicMock()])
    db_repo.add = MagicMock()
    db_repo.flush = AsyncMock()
    repo = AuftragStandortRepo(db_repo)
    created = await repo.create(
        tenant_id=TENANT,
        auftrag_id=AUFTRAG_A,
        name="Hinterhof Laderampe",
        adresse="Nebenstrasse 2",
        lat=52.521,
        lng=13.406,
        radius_green_m=60,
        radius_yellow_m=180,
        is_primary=True,
    )
    assert created.is_primary is True
    assert db_repo.execute.await_count >= 1
    db_repo.add.assert_called_once()

    # PATCH validation prevents radius_yellow_m <= existing radius_green_m -> 422
    monkeypatch.setattr(
        gps_router_mod,
        "load_allowed_kolonne_ids",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        gps_router_mod,
        "resolve_department_scope",
        AsyncMock(
            return_value=DepartmentScope(
                tenant_id=TENANT,
                user_id=USER_MGR,
                role="admin",
                is_tenant_wide=True,
            )
        ),
    )
    monkeypatch.setattr(
        gps_router_mod,
        "AuftragRepo",
        MagicMock(return_value=SimpleNamespace(get=AsyncMock(return_value=auftrag))),
    )
    existing_pin = _standort(green=200, yellow=400)
    monkeypatch.setattr(
        gps_router_mod,
        "AuftragStandortRepo",
        MagicMock(
            return_value=SimpleNamespace(
                get=AsyncMock(return_value=existing_pin),
                update=AsyncMock(
                    return_value=_standort(sid=existing_pin.id, green=200, yellow=150)
                ),
            )
        ),
    )
    with pytest.raises(HTTPException) as exc_rad:
        await gps_router_mod.update_auftrag_standort(
            _req(method="PATCH"),
            auftrag_id=AUFTRAG_A,
            standort_id=existing_pin.id,
            data=AuftragStandortUpdateRequest(radius_yellow_m=150),
            current_user=_token("admin"),
            tenant_id=TENANT,
            db=db,
        )
    assert exc_rad.value.status_code == 422


# === 4. Department RBAC & Role Visibility Matrix ===


def test_resolve_gps_visibility_matrix():
    s_none_emp = _settings_row(
        gps_sichtbar_admin=True,
        gps_sichtbar_zentral_hr=False,
        gps_sichtbar_abteilungsleiter=True,
        gps_sichtbar_mitarbeiter_eigene=False,
    )
    assert resolve_gps_visibility(s_none_emp, DepartmentScope(TENANT, uuid4(), "admin", is_tenant_wide=True)) is True
    assert resolve_gps_visibility(s_none_emp, DepartmentScope(TENANT, uuid4(), "pruefer_readonly", is_tenant_wide=True)) is False
    assert resolve_gps_visibility(s_none_emp, DepartmentScope(TENANT, uuid4(), "sachbearbeiter_lohn", is_tenant_wide=True)) is False
    assert resolve_gps_visibility(s_none_emp, DepartmentScope(TENANT, uuid4(), "disponent", abteilung="Bau")) is True
    assert resolve_gps_visibility(
        s_none_emp, DepartmentScope(TENANT, USER_EMP, "mitarbeiter", is_self_only=True), target_user_id=USER_EMP
    ) is False


async def test_build_schicht_auswertung_rbac_redaction_and_route_metrics(monkeypatch):
    target_emp = SimpleNamespace(
        id=USER_EMP,
        tenant_id=TENANT,
        vorname="Max",
        nachname="Mustermann",
        name="Max Mustermann",
        email="max@example.com",
        abteilung="Bau",
        kolonne_id=None,
    )
    pin = _standort(name="Bauhof Nord", lat=52.5200, lng=13.4050)
    ze1 = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER_EMP,
        typ="kommen",
        auftrag_id=AUFTRAG_A,
        notiz="Schichtstart",
        timestamp=NOW,
        gps_lat=52.5200,
        gps_lng=13.4050,
        gps_accuracy_m=12.0,
        gps_status="captured_high_accuracy",
        gps_source_hint="gnss_candidate",
        gps_platform="ios",
        gps_zone_status="green",
        distance_to_target_m=4.0,
        matched_standort_id=pin.id,
    )
    zb1 = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER_EMP,
        auftrag_id=AUFTRAG_A,
        start_zeit=NOW + timedelta(hours=2),
        end_zeit=NOW + timedelta(hours=4),
        intern_notiz="Wechsel",
        notiz="Wechsel",
        start_gps_lat=52.5210,
        start_gps_lng=13.4050,
        start_gps_accuracy_m=180.0,
        start_gps_status="captured_coarse_or_fused",
        start_gps_source_hint="fused_or_network_possible",
        start_gps_platform="android",
        start_gps_zone_status="uncertain_accuracy",
        start_distance_to_target_m=111.0,
        start_matched_standort_id=pin.id,
        end_gps_lat=None,
        end_gps_lng=None,
        end_gps_accuracy_m=None,
        end_gps_status="signal_unavailable",
        end_gps_source_hint="unavailable",
        end_gps_platform="android",
        end_gps_zone_status="unknown",
        end_distance_to_target_m=None,
        end_matched_standort_id=None,
    )

    def make_db():
        db = MagicMock()
        db.execute = AsyncMock(
            side_effect=[
                _scalars_result([ze1]),
                _scalars_result([zb1]),
                _rows_result([(AUFTRAG_A, "Kita Sonnenberg")]),
            ]
        )
        return db

    monkeypatch.setattr(gps_service_mod, "assert_target_user_access", AsyncMock(return_value=target_emp))
    monkeypatch.setattr(
        gps_service_mod,
        "AuftragStandortRepo",
        MagicMock(return_value=SimpleNamespace(list_for_auftraege=AsyncMock(return_value={AUFTRAG_A: [pin]}))),
    )

    # 1) Manager allowed + visible -> full route distance & fused warning counted
    monkeypatch.setattr(
        gps_service_mod,
        "resolve_department_scope",
        AsyncMock(return_value=DepartmentScope(TENANT, USER_MGR, "disponent", abteilung="Bau")),
    )
    svc = GpsService(make_db())
    svc.load_tenant_settings = AsyncMock(return_value=_settings_row(gps_sichtbar_abteilungsleiter=True))
    res = await svc.build_schicht_auswertung(
        current_user=_token("disponent", user_id=USER_MGR, abteilung="Bau"),
        tenant_id=TENANT,
        target_user_id=USER_EMP,
        von_dt=NOW - timedelta(hours=1),
        bis_dt=NOW + timedelta(hours=8),
    )
    assert res.gps_sichtbar is True
    assert res.gps_redacted is False
    assert len(res.wegpunkte) == 3
    assert res.wegpunkte[0].gps_lat == 52.52
    assert res.wegpunkte[1].fused_warning is True
    assert res.fused_warning_count == 1
    assert res.total_route_distance_m > 100.0
    assert len(res.standorte) == 1

    # 2) Employee viewing own shift with gps_sichtbar_mitarbeiter_eigene=False -> redacted!
    monkeypatch.setattr(
        gps_service_mod,
        "resolve_department_scope",
        AsyncMock(return_value=DepartmentScope(TENANT, USER_EMP, "mitarbeiter", is_self_only=True)),
    )
    svc_red = GpsService(make_db())
    svc_red.load_tenant_settings = AsyncMock(return_value=_settings_row(gps_sichtbar_mitarbeiter_eigene=False))
    res_red = await svc_red.build_schicht_auswertung(
        current_user=_token("mitarbeiter", user_id=USER_EMP),
        tenant_id=TENANT,
        target_user_id=USER_EMP,
        von_dt=NOW - timedelta(hours=1),
        bis_dt=NOW + timedelta(hours=8),
    )
    assert res_red.gps_sichtbar is False
    assert res_red.gps_redacted is True
    assert res_red.standorte == []
    assert res_red.total_route_distance_m == 0.0
    assert all(wp.gps_lat is None and wp.gps_lng is None and wp.gps_redacted for wp in res_red.wegpunkte)

    # 3) Cross-department access blocked by assert_target_user_access -> 403
    monkeypatch.setattr(
        gps_service_mod,
        "assert_target_user_access",
        AsyncMock(side_effect=HTTPException(403, detail="Kein Abteilungszugriff")),
    )
    with pytest.raises(HTTPException) as exc_rbac:
        await svc_red.build_schicht_auswertung(
            current_user=_token("disponent", user_id=USER_MGR, abteilung="Elektro"),
            tenant_id=TENANT,
            target_user_id=USER_OTHER,
            von_dt=NOW - timedelta(hours=1),
            bis_dt=NOW + timedelta(hours=8),
        )
    assert exc_rbac.value.status_code == 403


# === 5. Umstempeln, Clock-In GPS Consent & GDPR Deletion ===


async def test_umstempeln_closes_open_and_starts_next_with_gps(monkeypatch):
    open_b = SimpleNamespace(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER_EMP,
        auftrag_id=AUFTRAG_A,
        auftrag_leistung_id=None,
        zeiteintrag_id=None,
        kolonne_id=None,
        start_zeit=NOW,
        end_zeit=None,
        notiz="Alt",
        intern_notiz="Alt",
        kunden_leistungsbeschreibung=None,
        is_storniert=False,
        ist_produktiv=True,
        unproduktiv_grund=None,
        created_at=NOW,
    )
    next_b = SimpleNamespace(
        **{
            **open_b.__dict__,
            "id": uuid4(),
            "auftrag_id": AUFTRAG_B,
            "start_gps_lat": 52.52,
            "start_gps_lng": 13.405,
            "start_gps_status": "captured_high_accuracy",
            "start_gps_zone_status": "green",
        }
    )

    fake_service = SimpleNamespace(
        beenden_buchung=AsyncMock(return_value=open_b),
        start_buchung=AsyncMock(return_value=[next_b]),
    )
    fake_repo = SimpleNamespace(offene_buchung_sperrend=AsyncMock(return_value=open_b))
    fake_consent_repo = SimpleNamespace(record_consent=AsyncMock())
    monkeypatch.setattr(zb_router_mod, "BuchungService", MagicMock(return_value=fake_service))
    monkeypatch.setattr(zb_router_mod, "ZeitbuchungRepo", MagicMock(return_value=fake_repo))
    monkeypatch.setattr(zb_router_mod, "GPSConsentRepo", MagicMock(return_value=fake_consent_repo))

    cap_end = SimpleNamespace(
        gps_lat=52.51, gps_lng=13.40, gps_accuracy_m=15.0,
        gps_status="captured_high_accuracy", gps_source_hint="gnss_candidate",
        gps_platform="android", gps_zone_status="yellow", distance_to_target_m=140.0,
        matched_standort_id=None, coords_stored=True,
    )
    cap_start = SimpleNamespace(
        gps_lat=52.52, gps_lng=13.405, gps_accuracy_m=11.0,
        gps_status="captured_high_accuracy", gps_source_hint="gnss_candidate",
        gps_platform="android", gps_zone_status="green", distance_to_target_m=8.0,
        matched_standort_id=None, coords_stored=True,
    )
    monkeypatch.setattr(
        zb_router_mod,
        "GpsService",
        MagicMock(
            return_value=SimpleNamespace(
                process_stamp_gps=AsyncMock(side_effect=[cap_end, cap_start])
            )
        ),
    )
    monkeypatch.setattr(zb_router_mod, "_buchungen_response", AsyncMock(return_value=[next_b]))

    db = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    res = await zb_router_mod.umstempeln_zeitbuchung(
        _req("/api/v1/zeitbuchungen/umstempeln", "POST"),
        data=ZeitbuchungUmstempelnRequest(
            auftrag_id=AUFTRAG_B,
            gps_lat=52.52,
            gps_lng=13.405,
            gps_accuracy_m=11.0,
            gps_platform="android",
            gps_consent=True,
            gps_zweck="Auftragswechsel Baustelle",
        ),
        current_user=_token("mitarbeiter", user_id=USER_EMP),
        tenant_id=TENANT,
        db=db,
    )
    assert len(res) == 1
    assert res[0].auftrag_id == AUFTRAG_B
    assert fake_service.beenden_buchung.await_args.kwargs["end_gps"]["end_gps_zone_status"] == "yellow"
    assert fake_service.start_buchung.await_args.kwargs["start_gps"]["start_gps_zone_status"] == "green"
    fake_consent_repo.record_consent.assert_awaited_once()
    db.commit.assert_awaited_once()


async def test_clock_in_records_gps_capture_and_consent(monkeypatch):
    created_entry = SimpleNamespace(
        id=uuid4(),
        typ="kommen",
        timestamp=NOW,
        timestamp_gerundet=NOW,
        occurred_at_utc=NOW,
        server_received_at_utc=NOW,
        event_timezone="Europe/Berlin",
        client_clock_drift_sec=0,
        gps_status="captured_high_accuracy",
        gps_zone_status="green",
        distance_to_target_m=12.5,
        gps_accuracy_m=10.0,
        gps_source_hint="gnss_candidate",
        gps_platform="ios",
        matched_standort_id=None,
    )
    monkeypatch.setattr(clockin_service, "lade_mandanten_rundung", AsyncMock(return_value="keine"))
    monkeypatch.setattr(clockin_service, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    monkeypatch.setattr(
        clockin_service,
        "lade_clock_drift_policy",
        AsyncMock(return_value=SimpleNamespace(warn_sec=120, block_sec=600)),
    )
    monkeypatch.setattr(clockin_service, "_assert_tenant_reference", AsyncMock())
    monkeypatch.setattr(
        clockin_service,
        "ZeiteintragRepo",
        MagicMock(return_value=SimpleNamespace(create=AsyncMock(return_value=created_entry))),
    )
    monkeypatch.setattr(
        clockin_service,
        "ArbZGService",
        MagicMock(return_value=SimpleNamespace(validate_clock_in=AsyncMock(return_value=[]))),
    )
    monkeypatch.setattr(
        clockin_service,
        "AuditRepo",
        MagicMock(return_value=SimpleNamespace(log=AsyncMock())),
    )
    consent_repo = SimpleNamespace(record_consent=AsyncMock())
    monkeypatch.setattr(clockin_service, "GPSConsentRepo", MagicMock(return_value=consent_repo))
    monkeypatch.setattr(
        clockin_service,
        "rundung_service",
        SimpleNamespace(runde_zeit=lambda timestamp, rundung, richtung="mathematisch": NOW),
    )
    monkeypatch.setattr(
        clockin_service,
        "GpsService",
        MagicMock(
            return_value=SimpleNamespace(
                process_stamp_gps=AsyncMock(
                    return_value=SimpleNamespace(
                        gps_lat=52.52, gps_lng=13.405, gps_accuracy_m=10.0,
                        gps_status="captured_high_accuracy", gps_source_hint="gnss_candidate",
                        gps_platform="ios", gps_zone_status="green", distance_to_target_m=12.5,
                        matched_standort_id=None, coords_stored=True,
                    )
                )
            )
        ),
    )

    db = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    resp = await ze_router_mod.clock_in(
        _req("/api/v1/zeiterfassung/clockin", "POST"),
        ClockInRequest(
            typ="kommen",
            auftrag_id=AUFTRAG_A,
            gps_lat=52.52,
            gps_lng=13.405,
            gps_accuracy_m=10.0,
            gps_platform="ios",
            gps_consent=True,
            gps_zweck="Schichtbeginn Baustelle",
        ),
        current_user=_token("mitarbeiter", user_id=USER_EMP),
        tenant_id=TENANT,
        db=db,
    )
    assert resp.gps_status == "captured_high_accuracy"
    assert resp.gps_zone_status == "green"
    consent_repo.record_consent.assert_awaited_once()


async def test_gdpr_deletion_nulls_both_zeiteintrag_and_zeitbuchung_gps():
    executed_sql: list[str] = []

    async def fake_execute(stmt, params=None):
        executed_sql.append(str(stmt))
        return SimpleNamespace(rowcount=1)

    db = MagicMock()
    db.execute = AsyncMock(side_effect=fake_execute)
    db.commit = AsyncMock()

    svc = GDPRDeletionService(db)
    svc._create_audit_log = AsyncMock()

    res = await svc.execute_pseudonymization(USER_EMP, TENANT)
    assert "zeiteintrag_leistungen" in res["tables_affected"]
    combined = "\n".join(executed_sql)
    assert "gps_accuracy_m = NULL" in combined
    assert "start_gps_lat = NULL" in combined
    assert "end_gps_lat = NULL" in combined
