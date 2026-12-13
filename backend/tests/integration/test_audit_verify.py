"""Integration tests: verify_audit_log_integrity v1/v2 (live Postgres).

Braucht eine echte Postgres-DB (DATABASE_URL aus app.core.config, via
.env.test vorgeladen - siehe Skill zeiterfassung-dev). Ohne DB: pytest.skip
mit ehrlichem Reason. Standard-Laeufe (pytest.ini addopts) ignorieren
tests/integration/ komplett.

Alle Tests laufen innerhalb EINER Transaktion, die am Ende zurueckgerollt
wird (inkl. DDL - Postgres ist transaktional). Dadurch sind sie
side-effect-frei und koennen z.B. beim Deploy gegen die produktionsnahe DB
laufen. Achtung: auf einer noch nicht migrierten DB fuehrt das Bootstrap
ALTER TABLE aus (kurze ACCESS EXCLUSIVE Locks im Deploy-Fenster).

Voraussetzung: DB-Session ist Table-Owner oder Superuser (RLS-Bypass) -
das ist die Rolle, in der auch `alembic upgrade head` laeuft. Unter einer
RLS-strikten Rolle schlagen INSERT/UPDATE/DELETE auf audit_log fehl.

Getestet wird:
1. verify dispatcht nach hash_version (v1-Legacy + v2) und validiert eine
   Chain ueber die Versionsgrenze hinweg.
2. v2 bindet alt_wert (Manipulation an alt_wert wird erkannt).
3. v1 bindet alt_wert NICHT (dokumentierte Luecke, Fix in v2).
4. Session-TimeZone-Unabhaengigkeit des v2-Epoch-Hashes.
5. Chain-Break-Erkennung nach DELETE (Trunkierung in der Mitte).
6. Unbekannte hash_version wird laut markiert.
7. Health-Check zaehlt v1/v2 getrennt.
"""
import importlib.util
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.integration

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_MIGRATION_PATH = (
    _BACKEND_ROOT / "migrations" / "versions" / "b2c1d0e5f4a3_audit_log_hash_v2.py"
)

_V1_TS_A = datetime(2026, 1, 19, 8, 0, 0, tzinfo=timezone.utc)
_V1_TS_B = datetime(2026, 1, 19, 9, 0, 0, tzinfo=timezone.utc)


def _load_migration():
    spec = importlib.util.spec_from_file_location("audit_hash_v2_migration", _MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
async def migrated_conn():
    """Transaktion + idempotentes Migration-Bootstrap, Rollback am Ende.

    Funktionsscoped inkl. Engine: pytest-asyncio oeffnet pro Test einen
    eigenen Event-Loop - eine session-scoped Engine wuerde in einem
    fremden Loop landen ("Future attached to a different loop").
    """
    from app.db.database import get_database_url

    migration = _load_migration()
    engine = create_async_engine(get_database_url(), pool_pre_ping=True)
    try:
        # Erreichbarkeits-Probe: JEDE Exception hier = ehrlicher Skip.
        # Alles danach laeuft ausserhalb dieses try und scheitert ehrlich
        # als Testfehler, nicht als Skip.
        async with engine.connect() as probe:
            await probe.execute(text("SELECT 1"))
    except Exception as exc:
        await engine.dispose()
        pytest.skip(
            f"Postgres nicht erreichbar ({type(exc).__name__}) - "
            "Integration-Tests brauchen eine echte DB (SKILL zeiterfassung-dev: dotenv .env.test)"
        )

    try:
        async with engine.connect() as conn:
            trans = await conn.begin()

            has_audit_log = await conn.scalar(
                text("SELECT count(*) FROM information_schema.tables WHERE table_name = 'audit_log'")
            )
            if not has_audit_log:
                pytest.skip("Tabelle audit_log fehlt (Schema nicht gebootstrapped)")

            # Bootstrap nur auf noch nicht migrierten DBs; auf migrierten DBs
            # (Deploy-Fall) keine DDL-Locks.
            has_v2_fn = await conn.scalar(
                text("SELECT count(*) FROM pg_proc WHERE proname = 'calculate_audit_hash_v2'")
            )
            if not has_v2_fn:
                # exec_driver_sql: rohe Durchreichung wie im Alembic-Lauf
                # (text() wuerde plpgsql ':=' als Bind-Param parsen).
                for statement in migration.upgrade_statements():
                    await conn.exec_driver_sql(statement)
            else:
                has_column = await conn.scalar(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_name = 'audit_log' AND column_name = 'hash_version'"
                    )
                )
                if not has_column:
                    pytest.skip("hash_version-Spalte fehlt trotz v2-Funktion - inkonsistenter Migrationsstand")

            await conn.execute(text("SELECT set_config('timezone', 'UTC', true)"))
            yield conn
            await trans.rollback()
    finally:
        await engine.dispose()


@pytest.fixture
async def chain_ctx(migrated_conn):
    """Isolierter Tenant mit Chain: 2 v1-Rows (Legacy) + 2 v2-Rows (Trigger)."""
    conn = migrated_conn
    tenant_id = str(uuid.uuid4())
    await conn.execute(
        text("INSERT INTO tenants (id, name, slug) VALUES (:id, :name, :slug)"),
        {"id": tenant_id, "name": "Audit V2 Verify Test", "slug": f"audit-v2-{uuid.uuid4().hex[:8]}"},
    )

    # --- v1 rows (Legacy-Stand, Trigger temporaer weg wie vor der Migration) ---
    migration = _load_migration()
    await conn.execute(text(migration.SQL_TRIGGER_DROP))
    v1_specs = [
        {"aktion": "clockin_v1", "nw": {"status": "offen"}, "ts": _V1_TS_A},
        {"aktion": "clockout_v1", "nw": {"status": "geschlossen"}, "ts": _V1_TS_B},
    ]
    prev_hash = "GENESIS"
    v1_ids = []
    for spec in v1_specs:
        row = (
            await conn.execute(
                text(
                    "INSERT INTO audit_log (tenant_id, user_id, aktion, entitaet_typ, entitaet_id,"
                    " neuer_wert, hash_version, previous_hash, current_hash, timestamp)"
                    " SELECT :tenant_id, NULL, :aktion, 'test', :eid, CAST(:nw AS jsonb), 1, :prev,"
                    " calculate_audit_hash(:tenant_id, :aktion, 'test', :eid, NULL, CAST(:nw AS jsonb), :prev, :ts),"
                    " :ts RETURNING id, current_hash"
                ),
                {
                    "tenant_id": tenant_id,
                    "aktion": spec["aktion"],
                    "eid": str(uuid.uuid4()),
                    "nw": json.dumps(spec["nw"]),
                    "prev": prev_hash,
                    "ts": spec["ts"],
                },
            )
        ).mappings().one()
        v1_ids.append(str(row["id"]))
        prev_hash = str(row["current_hash"])

    # --- Trigger wieder herstellen (v2), dann v2 rows ueber den Trigger ---
    await conn.execute(text(migration.SQL_TRIGGER_CREATE))
    v2_ids = []
    for spec in (
        {"aktion": "clockin_v2", "aw": None, "nw": {"status": "offen_v2"}},
        {"aktion": "edit_v2", "aw": {"betrag": 100}, "nw": {"betrag": 150}},
    ):
        row = (
            await conn.execute(
                text(
                    "INSERT INTO audit_log (tenant_id, user_id, aktion, entitaet_typ, entitaet_id,"
                    " alt_wert, neuer_wert) VALUES (:tenant_id, NULL, :aktion, 'test', :eid,"
                    " CAST(:aw AS jsonb), CAST(:nw AS jsonb)) RETURNING id, sequence_number"
                ),
                {
                    "tenant_id": tenant_id,
                    "aktion": spec["aktion"],
                    "eid": str(uuid.uuid4()),
                    "aw": json.dumps(spec["aw"]) if spec["aw"] is not None else None,
                    "nw": json.dumps(spec["nw"]),
                },
            )
        )
        v2_ids.append(str(row.scalar_one()))

    return {"conn": conn, "tenant_id": tenant_id, "v1_ids": v1_ids, "v2_ids": v2_ids}


async def _verify_rows(ctx):
    result = await ctx["conn"].execute(
        text(
            "SELECT entry_id, sequence_num, hash_version, is_valid, error_message"
            " FROM verify_audit_log_integrity(:tenant_id) ORDER BY sequence_num ASC"
        ),
        {"tenant_id": ctx["tenant_id"]},
    )
    return result.mappings().all()


class TestVerifyIntegrity:
    async def test_chain_across_version_boundary_is_valid(self, chain_ctx):
        rows = await _verify_rows(chain_ctx)
        assert len(rows) == 4
        assert [r["hash_version"] for r in rows] == [1, 1, 2, 2]
        assert all(r["is_valid"] for r in rows), [dict(r) for r in rows]
        assert all(r["error_message"] is None for r in rows)

    async def test_v2_hash_is_session_timezone_independent(self, chain_ctx):
        # v2-Epoch-Design: dieselben Rows, in einer Berlin-Session nachgerechnet,
        # muessen denselben Hash liefern (v1 waere hier TZ-abhaengig).
        conn = chain_ctx["conn"]
        await conn.execute(text("SELECT set_config('timezone', 'Europe/Berlin', true)"))
        result = await conn.execute(
            text(
                "SELECT CASE WHEN current_hash = calculate_audit_hash_v2(tenant_id, aktion,"
                " entitaet_typ, entitaet_id, user_id, alt_wert, neuer_wert, previous_hash, timestamp)"
                " THEN 'ok' ELSE 'broken' END FROM audit_log WHERE tenant_id = :t AND hash_version = 2"
            ),
            {"t": chain_ctx["tenant_id"]},
        )
        assert all(r[0] == "ok" for r in result.fetchall())

    async def test_v2_binds_alt_wert_tampering_detected(self, chain_ctx):
        conn = chain_ctx["conn"]
        target = chain_ctx["v2_ids"][1]
        original = await conn.scalar(
            text("SELECT alt_wert::text FROM audit_log WHERE id = :id"), {"id": target}
        )
        await conn.execute(
            text("UPDATE audit_log SET alt_wert = '{\"betrag\": 42}'::jsonb WHERE id = :id"),
            {"id": target},
        )
        rows = await _verify_rows(chain_ctx)
        flagged = [r for r in rows if str(r["entry_id"]) == target]
        assert len(flagged) == 1
        assert not flagged[0]["is_valid"]
        assert "TAMPERING" in flagged[0]["error_message"]
        # successors after the tampered row keep their own hash valid - the
        # chain break surfaces via their previous_hash check in the delete test
        await conn.execute(
            text("UPDATE audit_log SET alt_wert = CAST(:aw AS jsonb) WHERE id = :id"),
            {"aw": original, "id": target},
        )
        rows = await _verify_rows(chain_ctx)
        assert all(r["is_valid"] for r in rows)

    async def test_v1_does_not_bind_alt_wert(self, chain_ctx):
        # Dokumentierte v1-Luecke: alt_wert-Aenderung bleibt unentdeckt
        # (neuer_wert ist Teil des v1-Hashes, alt_wert nicht). Genau deshalb
        # existiert v2. Wenn dieser Test rot wird, haette jemand v1
        # nachtraeglich "gefixt" - historische Hashes duerfen nicht neu
        # berechnet werden.
        conn = chain_ctx["conn"]
        target = chain_ctx["v1_ids"][0]
        original = await conn.scalar(
            text("SELECT alt_wert::text FROM audit_log WHERE id = :id"), {"id": target}
        )
        await conn.execute(
            text("UPDATE audit_log SET alt_wert = '{\"betrag\": 42}'::jsonb WHERE id = :id"),
            {"id": target},
        )
        rows = await _verify_rows(chain_ctx)
        flagged = [r for r in rows if str(r["entry_id"]) == target]
        assert flagged[0]["is_valid"], "v1 must NOT detect alt_wert changes (legacy gap)"
        await conn.execute(
            text("UPDATE audit_log SET alt_wert = CAST(:aw AS jsonb) WHERE id = :id"),
            {"aw": original, "id": target},
        )

    async def test_chain_break_detected_after_delete(self, chain_ctx):
        conn = chain_ctx["conn"]
        victim = chain_ctx["v2_ids"][0]
        successor = chain_ctx["v2_ids"][1]
        await conn.execute(text("DELETE FROM audit_log WHERE id = :id"), {"id": victim})
        rows = await _verify_rows(chain_ctx)
        by_id = {str(r["entry_id"]): r for r in rows}
        assert victim not in by_id, "deleted row must be gone from verification"
        assert not by_id[successor]["is_valid"]
        assert "CHAIN BROKEN" in by_id[successor]["error_message"]

    async def test_unknown_hash_version_flagged(self, chain_ctx):
        conn = chain_ctx["conn"]
        migration = _load_migration()
        await conn.execute(text(migration.SQL_TRIGGER_DROP))
        row = await conn.execute(
            text(
                "INSERT INTO audit_log (tenant_id, user_id, aktion, entitaet_typ, entitaet_id,"
                " hash_version, previous_hash, current_hash)"
                " VALUES (:tenant_id, NULL, 'future_v99', 'test', :eid, 99, 'GENESIS', 'deadbeef')"
                " RETURNING id"
            ),
            {"tenant_id": chain_ctx["tenant_id"], "eid": str(uuid.uuid4())},
        )
        weird_id = str(row.scalar_one())
        await conn.execute(text(migration.SQL_TRIGGER_CREATE))
        rows = await _verify_rows(chain_ctx)
        by_id = {str(r["entry_id"]): r for r in rows}
        assert by_id[weird_id]["hash_version"] == 99
        assert not by_id[weird_id]["is_valid"]
        assert "UNKNOWN HASH_VERSION" in by_id[weird_id]["error_message"]

    async def test_health_check_counts_v1_v2_separately(self, chain_ctx):
        result = await chain_ctx["conn"].execute(
            text(
                "SELECT total_entries, valid_entries, invalid_entries, integrity_percentage,"
                " v1_entries, v2_entries, v1_valid_entries, v2_valid_entries"
                " FROM audit_log_health_check(:tenant_id)"
            ),
            {"tenant_id": chain_ctx["tenant_id"]},
        )
        health = result.mappings().first()
        assert health["total_entries"] == 4
        assert health["valid_entries"] == 4
        assert health["invalid_entries"] == 0
        assert float(health["integrity_percentage"]) == 100.00
        assert health["v1_entries"] == 2
        assert health["v2_entries"] == 2
        assert health["v1_valid_entries"] == 2
        assert health["v2_valid_entries"] == 2

    async def test_find_first_tampered_entry_still_works(self, chain_ctx):
        conn = chain_ctx["conn"]
        target = chain_ctx["v2_ids"][1]
        await conn.execute(
            text("UPDATE audit_log SET current_hash = 'TAMPERED' WHERE id = :id"), {"id": target}
        )
        result = await conn.execute(
            text("SELECT find_first_tampered_entry(:tenant_id)"), {"tenant_id": chain_ctx["tenant_id"]}
        )
        assert str(result.scalar_one()) == target
