"""The tenant binding of get_db (#282): every transaction, all settings, off by default.

The binding is what lets a NOBYPASSRLS role see its own tenant at all. Each
test therefore starts from a positive control: without a working binding the
role sees nothing and every INSERT is rejected.
"""
import json
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from starlette.requests import Request as StarletteRequest

from app.core.config import settings
from app.models.zeiteintrag import Zeiteintrag
from tests.integration.db_support import ADMIN_ID, OTHER_TENANT_ID, TENANT_ID, USER_ID, database_url
from tests.integration.rls_support import (
    FOREIGN_EMAIL,
    FOREIGN_USER_ID,
    NIL_UUID,
    Request,
    async_url,
    bound_settings,
    foreign_request,
    get_db_session,
    owner_rows,
    rls_pool,  # noqa: F401 - fixture
    rls_role_url,
    two_tenants,  # noqa: F401 - fixture
    user_request,
)
from tests.integration.stempel_support import historie, rate_limiter_zurueck, token  # noqa: F401 - autouse fixture

pytestmark = pytest.mark.integration

CROSS_TENANT = text(
    "INSERT INTO zeiteintrag (id, tenant_id, user_id, typ, herkunft) "
    "VALUES (:id, :tenant, :user, 'kommen', 'manuell')"
)
OWN_STAMPS = "SELECT count(*) FROM zeiteintrag WHERE user_id = %s"


def test_the_binding_ships_switched_off():
    # the default, not what a .env of the environment might set
    assert type(settings).model_fields["DB_RLS_TENANT_BINDING"].default is False


async def test_get_db_sets_tenant_user_and_claims(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        tenant, user, claims = await bound_settings(db)
        assert (tenant, user) == (str(TENANT_ID), str(USER_ID))
        assert json.loads(claims) == {"sub": str(USER_ID), "tenant_id": str(TENANT_ID)}
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 3


async def test_each_transaction_is_bound_again(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        await db.execute(text("SELECT count(*) FROM zeiteintrag"))
        await db.commit()
        # the second transaction starts with nothing set: it has to be bound again
        now = datetime.now(timezone.utc)
        db.add(Zeiteintrag(tenant_id=TENANT_ID, user_id=USER_ID, typ="kommen", timestamp=now, timestamp_gerundet=now))
        await db.commit()
    assert owner_rows(OWN_STAMPS, (str(USER_ID),)) == [(4,)]


async def test_a_rollback_leaves_the_next_transaction_bound(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        with pytest.raises(DBAPIError) as rejected:
            await db.execute(CROSS_TENANT, {"id": uuid.uuid4(), "tenant": OTHER_TENANT_ID, "user": USER_ID})
        assert rejected.value.orig.sqlstate == "42501"
        await db.rollback()
        assert (await bound_settings(db))[:2] == (str(TENANT_ID), str(USER_ID))
        now = datetime.now(timezone.utc)
        db.add(Zeiteintrag(tenant_id=TENANT_ID, user_id=USER_ID, typ="kommen", timestamp=now, timestamp_gerundet=now))
        await db.commit()
    assert owner_rows(OWN_STAMPS, (str(USER_ID),)) == [(4,)]


async def test_a_savepoint_rollback_does_not_undo_the_binding(rls_pool, two_tenants):
    """ROLLBACK TO SAVEPOINT puts the settings of the savepoint back; the session has to notice."""
    request = user_request()
    async with get_db_session(request) as db:
        await db.execute(text("SELECT count(*) FROM zeiteintrag"))
        savepoint = await db.begin_nested()
        request.state.tenant_id, request.state.user_id = OTHER_TENANT_ID, FOREIGN_USER_ID
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 1
        await savepoint.rollback()
        assert (await bound_settings(db))[:2] == (str(OTHER_TENANT_ID), str(FOREIGN_USER_ID))
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 1


async def test_the_next_request_on_the_connection_gets_its_own_tenant(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        pid = (await db.execute(text("SELECT pg_backend_pid()"))).scalar()
    async with get_db_session(foreign_request()) as db:
        assert (await db.execute(text("SELECT pg_backend_pid()"))).scalar() == pid
        assert (await bound_settings(db))[:2] == (str(OTHER_TENANT_ID), str(FOREIGN_USER_ID))
        seen = (await db.execute(text("SELECT user_id FROM zeiteintrag"))).scalars().all()
        assert [uuid.UUID(str(value)) for value in seen] == [FOREIGN_USER_ID]


async def test_switched_off_nothing_is_bound(rls_pool, two_tenants, monkeypatch):
    monkeypatch.setattr(settings, "DB_RLS_TENANT_BINDING", False)
    async with get_db_session(user_request()) as db:
        # 0 rows alone would pass with the nil context bound as well
        assert await bound_settings(db) == (None, None, None)
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 0


async def test_a_bare_request_state_raises_nothing(rls_pool, two_tenants):
    """Starlette's State answers a key nobody set with AttributeError; the binding must not depend on the middleware."""
    async with get_db_session(StarletteRequest({"type": "http"})) as db:
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 0
        assert await bound_settings(db) == (NIL_UUID, NIL_UUID, "{}")


async def test_a_tenant_without_a_user_sees_the_tenant_but_no_entry(rls_pool, two_tenants):
    """The policies on mitarbeiter and tenants check the tenant alone; an entry needs the user."""
    async with get_db_session(Request(TENANT_ID)) as db:
        tenant, user, claims = await bound_settings(db)
        assert (tenant, user) == (str(TENANT_ID), NIL_UUID)
        assert json.loads(claims) == {"tenant_id": str(TENANT_ID)}
        assert (await db.execute(text("SELECT count(*) FROM mitarbeiter"))).scalar() == 3
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 0


@pytest.fixture
def rls_settings(rls_role, monkeypatch):
    """The app on the NOBYPASSRLS role with the binding on, set before the app starts."""
    monkeypatch.setattr(settings, "DATABASE_URL", async_url(rls_role_url(database_url())))
    monkeypatch.setattr(settings, "DB_RLS_TENANT_BINDING", True)


@pytest.fixture
def rls_client(rls_settings, client):
    return client


def test_api_requests_keep_working_under_the_binding(rls_client, two_tenants):
    """The real path - middleware, identity resolution, get_db - works with the binding on.

    Without the binding the identity lookup finds no row and every request answers 401
    (evidence 03). The isolation itself is proven one level down: /history filters by
    tenant and user in the application too, so these requests would look the same under BYPASSRLS.
    """
    own = historie(rls_client, token(USER_ID))
    assert sorted(entry["id"] for entry in own) == sorted(str(two_tenants[name]) for name in ("own", "own2", "old"))
    # /history is documented as "own entries" - for an admin as well
    admin = historie(rls_client, token(ADMIN_ID, email="test.admin@testbetrieb.de"))
    assert [entry["id"] for entry in admin] == [str(two_tenants["admin"])]
    foreign = historie(rls_client, token(FOREIGN_USER_ID, tenant_id=OTHER_TENANT_ID, email=FOREIGN_EMAIL))
    assert [entry["id"] for entry in foreign] == [str(two_tenants["foreign"])]


async def test_a_tenant_learned_inside_the_transaction_is_bound(rls_pool, two_tenants):
    """API-key requests resolve their tenant through the same session, after its first statement."""
    request = Request()
    async with get_db_session(request) as db:
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 0
        request.state.tenant_id, request.state.user_id, request.state.role = TENANT_ID, USER_ID, "mitarbeiter"
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 3
        # a change followed by nothing but a flush (the foreign employee of tenant B)
        request.state.tenant_id, request.state.user_id = OTHER_TENANT_ID, FOREIGN_USER_ID
        now = datetime.now(timezone.utc)
        db.add(Zeiteintrag(tenant_id=OTHER_TENANT_ID, user_id=FOREIGN_USER_ID, typ="kommen", timestamp=now, timestamp_gerundet=now))
        await db.commit()
    assert owner_rows(OWN_STAMPS, (str(FOREIGN_USER_ID),)) == [(2,)]
