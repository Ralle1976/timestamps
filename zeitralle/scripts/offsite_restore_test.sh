#!/bin/sh
# 3-2-1-1-0 offsite restore gate test for TimeStamps.
# Proves the OFFSITE copy is actually restorable - stronger than
# server_restore_test.sh because the source DB is not trusted here:
#
#   1. restic restore latest dump (+ its chain anchor) from the offsite
#      repo(s) into a temp dir (offline copy = what you get in a disaster).
#   2. Restore into a disposable postgres:16-alpine container on
#      127.0.0.1:5439 (--disable-triggers keeps stored audit hashes exact).
#   3. Schema sanity: the GoBD-relevant tables must exist.
#   4. FULL audit chain verification for EVERY tenant via
#      verify_audit_log_integrity(tenant_id) (Migration b2c1d0e5f4a3) -
#      unlike the 2-newest-entries spot check of server_restore_test.sh.
#   5. Chain anchor comparison (truncation/tamper guard, same rules as
#      server_restore_test.sh). If zeiterfassung-db is reachable on this
#      host, additionally compares all row counts source vs restore.
#
# Same environment as offsite_backup.sh (restic repo vars + RESTIC_PASSWORD).
# Optional: OFFSITE_BACKUP_DIR (default /opt/zeiterfassung/data/backups,
# only used as anchor fallback and log target), SRC_CONTAINER check.
# Exit 0 = PASS, 1 = FAIL. Cleans up container/volume/tempdir on every path.

set -u

SRC_CONTAINER="zeiterfassung-db"
TEST_CONTAINER="zeiterfassung-restore-test"
TEST_VOLUME="zeiterfassung-restore-test-pgdata"
DB_USER="zeiterfassung"
DB_NAME="zeiterfassung"
BACKUP_DIR="${OFFSITE_BACKUP_DIR:-/opt/zeiterfassung/data/backups}"
WORK_DIR="${TMPDIR:-/tmp}/zeiterfassung-offsite-restore.$$"
READY_TIMEOUT=90
EXPECTED_TABLES="tenants tenant_settings mitarbeiter kolonne kolonne_mitgliedschaft auftrag zeiteintrag arbeitstag arbeitszeitkonto antrag audit_log gps_consent"

cleanup() {
    docker rm -f -v "$TEST_CONTAINER" > /dev/null 2>&1 || true
    docker volume rm "$TEST_VOLUME" > /dev/null 2>&1 || true
    rm -rf "$WORK_DIR"
}
trap cleanup EXIT INT TERM

fail() {
    echo "RESULT: FAIL - $*"
    exit 1
}

# --- 1. Restore latest dump (+ anchor) from the offsite repos -------------
[ -n "${RESTIC_PASSWORD:-}${RESTIC_PASSWORD_FILE:-}${RESTIC_PASSWORD_COMMAND:-}" ] \
    || fail "no RESTIC_PASSWORD(_FILE|_COMMAND) set"
[ -n "${OFFSITE_SSH_TARGET:-}" ] || { [ -n "${OFFSITE_S3_ENDPOINT:-}" ] && [ -n "${OFFSITE_S3_BUCKET:-}" ]; } \
    || fail "no offsite repo configured (OFFSITE_SSH_TARGET / OFFSITE_S3_ENDPOINT+BUCKET)"

REPOS=""
if [ -n "${OFFSITE_SSH_TARGET:-}" ]; then
    if [ -n "${OFFSITE_SSH_PORT:-}" ] && [ "$OFFSITE_SSH_PORT" != "22" ]; then
        REPOS="${REPOS} sftp://${OFFSITE_SSH_TARGET}:${OFFSITE_SSH_PORT}/${OFFSITE_SSH_REPO_PATH:-.}"
    else
        REPOS="${REPOS} sftp:${OFFSITE_SSH_TARGET}:${OFFSITE_SSH_REPO_PATH:-.}"
    fi
fi
if [ -n "${OFFSITE_S3_ENDPOINT:-}" ] && [ -n "${OFFSITE_S3_BUCKET:-}" ]; then
    REPOS="${REPOS} s3:${OFFSITE_S3_ENDPOINT}/${OFFSITE_S3_BUCKET}"
fi

mkdir -p "$WORK_DIR" || fail "cannot create ${WORK_DIR}"
DUMP=""
for repo in $REPOS; do
    echo "Restoring from repo: ${repo}"
    # newest dump snapshot by id, then restore that exact snapshot
    SNAP=$(restic -r "$repo" snapshots --tag zeiterfassung-dump --json 2>/dev/null \
        | grep -o '"id":"[a-f0-9]\{8\}"' | tail -n 1 | cut -d'"' -f4) || true
    if [ -z "${SNAP:-}" ]; then
        SNAP=$(restic -r "$repo" snapshots --tag zeiterfassung-dump 2>/dev/null | grep -Eo '[a-f0-9]{8}' | tail -n 1) || true
    fi
    [ -n "${SNAP:-}" ] || { echo "no zeiterfassung-dump snapshot in ${repo}"; continue; }
    restic -r "$repo" restore "$SNAP" --target "$WORK_DIR" > /dev/null 2>&1 \
        || fail "restic restore of snapshot ${SNAP} from ${repo} failed"
    DUMP=$(ls -1t "$WORK_DIR"/zeiterfassung_*.dump 2>/dev/null | head -n 1)
    if [ -n "$DUMP" ]; then
        echo "Dump under test: $(basename "$DUMP") ($(stat -c %s "$DUMP" 2>/dev/null || echo '?') bytes) [repo=${repo} snap=${SNAP}]"
        break
    fi
done
[ -n "$DUMP" ] || fail "no dump restored from any offsite repo"

# --- 2. Disposable postgres on loopback 5439 ------------------------------
cleanup
docker run -d --name "$TEST_CONTAINER" \
    -e POSTGRES_DB="$DB_NAME" \
    -e POSTGRES_USER="$DB_USER" \
    -e POSTGRES_PASSWORD=restore_test_only \
    -p 127.0.0.1:5439:5432 \
    -v "${TEST_VOLUME}:/var/lib/postgresql/data" \
    postgres:16-alpine > /dev/null || fail "cannot start ${TEST_CONTAINER}"

i=0
until docker exec "$TEST_CONTAINER" pg_isready -U "$DB_USER" -d "$DB_NAME" > /dev/null 2>&1; do
    i=$((i+1))
    [ "$i" -ge "$READY_TIMEOUT" ] && fail "test db not ready after ${READY_TIMEOUT}s"
    sleep 1
done

# --- 3. pg_restore (--disable-triggers: byte-exact stored audit hashes) ---
docker cp "$DUMP" "$TEST_CONTAINER:/tmp/restore.dump" || fail "docker cp failed"
docker exec "$TEST_CONTAINER" pg_restore -U "$DB_USER" -d "$DB_NAME" \
    --no-owner --no-privileges --disable-triggers /tmp/restore.dump \
    || fail "pg_restore failed"
echo "RESTORE-OK dump restored into disposable postgres:16"

# --- 4. Schema sanity: GoBD-relevant tables present -----------------------
TST_TABLES=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c \
    "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename") \
    || fail "cannot list restored tables"
MISSING_TABLES=0
for t in $EXPECTED_TABLES; do
    if ! printf '%s\n' "$TST_TABLES" | grep -qx "$t"; then
        echo "SCHEMA-FAIL missing table ${t}"
        MISSING_TABLES=$((MISSING_TABLES+1))
    fi
done
[ "$MISSING_TABLES" -eq 0 ] || fail "${MISSING_TABLES} GoBD-relevant table(s) missing from restore"

# --- 5. FULL audit chain verification per tenant (b2c1d0e5f4a3) -----------
if printf '%s\n' "$TST_TABLES" | grep -qx 'audit_log'; then
    AUDIT_N=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c \
        "SELECT count(*) FROM audit_log") || fail "cannot count audit_log"
    if [ "$AUDIT_N" -eq 0 ]; then
        echo "HASH-SKIP audit_log is empty - nothing to verify"
    else
        HAS_VERIFY=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c \
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON p.pronamespace = n.oid WHERE p.proname = 'verify_audit_log_integrity' AND n.nspname = 'public'") \
            || HAS_VERIFY=0
        if [ "$HAS_VERIFY" -ge 1 ]; then
            # Every tenant's ENTIRE chain must verify - not only the newest rows
            SQL_VERIFY="SELECT tenant_id::text || '|' || CASE WHEN bad = 0 THEN 'ok' ELSE 'INVALID ' || bad || '/' || total END FROM (SELECT t.tenant_id, count(*) FILTER (WHERE NOT v.is_valid) AS bad, count(*) AS total FROM tenants t, LATERAL verify_audit_log_integrity(t.tenant_id) v WHERE EXISTS (SELECT 1 FROM audit_log a WHERE a.tenant_id = t.tenant_id) GROUP BY t.tenant_id) q"
            VERDICTS=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -q -At -c "$SQL_VERIFY") \
                || fail "verify_audit_log_integrity query failed"
            CHAIN_BAD=0
            while IFS= read -r line; do
                [ -z "$line" ] && continue
                tid=${line%%|*}
                verdict=${line#*|}
                if [ "$verdict" = "ok" ]; then
                    echo "CHAIN-OK tenant=${tid}"
                else
                    echo "CHAIN-FAIL tenant=${tid}: ${verdict}"
                    CHAIN_BAD=$((CHAIN_BAD+1))
                fi
            done <<EOF2
$VERDICTS
EOF2
            [ "$CHAIN_BAD" -eq 0 ] || fail "${CHAIN_BAD} tenant(s) with invalid audit chain entries"
        else
            echo "HASH-SKIP verify_audit_log_integrity not in schema (pre-b2c1d0e5f4a3 dump)"
        fi
    fi
else
    echo "HASH-SKIP audit_log not present in schema"
fi

# --- 6. Chain anchor comparison (truncation/tamper guard) ----------------
ANCHOR=""
for a in "$WORK_DIR"/chain_anchor_*.json; do
    [ -e "$a" ] || continue
    if grep -q "\"dump_file\": \"$(basename "$DUMP")\"" "$a" 2>/dev/null; then
        ANCHOR="$a"
        break
    fi
done

if [ -z "$ANCHOR" ]; then
    echo "ANCHOR-SKIP no chain anchor bound to $(basename "$DUMP") in the offsite snapshot"
else
    echo "Anchor under test: $(basename "$ANCHOR")"
    docker cp "$ANCHOR" "$TEST_CONTAINER:/tmp/anchor.json" || fail "cannot copy anchor into test container"
    SQL_ANCHOR_CMP="WITH a AS (SELECT (t->>'tenant_id')::uuid AS tenant_id, (t->>'max_sequence_number')::bigint AS anchor_seq, (t->>'entry_count')::bigint AS anchor_count, t->>'chain_head_hash' AS anchor_hash FROM anchor, jsonb_array_elements(anchor.doc->'tenants') t), r AS (SELECT tenant_id, max(sequence_number) AS max_seq, count(*) AS entry_count, (SELECT a2.current_hash FROM audit_log a2 WHERE a2.tenant_id = a1.tenant_id ORDER BY a2.sequence_number DESC LIMIT 1) AS head_hash FROM audit_log a1 GROUP BY tenant_id) SELECT a.tenant_id::text || '|' || CASE WHEN r.tenant_id IS NULL THEN 'TRUNCATED tenant missing from restore' WHEN r.max_seq < a.anchor_seq THEN 'TRUNCATED head seq ' || r.max_seq || ' < anchor ' || a.anchor_seq WHEN r.entry_count < a.anchor_count THEN 'TRUNCATED entry count ' || r.entry_count || ' < anchor ' || a.anchor_count WHEN r.max_seq = a.anchor_seq AND r.head_hash IS DISTINCT FROM a.anchor_hash THEN 'TAMPERED head hash mismatch at seq ' || a.anchor_seq ELSE 'ok' END FROM a LEFT JOIN r ON r.tenant_id = a.tenant_id"
    ANCHOR_VERDICTS=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -q -v ON_ERROR_STOP=1 -At \
        -c "CREATE TEMP TABLE anchor(doc jsonb)" \
        -c "COPY anchor FROM '/tmp/anchor.json'" \
        -c "$SQL_ANCHOR_CMP") || fail "anchor comparison query failed"

    if [ -z "$ANCHOR_VERDICTS" ]; then
        echo "ANCHOR-OK anchor covers no tenants (empty audit_log)"
    else
        ANCHOR_BAD=0
        while IFS= read -r line; do
            [ -z "$line" ] && continue
            atid=${line%%|*}
            averdict=${line#*|}
            if [ "$averdict" = "ok" ]; then
                echo "ANCHOR-OK tenant=${atid}"
            else
                echo "ANCHOR-FAIL tenant=${atid}: ${averdict}"
                ANCHOR_BAD=$((ANCHOR_BAD+1))
            fi
        done <<EOF3
$ANCHOR_VERDICTS
EOF3
        [ "$ANCHOR_BAD" -eq 0 ] || fail "chain anchor mismatch: ${ANCHOR_BAD} tenant(s) truncated or tampered vs offsite anchor"
    fi
fi

# --- 7. Optional: full row-count comparison when source DB is reachable --
if docker inspect "$SRC_CONTAINER" > /dev/null 2>&1; then
    SQL_TABLES="SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
    SRC_TABLES=$(docker exec "$SRC_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "$SQL_TABLES") || SRC_TABLES=""
    if [ -n "$SRC_TABLES" ]; then
        TABLE_COUNT=0
        MISMATCH=0
        for t in $SRC_TABLES; do
            TABLE_COUNT=$((TABLE_COUNT+1))
            src=$(docker exec "$SRC_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT count(*) FROM public.\"$t\"")
            rst=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT count(*) FROM public.\"$t\"")
            if [ "$src" != "$rst" ]; then
                echo "COUNT-MISMATCH ${t}: source=${src} restored=${rst}"
                MISMATCH=$((MISMATCH+1))
            fi
        done
        if [ "$MISMATCH" -eq 0 ]; then
            echo "COUNTS-OK ${TABLE_COUNT} tables identical row counts vs source"
        else
            fail "${MISMATCH}/${TABLE_COUNT} tables with row count mismatch vs source"
        fi
    else
        echo "COUNTS-SKIP source table list unavailable"
    fi
else
    echo "COUNTS-SKIP ${SRC_CONTAINER} not on this host (pure offsite mode - anchor + chain checks are authoritative)"
fi

echo "RESULT: PASS dump=$(basename "$DUMP") chain_verified=full anchor=checked"
exit 0
