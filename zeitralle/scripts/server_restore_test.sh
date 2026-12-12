#!/bin/sh
# GoBD restore gate test for TimeStamps Zeiterfassung.
# Restores the newest dump into a disposable postgres:16-alpine container,
# compares row counts of all public tables against the source database and
# verifies the audit hash chain by recomputing the stored hashes for the
# two newest audit_log entries (dispatched per hash_version: v1 legacy
# '|'-framing, v2 canonical JSON framing with alt_wert, Migration
# b2c1d0e5f4a3). Truncation of the dump is detected against the chain-head
# anchor written by server_backup.sh (chain_anchor_YYYYmmdd.json, bound to
# its dump_file name); without a matching anchor that check is skipped.
# Exit 0 = PASS, 1 = FAIL. Cleans up container and volume on every exit path.
#
# Run manually via (the host path MUST be mounted at the same path - the script
# reads /opt/zeiterfassung/data/backups; mounting the repo at /repo silently
# made the first backup run write into the container's throwaway filesystem):
#   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
#     -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
#     sh /opt/zeiterfassung/zeitralle/scripts/server_restore_test.sh

set -u

SRC_CONTAINER="zeiterfassung-db"
TEST_CONTAINER="zeiterfassung-restore-test"
TEST_VOLUME="zeiterfassung-restore-test-pgdata"
DB_USER="zeiterfassung"
DB_NAME="zeiterfassung"
BACKUP_DIR="/opt/zeiterfassung/data/backups"
READY_TIMEOUT=90

cleanup() {
    docker rm -f -v "$TEST_CONTAINER" >/dev/null 2>&1 || true
    docker volume rm "$TEST_VOLUME" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

fail() {
    echo "RESULT: FAIL - $*"
    exit 1
}

# --- 1. Newest dump ---
DUMP=$(ls -1t "$BACKUP_DIR"/zeiterfassung_*.dump 2>/dev/null | head -n 1)
[ -n "$DUMP" ] || fail "no dump found in ${BACKUP_DIR}"
echo "Dump under test: $(basename "$DUMP") ($(stat -c %s "$DUMP" 2>/dev/null || echo '?') bytes)"

# --- 2. Disposable postgres on loopback 5439 ---
cleanup
docker run -d --name "$TEST_CONTAINER" \
    -e POSTGRES_DB="$DB_NAME" \
    -e POSTGRES_USER="$DB_USER" \
    -e POSTGRES_PASSWORD=restore_test_only \
    -p 127.0.0.1:5439:5432 \
    -v "${TEST_VOLUME}:/var/lib/postgresql/data" \
    postgres:16-alpine >/dev/null || fail "cannot start ${TEST_CONTAINER}"

i=0
until docker exec "$TEST_CONTAINER" pg_isready -U "$DB_USER" -d "$DB_NAME" >/dev/null 2>&1; do
    i=$((i+1))
    [ "$i" -ge "$READY_TIMEOUT" ] && fail "test db not ready after ${READY_TIMEOUT}s"
    sleep 1
done

# --- 3. Restore. --disable-triggers keeps stored audit hashes byte-exact:
# the audit_log insert trigger would otherwise recompute current_hash with the
# session timezone of the restore session and break the chain comparison.
docker cp "$DUMP" "$TEST_CONTAINER:/tmp/restore.dump" || fail "docker cp failed"
docker exec "$TEST_CONTAINER" pg_restore -U "$DB_USER" -d "$DB_NAME" \
    --no-owner --no-privileges --disable-triggers /tmp/restore.dump
rc=$?
[ "$rc" -eq 0 ] || fail "pg_restore failed rc=${rc}"

# --- 4. Table list + row counts source vs restore ---
SQL_TABLES="SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
SRC_TABLES=$(docker exec "$SRC_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "$SQL_TABLES") || fail "cannot list source tables"
TST_TABLES=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "$SQL_TABLES") || fail "cannot list restored tables"

if [ "$SRC_TABLES" != "$TST_TABLES" ]; then
    echo "TABLE LIST DIFFERS (source vs restore):"
    echo "$SRC_TABLES" >/tmp/src_tables.$$
    echo "$TST_TABLES" >/tmp/tst_tables.$$
    diff /tmp/src_tables.$$ /tmp/tst_tables.$$ || true
    rm -f /tmp/src_tables.$$ /tmp/tst_tables.$$
    fail "restored schema is missing or has extra tables"
fi

TABLE_COUNT=0
MISMATCH=0
for t in $SRC_TABLES; do
    TABLE_COUNT=$((TABLE_COUNT+1))
    src=$(docker exec "$SRC_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT count(*) FROM public.\"$t\"")
    rst=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT count(*) FROM public.\"$t\"")
    if [ "$src" != "$rst" ]; then
        echo "COUNT-MISMATCH ${t}: source=${src} restored=${rst}"
        MISMATCH=$((MISMATCH+1))
    else
        echo "COUNT-OK ${t}: ${src}"
    fi
done
[ "$MISMATCH" -eq 0 ] || fail "${MISMATCH}/${TABLE_COUNT} tables with row count mismatch"

# --- 5. Audit hash chain spot check (2 newest entries) ---
# Hashes were written with session timezone UTC (postgres:16-alpine default),
# so the recompute forces the same rendering with SET timezone='UTC'.
if printf '%s\n' "$SRC_TABLES" | grep -qx 'audit_log'; then
    AUDIT_N=$(docker exec "$SRC_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT count(*) FROM audit_log") || fail "cannot count audit_log"
    if [ "$AUDIT_N" -eq 0 ]; then
        echo "HASH-SKIP audit_log is empty - nothing to recompute"
    else
        if [ "$AUDIT_N" -ge 2 ]; then EXPECT=2; else EXPECT=$AUDIT_N; fi

        SQL_PROBE_VALS="SET timezone='UTC'; SELECT current_hash FROM audit_log ORDER BY sequence_number DESC LIMIT ${EXPECT}"
        SRC_HASHES=$(docker exec "$SRC_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -q -At -c "$SQL_PROBE_VALS") || fail "cannot read source audit hashes"
        TST_HASHES=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -q -At -c "$SQL_PROBE_VALS") || fail "cannot read restored audit hashes"
        if [ "$SRC_HASHES" = "$TST_HASHES" ]; then
            echo "HASH-TRANSFER-OK stored audit hashes identical in source and restore"
        else
            fail "stored audit hashes differ between source and restore"
        fi

        # Recompute with the algorithm the row was written with. The v2
        # branch only exists if the dump was taken after the v2 migration
        # deployed - gate on the function, not on the rows.
        HAS_V2=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON p.pronamespace = n.oid WHERE p.proname = 'calculate_audit_hash_v2' AND n.nspname = 'public'") || HAS_V2=0
        if [ "$HAS_V2" -ge 1 ]; then
            SQL_PROBE_HASH="SET timezone='UTC'; SELECT CASE WHEN current_hash = CASE WHEN hash_version = 2 THEN calculate_audit_hash_v2(tenant_id, aktion, entitaet_typ, entitaet_id, user_id, alt_wert, neuer_wert, previous_hash, timestamp) ELSE calculate_audit_hash(tenant_id, aktion, entitaet_typ, entitaet_id, user_id, neuer_wert, previous_hash, timestamp) END THEN 'ok' ELSE 'broken' END FROM audit_log ORDER BY sequence_number DESC LIMIT ${EXPECT}"
        else
            SQL_PROBE_HASH="SET timezone='UTC'; SELECT CASE WHEN current_hash = calculate_audit_hash(tenant_id, aktion, entitaet_typ, entitaet_id, user_id, neuer_wert, previous_hash, timestamp) THEN 'ok' ELSE 'broken' END FROM audit_log ORDER BY sequence_number DESC LIMIT ${EXPECT}"
        fi
        # -q is required: the probe starts with "SET timezone", and without -q
        # psql prints the "SET" command tag, which the loop below would count
        # as a broken hash (false FAIL, seen on the first real restore test).
        PROBE=$(docker exec "$TEST_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -q -At -c "$SQL_PROBE_HASH") || fail "hash recompute query failed"
        HASH_OK=0
        HASH_BROKEN=0
        for verdict in $PROBE; do
            if [ "$verdict" = "ok" ]; then
                HASH_OK=$((HASH_OK+1))
            else
                HASH_BROKEN=$((HASH_BROKEN+1))
            fi
        done
        if [ "$HASH_BROKEN" -ne 0 ] || [ "$HASH_OK" -ne "$EXPECT" ]; then
            fail "audit hash recompute: ${HASH_OK}/${EXPECT} ok, ${HASH_BROKEN} broken"
        fi
        echo "HASH-CHAIN-OK ${HASH_OK}/${EXPECT} recomputed hashes match stored current_hash"
    fi
else
    echo "HASH-SKIP audit_log not present in schema"
fi

# --- 6. Chain anchor comparison (truncation guard) ---
# server_backup.sh captures the per-tenant chain head BEFORE the dump, so
# the restored state must be >= the anchor: missing tenant, lower head
# sequence or lower entry count = truncation; equal sequence with a
# different head hash = tampering. A higher restored head is fine (rows
# appended between anchor capture and dump snapshot).
ANCHOR_FILE=""
for a in "$BACKUP_DIR"/chain_anchor_*.json; do
    [ -e "$a" ] || continue
    if grep -q "\"dump_file\": \"$(basename "$DUMP")\"" "$a"; then
        ANCHOR_FILE="$a"
        break
    fi
done

if [ -z "$ANCHOR_FILE" ]; then
    echo "ANCHOR-SKIP no chain anchor bound to $(basename "$DUMP") (old backup or anchor support not deployed)"
else
    echo "Anchor under test: $(basename "$ANCHOR_FILE")"
    docker cp "$ANCHOR_FILE" "$TEST_CONTAINER:/tmp/anchor.json" || fail "cannot copy anchor into test container"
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
            anchor_tenant=${line%%|*}
            anchor_verdict=${line#*|}
            if [ "$anchor_verdict" = "ok" ]; then
                echo "ANCHOR-OK tenant=${anchor_tenant}"
            else
                echo "ANCHOR-FAIL tenant=${anchor_tenant}: ${anchor_verdict}"
                ANCHOR_BAD=$((ANCHOR_BAD+1))
            fi
        done <<EOF
$ANCHOR_VERDICTS
EOF
        [ "$ANCHOR_BAD" -eq 0 ] || fail "chain anchor mismatch: ${ANCHOR_BAD} tenant(s) truncated or tampered vs backup anchor"
    fi
fi

echo "RESULT: PASS tables=${TABLE_COUNT} row_mismatches=0 dump=$(basename "$DUMP")"
exit 0
