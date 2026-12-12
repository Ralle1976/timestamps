#!/bin/sh
# Alembic upgrade for TimeStamps as the database owner.
#
# The app connects as the least-privilege role zeitralle_app, which may not
# create functions or views - and new objects have to be created by the
# owner anyway, otherwise the default privileges for zeitralle_app (set by
# harden_db_role.sh) do not apply to them.
#
# In production the owner password is read from data/deploy.env on the host
# and passed into the short-lived migration container only; it is never
# printed. Rehearsal: REHEARSAL_DB=<container> runs against the copy created
# by rehearsal_db.sh (throwaway password there).
#
# Run via (the host path MUST be mounted at the same path, see
# server_backup.sh):
#   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
#     -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
#     sh /opt/zeiterfassung/zeitralle/scripts/run_migration.sh
# Rehearsal: add -e REHEARSAL_DB=zeiterfassung-rehearsal-db
#
# Order for a release with a migration: server_backup.sh -> rehearsal_db.sh
# -> this script against the rehearsal -> e2e_smoke.py against the rehearsal
# -> this script against production -> swap the containers.

set -u

REPO="/opt/zeiterfassung"
COMPOSE_NETWORK="zeitralle_default"
IMAGE="zeitralle-backend"
ENV_FILE="${REPO}/data/deploy.env"

fail() {
    echo "run_migration: FAILED - $*"
    exit 1
}

if [ -n "${REHEARSAL_DB:-}" ]; then
    DB_CONTAINER="$REHEARSAL_DB"
    OWNER_URL="postgresql+asyncpg://zeiterfassung:rehearsal_only@${REHEARSAL_DB}:5432/zeiterfassung"
else
    DB_CONTAINER="zeiterfassung-db"
    [ -f "$ENV_FILE" ] || fail "${ENV_FILE} missing"
    DB_PASSWORD=$( . "$ENV_FILE" 2>/dev/null; printf '%s' "${DB_PASSWORD:-}" )
    [ -n "$DB_PASSWORD" ] || fail "DB_PASSWORD not set in ${ENV_FILE}"
    OWNER_URL="postgresql+asyncpg://zeiterfassung:${DB_PASSWORD}@db:5432/zeiterfassung"
fi

version() {
    docker exec "$DB_CONTAINER" psql -U zeiterfassung -d zeiterfassung -At \
        -c "SELECT version_num FROM alembic_version" 2>/dev/null
}

echo "run_migration: from $(version) on ${DB_CONTAINER}"

# output goes to a file first: the exit code of docker must not be lost in
# the masking pipe, and a DSN that an error traceback may contain is masked
LOG="$(mktemp)"
docker run --rm --network "$COMPOSE_NETWORK" \
    -e "DATABASE_URL=${OWNER_URL}" \
    -e JWT_SECRET=migration-run-only-placeholder-not-a-secret \
    --entrypoint alembic "$IMAGE" upgrade head >"$LOG" 2>&1
rc=$?
sed -E 's#(://[^:/@ ]+):[^@ ]+@#\1:***@#g' "$LOG" | tail -n 12
rm -f "$LOG"
[ "$rc" -eq 0 ] || fail "alembic upgrade head exited with ${rc}"

echo "run_migration: OK at $(version) on ${DB_CONTAINER}"
exit 0
