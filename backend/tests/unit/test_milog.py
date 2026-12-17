"""
Unit-Tests: MiLoG (BP-014/015) — §2-Unterschreitung + §17-Aufzeichnung.

Deckt ab: Unterschreitung erkannt, Tenant-Mindestlohn mit Fallback auf den
globalen Default, Stundenlohn nicht gepflegt, Aufzeichnungs-Lücken (§17
Abs. 1, 7-Tage-Frist), Export-Felder im FKS/Zoll-Export, Tenant-Isolation
(Service + Router) und Admin-Pflicht für fremde user_id.

Service-Pfade laufen mit einer FIFO-FakeSession (eine Result je Query in
Aufrufreihenfolge), Router-Pfade über TestClient mit echtem JWT und
Dependency-Overrides (Muster wie test_storno.py — kein Postgres nötig).
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
import jwt

from app.main import app
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.config import settings
from app.db.database import get_db
from app.services.export_generators import ExportGenerators
from app.services.milog_service import (
    AUFZEICHNUNGS_FRIST_TAGE,
    MiLoGService,
    milog_warnung,
)

BERLIN = ZoneInfo("Europe/Berlin")
TENANT = uuid4()
USER = uuid4()
OTHER_TENANT = uuid4()

VON = date(2026, 11, 1)
BIS = date(2026, 11, 30)


# =============================================================================
# FAKE DB-GERUEST (FIFO: eine Result je Query in Aufrufreihenfolge)
# =============================================================================


def make_result(rows):
    """Mocked execute()-Result wie von SQLAlchemy (scalars/all/scalar)."""
    return SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: rows, first=lambda: rows[0] if rows else None),
        scalar_one_or_none=lambda: rows[0] if rows else None,
        all=lambda: rows,
    )


class FakeSession:
    """AsyncSession-Ersatz: vordefinierte Results, captured Statements."""

    def __init__(self, results=None):
        self.results = list(results or [])
        self.captured = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add_result(self, rows):
        self.results.append(make_result(rows))

    async def execute(self, stmt):
        self.captured.append(stmt)
        if self.results:
            return self.results.pop(0)
        return make_result([])


def make_mitarbeiter(**overrides):
    base = dict(
        id=USER,
        tenant_id=TENANT,
        name="Max Mustermann",
        stundenlohn_eur=Decimal("12.00"),
        is_active=True,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def stempel(tag: date, stunde: int = 8):
    """kommen-Zeitstempel lokal Europe/Berlin als aware UTC-datetime."""
    return datetime(tag.year, tag.month, tag.day, stunde, tzinfo=BERLIN).astimezone(
        timezone.utc
    )


def heutiges_datum(offset_tage: int) -> date:
    """Lokales Datum (Europe/Berlin) relativ zu heute für §17-Frist-Tests."""
    return datetime.now(BERLIN).date() - timedelta(days=offset_tage)


def service_results(mitarbeiter_rows, mindestlohn_rows, stempel_rows, arbeitstag_rows):
    """Results in der Query-Reihenfolge von berechne_milog_status."""
    return [
        make_result(mitarbeiter_rows),
        make_result(mindestlohn_rows),
        make_result(stempel_rows),
        make_result(arbeitstag_rows),
    ]


# =============================================================================
# SERVICE: §2 MiLoG — UNTERSCHREITUNG (BP-015)
# =============================================================================


async def test_unterschreitung_erkannt():
    """Tenant-Mindestlohn 15,00 > Stundenlohn 12,00 => Verstoß + Hinweis."""
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("12.00"))],
        [Decimal("15.00")],
        [(stempel(date(2026, 11, 20)),)],
        [(date(2026, 11, 20),)],
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=VON, bis=BIS
    )
    assert status is not None
    assert status.unterschritten is True
    assert status.stundenlohn == Decimal("12.00")
    assert status.mindestlohn == Decimal("15.00")
    assert status.aufzeichnung_vollstaendig is True
    assert any("Mindestlohn-Unterschreitung" in h for h in status.hinweise)
    assert any("12.00" in h and "15.00" in h for h in status.hinweise)


async def test_tenant_mindestlohn_gilt_ueber_default():
    """Mandant-Schwelle 15,00 schlägt den globalen Default (13,90)."""
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("14.50"))],
        [Decimal("15.00")],
        [],
        [],
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=VON, bis=BIS
    )
    assert status.mindestlohn == Decimal("15.00")
    assert status.unterschritten is True


async def test_kein_tenant_mindestlohn_fällt_auf_globalen_default():
    """tenant_settings.mindestlohn_eur NULL => DEFAULT_MINDESTLOHN_EUR."""
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("14.00"))],
        [],  # scalar_one_or_none -> None
        [],
        [],
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=VON, bis=BIS
    )
    assert status.mindestlohn == settings.DEFAULT_MINDESTLOHN_EUR
    assert status.unterschritten is False


async def test_kein_stundenlohn_kein_verstoss_aber_hinweis():
    """Ohne gepflegten Stundenlohn ist die Prüfung nicht möglich (BP-014)."""
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=None)],
        [Decimal("13.90")],
        [],
        [],
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=VON, bis=BIS
    )
    assert status.unterschritten is False
    assert status.stundenlohn is None
    assert any("Kein Stundenlohn" in h for h in status.hinweise)


# =============================================================================
# SERVICE: §17 ABS. 1 MiLoG — AUFZEICHNUNGS-VOLLSTÄNDIGKEIT
# =============================================================================


async def test_aufzeichnungsluecke_erzeugt_hinweis():
    """Stempel-Tag ohne arbeitstag-Aggregat => 'Aufzeichnung nachholen'."""
    frisch = heutiges_datum(2)  # innerhalb der 7-Tage-Frist
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("14.00"))],
        [Decimal("13.90")],
        [(stempel(frisch),)],
        [],  # kein arbeitstag für den Tag
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=frisch, bis=frisch
    )
    assert status.aufzeichnung_vollstaendig is False
    hinweis = next(h for h in status.hinweise if "Aufzeichnung nachholen" in h)
    assert "1 Tag" in hinweis
    assert frisch.isoformat() in hinweis
    # frisch liegt binnen 7 Tagen => kein §17-Überfälligkeits-Hinweis
    assert not any("§17" in h for h in status.hinweise)


async def test_aufzeichnung_ueber_7_tage_überfaellig():
    """§17 Abs. 1: älter als 7 Tage ohne Aufzeichnung => Überfälligkeit."""
    alt = heutiges_datum(AUFZEICHNUNGS_FRIST_TAGE + 3)
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("14.00"))],
        [Decimal("13.90")],
        [(stempel(alt),)],
        [],
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=alt, bis=alt
    )
    assert status.aufzeichnung_vollstaendig is False
    assert any("§17" in h and "ueberfaellig" in h for h in status.hinweise)


async def test_stornierte_stempel_zaehlen_nicht_als_luecke():
    """WHERE-Check: Storno-Filter bleibt in der Stempel-Query (GoBD)."""
    from sqlalchemy.dialects import postgresql

    frisch = heutiges_datum(1)
    session = FakeSession(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("14.00"))],
        [Decimal("13.90")],
        [],
        [],
    ))
    await MiLoGService(session).berechne_milog_status(
        tenant_id=TENANT, user_id=USER, von=frisch, bis=frisch
    )
    stempel_stmt = session.captured[2]
    sql = str(stempel_stmt.compile(dialect=postgresql.dialect()))
    assert "is_storniert" in sql
    assert "tenant_id" in sql
    assert "user_id" in sql


# =============================================================================
# SERVICE: TENANT-ISOLATION
# =============================================================================


async def test_fremder_mitarbeiter_unsichtbar():
    """Mitarbeiter eines anderen Mandanten => None (nie ein fremdes Urteil)."""
    session = FakeSession(service_results(
        [],  # tenant-scoped Query findet die Row nicht
        [Decimal("13.90")],
        [],
        [],
    ))
    status = await MiLoGService(session).berechne_milog_status(
        tenant_id=OTHER_TENANT, user_id=USER, von=VON, bis=BIS
    )
    assert status is None


def test_milog_warnung_reine_funktion():
    assert milog_warnung(Decimal("12.00"), Decimal("13.90")).startswith(
        "Mindestlohn-Unterschreitung"
    )
    assert milog_warnung(Decimal("13.90"), Decimal("13.90")) is None
    assert "Kein Stundenlohn" in milog_warnung(None, Decimal("13.90"))


# =============================================================================
# EXPORT: FKS/ZOLL-FELDER (BP-014)
# =============================================================================


async def test_fks_zoll_export_milog_felder():
    """generate_fks_zoll_data ergänzt stundenlohn/mindestlohn/Warnung je Zeile."""
    session = FakeSession([make_result([Decimal("15.00")])])  # lade_mindestlohn
    gen = ExportGenerators(session)

    zeile = {"mitarbeiter_id": str(USER), "datum": "2026-11-20"}
    mitarbeiter = SimpleNamespace(
        stundenlohn_eur=Decimal("12.50"), ausweis_nummer="ID-123"
    )
    eintrag = SimpleNamespace(mindestlohn_geprueft=True, notiz=None)
    gen._tag_zeilen = AsyncMock(return_value=[(zeile, mitarbeiter, eintrag)])

    data = await gen.generate_fks_zoll_data(
        TENANT,
        datetime(2026, 11, 1, tzinfo=timezone.utc),
        datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc),
    )
    assert len(data) == 1
    row = data[0]
    assert row["stundenlohn_eur"] == "12.50"
    assert row["mindestlohn_eur"] == "15.00"
    assert row["mindestlohn_geprueft"] is True
    assert row["milog_warnung"] == (
        "Mindestlohn-Unterschreitung: 12.50 EUR/h < 15.00 EUR/h"
    )
    assert row["ausweisnummer"] == "ID-123"


async def test_fks_zoll_export_ohne_stundenlohn_ohne_verstoss():
    session = FakeSession([make_result([Decimal("13.90")])])
    gen = ExportGenerators(session)
    mitarbeiter = SimpleNamespace(stundenlohn_eur=None, ausweis_nummer=None)
    gen._tag_zeilen = AsyncMock(return_value=[({"datum": "2026-11-20"}, mitarbeiter, None)])

    data = await gen.generate_fks_zoll_data(
        TENANT,
        datetime(2026, 11, 1, tzinfo=timezone.utc),
        datetime(2026, 11, 30, tzinfo=timezone.utc),
    )
    assert data[0]["stundenlohn_eur"] is None
    assert data[0]["milog_warnung"] == "Kein Stundenlohn hinterlegt - MiLoG-Prüfung nicht möglich"


# =============================================================================
# ROUTER: GET /milog/status
# =============================================================================


def _auth_setup(rolle: str = "mitarbeiter"):
    """Echtes JWT (Middleware decode-only) + Auth-Dependencies ohne DB."""
    payload = TokenPayload({
        "sub": str(USER),
        "tenant_id": str(TENANT),
        "email": "test@example.com",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
    })
    payload.user_id = USER
    payload.tenant_id = TENANT
    if rolle:
        payload.mitarbeiter = SimpleNamespace(
            id=USER, tenant_id=TENANT, rolle=rolle, is_active=True
        )

    token = jwt.encode(
        {
            "sub": str(USER),
            "tenant_id": str(TENANT),
            "email": "test@example.com",
            "aud": "authenticated",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    headers = {"Authorization": f"Bearer {token}"}

    app.dependency_overrides[get_current_user] = lambda: payload
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    return headers


@pytest.fixture
def auth_override():
    """Mitarbeiter-Rolle (kein Admin): fremde user_id -> 403."""
    yield _auth_setup(rolle="mitarbeiter")
    app.dependency_overrides.clear()


@pytest.fixture
def admin_auth_override():
    """Admin-Rolle: darf fremde user_id abfragen (Tenant bleibt scoped)."""
    yield _auth_setup(rolle="admin")
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


def override_db(results):
    """get_db-Override muss ein async Generator sein (wie das Original)."""
    session = FakeSession(results)

    async def _fake_db():
        yield session

    app.dependency_overrides[get_db] = _fake_db
    return session


def test_status_endpoint_eigene_daten(auth_override, client):
    """Ohne user_id: eigene Daten; JSON-Spiegel des Service-DTOs."""
    session = override_db(service_results(
        [make_mitarbeiter(stundenlohn_eur=Decimal("12.00"))],
        [Decimal("13.90")],
        [(stempel(date(2026, 11, 20)),)],
        [(date(2026, 11, 20),)],
    ))
    response = client.get(
        "/api/v1/milog/status",
        headers=auth_override,
        params={"von": "2026-11-01", "bis": "2026-11-30"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == str(USER)
    assert body["stundenlohn"] == "12.00"
    assert body["mindestlohn"] == "13.90"
    assert body["unterschritten"] is True
    assert body["aufzeichnung_vollstaendig"] is True
    assert any("Mindestlohn-Unterschreitung" in h for h in body["hinweise"])
    session.rollback.assert_not_awaited()


def test_status_endpoint_fremder_user_ohne_admin_403(auth_override, client):
    """Nicht-Admin fragt fremde user_id ab => 403 vor jedem DB-Zugriff."""
    session = override_db([])
    response = client.get(
        "/api/v1/milog/status",
        headers=auth_override,
        params={"user_id": str(uuid4()), "von": "2026-11-01", "bis": "2026-11-30"},
    )
    assert response.status_code == 403
    assert session.captured == []


def test_status_endpoint_unbekannter_mitarbeiter_404(admin_auth_override, client):
    """Fremd-Tenant-Mitarbeiter ist unsichtbar => 404 wie unbekannt."""
    override_db(service_results([], [Decimal("13.90")], [], []))
    response = client.get(
        "/api/v1/milog/status",
        headers=admin_auth_override,
        params={"user_id": str(uuid4()), "von": "2026-11-01", "bis": "2026-11-30"},
    )
    assert response.status_code == 404


def test_status_endpoint_admin_fremde_user_ok(admin_auth_override, client):
    """Admin darf fremde user_id desselben Mandanten abfragen."""
    fremd = uuid4()
    override_db(service_results(
        [make_mitarbeiter(id=fremd, stundenlohn_eur=Decimal("14.00"))],
        [Decimal("13.90")],
        [],
        [],
    ))
    response = client.get(
        "/api/v1/milog/status",
        headers=admin_auth_override,
        params={"user_id": str(fremd), "von": "2026-11-01", "bis": "2026-11-30"},
    )
    assert response.status_code == 200
    assert response.json()["user_id"] == str(fremd)


def test_status_endpoint_zeitraum_invalid_422(auth_override, client):
    override_db([])
    response = client.get(
        "/api/v1/milog/status",
        headers=auth_override,
        params={"von": "2026-11-30", "bis": "2026-11-01"},
    )
    assert response.status_code == 422
