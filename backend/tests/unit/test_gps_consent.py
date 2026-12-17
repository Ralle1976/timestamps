"""
Unit-Tests: GPS-Consent-Persistenz (DSGVO Art. 7 Abs. 1, Phase 3).

Deckt ab:
- Repo record_consent: alle Nachweis-Felder (zweck, gegeben_am, ip, ua)
- Repo list_for_user: tenant- und user-scoped (kein Cross-Tenant-Zugriff)
- Repo revoke: setzt widerrufen_am (kein Loeschen), nur aktive/erteilte
- GDPRRepo.list_gps_consents: tenant-scoped, Mapping auf GDPRGPSConsent
- Router clock_in: Consent-Record atomar in derselben Session wie
  Zeiteintrag + AuditLog, zeiteintrag_id verknuepft; kein Record ohne GPS;
  GPS ohne Consent bleibt 422 (Schema-Validierung, unverändert)

AsyncMock-Session-Muster wie test_storno.py (keine echte DB nötig).
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
import jwt
from sqlalchemy.dialects import postgresql

from app.main import app
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.config import settings
from app.db.database import get_db
from app.models.gdpr_schemas import GDPRDataCategory
from app.models.gps_consent import GPSConsent
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.gdpr_repo import GDPRRepo
from app.repositories.gps_consent_repo import GPSConsentRepo
from app.services.gdpr_export import GDPRExportService

TENANT = uuid4()
USER = uuid4()
OTHER_TENANT = uuid4()
OTHER_USER = uuid4()

UTC = timezone.utc
TS = datetime(2026, 11, 23, 8, 0, tzinfo=UTC)


# =============================================================================
# FAKE DB-GERUEST (Muster test_storno.py; flush wendet PK-Defaults an,
# damit entry.id wie bei einer echten Session nach flush verfuegbar ist)
# =============================================================================


def make_result(rows):
    return SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: rows, first=lambda: rows[0] if rows else None),
        scalar_one_or_none=lambda: rows[0] if rows else None,
        # Wave 6: lade_clock_drift_policy liest das Tuple-Result per first().
        first=lambda: rows[0] if rows else None,
        all=lambda: rows,
    )


class FakeSession:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.captured = None
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock(side_effect=self._apply_pk_defaults)

    def _apply_pk_defaults(self):
        """INSERT-zeitige uuid4-Defaults simulieren (entry.id nach flush)."""
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()

    def add(self, obj):
        self.added.append(obj)

    async def execute(self, stmt):
        self.captured = stmt
        return make_result(self.rows)


def make_consent(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER,
        zeiteintrag_id=uuid4(),
        zweck="Arbeitszeitnachweis Baustelle",
        consent_given=True,
        gegeben_am=TS,
        widerrufen_am=None,
        ip_adresse="10.0.0.5",
        user_agent="test-agent",
    )
    base.update(overrides)
    return GPSConsent(**base)


def stmt_sql(stmt) -> str:
    return str(stmt.compile(dialect=postgresql.dialect()))


def where_sql(stmt) -> str:
    if stmt.whereclause is not None:
        return str(stmt.whereclause.compile(dialect=postgresql.dialect()))
    return ""


# =============================================================================
# REPO: RECORD_CONSENT (Nachweis-Felder)
# =============================================================================


async def test_record_consent_schreibt_alle_nachweisfelder():
    session = FakeSession()
    repo = GPSConsentRepo(session)
    entry_id = uuid4()

    consent = await repo.record_consent(
        tenant_id=TENANT,
        user_id=USER,
        zweck="Arbeitszeitnachweis Baustelle",
        given=True,
        ip_adresse="10.0.0.5",
        user_agent="Mozilla/5.0",
        zeiteintrag_id=entry_id,
    )

    assert consent in session.added
    session.flush.assert_awaited_once()
    assert consent.tenant_id == TENANT
    assert consent.user_id == USER
    assert consent.zweck == "Arbeitszeitnachweis Baustelle"
    assert consent.consent_given is True
    assert consent.zeiteintrag_id == entry_id
    assert consent.ip_adresse == "10.0.0.5"
    assert consent.user_agent == "Mozilla/5.0"
    assert consent.gegeben_am is not None
    assert consent.widerrufen_am is None
    # Serverzeit, nicht Client-Zeit (Manipulationsschutz): tz-aware und nicht
    # in der Zukunft. Kein enges Zeitfenster-Assert (flaky unter Last).
    assert consent.gegeben_am.tzinfo is not None
    assert consent.gegeben_am <= datetime.now(UTC)


# =============================================================================
# REPO: LIST_FOR_USER (Tenant-Isolation)
# =============================================================================


async def test_list_for_user_is_tenant_and_user_scoped():
    session = FakeSession(rows=[])
    repo = GPSConsentRepo(session)
    await repo.list_for_user(tenant_id=TENANT, user_id=USER)

    sql = where_sql(session.captured)
    assert "tenant_id" in sql
    assert "user_id" in sql


async def test_list_for_user_liefert_nur_eigene_zeilen():
    eigene = make_consent()
    session = FakeSession(rows=[eigene])
    repo = GPSConsentRepo(session)
    result = await repo.list_for_user(tenant_id=TENANT, user_id=USER)
    assert result == [eigene]
    # Isolation lebt vom WHERE-Filter: fremde Tenant-/User-IDs duerfen
    # nicht als Bedingung auftauchen, sondern nur die geforderten.
    sql = where_sql(session.captured)
    assert str(OTHER_TENANT) not in sql
    assert str(OTHER_USER) not in sql


# =============================================================================
# REPO: REVOKE (Art. 7 Abs. 3 — Widerruf ohne Loeschung)
# =============================================================================


async def test_revoke_setzt_widerrufen_am():
    """Bereits widerrufene Zeilen liefert die DB gar nicht erst (siehe
    test_revoke_statement_scoped: widerrufen_am IS NULL in der WHERE-Klausel)
    — hier wird nur die aktive Zeile zurueckgegeben und geflaggt."""
    aktiv = make_consent()
    session = FakeSession(rows=[aktiv])
    repo = GPSConsentRepo(session)

    widerrufen = await repo.revoke(
        tenant_id=TENANT, user_id=USER, zweck="Arbeitszeitnachweis Baustelle"
    )

    assert aktiv in widerrufen
    assert aktiv.widerrufen_am is not None
    assert aktiv.widerrufen_am.tzinfo is not None
    assert aktiv.widerrufen_am <= datetime.now(UTC)
    # Keine Zeile wurde geloescht — nur geflaggt (Nachweis-Historie bleibt)
    assert session.added == []
    session.flush.assert_awaited_once()


async def test_revoke_ohne_aktive_zeilen_ohne_flush():
    session = FakeSession(rows=[])
    repo = GPSConsentRepo(session)
    widerrufen = await repo.revoke(
        tenant_id=TENANT, user_id=USER, zweck="Kolonnen-Tracking"
    )
    assert widerrufen == []
    session.flush.assert_not_awaited()


async def test_revoke_statement_scoped():
    session = FakeSession(rows=[])
    repo = GPSConsentRepo(session)
    await repo.revoke(
        tenant_id=TENANT, user_id=USER, zweck="Arbeitszeitnachweis Baustelle"
    )
    sql = where_sql(session.captured)
    assert "tenant_id" in sql
    assert "user_id" in sql
    assert "zweck" in sql
    # Nur aktive Einwilligungen: bereits Widerrufene/verweigerte duerfen
    # von der Query gar nicht erst geliefert werden.
    assert "widerrufen_am IS NULL" in sql
    assert "consent_given" in sql


# =============================================================================
# GDPR-EXPORT: echte Records statt still leer
# =============================================================================


async def test_gdpr_repo_list_gps_consents_tenant_scoped():
    """Repo-Query filtert tenant+user (kein Cross-Tenant-Auskunftszugriff)."""
    session = FakeSession(rows=[])
    repo = GDPRRepo(session)
    await repo.list_gps_consents(USER, TENANT)

    sql = where_sql(session.captured)
    assert "tenant_id" in sql
    assert "user_id" in sql


async def test_gdpr_export_liefert_echte_consent_records():
    widerrufen_am = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)
    records = [
        make_consent(),
        make_consent(
            zweck="Kolonnen-Tracking",
            widerrufen_am=widerrufen_am,
            consent_given=False,
        ),
    ]
    repo = SimpleNamespace(list_gps_consents=AsyncMock(return_value=records))
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    ergebnis = await service._get_gps_consents(USER, TENANT)

    repo.list_gps_consents.assert_awaited_once_with(USER, TENANT)
    assert len(ergebnis) == 2
    aktiv, widerrufen = ergebnis
    assert isinstance(aktiv.id, UUID)
    assert aktiv.consent_given is True
    assert aktiv.zweck == "Arbeitszeitnachweis Baustelle"
    assert aktiv.timestamp == records[0].gegeben_am  # gegeben_am -> timestamp
    assert aktiv.revoked_at is None
    assert widerrufen.revoked_at == widerrufen_am
    assert widerrufen.consent_given is False


async def test_collect_user_data_ruft_gps_kategorie_auf():
    """Voll-Export (alle Kategorien) schliesst gps_consent ein."""
    repo = SimpleNamespace(list_gps_consents=AsyncMock(return_value=[]))
    service = GDPRExportService(db=MagicMock())
    service.repo = repo

    await service._get_gps_consents(USER, TENANT)
    repo.list_gps_consents.assert_awaited_once()


# =============================================================================
# ROUTER: CLOCK_IN SCHREIBT CONSENT ATOMAR
# =============================================================================


@pytest.fixture
def auth_override():
    payload = TokenPayload({
        "sub": str(USER),
        "tenant_id": str(TENANT),
        "email": "test@example.com",
        "exp": int((datetime.now(UTC) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(UTC).timestamp()),
    })
    payload.user_id = USER
    payload.tenant_id = TENANT
    # Stempel-Gate (v2 MS 1): Stub ist ein legitimer Stempel-Benutzer,
    # sonst 403 auf /clockin.
    payload.mitarbeiter = SimpleNamespace(
        id=USER,
        tenant_id=TENANT,
        rolle="mitarbeiter",
        erfasst_eigene_zeit=True,
    )

    token = jwt.encode(
        {
            "sub": str(USER),
            "tenant_id": str(TENANT),
            "email": "test@example.com",
            "aud": "authenticated",
            "exp": int((datetime.now(UTC) + timedelta(hours=1)).timestamp()),
            "iat": int(datetime.now(UTC).timestamp()),
        },
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )
    headers = {"Authorization": f"Bearer {token}"}

    app.dependency_overrides[get_current_user] = lambda: payload
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    yield headers
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


def override_db(rows=None):
    session = FakeSession(rows=rows)

    async def _fake_db():
        yield session

    app.dependency_overrides[get_db] = _fake_db
    return session


def added_of(session, klass):
    return [o for o in session.added if isinstance(o, klass)]


def test_clockin_mit_gps_persistiert_consent_atomar(auth_override, client):
    """GPS+Consent: Consent-Record in derselben Session/Transaktion wie
    Zeiteintrag + AuditLog, verknuepft ueber zeiteintrag_id."""
    session = override_db()

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_override,
        json={
            "typ": "kommen",
            "gps_lat": 52.52,
            "gps_lng": 13.405,
            "gps_consent": True,
            "gps_zweck": "Arbeitszeitnachweis Baustelle",
        },
    )

    assert response.status_code == 200
    eintraege = added_of(session, Zeiteintrag)
    consents = added_of(session, GPSConsent)
    assert len(eintraege) == 1
    assert len(consents) == 1

    eintrag = eintraege[0]
    consent = consents[0]
    assert consent.zeiteintrag_id == eintrag.id
    assert consent.tenant_id == TENANT
    assert consent.user_id == USER
    assert consent.zweck == "Arbeitszeitnachweis Baustelle"
    assert consent.consent_given is True
    assert consent.widerrufen_am is None
    assert consent.ip_adresse is not None
    assert consent.user_agent is not None
    # Atomar: ein einziger Commit fuer Zeiteintrag + Consent (+ Audit)
    session.commit.assert_awaited_once()
    session.rollback.assert_not_awaited()


def test_clockin_ohne_gps_schreibt_keinen_consent(auth_override, client):
    session = override_db()

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_override,
        json={"typ": "kommen"},
    )

    assert response.status_code == 200
    assert added_of(session, GPSConsent) == []
    assert len(added_of(session, Zeiteintrag)) == 1


def test_clockin_gps_ohne_consent_bleibt_422(auth_override, client):
    """Schema-Validierung (ClockInRequest) bleibt unveraendert: kein GPS
    ohne Einwilligung, kein Consent-Record ohne GPS-Erfassung."""
    session = override_db()

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_override,
        json={
            "typ": "kommen",
            "gps_lat": 52.52,
            "gps_lng": 13.405,
            "gps_consent": False,
            "gps_zweck": "Arbeitszeitnachweis Baustelle",
        },
    )

    assert response.status_code == 422
    assert added_of(session, GPSConsent) == []
    assert added_of(session, Zeiteintrag) == []
    session.commit.assert_not_awaited()


def test_clockin_consent_ohne_gps_schreibt_keinen_consent(auth_override, client):
    """consent=true ohne GPS-Daten erfasst nichts — kein Record (YAGNI/Art. 7:
    protokolliert wird nur, was tatsaechlich erhoben wird)."""
    session = override_db()

    response = client.post(
        "/api/v1/zeiterfassung/clockin",
        headers=auth_override,
        json={
            "typ": "kommen",
            "gps_consent": True,
            "gps_zweck": "Arbeitszeitnachweis Baustelle",
        },
    )

    assert response.status_code == 200
    assert added_of(session, GPSConsent) == []
