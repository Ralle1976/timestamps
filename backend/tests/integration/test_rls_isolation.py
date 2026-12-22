"""What the database enforces for the NOBYPASSRLS role (#282).

Every isolation test goes through the real get_db with the tenant binding on
and keeps a positive control: a role that sees nothing at all would pass every
"foreign row is invisible" assertion. The catalog tests pin what was measured
so that a migration changes them consciously.
"""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.integration.db_support import ADMIN_ID, OTHER_TENANT_ID, TENANT_ID, USER_ID
from tests.integration.rls_support import (
    NIL_UUID,
    Request,
    SETTINGS,
    admin_request,
    app_role_rows,
    bound_settings,
    get_db_session,
    owner_rows,
    rls_pool,  # noqa: F401 - fixture
    run,
    two_tenants,  # noqa: F401 - fixture
    user_request,
)

pytestmark = pytest.mark.integration

# Measured on the bootstrapped database: the only tables with a policy at all.
RLS_TABLES = {
    "antrag", "antrag_archive", "arbeitszeitkonto", "arbeitszeitkonto_archive",
    "archive_metadata", "audit_log", "auftraege", "deletion_requests",
    "jugendschutz_profil", "jugendschutz_restriktion", "jugendschutz_verstoss",
    "kolonnen", "mitarbeiter", "tenant_settings", "tenants", "zeiteintrag",
    "zeiteintrag_archive",
}
INSERT = text(
    "INSERT INTO zeiteintrag (id, tenant_id, user_id, typ, herkunft) "
    "VALUES (:id, :tenant, :user, 'kommen', 'manuell')"
)
LEAKY_FILTER = text("SELECT count(*) FROM zeiteintrag WHERE tenant_id::text = :tenant OR '1' = '1'")


async def test_the_rls_role_cannot_bypass(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        role = (await db.execute(text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"))).one()
        assert tuple(role) == (False, False)
        # the membership in the app role is no way back to the bypass either
        with pytest.raises(DBAPIError) as denied:
            await db.execute(text("SET ROLE timestamps_test_app"))
        assert denied.value.orig.sqlstate == "42501"
    # today's role is the contrast: same privileges, plus the bypass
    assert app_role_rows("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user") == [(False, True)]


async def test_without_a_tenant_nothing_is_visible_and_nothing_fails(rls_pool, two_tenants):
    """On the connection a binding ended on: its settings are '' there, the value the audit policies cannot cast."""
    async with get_db_session(admin_request()) as db:
        # the positive control: the audit trigger wrote a line per entry of the tenant
        assert (await db.execute(text("SELECT count(*) FROM audit_log"))).scalar() == 5
    async with get_db_session(Request()) as db:
        for table in sorted(RLS_TABLES):
            assert (await db.execute(text(f"SELECT count(*) FROM {table}"))).scalar() == 0, table
        assert await bound_settings(db) == (NIL_UUID, NIL_UUID, "{}")


async def test_foreign_rows_are_invisible_without_any_application_filter(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        seen = (await db.execute(text("SELECT id FROM zeiteintrag"))).scalars().all()
        assert sorted(seen) == sorted((two_tenants["own"], two_tenants["own2"], two_tenants["old"]))
        for name in ("colleague", "admin", "foreign"):
            hit = (await db.execute(text("SELECT id FROM zeiteintrag WHERE id = :id"), {"id": two_tenants[name]})).scalar()
            assert hit is None, name
        users = (await db.execute(text("SELECT array_agg(DISTINCT user_id) FROM zeiteintrag"))).scalar()
        assert [uuid.UUID(str(value)) for value in users] == [USER_ID]
    async with get_db_session(admin_request()) as db:
        seen = (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar()
        assert seen == 5  # the whole own tenant, none of tenant B


async def test_an_admin_bound_to_a_foreign_tenant_is_no_admin_there(rls_pool, two_tenants):
    """The binding takes tenant and user as they come; the policies keep the pair apart.

    auth.is_admin() looks the role up by id alone, but under the SELECT policy of
    mitarbeiter, which is scoped to the bound tenant: the admin of tenant A has no
    row there. The tenant stays open as for any user without a row - its employees
    are listed (see "Mandant ohne Benutzer").
    """
    async with get_db_session(admin_request()) as db:
        # the positive control: at home the admin sees every entry and the audit log
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 5
        assert (await db.execute(text("SELECT count(*) FROM audit_log"))).scalar() == 5
    async with get_db_session(Request(OTHER_TENANT_ID, ADMIN_ID, "admin")) as db:
        assert (await bound_settings(db))[:2] == (str(OTHER_TENANT_ID), str(ADMIN_ID))
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 0
        assert (await db.execute(text("SELECT count(*) FROM audit_log"))).scalar() == 0


async def test_cross_tenant_insert_is_rejected_and_own_insert_accepted(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        with pytest.raises(DBAPIError) as rejected:
            await db.execute(INSERT, {"id": uuid.uuid4(), "tenant": OTHER_TENANT_ID, "user": USER_ID})
        assert rejected.value.orig.sqlstate == "42501"
        await db.rollback()
        own = uuid.uuid4()
        assert (await db.execute(INSERT, {"id": own, "tenant": TENANT_ID, "user": USER_ID})).rowcount == 1
        await db.commit()
    assert owner_rows("SELECT tenant_id FROM zeiteintrag WHERE id = %s", (str(own),)) == [(str(TENANT_ID),)]


async def test_update_and_delete_cannot_reach_other_users_entries(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        for name in ("foreign", "colleague", "admin"):
            hit = await db.execute(text("UPDATE zeiteintrag SET notiz = 'x' WHERE id = :id"), {"id": two_tenants[name]})
            assert hit.rowcount == 0, name
            hit = await db.execute(text("DELETE FROM zeiteintrag WHERE id = :id"), {"id": two_tenants[name]})
            assert hit.rowcount == 0, name
        own = await db.execute(text("UPDATE zeiteintrag SET notiz = 'x' WHERE id = :id"), {"id": two_tenants["own"]})
        assert own.rowcount == 1
    # the admin role is no way around it either
    async with get_db_session(admin_request()) as db:
        for statement in ("UPDATE zeiteintrag SET notiz = 'x' WHERE id = :id", "DELETE FROM zeiteintrag WHERE id = :id"):
            assert (await db.execute(text(statement), {"id": two_tenants["foreign"]})).rowcount == 0
        colleague = await db.execute(text("UPDATE zeiteintrag SET notiz = 'x' WHERE id = :id"), {"id": two_tenants["colleague"]})
        assert colleague.rowcount == 1  # positive control


async def test_own_entries_older_than_a_week_cannot_be_changed(rls_pool, two_tenants):
    """The 7-day rule of the UPDATE policy, not the tenant line - and no user has a DELETE policy at all."""
    async with get_db_session(user_request()) as db:
        # the positive control: the same statement reaches a fresh entry of the same user
        fresh = await db.execute(text("UPDATE zeiteintrag SET notiz = 'x' WHERE id = :id"), {"id": two_tenants["own"]})
        assert fresh.rowcount == 1
        for statement in ("UPDATE zeiteintrag SET notiz = 'x' WHERE id = :id", "DELETE FROM zeiteintrag WHERE id = :id"):
            assert (await db.execute(text(statement), {"id": two_tenants["old"]})).rowcount == 0


async def test_an_injected_filter_cannot_widen_the_view(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        seen = (await db.execute(LEAKY_FILTER, {"tenant": str(TENANT_ID)})).scalar()
        assert seen == 3
    # the same broken filter reads every tenant under today's role
    assert app_role_rows(
        "SELECT count(*) FROM zeiteintrag WHERE tenant_id::text = %s OR '1' = '1'", (str(TENANT_ID),)
    ) == [(6,)]


async def test_the_binding_ends_with_the_transaction(rls_pool, two_tenants):
    async with get_db_session(user_request()) as db:
        pid = (await db.execute(text("SELECT pg_backend_pid()"))).scalar()
        await db.commit()
    # the same pooled connection, now without a request: nothing of tenant A is left on it
    async with rls_pool.connect() as probe:
        assert (await probe.execute(text("SELECT pg_backend_pid()"))).scalar() == pid
        raw = await probe.get_raw_connection()
        left = await raw.driver_connection.fetchrow(str(SETTINGS))
        assert tuple(left) == ("", "", "")


async def test_archive_policies_need_auth_user_id(rls_pool, two_tenants):
    """Characterises the blocker of switching over: production leaves mitarbeiter.auth_user_id NULL.

    The four archive policies compare mitarbeiter.auth_user_id with auth.uid(). The test
    data sets auth_user_id = id, so the admin sees the archive - until the column is NULL.
    """
    run(
        "INSERT INTO zeiteintrag_archive (id, tenant_id, user_id, typ, timestamp, created_at, updated_at, archived_at) "
        "SELECT id, tenant_id, user_id, typ, \"timestamp\", now(), now(), now() FROM zeiteintrag WHERE id = %s",
        [(str(two_tenants["own"]),)],
    )
    async with get_db_session(admin_request()) as db:
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag_archive"))).scalar() == 1
    run("UPDATE mitarbeiter SET auth_user_id = NULL WHERE id = %s", [(str(ADMIN_ID),)])
    async with get_db_session(admin_request()) as db:
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag_archive"))).scalar() == 0
        assert (await db.execute(text("SELECT count(*) FROM zeiteintrag"))).scalar() == 5  # auth.user_id() does not need the column


async def test_tables_without_rls_stay_open_across_tenants(rls_pool, two_tenants):
    """Characterises the measured gap: on these tables the application filter is the only isolation."""
    run(
        "INSERT INTO api_tokens (id, tenant_id, name, prefix, token_hash) VALUES (%s, %s, 'Fremd', 'fk', %s)",
        [(str(uuid.uuid4()), str(OTHER_TENANT_ID), str(uuid.uuid4()))],
    )
    async with get_db_session(user_request()) as db:
        hit = await db.execute(text("UPDATE api_tokens SET name = 'ueberschrieben' WHERE tenant_id = :tenant"), {"tenant": OTHER_TENANT_ID})
        assert hit.rowcount == 1


async def test_jugendschutz_policies_do_not_reach_the_app_role(rls_pool):
    """Their policies are FOR ROLE authenticated and read app.current_tenant - neither exists for the app."""
    run(
        "INSERT INTO jugendschutz_profil (id, tenant_id, employee_id, geburtsdatum, altersgruppe) "
        "VALUES (%s, %s, %s, '2008-01-01', '16')",
        [(str(uuid.uuid4()), str(TENANT_ID), str(USER_ID))],
    )
    async with get_db_session(admin_request()) as db:
        assert (await db.execute(text("SELECT count(*) FROM jugendschutz_profil"))).scalar() == 0
        assert (await db.execute(text("SELECT count(*) FROM mitarbeiter"))).scalar() == 3  # positive control


def test_the_pinned_tables_match_the_catalog(two_tenants):
    with_rls = {name for (name,) in owner_rows(
        "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relrowsecurity"
    )}
    assert with_rls == RLS_TABLES
    # 40 permissive policies, not one restrictive: a permissive policy only ever widens
    assert owner_rows(
        "SELECT count(*), count(*) FILTER (WHERE permissive = 'RESTRICTIVE') FROM pg_policies WHERE schemaname = 'public'"
    ) == [(40, 0)]
    # no table forces RLS: the owner stands above every policy
    assert owner_rows("SELECT count(*) FROM pg_class WHERE relforcerowsecurity") == [(0,)]
    foreign = two_tenants["foreign"]
    assert owner_rows("SELECT count(*) FROM zeiteintrag WHERE id = %s", (str(foreign),)) == [(1,)]
