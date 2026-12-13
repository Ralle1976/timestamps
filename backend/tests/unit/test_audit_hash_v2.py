"""Unit tests: Audit hash-chain v2 (Migration b2c1d0e5f4a3).

Die SQL-Funktionen selbst laufen nur mit Postgres (dafür: tests/integration/
test_audit_verify.py). Hier werden die DESIGN-Eigenschaften geprüft:

1. Framing-Injektivität: das v1-'|'-Framing erlaubt Kollisionen, das
   v2-JSON-Framing nicht (gespiegelt in Python).
2. v2 bindet alt_wert.
3. Timestamp-Normalisierung: UTC-Epoch ist session-TZ-unabhängig.
4. SQL-Form der Migration: Advisory-Lock, hash_version-Dispatch,
   RECORD-vs-TEXT-Fix, v1-Funktion unangetastet, kein Genesis-Reset.

Python-Mirror: spiegeln die Semantik der SQL-Funktionen (v1: 006,
v2: b2c1d0e5f4a3). Es geht um Kollisionsfreiheit, nicht um Byte-Gleichheit
mit dem Postgres-Renderer.
"""
import hashlib
import importlib.util
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_MIGRATION_PATH = (
    _BACKEND_ROOT / "migrations" / "versions" / "b2c1d0e5f4a3_audit_log_hash_v2.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("audit_hash_v2_migration", _MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def migration():
    return _load_migration()


# --- Python-Mirror der SQL-Framings ----------------------------------------


def _v1_frame(tenant_id, aktion, entitaet_typ, entitaet_id, user_id, neuer_wert, previous_hash, ts_text):
    """Spiegelt calculate_audit_hash aus 006 ('|'-Verkettung)."""
    return "|".join(
        [
            str(tenant_id),
            aktion,
            entitaet_typ,
            str(entitaet_id),
            user_id if user_id else "NULL",
            json.dumps(neuer_wert, separators=(",", ":")) if neuer_wert is not None else "NULL",
            previous_hash if previous_hash else "GENESIS",
            ts_text,
        ]
    )


def _v2_payload(tenant_id, aktion, entitaet_typ, entitaet_id, user_id, alt_wert, neuer_wert, previous_hash, epoch):
    """Spiegelt calculate_audit_hash_v2 (kanonisches JSON, sortierte Keys)."""
    doc = {
        "tenant_id": str(tenant_id),
        "aktion": aktion,
        "entitaet_typ": entitaet_typ,
        "entitaet_id": str(entitaet_id),
        "user_id": str(user_id) if user_id else None,
        "alt_wert": alt_wert,
        "neuer_wert": neuer_wert,
        "previous_hash": previous_hash if previous_hash else "GENESIS",
        "epoch": epoch,
    }
    return json.dumps(doc, sort_keys=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- 1/2: Framing-Injektivität + alt_wert ----------------------------------


class TestFramingInjectivity:
    """Das v1-'|'-Framing ist nicht injektiv; das v2-JSON-Framing ist es."""

    # Zwei verschiedene Sachverhalte, die unter '|' zur selben Zeile werden:
    # aktion="edit|storno", typ="zeiteintrag"  vs.  aktion="edit", typ="storno|zeiteintrag"
    TUPLE_A = dict(aktion="edit|storno", entitaet_typ="zeiteintrag")
    TUPLE_B = dict(aktion="edit", entitaet_typ="storno|zeiteintrag")
    _BASE = dict(
        tenant_id="11111111-1111-1111-1111-111111111111",
        entitaet_id="22222222-2222-2222-2222-222222222222",
        user_id="33333333-3333-3333-3333-333333333333",
        previous_hash="GENESIS",
        ts_text="2026-01-19 08:00:00+00",
    )

    def test_v1_collision_documented(self):
        base = dict(self._BASE)
        frame_a = _v1_frame(base["tenant_id"], self.TUPLE_A["aktion"], self.TUPLE_A["entitaet_typ"], base["entitaet_id"], base["user_id"], {"x": 1}, base["previous_hash"], base["ts_text"])
        frame_b = _v1_frame(base["tenant_id"], self.TUPLE_B["aktion"], self.TUPLE_B["entitaet_typ"], base["entitaet_id"], base["user_id"], {"x": 1}, base["previous_hash"], base["ts_text"])
        assert frame_a == frame_b, "v1 framing must collide here (documented flaw)"

    def test_v2_framing_separates_the_tuples(self):
        base = dict(self._BASE)
        epoch = 1768723200
        payload_a = _v2_payload(base["tenant_id"], self.TUPLE_A["aktion"], self.TUPLE_A["entitaet_typ"], base["entitaet_id"], base["user_id"], None, {"x": 1}, base["previous_hash"], epoch)
        payload_b = _v2_payload(base["tenant_id"], self.TUPLE_B["aktion"], self.TUPLE_B["entitaet_typ"], base["entitaet_id"], base["user_id"], None, {"x": 1}, base["previous_hash"], epoch)
        assert payload_a != payload_b
        assert _sha256(payload_a) != _sha256(payload_b)

    def test_v2_framing_is_injective_for_delimiter_bombs(self):
        # Systematischer Sweep: Delimiter in Werten dürfen niemals zwei
        # verschiedene Eingabetupel auf dasselbe Payload abbilden.
        seen = {}
        for aktion in ["a", "a|b", "|", "a|"]:
            for typ in ["c", "c|d", "|", "|c"]:
                payload = _v2_payload("t", aktion, typ, "e", None, None, None, None, 0)
                assert payload not in seen, f"collision: {aktion!r}/{typ!r} vs {seen.get(payload)!r}"
                seen[payload] = (aktion, typ)

    def test_v2_binds_alt_wert(self):
        # alt_wert ist Teil des v2-Hashes: gleicher Endzustand, anderer
        # Ausgangszustand -> anderer Hash (v1 sah alt_wert nicht).
        common = dict(
            tenant_id="t", aktion="edit", entitaet_typ="zeiteintrag",
            entitaet_id="e", user_id="u", neuer_wert={"status": "ok"},
            previous_hash=None, epoch=100,
        )
        payload_old1 = _v2_payload(alt_wert={"betrag": 100}, **common)
        payload_old2 = _v2_payload(alt_wert={"betrag": 999}, **common)
        assert payload_old1 != payload_old2
        assert _sha256(payload_old1) != _sha256(payload_old2)

    def test_v2_distinguishes_null_and_empty_alt_wert(self):
        common = dict(
            tenant_id="t", aktion="edit", entitaet_typ="zeiteintrag",
            entitaet_id="e", user_id="u", neuer_wert=None,
            previous_hash="GENESIS", epoch=1,
        )
        assert _v2_payload(alt_wert=None, **common) != _v2_payload(alt_wert={}, **common)


# --- 3: UTC-Epoch-Normalisierung -------------------------------------------


class TestEpochNormalization:
    """v2 nutzt extract(epoch ... at time zone 'UTC')::bigint - TZ-unabhängig."""

    _INSTANT = datetime(2026, 1, 19, 8, 0, 0, tzinfo=timezone.utc)

    def test_same_instant_different_timezones_same_epoch(self):
        berlin = self._INSTANT.astimezone(timezone(timedelta(hours=1)))
        assert int(self._INSTANT.timestamp()) == int(berlin.timestamp())

    def test_epoch_matches_python_timestamp(self):
        assert int(self._INSTANT.timestamp()) == 1768809600

    def test_wall_clock_text_same_epoch_different_instant(self):
        # Der v1-Fehlermodus: gleiche Wanduhrzeit in anderer TZ wäre unter
        # ::TEXT-Timestamps identisch gerendert, ist aber ein anderer Moment.
        shifted = self._INSTANT + timedelta(hours=1)
        assert int(self._INSTANT.timestamp()) != int(shifted.timestamp())


# --- 4: SQL-Form der Migration ---------------------------------------------


class TestMigrationSqlForm:
    def test_trigger_has_advisory_lock_before_head_read(self, migration):
        sql = migration.SQL_TRIGGER_FN
        assert "pg_advisory_xact_lock(hashtextextended(NEW.tenant_id::text, 0))" in sql
        lock_pos = sql.index("pg_advisory_xact_lock")
        head_pos = sql.index("ORDER BY sequence_number DESC")
        assert lock_pos < head_pos, "advisory lock must be taken before the chain-head read"

    def test_trigger_sets_hash_version_2_and_uses_v2(self, migration):
        sql = migration.SQL_TRIGGER_FN
        assert "NEW.hash_version := 2" in sql
        assert "calculate_audit_hash_v2(" in sql
        assert "NEW.alt_wert" in sql, "v2 hash must receive alt_wert"

    def test_trigger_is_dropped_and_recreated(self, migration):
        assert "DROP TRIGGER IF EXISTS audit_log_hash_before_insert" in migration.SQL_TRIGGER_DROP
        assert "CREATE TRIGGER audit_log_hash_before_insert" in migration.SQL_TRIGGER_CREATE
        assert "EXECUTE FUNCTION audit_log_hash_trigger()" in migration.SQL_TRIGGER_CREATE

    def test_v1_function_untouched(self, migration):
        for statement in migration.upgrade_statements():
            assert "CREATE OR REPLACE FUNCTION calculate_audit_hash(" not in statement
            assert "DROP FUNCTION IF EXISTS calculate_audit_hash" not in statement

    def test_no_genesis_reset_no_column_drop_in_upgrade(self, migration):
        # Historische Hashes bleiben unangetastet: kein UPDATE der Rows,
        # kein Drop der Chain-Spalten im Upgrade.
        for statement in migration.upgrade_statements():
            assert "UPDATE audit_log" not in statement
            assert "DROP COLUMN" not in statement

    def test_verify_dispatches_by_hash_version(self, migration):
        sql = migration.SQL_VERIFY
        assert "IF v_record.hash_version = 2 THEN" in sql
        assert "ELSIF v_record.hash_version = 1 THEN" in sql
        v2_branch = sql[sql.index("IF v_record.hash_version = 2"):sql.index("ELSIF")]
        v1_branch = sql[sql.index("ELSIF v_record.hash_version = 1"):sql.index("ELSE")]
        assert "calculate_audit_hash_v2(" in v2_branch
        assert "calculate_audit_hash(" in v1_branch
        assert "calculate_audit_hash_v2(" not in v1_branch
        assert "UNKNOWN HASH_VERSION" in sql, "unknown versions must fail loudly"

    def test_verify_fixes_record_vs_text_comparison(self, migration):
        sql = migration.SQL_VERIFY
        assert "v_prev_entry.current_hash != v_record.previous_hash" in sql
        # Der 006-Bug: RECORD direkt mit TEXT verglichen (Laufzeitfehler).
        assert "v_prev_entry !=" not in sql

    def test_verify_utc_normalization(self, migration):
        assert "set_config('timezone', 'UTC', true)" in migration.SQL_VERIFY

    def test_verify_output_column_timestamp_is_quoted(self, migration):
        # PG16 lehnt den nacken Typnamen als OUT-Label ab (006-Fehler);
        # quoted bleibt die Spalte fuer Konsumenten unverändert.
        for sql in (migration.SQL_VERIFY, migration._DOWNGRADE_VERIFY):
            assert '"timestamp" TIMESTAMPTZ' in sql
            assert "timestamp :=" not in sql
            assert '"timestamp" :=' in sql

    def test_verify_includes_previous_hash_in_recompute(self, migration):
        sql = migration.SQL_VERIFY
        assert sql.count("v_record.previous_hash") >= 2, "both branches must pass previous_hash"

    def test_health_check_counts_v1_v2_separately(self, migration):
        sql = migration.SQL_HEALTH
        for column in ("v1_entries", "v2_entries", "v1_valid_entries", "v2_valid_entries"):
            assert column in sql

    def test_hash_v2_uses_json_framing_and_utc_epoch(self, migration):
        sql = migration.SQL_HASH_V2
        assert "jsonb_build_object(" in sql
        assert "p_alt_wert" in sql
        assert "extract(epoch FROM p_timestamp AT TIME ZONE 'UTC')::bigint" in sql
        assert "digest(v_payload, 'sha256')" in sql

    def test_upgrade_statements_are_single_statements(self, migration):
        # asyncpg erlaubt kein Multi-Statement-Prepare: jedes op.execute
        # darf nur EIN Top-Level-Statement enthalten ($$-Bodies zählen als
        # eines). Dollar-quoted Bereiche, '--'-Kommentare und String-Literale
        # (Semikolons darin sind unschädlich) entfernen, dann zählen.
        for statement in migration.upgrade_statements():
            outside_body = []
            in_body = False
            for line in statement.splitlines():
                if line.strip() == "$$" or line.strip().endswith("$$"):
                    in_body = not in_body
                    continue
                if not in_body:
                    outside_body.append(line)
            text = "\n".join(outside_body)
            text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("--"))
            text = re.sub(r"'[^']*'", "''", text)
            assert text.count(";") <= 1, f"multi-statement op.execute: {statement[:60]}..."

    def test_upgrade_order_drops_before_recreates_verify(self, migration):
        statements = [s.strip().split("\n")[0] for s in migration.upgrade_statements()]
        drop_idx = next(i for i, s in enumerate(statements) if s.startswith("DROP FUNCTION IF EXISTS verify"))
        create_idx = next(i for i, s in enumerate(statements) if s.startswith("CREATE FUNCTION verify"))
        assert drop_idx < create_idx
        trigger_fn_idx = next(i for i, s in enumerate(statements) if s.startswith("CREATE OR REPLACE FUNCTION audit_log_hash_trigger"))
        trigger_create_idx = next(i for i, s in enumerate(statements) if s.startswith("CREATE TRIGGER"))
        assert trigger_fn_idx < trigger_create_idx


class TestModelHashVersion:
    def test_audit_log_model_has_hash_version(self):
        from app.models.audit_log import AuditLog

        column = AuditLog.__table__.columns["hash_version"]
        assert column.nullable is False
        assert column.server_default is not None
        assert "1" in str(column.server_default.arg)
        assert "Hash algorithm" in (column.comment or "")

    def test_create_entry_does_not_set_hash_version(self):
        # Der Trigger ist autoritativ: die App setzt hash_version nie selbst.
        import uuid as uuid_mod

        from app.models.audit_log import AuditLog

        entry = AuditLog.create_entry(
            tenant_id=uuid_mod.uuid4(),
            user_id=None,
            aktion="test",
            entitaet_typ="test",
            entitaet_id=uuid_mod.uuid4(),
        )
        assert entry.hash_version is None
