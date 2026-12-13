"""Analytics-RBAC, HTTP-Vertrag und GoBD-Audit der Exporte.

Die Endpunkte laufen gegen die echte App, aber mit einer Fake-Session und
einem Fake-Service: keine Postgres-Abhaengigkeit, trotzdem werden
Dependency-Injection, Query-Validierung, die Response-Form und der
Audit-Schreibpfad echt durchlaufen.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.auth import TokenPayload, get_current_tenant_id, get_current_user
from app.core.limiter import limiter
from app.db.database import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.routers import analytics as analytics_router
from app.routers import analytics_export as analytics_export_router
from app.services.analytics_auswertung import (
    MitarbeiterKennzahlen,
    SerienPunkt,
    summen,
)
from app.services.analytics_service import AnalyticsBericht, AnalyticsService


class RecordingSession:
    """Minimal-Session: sammelt add()-Objekte, zaehlt Commits."""

    def __init__(self):
        self.added = []
        self.commits = 0
        self.flushes = 0

    def add(self, obj):
        self.added.append(obj)
        return obj

    async def flush(self):
        self.flushes += 1

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        pass


def kennzahlen(index: int, **overrides) -> MitarbeiterKennzahlen:
    basis = dict(
        user_id=uuid4(),
        name=f"Mitarbeiter {index}",
        personalnummer=f"{index:03d}",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("170.00"),
        saldo_stunden=Decimal("10.00"),
        kumulativ_saldo_stunden=Decimal("10.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("1.50"),
        sonntag_stunden=Decimal("0.00"),
        feiertag_stunden=Decimal("0.00"),
        pausen_verstoesse=0,
        tages_verstoesse=0,
        ruhezeit_verstoesse=0,
        tage=20,
        compliance_status="gruen",
        warnungen=(),
    )
    basis.update(overrides)
    return MitarbeiterKennzahlen(**basis)


def bericht(anzahl: int = 3) -> AnalyticsBericht:
    rows = tuple(kennzahlen(i) for i in range(anzahl))
    return AnalyticsBericht(
        zeitraum_typ="monat",
        zeitraum_label="11/2026",
        von=date(2026, 11, 1),
        bis=date(2026, 11, 30),
        kennzahlen=rows,
        serie=(
            SerienPunkt(
                label="KW 48", von=date(2026, 11, 23), bis=date(2026, 11, 29),
                soll_stunden=Decimal("40.00"), ist_stunden=Decimal("42.00"),
                saldo_stunden=Decimal("2.00"),
            ),
        ),
        summe=summen(rows),
        hinweise=(),
        gesamt_mitarbeiter=anzahl,
    )


class FakeService:
    def __init__(self, daten=None, fehler=None):
        self.daten = daten or bericht()
        self.fehler = fehler
        self.aufrufe = []

    async def bericht(self, **kwargs):
        self.aufrufe.append(kwargs)
        if self.fehler:
            raise self.fehler
        return self.daten

    async def lade_tenant_name(self, tenant_id):
        return "Test GmbH"


def _payload(rolle: str = "admin") -> TokenPayload:
    payload = TokenPayload({
        "sub": str(uuid4()),
        "tenant_id": str(uuid4()),
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
    })
    payload.user_id = uuid4()
    payload.mitarbeiter = SimpleNamespace(
        id=payload.user_id, rolle=rolle, is_active=True
    )
    return payload


@pytest.fixture
def api_factory(auth_headers):
    """Baut TestClient + FakeService + RecordingSession mit Overrides.

    Die Auth-Middleware prueft das JWT unabhaengig von den Dependencies,
    daher bekommt der Client einen echt signierten Test-Token-Header.
    """
    def _bauen(fake: FakeService | None = None, rolle: str = "admin"):
        fake = fake or FakeService()
        session = RecordingSession()
        payload = _payload(rolle)

        app.dependency_overrides[get_current_user] = lambda: payload
        app.dependency_overrides[get_current_tenant_id] = lambda: payload.tenant_id

        async def _db():
            yield session

        app.dependency_overrides[get_db] = _db
        app.dependency_overrides[analytics_router.get_analytics_service] = lambda: fake
        app.dependency_overrides[analytics_export_router.get_analytics_service] = lambda: fake
        limiter.reset()
        client = TestClient(app)
        client.headers.update(auth_headers)
        return client, fake, session, payload

    yield _bauen
    app.dependency_overrides.clear()
    limiter.reset()


# =============================================================================
# Uebersicht
# =============================================================================


def test_uebersicht_paginiert_mitarbeiter_summe_bleibt_gesamt(api_factory):
    client, fake, _, payload = api_factory()

    antwort = client.get(
        "/api/v1/analytics/uebersicht",
        params={"zeitraum": "monat", "stichtag": "2026-11-26", "limit": 2, "offset": 1},
    )

    assert antwort.status_code == 200
    data = antwort.json()
    assert data["zeitraum"] == {
        "typ": "monat", "label": "11/2026",
        "von": "2026-11-01", "bis": "2026-11-30",
    }
    assert data["gesamt_mitarbeiter"] == 3
    assert len(data["kennzahlen"]) == 2
    assert data["kennzahlen"][0]["name"] == "Mitarbeiter 1"
    assert data["summe"]["mitarbeiter"] == 3
    assert data["summe"]["ist_stunden"] == 510.0
    assert data["serie"][0]["label"] == "KW 48"
    assert data["limit"] == 2 and data["offset"] == 1

    aufruf = fake.aufrufe[0]
    assert aufruf["tenant_id"] == payload.tenant_id
    assert aufruf["current_user"] is payload


def test_uebersicht_gibt_fehler_des_services_weiter(api_factory):
    client, _, _, _ = api_factory(FakeService(fehler=PermissionError("kein Zugriff")))
    antwort = client.get("/api/v1/analytics/uebersicht")
    assert antwort.status_code == 403

    client, _, _, _ = api_factory(FakeService(fehler=LookupError("nicht da")))
    antwort = client.get("/api/v1/analytics/uebersicht")
    assert antwort.status_code == 404


def test_uebersicht_validiert_query(api_factory):
    client, _, _, _ = api_factory()

    assert client.get("/api/v1/analytics/uebersicht", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/analytics/uebersicht", params={"offset": -1}).status_code == 422
    assert client.get("/api/v1/analytics/uebersicht", params={"zeitraum": "jahr"}).status_code == 422


# =============================================================================
# Exporte + Audit
# =============================================================================


def _audits(session: RecordingSession):
    return [obj for obj in session.added if isinstance(obj, AuditLog)]


def test_csv_export_liefert_bom_und_auditiert(api_factory):
    client, _, session, _ = api_factory()

    antwort = client.get(
        "/api/v1/analytics/export/csv",
        params={"zeitraum": "monat", "stichtag": "2026-11-26"},
    )

    assert antwort.status_code == 200
    assert antwort.headers["content-type"].startswith("text/csv")
    assert antwort.headers["content-disposition"].startswith("attachment; filename=")
    assert antwort.headers["cache-control"] == "no-store, private"
    assert antwort.content.startswith(b"\xef\xbb\xbf")

    audits = _audits(session)
    assert len(audits) == 1
    assert audits[0].aktion == "analytics_export"
    assert audits[0].neuer_wert["format"] == "csv"
    assert audits[0].neuer_wert["mitarbeiter"] == 3
    assert session.commits >= 1


def test_datev_export_cp1252(api_factory):
    client, _, _, _ = api_factory()

    antwort = client.get(
        "/api/v1/analytics/export/datev",
        params={"zeitraum": "monat", "stichtag": "2026-11-26", "encoding": "cp1252"},
    )

    assert antwort.status_code == 200
    assert "windows-1252" in antwort.headers["content-type"]
    assert not antwort.content.startswith(b"\xef\xbb\xbf")
    kopf = antwort.content.decode("cp1252").split("\r\n")[0]
    assert kopf.startswith("Personalnummer;Lohnart;Bezeichnung;Wert;Einheit;")


def test_pdf_export_ist_ein_pdf(api_factory):
    client, fake, session, _ = api_factory()

    antwort = client.get(
        "/api/v1/analytics/export/pdf",
        params={"zeitraum": "monat", "stichtag": "2026-11-26"},
    )

    assert antwort.status_code == 200
    assert antwort.headers["content-type"] == "application/pdf"
    assert antwort.content.startswith(b"%PDF-")
    assert _audits(session)[0].neuer_wert["format"] == "pdf"


def test_export_ohne_mitarbeiter_ist_nicht_500(api_factory):
    client, _, _, _ = api_factory(FakeService(daten=bericht(anzahl=0)))

    antwort = client.get("/api/v1/analytics/export/csv")

    assert antwort.status_code == 200
    assert "Personalnummer;Mitarbeiter;Zeitraum" in antwort.content.decode("utf-8-sig")


@pytest.mark.parametrize("rolle", ["mitarbeiter", "kolonnenführer"])
@pytest.mark.parametrize("pfad", [
    "/api/v1/analytics/export/csv",
    "/api/v1/analytics/export/datev",
    "/api/v1/analytics/export/pdf",
])
def test_export_fuer_nicht_admins_strikt_403_dsgvo(api_factory, rolle, pfad):
    """DSGVO-Sperre: weder Mitarbeiter noch Kolonnenfuehrer duerfen CSV/DATEV/PDF exportieren."""
    client, _, _, _ = api_factory(rolle=rolle)
    antwort = client.get(pfad)
    assert antwort.status_code == 403


# =============================================================================
# Authentifizierung
# =============================================================================


@pytest.mark.parametrize("pfad", [
    "/api/v1/analytics/uebersicht",
    "/api/v1/analytics/export/csv",
    "/api/v1/analytics/export/datev",
    "/api/v1/analytics/export/pdf",
])
def test_analytics_erfordert_authentifizierung(client, pfad):
    antwort = client.get(pfad)
    assert antwort.status_code in (401, 403)


def test_openapi_markiert_analytics_als_geschuetzt():
    spec = app.openapi()
    for pfad in (
        "/api/v1/analytics/uebersicht",
        "/api/v1/analytics/export/csv",
        "/api/v1/analytics/export/datev",
        "/api/v1/analytics/export/pdf",
    ):
        assert spec["paths"][pfad]["get"]["security"], pfad


# =============================================================================
# Service-Scope (reine Rollenlogik)
# =============================================================================


@pytest.mark.asyncio
async def test_admin_darf_jeden_mitarbeiter_sehen():
    service = AnalyticsService(db=None)
    ziel = SimpleNamespace(id=uuid4(), kolonne_id=uuid4())

    assert await service._darf_mitarbeiter_sehen(
        tenant_id=uuid4(), current_user=_payload("admin"), mitarbeiter=ziel
    )


@pytest.mark.asyncio
async def test_mitarbeiter_sieht_nur_sich_selbst():
    service = AnalyticsService(db=None)
    payload = _payload("mitarbeiter")

    assert await service._darf_mitarbeiter_sehen(
        tenant_id=uuid4(), current_user=payload,
        mitarbeiter=SimpleNamespace(id=payload.user_id, kolonne_id=None),
    )
    assert not await service._darf_mitarbeiter_sehen(
        tenant_id=uuid4(), current_user=payload,
        mitarbeiter=SimpleNamespace(id=uuid4(), kolonne_id=None),
    )


@pytest.mark.asyncio
async def test_kolonnenfuehrer_sieht_nur_eigene_kolonne(monkeypatch):
    eigene = uuid4()
    service = AnalyticsService(db=None)
    payload = _payload("kolonnenführer")
    monkeypatch.setattr(
        AnalyticsService, "_eigene_kolonne_ids", AsyncMock(return_value=[eigene])
    )

    assert await service._darf_mitarbeiter_sehen(
        tenant_id=uuid4(), current_user=payload,
        mitarbeiter=SimpleNamespace(id=uuid4(), kolonne_id=eigene),
    )
    assert not await service._darf_mitarbeiter_sehen(
        tenant_id=uuid4(), current_user=payload,
        mitarbeiter=SimpleNamespace(id=uuid4(), kolonne_id=uuid4()),
    )
