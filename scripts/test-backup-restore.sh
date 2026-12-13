#!/bin/sh
# Verifiziert das neueste verschluesselte Self-Hosting-Backup gegen eine temporaere Test-DB.
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT_DIR="$(CDPATH= cd -- "${SCRIPT_DIR}/.." && pwd)"
COMPOSE_FILE="${ROOT_DIR}/docker-compose.selfhost.yml"
BACKUP_DIR="${ROOT_DIR}/data/backups"

if [ -f "${ROOT_DIR}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "${ROOT_DIR}/.env"
  set +a
fi

LATEST="$(ls -1t "${BACKUP_DIR}"/timestamps_*.dump* 2>/dev/null | head -n 1 || true)"
if [ -z "$LATEST" ]; then
  echo "Kein Backup in ${BACKUP_DIR} gefunden — erstelle zuerst ein Ad-hoc-Backup..."
  TS="$(date -u +%Y%m%d_%H%M)"
  LATEST="${BACKUP_DIR}/timestamps_${TS}.dump.enc"
  docker compose -f "$COMPOSE_FILE" exec -T db pg_dump -U zeiterfassung -d zeiterfassung -Fc -Z 6 \
    | openssl enc -aes-256-cbc -salt -pbkdf2 -pass env:BACKUP_PASSPHRASE -out "$LATEST"
fi

TMP_DUMP="/tmp/timestamps_restore_check.dump"
if printf '%s' "$LATEST" | grep -q '\.enc$'; then
  [ -n "${BACKUP_PASSPHRASE:-}" ] || { echo "BACKUP_PASSPHRASE fehlt in .env" >&2; exit 1; }
  openssl enc -d -aes-256-cbc -pbkdf2 -pass env:BACKUP_PASSPHRASE -in "$LATEST" -out "$TMP_DUMP"
else
  cp "$LATEST" "$TMP_DUMP"
fi

trap 'rm -f "$TMP_DUMP"; docker compose -f "$COMPOSE_FILE" exec -T db psql -U zeiterfassung -d postgres -c "DROP DATABASE IF EXISTS timestamps_restore_verify;" >/dev/null 2>&1 || true' EXIT

docker compose -f "$COMPOSE_FILE" exec -T db psql -U zeiterfassung -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS timestamps_restore_verify; CREATE DATABASE timestamps_restore_verify;"
docker compose -f "$COMPOSE_FILE" exec -T db pg_restore -U zeiterfassung -d timestamps_restore_verify --no-owner --no-acl < "$TMP_DUMP"

TENANT_CNT="$(docker compose -f "$COMPOSE_FILE" exec -T db psql -U zeiterfassung -d timestamps_restore_verify -At -c "SELECT count(*) FROM tenants;")"
AUDIT_CNT="$(docker compose -f "$COMPOSE_FILE" exec -T db psql -U zeiterfassung -d timestamps_restore_verify -At -c "SELECT count(*) FROM audit_log;")"

echo "RESTORE_VERIFY_OK: backup=$(basename "$LATEST") tenants=${TENANT_CNT} audit_rows=${AUDIT_CNT}"
