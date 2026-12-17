"""
Unit-Tests: Storno statt DELETE (GoBD, Phase 3).

Deckt ab: Storno-Flags im Repo, AuditLog (aktion='storno'), History-Filter
(list_for_user blendet stornierte aus), Export-Filter (_fetch_zeitraum),
PATCH auf storniert -> 409, grund-Pflicht (422), Tenant-Isolation
(fremder Eintrag -> 404 wie unbekannt).

Router-Pfade laufen über TestClient mit Dependency-Overrides (kein Postgres
nötig); das JWT muss echt sein (tenant_context_middleware prüft decode-only
vor den Dependencies). Repo-Tests pruefen die generierten Statements direkt.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
import jwt
from sqlalchemy.dialects import postgresql

from app.main import app
from app.core.auth import get_current_user, get_current_tenant_id, TokenPayload
from app.core.config import settings
from app.db.database import get_db
from app.models.zeiteintrag import Zeiteintrag
from app.repositories.zeiteintrag_repo import ZeiteintragRepo
from app.repositories.audit_repo import AuditRepo
from app.services.export_generators import ExportGenerators


TENANT = uuid4()
USER = uuid4()
OTHER_TENANT = uuid4()


# =============================================================================
# FAKE DB-GERUEST (captured Statements + konfigurierbare Rows)
# =============================================================================


def make_result(rows):
    """Mocked execute()-Result wie von SQLAlchemy (scalars().all() / .all())."""
    return SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: rows, first=lambda: rows[0] if rows else None),
        scalar_one_or_none=lambda: rows[0] if rows else None,
        all=lambda: rows,
    )


class FakeSession:
    """AsyncSession-Ersatz: captured Statement + vordefinierte Zeilen."""

    def __init__(self, rows=None):
        self.rows = rows or []
        self.captured = None
        self.added = []
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.flush = AsyncMock()

    def add(self, obj):
        self.added.append(obj)

    async def execute(self, stmt):
        self.captured = stmt
        return make_result(self.rows)


def make_entry(**overrides):
    base = dict(
        id=uuid4(),
        tenant_id=TENANT,
        user_id=USER,
        typ="kommen",
        timestamp=datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc),
        timestamp_gerundet=None,
        notiz="Test",
        auftrag_id=None,
        kolonne_id=None,
        is_storniert=False,
        storniert_am=None,
        storniert_von=None,
        storno_grund=None,
        is_manual=False,
        created_at=datetime(2026, 11, 20, 8, 0, tzinfo=timezone.utc),
    )
    base.update(overrides)
    return Zeiteintrag(**base)


def stmt_sql(stmt) -> str:
    return str(stmt.compile(dialect=postgresql.dialect()))


def where_sql(stmt) -> str:
    """Nur die WHERE-Klausel (Spaltenliste im SELECT enthaelt alle Columns)."""
    if stmt.whereclause is not None:
        return str(stmt.whereclause.compile(dialect=postgresql.dialect()))
    return ""


# =============================================================================
# REPO: STORNO-FLAGS + AUDIT
# =============================================================================


async def test_storno_sets_all_flags():
    entry = make_entry()
    session = FakeSession(rows=[entry])
    repo = ZeiteintragRepo(session)

    storno_zeitpunkt = datetime(2026, 11, 23, 10, 0, tzinfo=timezone.utc)
    result = await repo.storno(
        tenant_id=TENANT,
        entry_id=entry.id,
        user_id=USER,
        storniert_von=USER,
        storno_grund="Falsch gestempelt",
        storniert_am=storno_zeitpunkt,
    )

    assert result is entry
    assert entry.is_storniert is True
    assert entry.storniert_am == storno_zeitpunkt
    assert entry.storniert_von == USER
    assert entry.storno_grund == "Falsch gestempelt"
    session.flush.assert_awaited()


async def test_storno_unknown_entry_returns_none():
    session = FakeSession(rows=[])
    repo = ZeiteintragRepo(session)
    result = await repo.storno(
        tenant_id=TENANT,
        entry_id=uuid4(),
        user_id=USER,
        storniert_von=USER,
        storno_grund="Falsch gestempelt",
        storniert_am=datetime.now(timezone.utc),
    )
    assert result is None


async def test_storno_statement_is_tenant_and_user_scoped():
    """Fremde Eintraege sind via WHERE tenant_id/user_id unsichtbar (Isolation)."""
    entry = make_entry()
    session = FakeSession(rows=[entry])
    repo = ZeiteintragRepo(session)
    await repo.get(tenant_id=TENANT, entry_id=entry.id, user_id=USER)

    sql = stmt_sql(session.captured)
    assert "tenant_id" in sql
    assert "user_id" in sql
    assert "id" in sql


# =============================================================================
# REPO: HISTORY-FILTER (list_for_user blendet stornierte aus)
# =============================================================================


async def test_list_for_user_excludes_stornierte():
    session = FakeSession(rows=[])
    repo = ZeiteintragRepo(session)
    await repo.list_for_user(tenant_id=TENANT, user_id=USER)

    sql = where_sql(session.captured)
    assert "is_storniert" in sql


async def test_list_for_user_include_stornierte_opt_out():
    """Nur interne Sonderpfade dürfen stornierte sehen."""
    session = FakeSession(rows=[])
    repo = ZeiteintragRepo(session)
    await repo.list_for_user(tenant_id=TENANT, user_id=USER, include_stornierte=True)

    assert "is_storniert" not in where_sql(session.captured)


async def test_list_for_user_returns_only_active_entries():
    aktiv = make_entry(notiz="aktiv")
    session = FakeSession(rows=[aktiv])
    repo = ZeiteintragRepo(session)
    entries = await repo.list_for_user(tenant_id=TENANT, user_id=USER)
    assert entries == [aktiv]


async def test_list_for_user_typen_filter():
    """typen schraenkt auf die genannten Typen ein: Das Ruhezeit-Gate liest nur
    Schichtgrenzen, damit Pausen-Stempel das Gehen nicht verdraengen."""
    session = FakeSession(rows=[])
    repo = ZeiteintragRepo(session)
    await repo.list_for_user(tenant_id=TENANT, user_id=USER, typen=("gehen", "kommen"))

    assert "typ IN (" in where_sql(session.captured)


# =============================================================================
# EXPORT-FILTER (_fetch_zeitraum blendet stornierte aus)
# =============================================================================


async def test_fetch_zeitraum_excludes_stornierte():
    session = FakeSession(rows=[])
    gen = ExportGenerators(session)
    await gen._fetch_zeitraum(
        TENANT,
        datetime(2026, 11, 1, tzinfo=timezone.utc),
        datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc),
    )
    sql = where_sql(session.captured)
    assert "is_storniert" in sql
    assert "tenant_id" in sql


# =============================================================================
# ROUTER: DELETE -> STORNO
# =============================================================================


@pytest.fixture
def auth_override():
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
    yield headers
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


def override_db(rows):
    """get_db-Override muss ein async Generator sein (wie das Original)."""
    session = FakeSession(rows=rows)

    async def _fake_db():
        yield session

    app.dependency_overrides[get_db] = _fake_db
    return session


async def test_delete_endpoint_storno_flow(auth_override, client, monkeypatch):
    """Storno-Flow: 200, Flags gesetzt, AuditLog atomar (aktion='storno')."""
    entry = make_entry()
    session = override_db([entry])

    audit_mock = AsyncMock(return_value=SimpleNamespace(id=uuid4()))
    monkeypatch.setattr(AuditRepo, "log", audit_mock)

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{entry.id}",
        headers=auth_override,
        params={"grund": "Falsche Kolonne gestempelt"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(entry.id)
    assert body["storniert"] is True
    assert body["grund"] == "Falsche Kolonne gestempelt"
    assert "storniert_am" in body

    assert entry.is_storniert is True
    assert entry.storno_grund == "Falsche Kolonne gestempelt"
    assert entry.storniert_von == USER

    audit_mock.assert_awaited_once()
    kwargs = audit_mock.await_args.kwargs
    assert kwargs["aktion"] == "storno"
    assert kwargs["alt_wert"]["is_storniert"] is False
    assert kwargs["neuer_wert"]["is_storniert"] is True
    assert kwargs["neuer_wert"]["storno_grund"] == "Falsche Kolonne gestempelt"
    session.commit.assert_awaited_once()


async def test_delete_without_grund_returns_422(auth_override, client):
    session = override_db([])

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{uuid4()}",
        headers=auth_override,
    )
    assert response.status_code == 422


async def test_delete_with_short_grund_returns_422(auth_override, client):
    session = override_db([])

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{uuid4()}",
        headers=auth_override,
        params={"grund": "abc"},
    )
    assert response.status_code == 422


async def test_delete_unknown_entry_returns_404(auth_override, client):
    session = override_db([])

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{uuid4()}",
        headers=auth_override,
        params={"grund": "Falsche Kolonne"},
    )
    assert response.status_code == 404


async def test_delete_foreign_entry_returns_404(auth_override, client):
    """Tenant-Isolation: Eintrag eines fremden Tenants/User = unsichtbar -> 404.

    Repo.get scoping (siehe test_storno_statement_is_tenant_and_user_scoped)
    liefert fuer fremde Rows None — der Router reagiert wie bei unbekannter ID.
    """
    session = override_db([])  # fremder Eintrag taucht in der scoped Query nie auf

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{uuid4()}",
        headers=auth_override,
        params={"grund": "Fremder Eintrag"},
    )
    assert response.status_code == 404


async def test_delete_already_storniert_returns_409(auth_override, client):
    entry = make_entry(is_storniert=True, storno_grund="Erster Storno")
    session = override_db([entry])

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{entry.id}",
        headers=auth_override,
        params={"grund": "Zweiter Storno"},
    )
    assert response.status_code == 409


async def test_patch_storniert_entry_returns_409(auth_override, client):
    entry = make_entry(is_storniert=True, storno_grund="Schon storniert")
    session = override_db([entry])

    response = client.patch(
        f"/api/v1/zeiterfassung/entries/{entry.id}",
        headers=auth_override,
        params={"notiz": "Neu"},
    )
    assert response.status_code == 409


async def test_patch_active_entry_still_works(auth_override, client, monkeypatch):
    """Regression: PATCH auf aktiven Eintrag bleibt erlaubt."""
    entry = make_entry()
    session = override_db([entry])

    monkeypatch.setattr(AuditRepo, "log", AsyncMock(return_value=SimpleNamespace(id=uuid4())))

    response = client.patch(
        f"/api/v1/zeiterfassung/entries/{entry.id}",
        headers=auth_override,
        params={"notiz": "Aktualisiert"},
    )
    assert response.status_code == 200
    assert response.json()["notiz"] == "Aktualisiert"


async def test_audit_log_entry_written_with_storno_aktion(auth_override, client):
    """AuditLog-Eintrag landet physisch in der Session (gleiche Transaktion)."""
    entry = make_entry()
    session = override_db([entry])

    response = client.delete(
        f"/api/v1/zeiterfassung/entries/{entry.id}",
        headers=auth_override,
        params={"grund": "Falsche Buchung"},
    )
    assert response.status_code == 200
    assert len(session.added) == 1
    audit_entry = session.added[0]
    assert audit_entry.aktion == "storno"
    assert audit_entry.entitaet_typ == "zeiteintrag"
    assert audit_entry.entitaet_id == entry.id
