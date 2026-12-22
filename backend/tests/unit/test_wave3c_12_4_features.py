"""Wave 3C §12.4 Features & Security Unit Tests."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import (
    get_current_tenant_id, get_current_user, require_admin, require_backoffice, require_planer, require_tenant_admin,
)
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.models.antrag import Antrag
from app.models.antrag_typen import AntragStatus
from app.models.audit_change_history import AuditChangeHistory, TarifRateSliceModel
from app.models.audit_log import AuditLog
from app.models.korrektur_antrag import KorrekturAntrag
from app.models.planung_eintrag import PlanEintrag
from app.models.regiebericht import Regiebericht
from app.models.ressource import Ressource
from app.models.zeitbuchung import Zeitbuchung
from app.models.zeiteintrag import Zeiteintrag
from app.models.zeitmodell import MitarbeiterZeitmodell, Zeitmodell
from app.routers import (
    antraege, antraege_gegenvorschlag, arbeitsplaene, aussendienst, integrations,
    korrekturen, korrekturen_entscheidung, regieberichte, tarif_slices, zeitbuchungen, zeiterfassung_secure,
)
from app.services.auth_service import build_token_pair

TENANT = uuid4()


class _FakeResult:
    def __init__(self, items=None, scalar_val=None):
        self._items = list(items or [])
        self._scalar_val = scalar_val

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def first(self):
        return self._items[0] if self._items else None

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalar(self):
        return self._scalar_val if self._scalar_val is not None else (self._items[0] if self._items else None)


class _QueueDb:
    def __init__(self, execute_results=None, scalar_results=None):
        self.execute_results = list(execute_results or [])
        self.scalar_results = list(scalar_results or [])
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        self.added.append(obj)

    async def execute(self, _stmt):
        return self.execute_results.pop(0) if self.execute_results else _FakeResult([])

    async def scalar(self, _stmt):
        return self.scalar_results.pop(0) if self.scalar_results else None


def _user(rolle: str = "mitarbeiter", *, uid=None, abteilung=None, kolonne_id=None):
    user_id = uid or uuid4()
    emp = SimpleNamespace(
        id=user_id, tenant_id=TENANT, email=f"{rolle}@demo.local", name=f"User {rolle}",
        rolle=rolle, abteilung=abteilung, kolonne_id=kolonne_id, is_active=True,
        erfasst_eigene_zeit=(rolle in ("mitarbeiter", "kolonnenführer")), full_name=f"User {rolle}",
    )
    return SimpleNamespace(user_id=user_id, tenant_id=TENANT, email=emp.email, role="authenticated", mitarbeiter=emp)


def _client(routers, user, db, *, admin_override: bool = True):
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    for r in routers:
        app.include_router(r, prefix="/api/v1")

    async def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_current_tenant_id] = lambda: user.tenant_id
    if admin_override:
        app.dependency_overrides[require_admin] = lambda: user
        app.dependency_overrides[require_tenant_admin] = lambda: user
        app.dependency_overrides[require_backoffice] = lambda: user
        app.dependency_overrides[require_planer] = lambda: user
    token = build_token_pair(
        SimpleNamespace(id=user.user_id, tenant_id=user.tenant_id, email=user.email, rolle=user.mitarbeiter.rolle, token_version=0)
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def test_korrektur_gegenvorschlag_create_accept_and_reject():
    admin, emp = _user("admin"), _user("mitarbeiter")
    now = datetime(2026, 6, 10, 10, 0, tzinfo=timezone.utc)
    entry_id, antrag_id = uuid4(), uuid4()
    orig_ts = datetime(2026, 6, 9, 8, 0, tzinfo=timezone.utc)
    proposed_ts = "2026-06-09T08:15:00+00:00"
    orig_entry = Zeiteintrag(
        id=entry_id, tenant_id=TENANT, user_id=emp.user_id, typ="kommen", timestamp=orig_ts,
        timestamp_gerundet=orig_ts, notiz=None, is_manual=False, is_storniert=False, herkunft="stempel",
        created_at=orig_ts, updated_at=orig_ts,
    )
    antrag = KorrekturAntrag(
        id=antrag_id, tenant_id=TENANT, zeiteintrag_id=entry_id, user_id=emp.user_id, feld="timestamp",
        alt_wert={"wert": orig_ts.isoformat()}, neu_wert={"wert": "2026-06-09T07:45:00+00:00"},
        grund="Morgens vergessen", status="offen", created_at=now, updated_at=now,
    )

    db = _QueueDb([_FakeResult([antrag]), _FakeResult([orig_entry]), _FakeResult([]), _FakeResult([])])
    with (
        patch("app.services.korrektur_service.namen_zu_ids", new=AsyncMock(return_value={})),
        _client([korrekturen_entscheidung.router, korrekturen.router], admin, db) as c_adm,
    ):
        r_gv = c_adm.post(f"/api/v1/korrekturen/{antrag_id}/gegenvorschlag", json={"vorgeschlagener_wert": proposed_ts, "grund": "Laut Torliste 08:15"})
        assert r_gv.status_code == 200, r_gv.text
        body = r_gv.json()
        assert body["status"] == "gegenvorschlag"
        assert body["gegenvorschlag_wert"] == {"wert": proposed_ts}
        assert body["neu_wert"] == {"wert": "2026-06-09T07:45:00+00:00"}
        assert orig_entry.is_storniert is False
        assert any(isinstance(o, AuditChangeHistory) for o in db.added) and any(isinstance(o, AuditLog) for o in db.added)

    with _client([korrekturen_entscheidung.router], emp, _QueueDb(), admin_override=False) as c_emp:
        assert c_emp.post(f"/api/v1/korrekturen/{antrag_id}/gegenvorschlag", json={"vorgeschlagener_wert": proposed_ts, "grund": "Versuch"}).status_code == 403

    db_lock = _QueueDb([_FakeResult([antrag]), _FakeResult([orig_entry]), _FakeResult([]), _FakeResult([SimpleNamespace(stufe="lohn")])])
    with _client([korrekturen.router], emp, db_lock) as c_lock:
        r_lock = c_lock.post(f"/api/v1/korrekturen/{antrag_id}/gegenvorschlag-annehmen", json={"notiz": "ok"})
        assert r_lock.status_code == 409 and "festgeschrieben" in r_lock.json()["detail"]

    ersatz_id = uuid4()
    ersatz_entry = Zeiteintrag(
        id=ersatz_id, tenant_id=TENANT, user_id=emp.user_id, typ="kommen",
        timestamp=datetime(2026, 6, 9, 8, 15, tzinfo=timezone.utc), timestamp_gerundet=datetime(2026, 6, 9, 8, 15, tzinfo=timezone.utc),
        notiz=None, is_manual=True, is_storniert=False, herkunft="korrektur", korrektur_von_id=entry_id, created_at=now, updated_at=now,
    )
    db_acc = _QueueDb([
        _FakeResult([antrag]), _FakeResult([orig_entry]), _FakeResult([]), _FakeResult([]),
        _FakeResult([]), _FakeResult([antrag]), _FakeResult([]), _FakeResult([]),
    ])
    with (
        patch("app.services.korrektur_service.ZeiteintragRepo.create", new=AsyncMock(return_value=ersatz_entry)),
        patch("app.services.korrektur_service.ZeiteintragRepo.storno", new=AsyncMock(return_value=orig_entry)),
        patch("app.services.korrektur_service.namen_zu_ids", new=AsyncMock(return_value={})),
        _client([korrekturen.router], emp, db_acc) as c_emp,
    ):
        r_acc = c_emp.post(f"/api/v1/korrekturen/{antrag_id}/gegenvorschlag-annehmen", json={"notiz": "Passt"})
        assert r_acc.status_code == 200, r_acc.text
        assert r_acc.json()["status"] == "freigegeben" and r_acc.json()["korrigierter_eintrag_id"] == str(ersatz_id)
        assert any(isinstance(o, AuditChangeHistory) and o.action == "ACCEPT_COUNTER_PROPOSAL" for o in db_acc.added)

    antrag.status = "gegenvorschlag"
    db_rej = _QueueDb([_FakeResult([antrag]), _FakeResult([antrag]), _FakeResult([orig_entry])])
    with (
        patch("app.services.korrektur_service.namen_zu_ids", new=AsyncMock(return_value={})),
        _client([korrekturen.router], emp, db_rej) as c_emp,
    ):
        r_rej = c_emp.post(f"/api/v1/korrekturen/{antrag_id}/gegenvorschlag-ablehnen", json={"grund": "Ich war puenktlich am Tor"})
        assert r_rej.status_code == 200 and r_rej.json()["status"] == "abgelehnt" and r_rej.json()["antwort"] == "Ich war puenktlich am Tor"


def test_antrag_gegenvorschlag_and_zeitmodell_vorschau():
    assert "gegenvorschlag" in next(c for c in Antrag.__table__.constraints if getattr(c, "name", None) == "check_status_values").sqltext.text
    assert AntragStatus.GEGENVORSCHLAG.value == "gegenvorschlag"
    admin, emp = _user("admin"), _user("mitarbeiter")
    now = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    krank_antrag = Antrag(id=uuid4(), tenant_id=TENANT, user_id=emp.user_id, typ="krank", von_datum=date(2026, 7, 1), bis_datum=date(2026, 7, 2), status="angezeigt", created_at=now, updated_at=now)
    urlaub_antrag = Antrag(id=uuid4(), tenant_id=TENANT, user_id=emp.user_id, typ="urlaub", von_datum=date(2026, 7, 6), bis_datum=date(2026, 7, 10), dauer_stunden=Decimal("40.00"), status="offen", created_at=now, updated_at=now)

    with patch("app.routers.antraege_gegenvorschlag.AntragRepo.get", new=AsyncMock(return_value=krank_antrag)), _client([antraege_gegenvorschlag.router, antraege.router], admin, _QueueDb()) as c_adm:
        assert c_adm.post(f"/api/v1/antraege/{krank_antrag.id}/gegenvorschlag", json={"von_datum": "2026-07-02", "bis_datum": "2026-07-03", "grund": "Verschieben"}).status_code == 409

    with patch("app.routers.antraege_gegenvorschlag.AntragRepo.get", new=AsyncMock(return_value=urlaub_antrag)), _client([antraege_gegenvorschlag.router], admin, _QueueDb()) as c_adm:
        # The employee is read from the database (#116); the employment rule has its own tests.
        with patch("app.routers.antraege_gegenvorschlag.assert_antrag_im_beschaeftigungsfenster", new=AsyncMock(return_value=None)):
            r_gv = c_adm.post(f"/api/v1/antraege/{urlaub_antrag.id}/gegenvorschlag", json={"von_datum": "2026-07-13", "bis_datum": "2026-07-16", "typ": "gleitzeit", "grund": "Baustelle voll"})
            assert r_gv.status_code == 200 and r_gv.json()["status"] == "gegenvorschlag" and r_gv.json()["gegenvorschlag_von_datum"] == "2026-07-13"

    zm = Zeitmodell(id=uuid4(), tenant_id=TENANT, name="4-Tage Bau 38h", typ="woche", konfiguration={"soll_wochenstunden": 38.0, "arbeitstage": ["mo", "di", "mi", "do"]}, is_active=True)
    mz = MitarbeiterZeitmodell(id=uuid4(), tenant_id=TENANT, mitarbeiter_id=emp.user_id, zeitmodell_id=zm.id, gueltig_von=date(2026, 1, 1), gueltig_bis=None)
    kontext = {"arbeitstage_set": frozenset({0, 1, 2, 3, 4}), "feiertage": [], "betriebsferien": []}
    with patch("app.routers.antraege.urlaubskonto_service.konto_kontext", new=AsyncMock(return_value=kontext)), _client([antraege.router], admin, _QueueDb([_FakeResult([(mz, zm)])])) as c_adm:
        r_v = c_adm.get("/api/v1/antraege/vorschau-tage", params={"von_datum": "2026-07-13", "bis_datum": "2026-07-17", "mitarbeiter_id": str(emp.user_id)})
        assert r_v.status_code == 200 and r_v.json()["arbeitstage_netto"] == 4.0 and r_v.json()["geschaetzte_stunden"] == 38.0 and r_v.json()["wochen_arbeitstage"] == [0, 1, 2, 3]

    with _client([antraege.router], emp, _QueueDb(), admin_override=False) as c_emp:
        assert c_emp.get("/api/v1/antraege/vorschau-tage", params={"von_datum": "2026-07-13", "bis_datum": "2026-07-17", "mitarbeiter_id": str(admin.user_id)}).status_code == 403

    urlaub_antrag.status, urlaub_antrag.gegenvorschlag_typ = "gegenvorschlag", "urlaub"
    # Create a mock vacation account with sufficient quota
    mock_konto = SimpleNamespace(jahr=2026)
    with (
        patch("app.routers.antraege_gegenvorschlag.AntragRepo.get", new=AsyncMock(return_value=urlaub_antrag)),
        patch("app.routers.antraege_gegenvorschlag.urlaubskonto_service.konto_kontext", new=AsyncMock(return_value=kontext)),
        patch("app.routers.antraege_gegenvorschlag.urlaubskonto_service.konto_holen", new=AsyncMock(return_value=mock_konto)),
        patch("app.routers.antraege_gegenvorschlag.urlaubskonto_service.konto_stand", new=AsyncMock(return_value={"verbleibend_tage": 10.0})),
        patch("app.routers.antraege_gegenvorschlag.assert_antrag_im_beschaeftigungsfenster", new=AsyncMock(return_value=None)),
        # First execute answers the own-overlap lookup (#217): nothing booked on the proposed days.
        _client([antraege_gegenvorschlag.router], emp, _QueueDb([_FakeResult([]), _FakeResult([(mz, zm)])])) as c_emp,
    ):
        r_acc = c_emp.post(f"/api/v1/antraege/{urlaub_antrag.id}/gegenvorschlag-annehmen", json={"notiz": "Ok"})
        assert r_acc.status_code == 200 and r_acc.json()["status"] == "genehmigt" and r_acc.json()["dauer_stunden"] == 38.0

    urlaub_antrag.status, urlaub_antrag.von_datum = "gegenvorschlag", date(2026, 7, 6)
    with patch("app.routers.antraege_gegenvorschlag.AntragRepo.get", new=AsyncMock(return_value=urlaub_antrag)), _client([antraege_gegenvorschlag.router], emp, _QueueDb()) as c_emp:
        r_rej = c_emp.post(f"/api/v1/antraege/{urlaub_antrag.id}/gegenvorschlag-ablehnen", json={"grund": "Geht nicht"})
        assert r_rej.status_code == 200 and r_rej.json()["status"] == "abgelehnt" and r_rej.json()["von_datum"] == "2026-07-06"


def test_clockin_event_timezone_validation_and_response():
    emp = _user("mitarbeiter")
    now = datetime(2026, 6, 10, 12, 0, tzinfo=timezone.utc)
    fake_entry = SimpleNamespace(
        id=uuid4(), typ="kommen", timestamp=now, timestamp_gerundet=now, notiz=None, auftrag_id=None, kolonne_id=None,
        occurred_at_utc=now, server_received_at_utc=now, event_timezone="America/New_York", client_clock_drift_sec=0,
    )
    with (
        patch("app.services.clockin_service.lade_mandanten_rundung", new=AsyncMock(return_value="keine")),
        patch("app.services.clockin_service.ArbZGService.validate_clock_in", new=AsyncMock(return_value=[])),
        patch("app.services.clockin_service.ZeiteintragRepo.create", new=AsyncMock(return_value=fake_entry)),
        patch("app.services.clockin_service.AuditRepo.log", new=AsyncMock()),
        _client([zeiterfassung_secure.router], emp, _QueueDb()) as client,
    ):
        r_ok = client.post("/api/v1/zeiterfassung/clockin", json={"typ": "kommen", "event_timezone": "America/New_York"})
        assert r_ok.status_code == 200 and r_ok.json()["event_timezone"] == "America/New_York"
        for bad_tz in ("Mars/Olympus", "Invalid/Zone", ""):
            assert client.post("/api/v1/zeiterfassung/clockin", json={"typ": "kommen", "event_timezone": bad_tz}).status_code == 422


def test_uebernachtung_produktiv_flags_and_idor_rbac_fixes():
    kol_a, kol_b = uuid4(), uuid4()
    ma_a = _user("mitarbeiter", abteilung="Montage", kolonne_id=kol_a)
    ma_b = _user("mitarbeiter", abteilung="Elektro", kolonne_id=kol_b)
    kf_a = _user("kolonnenführer", abteilung="Montage", kolonne_id=kol_a)
    zb_b = Zeitbuchung(
        id=uuid4(), tenant_id=TENANT, user_id=ma_b.user_id, auftrag_id=uuid4(), kolonne_id=kol_b,
        start_zeit=datetime(2026, 6, 10, 7, 0, tzinfo=timezone.utc), ist_produktiv=True, is_storniert=False,
        created_at=datetime(2026, 6, 10, 7, 0, tzinfo=timezone.utc), updated_at=datetime(2026, 6, 10, 7, 0, tzinfo=timezone.utc),
    )

    with patch("app.routers.aussendienst.sicherstelle_aktiv", new=AsyncMock()):
        with _client([aussendienst.router], ma_a, _QueueDb([_FakeResult([zb_b])]), admin_override=False) as c_ma:
            assert c_ma.get(f"/api/v1/aussendienst/buchungen/{zb_b.id}").status_code == 403
        with _client([aussendienst.router], ma_a, _QueueDb([_FakeResult([zb_b])]), admin_override=False) as c_ma:
            assert c_ma.get(f"/api/v1/aussendienst/buchungen/{zb_b.id}/vorschlag").status_code == 403
        db_idor_kf = _QueueDb([_FakeResult([kol_a]), _FakeResult([zb_b]), _FakeResult([ma_b.mitarbeiter]), _FakeResult([kol_b])])
        with _client([aussendienst.router], kf_a, db_idor_kf, admin_override=False) as c_kf:
            assert c_kf.put(f"/api/v1/aussendienst/buchungen/{zb_b.id}", json={"uebernachtung": True, "uebernachtung_pauschale_eur": "25.00"}).status_code == 403
        with _client([aussendienst.router], ma_b, _QueueDb([_FakeResult([zb_b]), _FakeResult([zb_b]), _FakeResult([])]), admin_override=False) as c_own:
            r_put = c_own.put(f"/api/v1/aussendienst/buchungen/{zb_b.id}", json={"uebernachtung": True, "uebernachtung_pauschale_eur": "34.50", "uebernachtung_ort": "<b>Hotel</b> Nord"})
            assert r_put.status_code == 200 and r_put.json()["uebernachtung"] is True and r_put.json()["uebernachtung_pauschale_eur"] == "34.50" and r_put.json()["uebernachtung_ort"] == "Hotel Nord"

    rb_b = Regiebericht(
        id=uuid4(), tenant_id=TENANT, auftrag_id=uuid4(), erstellt_von_user_id=ma_b.user_id,
        bericht_nummer="RG-2026-010", titel="Test", status="offen", ist_produktiv=False, uebernachtung=True, kilometer=Decimal("42.5"),
    )
    with patch("app.routers.regieberichte._gate", new=AsyncMock()):
        for method, path, kw in (
            ("GET", f"/api/v1/aussendienst/regieberichte/{rb_b.id}", {}),
            ("PUT", f"/api/v1/aussendienst/regieberichte/{rb_b.id}", {"json": {"titel": "Hack"}}),
            ("POST", f"/api/v1/aussendienst/regieberichte/{rb_b.id}/signatur", {"json": {"unterschrift_png": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "unterzeichner_name": "Max Kunde"}}),
            ("GET", f"/api/v1/aussendienst/regieberichte/{rb_b.id}/pdf", {}),
        ):
            with _client([regieberichte.router], ma_a, _QueueDb([_FakeResult([rb_b]), _FakeResult([kol_b])]), admin_override=False) as c_rb:
                assert c_rb.request(method, path, **kw).status_code == 403, f"{method} {path}"
        auftrag_b = SimpleNamespace(id=rb_b.auftrag_id, tenant_id=TENANT, name="Auftrag", kolonne_id=kol_b)
        with _client([regieberichte.router], ma_b, _QueueDb([_FakeResult([auftrag_b]), _FakeResult([kol_b]), _FakeResult([]), _FakeResult([auftrag_b]), _FakeResult([], scalar_val=0)]), admin_override=False) as c_rb:
            r_rb = c_rb.post("/api/v1/aussendienst/regieberichte", json={"auftrag_id": str(rb_b.auftrag_id), "titel": "Wartezeit", "ist_produktiv": False, "uebernachtung": True, "kilometer": "18.5"})
            assert r_rb.status_code == 201 and r_rb.json()["ist_produktiv"] is False and r_rb.json()["uebernachtung"] is True and Decimal(str(r_rb.json()["kilometer"])) == Decimal("18.5")

    with patch("app.routers.zeitbuchungen.BuchungService.start_buchung", new=AsyncMock(return_value=[zb_b])), _client([zeitbuchungen.router], ma_b, _QueueDb([_FakeResult([(zb_b.auftrag_id, "Baustelle")])]), admin_override=False) as c_zb:
        r_zb = c_zb.post("/api/v1/zeitbuchungen", json={"ist_produktiv": False, "unproduktiv_grund": "<b>Stau</b> A1"})
        assert r_zb.status_code == 201 and r_zb.json()[0]["ist_produktiv"] is False and r_zb.json()[0]["unproduktiv_grund"] == "Stau A1"

    db_zb_kf = _QueueDb([_FakeResult([kol_a]), _FakeResult([kol_a]), _FakeResult([ma_b.mitarbeiter]), _FakeResult([kol_b])])
    with _client([zeitbuchungen.router], kf_a, db_zb_kf, admin_override=False) as c_kf:
        assert c_kf.get(f"/api/v1/zeitbuchungen?mitarbeiter_id={ma_b.user_id}").status_code == 403
    db_zb_auftrag = _QueueDb([_FakeResult([kol_a]), _FakeResult([zb_b]), _FakeResult([ma_b.mitarbeiter])])
    with _client([zeitbuchungen.router], kf_a, db_zb_auftrag, admin_override=False) as c_kf:
        r_auf = c_kf.get(f"/api/v1/zeitbuchungen?auftrag_id={zb_b.auftrag_id}")
        assert r_auf.status_code == 200 and r_auf.json() == []


def test_wave3c_tarif_slices_workplan_auftrag_and_integrations():
    admin = _user("admin")
    disp_a = _user("disponent", abteilung="Montage", kolonne_id=uuid4())
    proj_a = _user("projektleiter", abteilung="Montage", kolonne_id=uuid4())
    lohn_op = _user("sachbearbeiter_lohn", abteilung="Montage")
    lohn_hr = _user("sachbearbeiter_lohn", abteilung=None)
    ma_a = _user("mitarbeiter", abteilung="Montage", kolonne_id=disp_a.mitarbeiter.kolonne_id)
    ma_b = _user("mitarbeiter", abteilung="Elektro", kolonne_id=uuid4())

    for denied_user in (disp_a, proj_a, lohn_op):
        with _client([tarif_slices.router], denied_user, _QueueDb(), admin_override=False) as c_den:
            assert c_den.get("/api/v1/tarif-slices").status_code == 403
            assert c_den.get("/api/v1/audit-history").status_code == 403
    with _client([tarif_slices.router], lohn_hr, _QueueDb([_FakeResult([])]), admin_override=False) as c_hr:
        assert c_hr.get("/api/v1/tarif-slices").status_code == 200
    with _client([tarif_slices.router], lohn_hr, _QueueDb([_FakeResult([])]), admin_override=False) as c_hr:
        assert c_hr.get("/api/v1/audit-history").status_code == 200

    existing_slice = TarifRateSliceModel(
        id=uuid4(), tenant_id=TENANT, entity_type="tarif_rate", entity_id=uuid4(), code="GESELLE", label="Geselle",
        hourly_rate_eur=Decimal("24.00"), valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31), reason="Basis",
        is_active=True, created_at_utc=datetime.now(timezone.utc),
    )
    with _client([tarif_slices.router], admin, _QueueDb([_FakeResult([existing_slice])])) as c_tarif:
        assert c_tarif.post("/api/v1/tarif-slices", json={
            "entity_type": "tarif_rate", "entity_id": str(existing_slice.entity_id), "code": "GESELLE",
            "label": "Geselle", "hourly_rate_eur": "26.00", "valid_from": "2026-06-01", "reason": "Ueberlappung",
        }).status_code == 409

    # PUT /arbeitsplaene/mitarbeiter/{ma_a}: foreign slot.id belonging to ma_b -> 403
    res_a = Ressource(id=uuid4(), tenant_id=TENANT, typ="mitarbeiter", mitarbeiter_id=ma_a.user_id)
    res_b = Ressource(id=uuid4(), tenant_id=TENANT, typ="mitarbeiter", mitarbeiter_id=ma_b.user_id)
    foreign_slot = PlanEintrag(
        id=uuid4(), tenant_id=TENANT, titel="Fremd", start=datetime(2026, 8, 11, 7, 0, tzinfo=timezone.utc),
        ende=datetime(2026, 8, 11, 15, 0, tzinfo=timezone.utc), status="freigegeben", ressourcen=[res_b],
    )
    db_wp_slot_403 = _QueueDb([
        _FakeResult([ma_a.mitarbeiter]), _FakeResult([ma_a.mitarbeiter.kolonne_id]), _FakeResult([]),
        _FakeResult([res_a]), _FakeResult([]), _FakeResult([]), _FakeResult([foreign_slot]),
    ])
    with _client([arbeitsplaene.router], disp_a, db_wp_slot_403) as c_disp:
        assert c_disp.put(f"/api/v1/arbeitsplaene/mitarbeiter/{ma_a.user_id}", json={
            "eintraege": [{"id": str(foreign_slot.id), "titel": "Overwrite", "start": "2026-08-11T07:00:00+02:00", "ende": "2026-08-11T15:00:00+02:00", "status": "freigegeben"}],
            "grund": "Check",
        }).status_code == 403

    auftrag_id = uuid4()
    slot_body = {"mitarbeiter_ids": [str(ma_b.user_id)], "titel": "Rohbau", "start": "2026-08-10T07:00:00+02:00", "ende": "2026-08-10T15:00:00+02:00", "status": "freigegeben", "grund": "Einsatzplanung"}
    db_wp_403 = _QueueDb([_FakeResult([auftrag_id]), _FakeResult([]), _FakeResult([ma_b.mitarbeiter]), _FakeResult([ma_b.mitarbeiter.kolonne_id])])
    with _client([arbeitsplaene.router], disp_a, db_wp_403) as c_disp:
        assert c_disp.put(f"/api/v1/arbeitsplaene/auftraege/{auftrag_id}", json=slot_body).status_code == 403

    slot_body["mitarbeiter_ids"] = [str(ma_a.user_id)]
    db_wp_ok = _QueueDb([_FakeResult([auftrag_id]), _FakeResult([]), _FakeResult([ma_a.mitarbeiter]), _FakeResult([ma_a.mitarbeiter.kolonne_id]), _FakeResult([res_a]), _FakeResult([]), _FakeResult([])])
    with _client([arbeitsplaene.router], disp_a, db_wp_ok) as c_disp:
        r_wp = c_disp.put(f"/api/v1/arbeitsplaene/auftraege/{auftrag_id}", json=slot_body)
        assert r_wp.status_code == 200 and r_wp.json()["auftrag_id"] == str(auftrag_id)
        assert any(isinstance(o, AuditChangeHistory) for o in db_wp_ok.added) and any(isinstance(o, AuditLog) for o in db_wp_ok.added)

    with _client([integrations.router], admin, _QueueDb()) as c_int:
        assert c_int.post("/api/v1/integrations/orders/sync", json={"extern_quelle": "erp", "auftraege": [{"extern_id": "A1", "name": "Bau 1"}, {"extern_id": "A1", "name": "Bau 2"}]}).status_code == 422
        assert c_int.post("/api/v1/integrations/orders/sync", json={"extern_quelle": "erp", "auftraege": [{"extern_id": "A2", "name": "Bau", "start_datum": "2026-08-10", "ende_datum": "2026-08-01"}]}).status_code == 422
