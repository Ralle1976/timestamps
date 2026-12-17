"""RBAC- & Berechtigungstests fuer Issues #67, #68 und #72 (ohne Postgres)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.config import settings
from app.core.limiter import limiter
from app.db.database import get_db
from app.main import app
from app.routers import analytics as analytics_router
from app.routers import analytics_common
from app.routers import auth_helpers
from app.routers import zertifikate as zert_router
from app.services.analytics_auswertung import MitarbeiterKennzahlen, SerienPunkt, summen
from app.services.analytics_service import AnalyticsBericht
from app.services.arbeitsunfall_service import ArbeitsunfallService
from app.services.planung_kapazitaet import Kapazitaet, KapazitaetSumme
from tests.fixtures import jwt_helpers

TENANT = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1")
CREW_ID = UUID("20000000-0000-0000-0000-000000000001")
CREW_USER_ID = UUID("10000000-0000-0000-0000-000000000011")
OTHER_USER_ID = UUID("10000000-0000-0000-0000-000000000022")


class _StubDb:
    def __init__(self, scalar_results=None):
        self._scalars = list(scalar_results or [])
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add(self, obj):
        self.added.append(obj)
        return obj

    async def execute(self, _stmt):
        val = self._scalars.pop(0) if self._scalars else None
        return SimpleNamespace(
            scalars=lambda: SimpleNamespace(all=lambda: [] if val is None else [val], first=lambda: val),
            scalar_one_or_none=lambda: val,
            first=lambda: val,
            all=lambda: [],
        )


def _emp(
    rolle: str,
    *,
    user_id: UUID | None = None,
    kolonne_id: UUID | None = None,
    erfasst_eigene_zeit: bool | None = None,
    berechtigungen_json: dict | None = None,
):
    uid = user_id or uuid4()
    if erfasst_eigene_zeit is None:
        erfasst_eigene_zeit = rolle in ("mitarbeiter", "kolonnenführer")
    return SimpleNamespace(
        id=uid,
        tenant_id=TENANT,
        auth_user_id=uid,
        email=f"{rolle}@example.com",
        vorname="Test",
        nachname=rolle,
        name=f"Test {rolle}",
        rolle=rolle,
        abteilung=None,
        kolonne_id=kolonne_id,
        kolonne_mitgliedschaften=[],
        erfasst_eigene_zeit=erfasst_eigene_zeit,
        erfassungsmodus="kommen_gehen",
        is_active=True,
        berechtigungen_json=berechtigungen_json,
        preferred_locale="de",
        token_version=0,
    )


def _tok(emp) -> TokenPayload:
    tp = TokenPayload({
        "sub": str(emp.id),
        "tenant_id": str(emp.tenant_id),
        "email": emp.email,
        "type": "access",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
    })
    tp.user_id = emp.id
    tp.tenant_id = emp.tenant_id
    tp.mitarbeiter = emp
    return tp


def _headers(emp) -> dict[str, str]:
    tok = jwt_helpers.encode(
        jwt_helpers.payload(emp.id, emp.tenant_id, email=emp.email, role="authenticated"),
        settings.JWT_SECRET,
        settings.JWT_ALGORITHM,
    )
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture
def rbac_client():
    state = {"emp": None, "db": _StubDb()}

    async def _db():
        yield state["db"]

    app.dependency_overrides[get_current_user] = lambda: _tok(state["emp"])
    app.dependency_overrides[get_current_tenant_id] = lambda: state["emp"].tenant_id
    app.dependency_overrides[get_db] = _db
    limiter.reset()
    client = TestClient(app)

    def _as(rolle: str, *, db=None, **kw):
        emp = _emp(rolle, **kw)
        state["emp"] = emp
        state["db"] = db or _StubDb()
        return client, _headers(emp), emp

    yield _as
    app.dependency_overrides.clear()
    limiter.reset()


# =============================================================================
# #72: analytics_common / analytics_enterprise / analytics_export / auth_helpers
# =============================================================================


@pytest.mark.parametrize(
    "rolle",
    ["pruefer_readonly", "mitarbeiter", "kolonnenführer", "disponent", "projektleiter"],
)
def test_72_check_analytics_permission_blocks_export_without_override(rolle: str):
    """Rollen ohne auswertung_export=True werden auch OHNE Override mit 403 geblockt."""
    tp = _tok(_emp(rolle, berechtigungen_json=None))
    analytics_common.check_analytics_permission(tp, need_export=False)
    with pytest.raises(HTTPException) as exc:
        analytics_common.check_analytics_permission(tp, need_export=True)
    assert exc.value.status_code == 403


def test_72_check_analytics_permission_allows_admin_lohn_and_override():
    for rolle in ("admin", "sachbearbeiter_lohn"):
        analytics_common.check_analytics_permission(_tok(_emp(rolle)), need_export=True)

    # Disponent mit explizitem Override darf exportieren
    disp_ok = _tok(_emp("disponent", berechtigungen_json={"auswertung_export": True}))
    analytics_common.check_analytics_permission(disp_ok, need_export=True)

    # Sachbearbeiter Lohn mit explizitem Entzug wird blockiert
    lohn_no = _tok(_emp("sachbearbeiter_lohn", berechtigungen_json={"auswertung_export": False}))
    with pytest.raises(HTTPException) as exc:
        analytics_common.check_analytics_permission(lohn_no, need_export=True)
    assert exc.value.status_code == 403

    # pruefer_readonly bleibt trotz Override gesperrt
    pruefer_inj = _tok(_emp("pruefer_readonly", berechtigungen_json={"auswertung_export": True}))
    with pytest.raises(HTTPException) as exc_p:
        analytics_common.check_analytics_permission(pruefer_inj, need_export=True)
    assert exc_p.value.status_code == 403


def test_72_dsgvo_and_enterprise_and_export_routes_reject_without_override(rbac_client):
    # pruefer_readonly darf DSGVO als JSON lesen (200), aber CSV-Export ohne Override -> 403
    client, hdr, _ = rbac_client("pruefer_readonly")
    with patch(
        "app.routers.analytics_enterprise.lade_dsgvo_konformitaet",
        AsyncMock(return_value={"stichtag": "2026-12-15", "ampel": "gruen", "score_prozent": 100.0, "kategorien": [], "summe": {"offene_risiken": 0}}),
    ):
        assert client.get("/api/v1/analytics/dsgvo-konformitaet", headers=hdr).status_code == 200
        assert client.get("/api/v1/analytics/dsgvo-konformitaet?format=csv", headers=hdr).status_code == 403

    # Feldzeit/Betriebsstatistik/Zeitkarte-PDF/Arbeitsnachweis ohne Override -> 403 fuer nicht-Exporter
    for rolle in ("kolonnenführer", "disponent", "projektleiter", "mitarbeiter", "pruefer_readonly"):
        c, h, _ = rbac_client(rolle)
        assert c.get("/api/v1/analytics/feldzeit?format=csv", headers=h).status_code == 403
        assert c.get("/api/v1/analytics/betriebsstatistik?format=csv", headers=h).status_code == 403
        assert c.get("/api/v1/analytics/zeitkarte/pdf", headers=h).status_code == 403
        assert c.get("/api/v1/analytics/arbeitsnachweis?format=csv", headers=h).status_code == 403
        assert c.get("/api/v1/analytics/export/csv", headers=h).status_code == 403

    # sachbearbeiter_lohn darf ueber /analytics/export/csv exportieren
    kz = MitarbeiterKennzahlen(
        user_id=uuid4(), name="Max", personalnummer="1", kolonne_id=None,
        soll_stunden=Decimal("8"), ist_stunden=Decimal("8"), saldo_stunden=Decimal("0"),
        kumulativ_saldo_stunden=Decimal("0"), urlaub_stunden=Decimal("0"),
        krank_stunden=Decimal("0"), nacht_stunden=Decimal("0"), sonntag_stunden=Decimal("0"),
        feiertag_stunden=Decimal("0"), pausen_verstoesse=0, tages_verstoesse=0,
        ruhezeit_verstoesse=0, tage=1, compliance_status="gruen", warnungen=(),
    )
    bericht = AnalyticsBericht(
        zeitraum_typ="monat", zeitraum_label="12/2026", von=date(2026, 12, 1), bis=date(2026, 12, 31),
        kennzahlen=(kz,), serie=(SerienPunkt("KW", date(2026, 12, 1), date(2026, 12, 7), Decimal("8"), Decimal("8"), Decimal("0")),),
        summe=summen((kz,)), hinweise=(), gesamt_mitarbeiter=1,
    )
    c_lohn, h_lohn, _ = rbac_client("sachbearbeiter_lohn")
    fake_svc = SimpleNamespace(bericht=AsyncMock(return_value=bericht), lade_tenant_name=AsyncMock(return_value="Firma"))
    app.dependency_overrides[analytics_router.get_analytics_service] = lambda: fake_svc
    from app.routers import analytics_export as ae_router
    app.dependency_overrides[ae_router.get_analytics_service] = lambda: fake_svc
    assert c_lohn.get("/api/v1/analytics/export/csv", headers=h_lohn).status_code == 200


def test_72_auth_user_response_exposes_effektive_berechtigungen():
    res_admin = auth_helpers.user_response(_emp("admin"))
    assert res_admin.effektive_berechtigungen is not None
    assert res_admin.effektive_berechtigungen["auswertung_export"] is True

    res_kf = auth_helpers.user_response(_emp("kolonnenführer"))
    assert res_kf.effektive_berechtigungen is not None
    assert res_kf.effektive_berechtigungen["auswertung_export"] is False


# =============================================================================
# #68a: Planung-Router (require_planer)
# =============================================================================


@pytest.mark.parametrize("rolle", ["admin", "disponent", "projektleiter", "kolonnenführer"])
def test_68_planung_router_allow_all_planer_roles(rbac_client, rolle: str):
    c, h, _ = rbac_client(rolle)
    with (
        patch("app.routers.planung_eintraege.PlanungKapazitaetService.kapazitaet", AsyncMock(return_value=Kapazitaet(
            von=date(2026, 12, 1), bis=date(2026, 12, 7),
            summe=KapazitaetSumme(
                brutto_stunden=Decimal("40"), abwesenheit_stunden=Decimal("0"),
                netto_stunden=Decimal("40"), geplant_stunden=Decimal("0"),
                auslastung_prozent=Decimal("0"), ampel="gruen",
            ),
            tage=(), datenbasis="vollstaendig", hinweise=(),
        ))),
        patch("app.routers.planung_ressourcen.PlanungStammdatenService.ressourcen_liste", AsyncMock(return_value=[])),
        patch("app.routers.planung_qualifikationen.PlanungStammdatenService.qualifikationen", AsyncMock(return_value=[])),
        patch("app.routers.planung_serien.PlanungSerieService.liste", AsyncMock(return_value=[])),
        patch("app.routers.planung_maschinenzeiten.PlanungMaschinenzeitService.liste", AsyncMock(return_value=[])),
        patch("app.routers.planung_einstellungen.PlanungEinstellungService.lesen", AsyncMock(return_value={"kolonne_id": None, "horizont_tage": 14, "geerbt": False})),
    ):
        assert c.get("/api/v1/planung/kapazitaet?von=2026-12-01T00:00:00Z&bis=2026-12-07T23:59:59Z", headers=h).status_code == 200
        assert c.get("/api/v1/planung/ressourcen", headers=h).status_code == 200
        assert c.get("/api/v1/planung/qualifikationen", headers=h).status_code == 200
        assert c.get("/api/v1/planung/serien", headers=h).status_code == 200
        assert c.get("/api/v1/planung/maschinenzeiten", headers=h).status_code == 200
        assert c.get("/api/v1/planung/einstellungen", headers=h).status_code == 200


@pytest.mark.parametrize("rolle", ["mitarbeiter", "sachbearbeiter_lohn", "pruefer_readonly"])
def test_68_planung_router_block_non_planer_roles(rbac_client, rolle: str):
    c, h, _ = rbac_client(rolle)
    assert c.get("/api/v1/planung/kapazitaet?von=2026-12-01T00:00:00Z&bis=2026-12-07T23:59:59Z", headers=h).status_code == 403
    assert c.get("/api/v1/planung/ressourcen", headers=h).status_code == 403
    assert c.get("/api/v1/planung/qualifikationen", headers=h).status_code == 403
    assert c.get("/api/v1/planung/serien", headers=h).status_code == 403
    assert c.get("/api/v1/planung/maschinenzeiten", headers=h).status_code == 403
    assert c.get("/api/v1/planung/einstellungen", headers=h).status_code == 403
    assert c.delete(f"/api/v1/planung/ressourcen/{uuid4()}/sperrzeiten/{uuid4()}", headers=h).status_code == 403


def test_68_planung_einstellungen_put_remains_tenant_admin_only(rbac_client):
    for rolle in ("kolonnenführer", "disponent", "projektleiter"):
        c, h, _ = rbac_client(rolle)
        assert c.put("/api/v1/planung/einstellungen", headers=h, json={"sichtbarkeits_horizont_tage": 14}).status_code == 403

    c_adm, h_adm, _ = rbac_client("admin")
    with patch(
        "app.routers.planung_einstellungen.PlanungEinstellungService.speichern",
        AsyncMock(return_value={"kolonne_id": None, "horizont_tage": 21, "geerbt": False}),
    ):
        assert c_adm.put("/api/v1/planung/einstellungen", headers=h_adm, json={"sichtbarkeits_horizont_tage": 21}).status_code == 200


# =============================================================================
# #68b: zertifikate.py (kolonnenführer Schreiben/Deaktivieren im Crew-Scope)
# =============================================================================


def test_68_zertifikate_kolonnenfuehrer_write_crew_scoped(rbac_client, monkeypatch):
    monkeypatch.setattr(zert_router, "resolve_department_scope", AsyncMock(return_value=SimpleNamespace(is_tenant_wide=False)))
    monkeypatch.setattr(zert_router, "load_allowed_kolonne_ids", AsyncMock(return_value={CREW_ID}))
    monkeypatch.setattr(zert_router, "load_scoped_user_ids", AsyncMock(return_value={CREW_USER_ID}))

    cert_id = uuid4()
    crew_cert = SimpleNamespace(
        id=cert_id, mitarbeiter_id=CREW_USER_ID, mitarbeiter_vorname="Max", mitarbeiter_nachname="Crew",
        typ="tuev", bezeichnung="Kran", ausgestellt_am=None, gueltig_bis=None, notiz=None,
        is_active=True, status="gueltig", tage_bis_ablauf=None,
    )
    foreign_cert = SimpleNamespace(
        id=uuid4(), mitarbeiter_id=OTHER_USER_ID, mitarbeiter_vorname="Fremd", mitarbeiter_nachname="User",
        typ="tuev", bezeichnung="Fremd", ausgestellt_am=None, gueltig_bis=None, notiz=None,
        is_active=True, status="gueltig", tage_bis_ablauf=None,
    )

    c_kf, h_kf, _ = rbac_client("kolonnenführer", kolonne_id=CREW_ID)
    with (
        patch.object(zert_router.ZertifikatService, "anlegen", AsyncMock(return_value=crew_cert)),
        patch.object(zert_router.ZertifikatService, "aendern", AsyncMock(return_value=crew_cert)),
        patch.object(zert_router.ZertifikatService, "deaktivieren", AsyncMock(return_value=None)),
        patch("app.repositories.zertifikat_repo.ZertifikatRepo.get", AsyncMock(side_effect=lambda **kw: crew_cert if kw["zertifikat_id"] == cert_id else foreign_cert)),
    ):
        # Eigene Kolonne erlaubt (201/200/204)
        assert c_kf.post("/api/v1/zertifikate", headers=h_kf, json={"mitarbeiter_id": str(CREW_USER_ID), "typ": "tuev", "bezeichnung": "Kran"}).status_code == 201
        assert c_kf.patch(f"/api/v1/zertifikate/{cert_id}", headers=h_kf, json={"bezeichnung": "Kran 2"}).status_code == 200
        assert c_kf.delete(f"/api/v1/zertifikate/{cert_id}", headers=h_kf).status_code == 204

        # Fremder Mitarbeiter ausserhalb der Kolonne -> 403
        assert c_kf.post("/api/v1/zertifikate", headers=h_kf, json={"mitarbeiter_id": str(OTHER_USER_ID), "typ": "tuev", "bezeichnung": "Fremd"}).status_code == 403
        assert c_kf.patch(f"/api/v1/zertifikate/{foreign_cert.id}", headers=h_kf, json={"bezeichnung": "Hack"}).status_code == 403
        assert c_kf.delete(f"/api/v1/zertifikate/{foreign_cert.id}", headers=h_kf).status_code == 403

    # Andere Rollen bleiben gesperrt (403)
    for blocked in ("mitarbeiter", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly"):
        c_b, h_b, _ = rbac_client(blocked)
        assert c_b.post("/api/v1/zertifikate", headers=h_b, json={"mitarbeiter_id": str(CREW_USER_ID), "typ": "tuev", "bezeichnung": "Kran"}).status_code == 403
        assert c_b.delete(f"/api/v1/zertifikate/{cert_id}", headers=h_b).status_code == 403


# =============================================================================
# #68c: arbeitsunfaelle.py & arbeitsunfall_meldung.py
# =============================================================================


def test_68_arbeitsunfaelle_rbac_harmonized(rbac_client, monkeypatch):
    now = datetime.now(timezone.utc)
    fake_unfall = SimpleNamespace(
        id=uuid4(), tenant_id=TENANT, mitarbeiter_id=CREW_USER_ID,
        betroffener_name="Max Muster", unfall_nummer="AU-2026-100",
        auftrag_id=None, ereignis_zeitpunkt=now, ort="Baustelle",
        unfallhergang="Sturz auf Treppe", verletzungsart="Prellung",
        koerperstelle="Knie", toedlich=False, arbeitsunfaehig_tage=5,
        meldefrist_bis=date.today() + timedelta(days=3),
        erste_hilfe=None, erste_hilfe_durch=None, zeugen=[],
        status="erfasst", bg_gemeldet_am=None, bg_aktenzeichen=None,
        created_at=now, updated_at=now,
    )
    reported_unfall = SimpleNamespace(**{**fake_unfall.__dict__, "status": "gemeldet", "bg_gemeldet_am": now.date(), "bg_aktenzeichen": "AZ-1"})
    monkeypatch.setattr(ArbeitsunfallService, "anlegen", AsyncMock(return_value=fake_unfall))
    monkeypatch.setattr(ArbeitsunfallService, "aktualisieren", AsyncMock(return_value=fake_unfall))
    monkeypatch.setattr(ArbeitsunfallService, "melden", AsyncMock(return_value=reported_unfall))
    monkeypatch.setattr(ArbeitsunfallService, "abschliessen", AsyncMock(return_value=fake_unfall))
    monkeypatch.setattr(ArbeitsunfallService, "stornieren", AsyncMock(return_value=fake_unfall))
    monkeypatch.setattr("app.repositories.audit_repo.AuditRepo.log", AsyncMock())

    # 1) Lesen fuer alle 6 Rollen erlaubt (inkl. pruefer_readonly); mitarbeiter -> 403
    for rolle in ("admin", "disponent", "projektleiter", "kolonnenführer", "sachbearbeiter_lohn", "pruefer_readonly"):
        c, h, _ = rbac_client(rolle)
        assert c.get("/api/v1/arbeitsunfaelle", headers=h).status_code == 200
    c_ma, h_ma, _ = rbac_client("mitarbeiter")
    assert c_ma.get("/api/v1/arbeitsunfaelle", headers=h_ma).status_code == 403

    # 2) Erfassen/Bearbeiten/BG-Meldung/Abschluss fuer die 5 Schreibrollen erlaubt
    create_payload = {
        "mitarbeiter_id": str(CREW_USER_ID),
        "ereignis_zeitpunkt": now.isoformat(),
        "ort": "Baustelle",
        "unfallhergang": "Sturz auf Treppe",
        "verletzungsart": "Prellung",
    }
    for rolle in ("admin", "disponent", "projektleiter", "kolonnenführer", "sachbearbeiter_lohn"):
        c, h, _ = rbac_client(rolle)
        assert c.post("/api/v1/arbeitsunfaelle", headers=h, json=create_payload).status_code == 201
        assert c.put(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}", headers=h, json={"ort": "Halle 2"}).status_code == 200
        assert c.post(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}/meldung", headers=h, json={"bg_aktenzeichen": "AZ-1"}).status_code == 200
        assert c.post(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}/abschluss", headers=h).status_code == 200

    # 3) pruefer_readonly & mitarbeiter auf allen Schreibpfaden -> 403
    for blocked in ("pruefer_readonly", "mitarbeiter"):
        c_b, h_b, _ = rbac_client(blocked)
        assert c_b.post("/api/v1/arbeitsunfaelle", headers=h_b, json=create_payload).status_code == 403
        assert c_b.put(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}", headers=h_b, json={"ort": "Halle 2"}).status_code == 403
        assert c_b.post(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}/meldung", headers=h_b, json={"bg_aktenzeichen": "AZ-1"}).status_code == 403
        assert c_b.post(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}/abschluss", headers=h_b).status_code == 403

    # 4) Storno (DELETE) bleibt strikt admin-only
    c_adm, h_adm, _ = rbac_client("admin")
    assert c_adm.delete(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}?grund=Fehlbuchung", headers=h_adm).status_code == 204
    for non_adm in ("kolonnenführer", "disponent", "projektleiter", "sachbearbeiter_lohn", "pruefer_readonly", "mitarbeiter"):
        c_na, h_na, _ = rbac_client(non_adm)
        assert c_na.delete(f"/api/v1/arbeitsunfaelle/{fake_unfall.id}?grund=Fehlbuchung", headers=h_na).status_code == 403
