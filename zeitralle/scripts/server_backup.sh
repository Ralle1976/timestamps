#!/bin/sh
# GoBD backup for TimeStamps Zeiterfassung (zeiterfassung-db on <APP-SERVER>).
# Runs on the host via cron (see zeiterfassung-backup.cron) or manually via
# (the host path MUST be mounted at the same path - the script writes to
# /opt/zeiterfassung/data/backups; with the repo mounted at /repo it reported
# OK but wrote into the container's throwaway filesystem and nothing was kept):
#   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
#     -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
#     sh /opt/zeiterfassung/zeitralle/scripts/server_backup.sh
#
# pg_dump inside the db container uses local trust - no secrets required.
# Retention in data/backups/: 14 daily + 8 weekly (Sundays) + 12 monthly
# (1st of month) dumps. One dump per month is mirrored to
# data/backups/monthly/ (GoBD 10-year archive, never rotated here).
# Must run with GNU date (host cron) or busybox date (docker:cli) - both work.

set -u

DB_CONTAINER="zeiterfassung-db"
DB_USER="zeiterfassung"
DB_NAME="zeiterfassung"
BACKUP_DIR="/opt/zeiterfassung/data/backups"
MONTHLY_DIR="${BACKUP_DIR}/monthly"
LOG_FILE="${BACKUP_DIR}/backup.log"
KEEP_DAILY=14
KEEP_WEEKLY=8
KEEP_MONTHLY=12

TS="$(date +%Y%m%d_%H%M)"
DUMP_FILE="${BACKUP_DIR}/zeiterfassung_${TS}.dump"

log() {
    printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >> "$LOG_FILE"
}

fail() {
    log "ERROR $*"
    echo "server_backup: FAILED - $*"
    exit 1
}

mkdir -p "$BACKUP_DIR" "$MONTHLY_DIR" || fail "cannot create ${BACKUP_DIR}"

# --- 0. Audit chain-head anchor (captured BEFORE the dump) ---
# Truncation guard for server_restore_test.sh. The audit log is append-only
# (rows are only INSERTed), so an anchor captured before pg_dump is always
# <= the dump state. That ordering makes the restore comparison exact and
# free of false positives; an anchor captured AFTER the dump could race
# with audit INSERTs committed between the dump snapshot and the anchor
# query and would be indistinguishable from truncation.
# Deviates from "export after dump" on purpose - see
# docs/compliance/AUDIT_LOG_INTEGRITY.md (chain anchor section).
SQL_ANCHOR="SELECT jsonb_build_object('anchor_version', 1, 'dump_file', 'zeiterfassung_${TS}.dump', 'generated_at_utc', to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'), 'tenants', COALESCE(jsonb_agg(to_jsonb(t) ORDER BY t.tenant_id), '[]'::jsonb))::text FROM (SELECT a1.tenant_id, max(a1.sequence_number) AS max_sequence_number, (SELECT a2.current_hash FROM audit_log a2 WHERE a2.tenant_id = a1.tenant_id ORDER BY a2.sequence_number DESC LIMIT 1) AS chain_head_hash, count(*) AS entry_count FROM audit_log a1 GROUP BY a1.tenant_id) t"
ANCHOR_FILE="${BACKUP_DIR}/chain_anchor_$(date +%Y%m%d).json"
if docker exec "$DB_CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -At -c "$SQL_ANCHOR" > "${ANCHOR_FILE}.tmp" 2>/dev/null && grep -q '"dump_file"' "${ANCHOR_FILE}.tmp"; then
    mv "${ANCHOR_FILE}.tmp" "$ANCHOR_FILE"
    log "ANCHOR wrote $(basename "$ANCHOR_FILE")"
else
    rm -f "${ANCHOR_FILE}.tmp"
    log "WARN chain anchor not written (audit_log missing or anchor query failed)"
fi

# --- 1. pg_dump inside the db container (local trust, no password) ---
docker exec "$DB_CONTAINER" pg_dump -U "$DB_USER" "$DB_NAME" -Fc -f /tmp/backup.dump
rc=$?
if [ "$rc" -ne 0 ]; then
    docker exec "$DB_CONTAINER" rm -f /tmp/backup.dump >/dev/null 2>&1 || true
    fail "pg_dump failed rc=${rc}"
fi

# --- 2. Copy to persistent volume, verify size, clean container /tmp ---
if ! docker cp "$DB_CONTAINER:/tmp/backup.dump" "$DUMP_FILE"; then
    docker exec "$DB_CONTAINER" rm -f /tmp/backup.dump >/dev/null 2>&1 || true
    fail "docker cp to ${DUMP_FILE} failed"
fi
docker exec "$DB_CONTAINER" rm -f /tmp/backup.dump >/dev/null 2>&1 || true

DUMP_SIZE=$(stat -c %s "$DUMP_FILE" 2>/dev/null || echo 0)
if [ "$DUMP_SIZE" -eq 0 ]; then
    rm -f "$DUMP_FILE"
    fail "dump ${DUMP_FILE} is empty"
fi

# --- 3. Plausibility: warn if size drops below 50% of previous dump ---
PREV=$(ls -1t "$BACKUP_DIR"/zeiterfassung_*.dump 2>/dev/null | sed -n 2p)
if [ -n "$PREV" ]; then
    PREV_SIZE=$(stat -c %s "$PREV" 2>/dev/null || echo 0)
    if [ "$PREV_SIZE" -gt 0 ] && [ $((DUMP_SIZE * 2)) -lt "$PREV_SIZE" ]; then
        log "WARN new dump ${DUMP_SIZE} bytes is <50% of previous $(basename "$PREV") (${PREV_SIZE} bytes) - check for data loss"
    fi
fi

# --- 4. Rotation: keep KEEP_DAILY by age, oldest Sundays/1st-of-month bounded ---
NOW=$(date +%s)
OLD_MONTHLY=""
OLD_WEEKLY=""
for f in "$BACKUP_DIR"/zeiterfassung_*.dump; do
    [ -e "$f" ] || continue
    base=$(basename "$f")
    d=${base#zeiterfassung_}
    d=${d%%_*}
    case "$d" in
        [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) ;;
        *) continue ;;
    esac
    y=$(printf '%s' "$d" | cut -c1-4)
    mo=$(printf '%s' "$d" | cut -c5-6)
    dy=$(printf '%s' "$d" | cut -c7-8)
    fepoch=$(date -d "${y}-${mo}-${dy}" +%s 2>/dev/null) || continue
    age=$(( (NOW - fepoch) / 86400 ))
    [ "$age" -lt 0 ] && age=0
    if [ "$age" -lt "$KEEP_DAILY" ]; then
        continue
    fi
    dom=${dy#0}
    dow=$(date -d "${y}-${mo}-${dy}" +%w 2>/dev/null) || continue
    if [ "$dom" = "1" ]; then
        OLD_MONTHLY="${OLD_MONTHLY} $f"
    elif [ "$dow" = "0" ]; then
        OLD_WEEKLY="${OLD_WEEKLY} $f"
    else
        if rm -f "$f"; then
            log "ROTATE deleted ${base}"
        else
            log "WARN cannot delete ${base}"
        fi
    fi
done

keep_newest() {
    # keep_newest <count> <files...>: keep the <count> newest by name, delete rest
    n=$1
    shift
    [ "$#" -ge 1 ] || return 0
    i=0
    for kf in $(printf '%s\n' "$@" | sort -r); do
        [ -e "$kf" ] || continue
        i=$((i+1))
        if [ "$i" -gt "$n" ]; then
            rm -f "$kf" && log "ROTATE deleted $(basename "$kf")"
        fi
    done
}
keep_newest "$KEEP_MONTHLY" $OLD_MONTHLY
keep_newest "$KEEP_WEEKLY" $OLD_WEEKLY

# --- 4b. Anchor rotation: anchors are only meaningful for recent dumps ---
for a in "$BACKUP_DIR"/chain_anchor_*.json; do
    [ -e "$a" ] || continue
    ad=${a##*_}
    ad=${ad%.json}
    case "$ad" in
        [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) ;;
        *) continue ;;
    esac
    ay=$(printf '%s' "$ad" | cut -c1-4)
    amo=$(printf '%s' "$ad" | cut -c5-6)
    ady=$(printf '%s' "$ad" | cut -c7-8)
    aepoch=$(date -d "${ay}-${amo}-${ady}" +%s 2>/dev/null) || continue
    aage=$(( (NOW - aepoch) / 86400 ))
    [ "$aage" -lt 0 ] && aage=0
    if [ "$aage" -gt "$KEEP_DAILY" ]; then
        rm -f "$a" && log "ROTATE deleted $(basename "$a")"
    fi
done

# --- 5. GoBD monthly archive: one dump per month into monthly/, no rotation ---
MONTH_PREFIX="zeiterfassung_$(date +%Y%m)"
if ! ls "${MONTHLY_DIR}/${MONTH_PREFIX}"*.dump >/dev/null 2>&1; then
    NEWEST=$(ls -1t "$BACKUP_DIR"/zeiterfassung_*.dump 2>/dev/null | head -n 1)
    if [ -n "$NEWEST" ]; then
        if cp -p "$NEWEST" "$MONTHLY_DIR/"; then
            log "MONTHLY archived $(basename "$NEWEST") for $(date +%Y-%m)"
        else
            log "WARN cannot copy $(basename "$NEWEST") to monthly/"
        fi
    fi
fi

log "OK backup ${DUMP_FILE} size=${DUMP_SIZE} bytes rc=0"
echo "server_backup: OK ${DUMP_FILE} (${DUMP_SIZE} bytes)"
exit 0
