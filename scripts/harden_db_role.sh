#!/bin/sh
# Least-privilege database role for the TimeStamps app connection.
#
# Why: the app used to connect as the cluster superuser (POSTGRES_USER), which
# can create roles/databases, read every database and even execute OS
# programs (COPY ... TO PROGRAM). The GoBD rules on audit_log ("cannot be
# updated", "cannot be deleted") never applied to that connection.
#
# What this creates:
#   role timestamps_app  LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
#                       NOREPLICATION BYPASSRLS
#   - read/write on the application tables and sequences
#   - NO UPDATE, NO DELETE on audit_log (append-only by privilege)
#   - future tables/sequences created by the owner get the same grants
#   - alembic keeps running as the owner (DDL needs it)
#
# BYPASSRLS is deliberate: the legacy row level security policies expect the
# session settings app.current_tenant_id / app.current_user_id, which the app
# never sets. Without the flag every audit INSERT would be rejected. Tenant
# isolation therefore stays in the application layer (as before); making the
# database enforce it is a separate, larger change.
#
# Idempotent - safe to run again. Exits non-zero if any verification fails.
#
# Run on the host (paths are host paths):
#   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
#     -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
#     sh /opt/zeiterfassung/scripts/harden_db_role.sh
set -u

DB_CONTAINER="${DB_CONTAINER:-zeiterfassung-db}"
OWNER="${OWNER:-zeiterfassung}"
DB_NAME="${DB_NAME:-zeiterfassung}"
APP_ROLE="${APP_ROLE:-timestamps_app}"
ENV_FILE="${ENV_FILE:-/opt/zeiterfassung/data/deploy.env}"
COMPOSE_ENV="${COMPOSE_ENV:-/opt/zeiterfassung/.env}"
REHEARSAL="${REHEARSAL:-0}"

fail() { echo "harden_db_role: FAIL - $*"; exit 1; }

psql_owner() { docker exec -i "$DB_CONTAINER" psql -U "$OWNER" -d "$DB_NAME" -q -v ON_ERROR_STOP=1 "$@"; }
psql_app() { docker exec -i "$DB_CONTAINER" psql -U "$APP_ROLE" -d "$DB_NAME" -q -At "$@"; }

# --- 1. password: from env, or generated once and stored next to the others ---
random_password() { head -c 96 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 40; }

ensure_key() { # ensure_key <file> <key> <value>
    if ! grep -q "^$2=" "$1" 2>/dev/null; then
        printf '%s=%s\n' "$2" "$3" >> "$1" || fail "cannot append $2 to $1"
        chmod 600 "$1"
    fi
}

if [ "$REHEARSAL" = "1" ]; then
    APP_PASSWORD="${APP_PASSWORD:-rehearsal_app_only}"
else
    [ -f "$ENV_FILE" ] || fail "env file missing: $ENV_FILE"
    APP_PASSWORD="$(sed -n 's/^APP_DB_PASSWORD=//p' "$ENV_FILE" | tail -n 1)"
    if [ -z "$APP_PASSWORD" ]; then
        APP_PASSWORD="$(random_password)"
        [ -n "$APP_PASSWORD" ] || fail "password generation failed"
    fi
    ensure_key "$ENV_FILE" APP_DB_PASSWORD "$APP_PASSWORD"
    ensure_key "$ENV_FILE" APP_DB_USER "$APP_ROLE"
    if [ -f "$COMPOSE_ENV" ]; then
        ensure_key "$COMPOSE_ENV" APP_DB_PASSWORD "$APP_PASSWORD"
        ensure_key "$COMPOSE_ENV" APP_DB_USER "$APP_ROLE"
    fi
fi

# --- 2. role + grants (as owner) ------------------------------------------------
EXISTS="$(docker exec "$DB_CONTAINER" psql -U "$OWNER" -d "$DB_NAME" -At -c "SELECT count(*) FROM pg_roles WHERE rolname = '$APP_ROLE'")"
[ "$EXISTS" = "0" ] || [ "$EXISTS" = "1" ] || fail "cannot look up role $APP_ROLE"

if [ "$EXISTS" = "0" ]; then
    printf "CREATE ROLE %s LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION BYPASSRLS PASSWORD '%s';\n" "$APP_ROLE" "$APP_PASSWORD" \
        | psql_owner || fail "CREATE ROLE failed"
    echo "created role $APP_ROLE"
else
    printf "ALTER ROLE %s LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION BYPASSRLS PASSWORD '%s';\n" "$APP_ROLE" "$APP_PASSWORD" \
        | psql_owner || fail "ALTER ROLE failed"
    echo "updated role $APP_ROLE"
fi

psql_owner <<'SQL' || fail "grants failed"
GRANT CONNECT ON DATABASE zeiterfassung TO timestamps_app;
GRANT USAGE ON SCHEMA public TO timestamps_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO timestamps_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO timestamps_app;
REVOKE UPDATE, DELETE ON audit_log FROM timestamps_app;
REVOKE UPDATE, DELETE ON alembic_version FROM timestamps_app;
ALTER DEFAULT PRIVILEGES FOR ROLE zeiterfassung IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO timestamps_app;
ALTER DEFAULT PRIVILEGES FOR ROLE zeiterfassung IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO timestamps_app;
SQL

# --- 3. verification as the app role -------------------------------------------
check_ok() { # check_ok <name> <sql> <expected first column>
    got="$(psql_app -c "$2" 2>&1 | head -n 1)"
    if [ "$got" = "$3" ]; then echo "PASS  $1 ($got)"; else echo "FAIL  $1 (got: $got, expected: $3)"; FAILED=$((FAILED + 1)); fi
}
check_denied() { # check_denied <name> <sql>  - must fail with 'permission denied'
    out="$(psql_app -c "$2" 2>&1)"
    # PostgreSQL denies with 'permission denied' or, for owner-only
    # operations, with 'must be owner of ...' - both are a denial
    if printf '%s' "$out" | grep -qiE 'permission denied|must be owner'; then
        echo "PASS  $1 (denied)"
    else
        echo "FAIL  $1 (was NOT denied: $(printf '%s' "$out" | head -n 1))"
        FAILED=$((FAILED + 1))
    fi
}

FAILED=0
check_ok "role is not superuser and bypasses RLS" "SELECT rolsuper::text || '/' || rolbypassrls::text FROM pg_roles WHERE rolname = current_user" "false/true"
check_ok "cannot create roles" "SELECT rolcreaterole::text FROM pg_roles WHERE rolname = current_user" "false"
check_ok "can read application tables" "SELECT (count(*) >= 0)::text FROM mitarbeiter" "true"
check_ok "can read audit_log" "SELECT (count(*) >= 0)::text FROM audit_log" "true"
check_ok "can read alembic_version" "SELECT (count(*) = 1)::text FROM alembic_version" "true"
check_denied "cannot UPDATE audit_log" "UPDATE audit_log SET aktion = aktion WHERE false"
check_denied "cannot DELETE audit_log" "DELETE FROM audit_log WHERE false"
check_denied "cannot TRUNCATE audit_log" "TRUNCATE audit_log"
check_denied "cannot ALTER audit_log" "ALTER TABLE audit_log ADD COLUMN probe_should_fail text"
check_denied "cannot create tables" "CREATE TABLE probe_should_fail (id int)"
check_denied "cannot create roles" "CREATE ROLE probe_should_fail"
# The trigger name follows the schema (audit_log_hash_trigger is the FUNCTION):
# take a trigger that really sits on audit_log, and fail if there is none.
# One name only: DROP TRIGGER takes one trigger, and the count stays at 13.
AUDIT_TRIGGER="$(docker exec "$DB_CONTAINER" psql -U "$OWNER" -d "$DB_NAME" -At -c "SELECT tgname || ' ON audit_log' FROM pg_trigger WHERE tgrelid = 'audit_log'::regclass AND NOT tgisinternal ORDER BY tgname LIMIT 1")"
[ -n "$AUDIT_TRIGGER" ] || fail "audit_log has no trigger - the hash chain would not be enforced"
check_denied "cannot drop the audit trigger" "DROP TRIGGER $AUDIT_TRIGGER"
check_denied "cannot write alembic_version" "UPDATE alembic_version SET version_num = version_num WHERE false"

echo "RESULT: $((13 - FAILED))/13 checks passed ($FAILED failed)"
[ "$FAILED" -eq 0 ] || exit 1
echo "harden_db_role: OK - app role $APP_ROLE is least-privilege, audit_log is append-only"
