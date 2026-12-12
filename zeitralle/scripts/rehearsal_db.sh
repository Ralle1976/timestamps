#!/bin/sh
# Rehearsal database for TimeStamps: restores the newest dump (or the dump
# given as $1) into a kept postgres:16-alpine container on the compose
# network, so a migration and the e2e smoke run against a copy of production
# before they touch production.
#
# The container carries throwaway passwords only and publishes no port:
#   owner zeiterfassung / rehearsal_only
#   app role zeitralle_app: created by harden_db_role.sh with
#     REHEARSAL=1 DB_CONTAINER=zeiterfassung-rehearsal-db
#
# Run via (the host path MUST be mounted at the same path, see
# server_backup.sh):
#   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
#     -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
#     sh /opt/zeiterfassung/zeitralle/scripts/rehearsal_db.sh [dump-file]
# Remove it afterwards: docker rm -f -v zeiterfassung-rehearsal-db

set -u

REHEARSAL_CONTAINER="zeiterfassung-rehearsal-db"
COMPOSE_NETWORK="zeitralle_default"
DB_USER="zeiterfassung"
DB_NAME="zeiterfassung"
BACKUP_DIR="/opt/zeiterfassung/data/backups"
READY_TIMEOUT=90

fail() {
    echo "rehearsal_db: FAILED - $*"
    exit 1
}

# --- 1. Dump to rehearse with ---
DUMP="${1:-$(ls -1t "$BACKUP_DIR"/zeiterfassung_*.dump 2>/dev/null | head -n 1)}"
[ -n "$DUMP" ] && [ -f "$DUMP" ] || fail "no dump found in ${BACKUP_DIR} (run server_backup.sh first)"
echo "Dump under rehearsal: $(basename "$DUMP") ($(stat -c %s "$DUMP" 2>/dev/null || echo '?') bytes)"

# --- 2. Fresh container (an older rehearsal is replaced) ---
docker rm -f -v "$REHEARSAL_CONTAINER" >/dev/null 2>&1 || true
docker run -d --name "$REHEARSAL_CONTAINER" \
    --network "$COMPOSE_NETWORK" \
    -e POSTGRES_DB="$DB_NAME" \
    -e POSTGRES_USER="$DB_USER" \
    -e POSTGRES_PASSWORD=rehearsal_only \
    postgres:16-alpine >/dev/null || fail "cannot start ${REHEARSAL_CONTAINER}"

i=0
# TCP only: during initdb the image runs a socket-only server that would
# answer pg_isready and then shut down for the final start
until docker exec "$REHEARSAL_CONTAINER" pg_isready -h 127.0.0.1 -U "$DB_USER" -d "$DB_NAME" >/dev/null 2>&1; do
    i=$((i+1))
    [ "$i" -ge "$READY_TIMEOUT" ] && fail "rehearsal db not ready after ${READY_TIMEOUT}s"
    sleep 1
done

# --- 3. Restore. --disable-triggers keeps stored audit hashes byte-exact
# (the audit_log insert trigger would recompute current_hash) - same reason
# as in server_restore_test.sh.
docker cp "$DUMP" "$REHEARSAL_CONTAINER:/tmp/rehearsal.dump" || fail "docker cp failed"
docker exec "$REHEARSAL_CONTAINER" pg_restore -U "$DB_USER" -d "$DB_NAME" \
    --no-owner --no-privileges --disable-triggers /tmp/rehearsal.dump
rc=$?
[ "$rc" -eq 0 ] || fail "pg_restore failed rc=${rc}"

# --- 4. Report the state the rehearsal starts from ---
docker exec "$REHEARSAL_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At \
    -c "SELECT 'alembic_version=' || version_num FROM alembic_version" \
    -c "SELECT 'audit_log=' || count(*) FROM audit_log" \
    -c "SELECT 'zeiteintrag=' || count(*) FROM zeiteintrag" \
    -c "SELECT 'mitarbeiter=' || count(*) FROM mitarbeiter"

echo "rehearsal_db: OK ${REHEARSAL_CONTAINER} from $(basename "$DUMP")"
exit 0
