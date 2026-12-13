"""audit_log hash-chain v2: hash_version, canonical JSON framing, UTC epoch, fork lock

Revision ID: b2c1d0e5f4a3
Revises: f4a3b2c1d0e5
Create Date: 2026-11-23

Haertung des Audit-Hash-Chain (Nachfolger von
backend/migrations/base_sql/20250119_006_immutable_audit_log.sql):

- hash_version-Spalte: Alt-Rows bleiben v1, historische Hashes werden NICHT
  neu geschrieben (KEIN Genesis-Reset - Beweiskraft bleibt unangetastet).
- calculate_audit_hash_v2: bindet alt_wert ein, nutzt injektives kanonisches
  JSON-Framing (jsonb_build_object statt '|'-Verkettung - Delimiter innerhalb
  von Werten koennen keine Kollisionen mehr erzeugen) und einen UTC-Epoch-
  Zeitstempel (unabhaengig von der session TimeZone).
- Trigger: neue Rows erhalten hash_version=2; previous_hash kommt weiter vom
  Vorgaenger, die Chain laeuft ueber die Versionsgrenze hinweg. NEU: per
  Tenant serialisierter Chain-Head-Read via pg_advisory_xact_lock (Fix fuer
  Fork-Risk bei concurrent INSERTs).
- verify_audit_log_integrity: dispatcht pro Row nach hash_version, UTC-
  Normalisierung beim v1-Nachrechnen, und fixt den RECORD-vs-TEXT-Vergleich
  aus 006 (v_prev_entry galt als Scalar, ist aber ein RECORD). Die
  Output-Spalte "timestamp" ist quoted: PG16 verwirft den nacken Typnamen
  als OUT-Label - die 006-Funktion konnte auf dem Deploy-Ziel (postgres:16)
  nie erzeugt werden. Fuer Konsumenten (SELECT ... timestamp FROM verify...)
  bleibt die Spalte unverändert.
- audit_log_health_check: zaehlt v1/v2 getrennt.

Design-Entscheidung (Minimax-Zweitmeinung, verbindlich): KEIN HMAC. Die App
verbindet als Superuser/DBO - ein in der DB oder App liegender HMAC-Key
waere fuer denselben Angreifer lesbar (Security-Theater). Substanz kommt
stattdessen durch v2-Bindung + Chain-Anker im Backup (Trunkierungsschutz).

Die SQL-Statements liegen als Modul-Konstanten, damit tests/unit/
test_audit_hash_v2.py die SQL-Form asserten kann, ohne eine DB zu brauchen.
"""
from typing import List, Tuple

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2c1d0e5f4a3"
down_revision: str = "f4a3b2c1d0e5"
branch_labels = None
depends_on = None

# --- Upgrade-SQL: jede Konstante ist GENAU EIN Statement (asyncpg erlaubt
# keine Multi-Statement-Prepares; op.execute je Statement aufrufen).

SQL_EXTENSION = """
CREATE EXTENSION IF NOT EXISTS pgcrypto
"""

SQL_COLUMNS = """
ALTER TABLE audit_log
ADD COLUMN IF NOT EXISTS previous_hash TEXT,
ADD COLUMN IF NOT EXISTS current_hash TEXT,
ADD COLUMN IF NOT EXISTS sequence_number BIGSERIAL UNIQUE,
ADD COLUMN IF NOT EXISTS signature TEXT,
ADD COLUMN IF NOT EXISTS hash_version SMALLINT NOT NULL DEFAULT 1
"""

SQL_INDEX_SEQUENCE = """
CREATE INDEX IF NOT EXISTS idx_audit_log_sequence
ON audit_log(tenant_id, sequence_number DESC)
"""

SQL_INDEX_HASH = """
CREATE INDEX IF NOT EXISTS idx_audit_log_hash ON audit_log(current_hash)
"""

# v1-Funktion calculate_audit_hash wird bewusst NICHT angefasst.
SQL_HASH_V2 = """
CREATE OR REPLACE FUNCTION calculate_audit_hash_v2(
    p_tenant_id UUID,
    p_aktion TEXT,
    p_entitaet_typ TEXT,
    p_entitaet_id UUID,
    p_user_id UUID,
    p_alt_wert JSONB,
    p_neuer_wert JSONB,
    p_previous_hash TEXT,
    p_timestamp TIMESTAMPTZ
) RETURNS TEXT AS $$
DECLARE
    v_payload TEXT;
BEGIN
    -- Injectives kanonisches JSON-Framing: feste Schluessel, jsonb
    -- normalisiert die Schluesselreihenfolge, NULLs werden als JSON null
    -- gerendert. Anders als die v1-'|'-Verkettung koennen Delimiter in
    -- Werten keine Kollisionen erzeugen.
    -- Epoch-Sekunden (UTC) statt ::TEXT: unabhaengig von der session
    -- TimeZone bei INSERT und VERIFY.
    v_payload := jsonb_build_object(
        'tenant_id',     p_tenant_id,
        'aktion',        p_aktion,
        'entitaet_typ',  p_entitaet_typ,
        'entitaet_id',   p_entitaet_id,
        'user_id',       p_user_id,
        'alt_wert',      p_alt_wert,
        'neuer_wert',    p_neuer_wert,
        'previous_hash', COALESCE(p_previous_hash, 'GENESIS'),
        'epoch',         extract(epoch FROM p_timestamp AT TIME ZONE 'UTC')::bigint
    )::TEXT;

    RETURN encode(digest(v_payload, 'sha256'), 'hex');
END;
$$ LANGUAGE plpgsql IMMUTABLE
"""

SQL_DROP_VERIFY = """
DROP FUNCTION IF EXISTS verify_audit_log_integrity(p_tenant_id UUID)
"""

SQL_DROP_HEALTH = """
DROP FUNCTION IF EXISTS audit_log_health_check(p_tenant_id UUID)
"""

SQL_TRIGGER_FN = """
CREATE OR REPLACE FUNCTION audit_log_hash_trigger()
RETURNS TRIGGER AS $$
DECLARE
    v_previous_hash TEXT;
BEGIN
    -- Fork-Fix: Chain-Head-Read und INSERT muessen pro Tenant serialisiert
    -- sein, sonst koennen zwei concurrent INSERTs denselben Head lesen und
    -- dieselbe previous_hash teilen. Xact-Lock gilt bis Commit.
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id::text, 0));

    -- Chain ueber Versionsgrenzen: previous_hash kommt vom Vorgaenger,
    -- gleichgueltig dessen hash_version.
    SELECT current_hash INTO v_previous_hash
    FROM audit_log
    WHERE tenant_id = NEW.tenant_id
    ORDER BY sequence_number DESC
    LIMIT 1;

    NEW.previous_hash := COALESCE(v_previous_hash, 'GENESIS');
    NEW.hash_version := 2;
    NEW.current_hash := calculate_audit_hash_v2(
        NEW.tenant_id,
        NEW.aktion,
        NEW.entitaet_typ,
        NEW.entitaet_id,
        NEW.user_id,
        NEW.alt_wert,
        NEW.neuer_wert,
        NEW.previous_hash,
        NEW.timestamp
    );

    RETURN NEW;
END;
$$ LANGUAGE plpgsql
"""

SQL_TRIGGER_DROP = """
DROP TRIGGER IF EXISTS audit_log_hash_before_insert ON audit_log
"""

SQL_TRIGGER_CREATE = """
CREATE TRIGGER audit_log_hash_before_insert
BEFORE INSERT ON audit_log
FOR EACH ROW
EXECUTE FUNCTION audit_log_hash_trigger()
"""

SQL_VERIFY = """
CREATE FUNCTION verify_audit_log_integrity(p_tenant_id UUID)
RETURNS TABLE(
    entry_id UUID,
    sequence_num BIGINT,
    hash_version SMALLINT,
    is_valid BOOLEAN,
    error_message TEXT,
    -- "timestamp" quoted: PG16 verwirft den nacken Typnamen als OUT-Label -
    -- die 006-Version dieser Funktion konnte auf PG16 nie erzeugt werden
    -- (Pre-existing Bug). Quoted identisch fuer alle Konsumenten.
    "timestamp" TIMESTAMPTZ
) AS $$
DECLARE
    v_record RECORD;
    v_calculated_hash TEXT;
    v_prev_entry RECORD;
BEGIN
    -- v1-Digests enthalten p_timestamp::TEXT mit der TimeZone der
    -- schreibenden Session. Nachrechnen unter UTC (Server-Default,
    -- postgres:16-alpine) macht die v1-Verifikation deterministisch;
    -- v2 ist per Epoch-Design TZ-unabhaengig. Local=true: gilt nur bis
    -- Transaktionsende.
    PERFORM set_config('timezone', 'UTC', true);

    FOR v_record IN
        SELECT * FROM audit_log
        WHERE tenant_id = p_tenant_id
        ORDER BY sequence_number ASC
    LOOP
        -- Hash mit dem Algorithmus nachrechnen, mit dem die Row
        -- geschrieben wurde.
        IF v_record.hash_version = 2 THEN
            v_calculated_hash := calculate_audit_hash_v2(
                v_record.tenant_id,
                v_record.aktion,
                v_record.entitaet_typ,
                v_record.entitaet_id,
                v_record.user_id,
                v_record.alt_wert,
                v_record.neuer_wert,
                v_record.previous_hash,
                v_record.timestamp
            );
        ELSIF v_record.hash_version = 1 THEN
            v_calculated_hash := calculate_audit_hash(
                v_record.tenant_id,
                v_record.aktion,
                v_record.entitaet_typ,
                v_record.entitaet_id,
                v_record.user_id,
                v_record.neuer_wert,
                v_record.previous_hash,
                v_record.timestamp
            );
        ELSE
            -- Unbekannte Version laut markieren statt still als v1 zu
            -- verifizieren.
            entry_id := v_record.id;
            sequence_num := v_record.sequence_number;
            hash_version := v_record.hash_version;
            "timestamp" := v_record.timestamp;
            is_valid := false;
            error_message := 'UNKNOWN HASH_VERSION ' || v_record.hash_version::TEXT;
            RETURN NEXT;
            CONTINUE;
        END IF;

        entry_id := v_record.id;
        sequence_num := v_record.sequence_number;
        hash_version := v_record.hash_version;
        "timestamp" := v_record.timestamp;

        -- Pruefung 1: Hash-Integritaet
        IF v_calculated_hash != v_record.current_hash THEN
            is_valid := false;
            error_message := 'TAMPERING DETECTED! Hash mismatch - Entry was modified.';
            RETURN NEXT;
            CONTINUE;
        END IF;

        -- Pruefung 2: Chain-Integritaet. v_prev_entry ist ein RECORD - der
        -- 006-Vergleich (record != text) warf zur Laufzeit einen Fehler;
        -- korrekt ist der Zugriff auf das Feld v_prev_entry.current_hash.
        IF v_record.previous_hash != 'GENESIS' THEN
            SELECT current_hash INTO v_prev_entry
            FROM audit_log
            WHERE tenant_id = p_tenant_id
              AND sequence_number < v_record.sequence_number
            ORDER BY sequence_number DESC
            LIMIT 1;

            IF v_prev_entry IS NULL
               OR v_prev_entry.current_hash != v_record.previous_hash THEN
                is_valid := false;
                error_message := 'CHAIN BROKEN! previous_hash does not match previous entry.';
                RETURN NEXT;
                CONTINUE;
            END IF;
        END IF;

        is_valid := true;
        error_message := NULL;
        RETURN NEXT;
    END LOOP;
END;
$$ LANGUAGE plpgsql
"""

SQL_HEALTH = """
CREATE FUNCTION audit_log_health_check(p_tenant_id UUID)
RETURNS TABLE(
    total_entries BIGINT,
    valid_entries BIGINT,
    invalid_entries BIGINT,
    integrity_percentage NUMERIC,
    v1_entries BIGINT,
    v2_entries BIGINT,
    v1_valid_entries BIGINT,
    v2_valid_entries BIGINT
) AS $$
DECLARE
    v_total BIGINT;
    v_valid BIGINT;
    v_v2_total BIGINT;
    v_v2_valid BIGINT;
BEGIN
    SELECT COUNT(*),
           COUNT(*) FILTER (WHERE hash_version = 2)
    INTO v_total, v_v2_total
    FROM audit_log
    WHERE tenant_id = p_tenant_id;

    SELECT COUNT(*) FILTER (WHERE is_valid),
           COUNT(*) FILTER (WHERE is_valid AND hash_version = 2)
    INTO v_valid, v_v2_valid
    FROM verify_audit_log_integrity(p_tenant_id);

    total_entries := v_total;
    valid_entries := v_valid;
    invalid_entries := v_total - v_valid;
    v1_entries := v_total - v_v2_total;
    v2_entries := v_v2_total;
    v1_valid_entries := v_valid - v_v2_valid;
    v2_valid_entries := v_v2_valid;
    integrity_percentage := CASE
        WHEN v_total > 0 THEN ROUND((v_valid::NUMERIC / v_total::NUMERIC) * 100, 2)
        ELSE 100.00
    END;

    RETURN NEXT;
END;
$$ LANGUAGE plpgsql
"""

SQL_COMMENT_V2 = """
COMMENT ON FUNCTION calculate_audit_hash_v2(uuid, text, text, uuid, uuid, jsonb, jsonb, text, timestamptz) IS
'v2: injektives JSON-Framing inkl. alt_wert, UTC-Epoch (hash_version=2)'
"""

SQL_COMMENT_VERIFY = """
COMMENT ON FUNCTION verify_audit_log_integrity(uuid) IS
'Dispatcht pro Row nach hash_version (v1/v2); UTC-Normalisierung; Chain-Check via v_prev_entry.current_hash'
"""

SQL_COMMENT_HEALTH = """
COMMENT ON FUNCTION audit_log_health_check(uuid) IS
'Health-Check mit getrennten v1/v2-Zaehlungen'
"""

_UPGRADE_STATEMENTS: Tuple[str, ...] = (
    SQL_EXTENSION,
    SQL_COLUMNS,
    SQL_INDEX_SEQUENCE,
    SQL_INDEX_HASH,
    SQL_HASH_V2,
    SQL_DROP_VERIFY,
    SQL_DROP_HEALTH,
    SQL_TRIGGER_FN,
    SQL_TRIGGER_DROP,
    SQL_TRIGGER_CREATE,
    SQL_VERIFY,
    SQL_HEALTH,
    SQL_COMMENT_V2,
    SQL_COMMENT_VERIFY,
    SQL_COMMENT_HEALTH,
)


def upgrade_statements() -> List[str]:
    """Upgrade-SQL in Ausfuehrungsreihenfolge (Nutzt auch das Integration-Test-Bootstrap)."""
    return list(_UPGRADE_STATEMENTS)


def _execute(statement: str) -> None:
    # exec_driver_sql statt op.execute: op.execute koerziert Strings nach
    # text() und parst ':name' als Bind-Param - plpgsql-Zuweisungen (':=')
    # wuerden auf asyncpg als Syntaxfehler enden. exec_driver_sql reicht
    # das Statement roh an den Treiber durch.
    op.get_bind().exec_driver_sql(statement)


def upgrade() -> None:
    for statement in _UPGRADE_STATEMENTS:
        _execute(statement)


def downgrade() -> None:
    """Rekonstruiert den 006-Stand (v1-Trigger, v1-Verifikation).

    ACHTUNG: nur sicher, solange noch KEINE v2-Rows geschrieben wurden.
    Nach einem Downgrade rechnet verify v1 nach - v2-Rows wuerden als
    TAMPERING markiert. hash_version wird gedroppt; die historischen
    v1-Hashes bleiben unangetastet.
    """
    _execute(SQL_TRIGGER_DROP)
    _execute(_DOWNGRADE_TRIGGER_FN)
    _execute(SQL_TRIGGER_CREATE)
    _execute("DROP FUNCTION IF EXISTS audit_log_health_check(p_tenant_id UUID)")
    _execute("DROP FUNCTION IF EXISTS verify_audit_log_integrity(p_tenant_id UUID)")
    _execute("DROP FUNCTION IF EXISTS calculate_audit_hash_v2(uuid, text, text, uuid, uuid, jsonb, jsonb, text, timestamptz)")
    _execute(_DOWNGRADE_VERIFY)
    _execute(_DOWNGRADE_HEALTH)
    _execute("ALTER TABLE audit_log DROP COLUMN IF EXISTS hash_version")


# 006-Trigger (v1) - unverändert rekonstruiert.
_DOWNGRADE_TRIGGER_FN = """
CREATE OR REPLACE FUNCTION audit_log_hash_trigger()
RETURNS TRIGGER AS $$
DECLARE
    v_previous_hash TEXT;
BEGIN
    SELECT current_hash INTO v_previous_hash
    FROM audit_log
    WHERE tenant_id = NEW.tenant_id
    ORDER BY sequence_number DESC
    LIMIT 1;

    NEW.previous_hash := COALESCE(v_previous_hash, 'GENESIS');
    NEW.current_hash := calculate_audit_hash(
        NEW.tenant_id,
        NEW.aktion,
        NEW.entitaet_typ,
        NEW.entitaet_id,
        NEW.user_id,
        NEW.neuer_wert,
        NEW.previous_hash,
        NEW.timestamp
    );

    RETURN NEW;
END;
$$ LANGUAGE plpgsql
"""

# 006-Verifikation, ohne hash_version-Dispatch - der RECORD-vs-TEXT-Bug
# aus 006 wird hier NICHT wieder eingefuehrt. "timestamp" quoted (PG16).
_DOWNGRADE_VERIFY = """
CREATE FUNCTION verify_audit_log_integrity(p_tenant_id UUID)
RETURNS TABLE(
    entry_id UUID,
    sequence_num BIGINT,
    is_valid BOOLEAN,
    error_message TEXT,
    "timestamp" TIMESTAMPTZ
) AS $$
DECLARE
    v_record RECORD;
    v_calculated_hash TEXT;
    v_prev_entry RECORD;
BEGIN
    PERFORM set_config('timezone', 'UTC', true);

    FOR v_record IN
        SELECT * FROM audit_log
        WHERE tenant_id = p_tenant_id
        ORDER BY sequence_number ASC
    LOOP
        v_calculated_hash := calculate_audit_hash(
            v_record.tenant_id,
            v_record.aktion,
            v_record.entitaet_typ,
            v_record.entitaet_id,
            v_record.user_id,
            v_record.neuer_wert,
            v_record.previous_hash,
            v_record.timestamp
        );

        entry_id := v_record.id;
        sequence_num := v_record.sequence_number;
        "timestamp" := v_record.timestamp;

        IF v_calculated_hash != v_record.current_hash THEN
            is_valid := false;
            error_message := 'TAMPERING DETECTED! Hash mismatch - Entry was modified.';
            RETURN NEXT;
            CONTINUE;
        END IF;

        IF v_record.previous_hash != 'GENESIS' THEN
            SELECT current_hash INTO v_prev_entry
            FROM audit_log
            WHERE tenant_id = p_tenant_id
              AND sequence_number < v_record.sequence_number
            ORDER BY sequence_number DESC
            LIMIT 1;

            IF v_prev_entry IS NULL
               OR v_prev_entry.current_hash != v_record.previous_hash THEN
                is_valid := false;
                error_message := 'CHAIN BROKEN! previous_hash does not match previous entry.';
                RETURN NEXT;
                CONTINUE;
            END IF;
        END IF;

        is_valid := true;
        error_message := NULL;
        RETURN NEXT;
    END LOOP;
END;
$$ LANGUAGE plpgsql
"""

_DOWNGRADE_HEALTH = """
CREATE FUNCTION audit_log_health_check(p_tenant_id UUID)
RETURNS TABLE(
    total_entries BIGINT,
    valid_entries BIGINT,
    invalid_entries BIGINT,
    integrity_percentage NUMERIC
) AS $$
DECLARE
    v_total BIGINT;
    v_valid BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_total
    FROM audit_log
    WHERE tenant_id = p_tenant_id;

    SELECT COUNT(*) INTO v_valid
    FROM verify_audit_log_integrity(p_tenant_id)
    WHERE is_valid = true;

    total_entries := v_total;
    valid_entries := v_valid;
    invalid_entries := v_total - v_valid;
    integrity_percentage := CASE
        WHEN v_total > 0 THEN ROUND((v_valid::NUMERIC / v_total::NUMERIC) * 100, 2)
        ELSE 100.00
    END;

    RETURN NEXT;
END;
$$ LANGUAGE plpgsql
"""
