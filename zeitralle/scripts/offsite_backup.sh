#!/bin/sh
# 3-2-1-1-0 offsite backup for TimeStamps (Stufe 2: external copy).
# Pushes the newest local dump (server_backup.sh output in
# /opt/zeiterfassung/data/backups) plus its matching chain anchor into
# ONE or TWO client-side-encrypted restic repositories:
#
#   1. SSH append-only (Stufe 1 <BACKUP-HOST>):
#        OFFSITE_SSH_TARGET="backup@<BACKUP-HOST>"   # user@host
#        OFFSITE_SSH_PORT=22                      # optional
#        OFFSITE_SSH_REPO_PATH="/srv/zeiterfassung-offsite"  # optional
#      repo = sftp:<target>:<path>. Append-only is enforced SERVER-SIDE,
#      not by this script: run restic rest-server --append-only on
#      <BACKUP-HOST> (or rclone serve restic --append-only) behind a
#      restricted SSH key so the backup identity cannot delete or
#      overwrite existing snapshots. Without server-side append-only
#      this is NOT an immutability guarantee - do not skip that step.
#
#   2. S3 object-lock (optional second target, e.g. Hetzner Object Storage):
#        OFFSITE_S3_ENDPOINT="https://<bucket>.<region>.your-objectstorage.com"
#        OFFSITE_S3_BUCKET="zeiterfassung-offsite"
#        AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY   (restic reads these)
#      repo = s3:<endpoint>/<bucket>. One-time WORM bucket setup:
#        aws s3api put-bucket-versioning --versioning-configuration Status=Enabled
#        aws s3api put-object-lock-configuration --object-lock-configuration
#          '{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"COMPLIANCE","Days":365}}}'
#      With OFFSITE_S3_OBJECT_LOCK=1 the script warns when the bucket
#      does not report object lock (needs aws CLI; skipped silently if
#      aws is not installed).
#
# Encryption: restic encrypts client-side; RESTIC_PASSWORD (or
# RESTIC_PASSWORD_FILE / RESTIC_PASSWORD_COMMAND) is REQUIRED and is
# never written to logs.
#
# Dry-run: OFFSITE_BACKUP_DRY_RUN=1 runs everything except mutations
# (init/backup with --dry-run, no forget/prune, no lock check).
#
# Retention: restic forget is only executed with OFFSITE_FORGET=1
# (append-only repos reject prune anyway; run retention from an
# elevated identity on a schedule you accept). Policy mirrors
# server_backup.sh: 14 daily + 8 weekly + 12 monthly.
#
# Run on <APP-SERVER> after server_backup.sh (cron), e.g.:
#   RESTIC_PASSWORD_FILE=/etc/zeiterfassung/offsite.pw
#   OFFSITE_SSH_TARGET=backup@<BACKUP-HOST>
#   sh /opt/zeiterfassung/zeitralle/scripts/offsite_backup.sh

set -u

BACKUP_DIR="${OFFSITE_BACKUP_DIR:-/opt/zeiterfassung/data/backups}"
LOG_FILE="${BACKUP_DIR}/offsite_backup.log"
KEEP_DAILY="${OFFSITE_KEEP_DAILY:-14}"
KEEP_WEEKLY="${OFFSITE_KEEP_WEEKLY:-8}"
KEEP_MONTHLY="${OFFSITE_KEEP_MONTHLY:-12}"
DRY_RUN="${OFFSITE_BACKUP_DRY_RUN:-0}"
DRY_FLAG=""
[ "$DRY_RUN" = "1" ] && DRY_FLAG="--dry-run"

log() { printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >> "$LOG_FILE"; }
fail() {
    log "ERROR $*"
    echo "offsite_backup: FAILED - $*"
    exit 1
}
# Never let a credential leak through command output into the log.
redact() { sed -e "s/\(RESTIC_PASSWORD[A-Z_]*\)=.*/\1=<redacted>/"; }

log "=== offsite_backup start dry_run=${DRY_RUN} ==="

[ -n "${RESTIC_PASSWORD:-}${RESTIC_PASSWORD_FILE:-}${RESTIC_PASSWORD_COMMAND:-}" ]
if [ "$?" -ne 0 ]; then
    fail "no RESTIC_PASSWORD(_FILE|_COMMAND) set - refusing unencrypted offsite push"
fi

# --- 1. Newest dump + its matching chain anchor --------------------------
DUMP=$(ls -1t "$BACKUP_DIR"/zeiterfassung_*.dump 2>/dev/null | head -n 1)
if [ -z "$DUMP" ]; then
    fail "no dump found in ${BACKUP_DIR} - run server_backup.sh first"
fi
DUMP_SIZE=$(stat -c %s "$DUMP" 2>/dev/null || echo 0)
if [ "$DUMP_SIZE" -eq 0 ]; then
    fail "dump ${DUMP} is empty"
fi
DUMP_NAME=$(basename "$DUMP")
echo "$DUMP_NAME" > "${BACKUP_DIR}/.offsite_last_dump"

ANCHOR_FILE=""
for a in "$BACKUP_DIR"/chain_anchor_*.json; do
    [ -e "$a" ] || continue
    if grep -q "\"dump_file\": \"$DUMP_NAME\"" "$a" 2>/dev/null; then
        ANCHOR_FILE="$a"
        break
    fi
done
if [ -n "$ANCHOR_FILE" ]; then
    log "ANCHOR using $(basename "$ANCHOR_FILE") (bound to ${DUMP_NAME})"
else
    log "WARN no chain anchor bound to ${DUMP_NAME} - pushing dump without anchor"
fi

# --- 2. Build target repos (at least one) --------------------------------
REPOS=""
if [ -n "${OFFSITE_SSH_TARGET:-}" ]; then
    SSH_PATH_PART="${OFFSITE_SSH_REPO_PATH:-.}"
    if [ -n "${OFFSITE_SSH_PORT:-}" ] && [ "$OFFSITE_SSH_PORT" != "22" ]; then
        REPOS="${REPOS} sftp://${OFFSITE_SSH_TARGET}:${OFFSITE_SSH_PORT}/${SSH_PATH_PART}"
    else
        REPOS="${REPOS} sftp:${OFFSITE_SSH_TARGET}:${SSH_PATH_PART}"
    fi
fi
if [ -n "${OFFSITE_S3_ENDPOINT:-}" ] && [ -n "${OFFSITE_S3_BUCKET:-}" ]; then
    REPOS="${REPOS} s3:${OFFSITE_S3_ENDPOINT}/${OFFSITE_S3_BUCKET}"
fi
if [ -z "$REPOS" ]; then
    fail "no target configured - set OFFSITE_SSH_TARGET and/or OFFSITE_S3_ENDPOINT+OFFSITE_S3_BUCKET"
fi

# --- 3. Push loop ---------------------------------------------------------
PUSHED=0
for repo in $REPOS; do
    log "REPO pushing ${DUMP_NAME} to ${repo}"
    if ! restic -r "$repo" snapshots > /dev/null 2>> "$LOG_FILE"; then
        if [ "$DRY_RUN" = "1" ]; then
            # init --dry-run still needs a reachable repo server-side; a
            # fresh repo without init fails snapshots - report, do not fail
            log "WARN repo ${repo} not initialized yet (dry-run: skipping real init)"
            continue
        fi
        restic -r "$repo" init 2>> "$LOG_FILE" || fail "cannot init ${repo}"
    fi

    if [ "$DRY_RUN" = "1" ]; then
        restic -r "$repo" backup --dry-run "$DUMP" --tag zeiterfassung-dump 2>> "$LOG_FILE" \
            || fail "dry-run backup to ${repo} failed"
        log "DRY-RUN backup verified against ${repo}"
        continue
    fi

    restic -r "$repo" backup "$DUMP" --tag zeiterfassung-dump 2>> "$LOG_FILE" \
        || fail "backup of ${DUMP_NAME} to ${repo} failed"
    if [ -n "$ANCHOR_FILE" ]; then
        restic -r "$repo" backup "$ANCHOR_FILE" --tag chain-anchor 2>> "$LOG_FILE" \
            || log "WARN anchor push to ${repo} failed (dump itself is safe)"
    fi

    # Object-lock check (optional, S3 only, needs aws CLI)
    if [ "${OFFSITE_S3_OBJECT_LOCK:-0}" = "1" ] && printf '%s' "$repo" | grep -q '^s3:'; then
        if command -v aws > /dev/null 2>&1; then
            if aws s3api get-object-lock-configuration --bucket "$OFFSITE_S3_BUCKET" > /dev/null 2>&1; then
                log "OBJECT-LOCK ${OFFSITE_S3_BUCKET} reports object lock enabled"
            else
                log "WARN ${OFFSITE_S3_BUCKET} has NO object lock - offsite copy is mutable"
            fi
        fi
    fi

    if [ "${OFFSITE_FORGET:-0}" = "1" ]; then
        restic -r "$repo" forget --keep-daily "$KEEP_DAILY" --keep-weekly "$KEEP_WEEKLY" \
            --keep-monthly "$KEEP_MONTHLY" --prune 2>> "$LOG_FILE" \
            || log "WARN forget/prune on ${repo} failed (append-only servers reject prune by design)"
    fi

    restic -r "$repo" check --quick 2>> "$LOG_FILE" \
        || fail "restic check failed on ${repo}"
    PUSHED=$((PUSHED+1))
    log "OK pushed to ${repo}"
done

if [ "$PUSHED" -lt 1 ] && [ "$DRY_RUN" != "1" ]; then
    fail "no repo accepted the backup"
fi
log "OK offsite backup complete (${PUSHED} repo(s), dump=${DUMP_NAME}, ${DUMP_SIZE} bytes)"
echo "offsite_backup: OK ${DUMP_NAME} -> ${PUSHED} repo(s)"
exit 0
