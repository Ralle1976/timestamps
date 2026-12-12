#!/bin/sh
# Creates SETTINGS_ENCRYPTION_KEY in data/deploy.env if it is missing.
#
# The key encrypts secrets an admin enters on the settings page (the SMTP
# password of the tenant). It is generated on the server and never printed.
# Keep a copy of deploy.env together with the backups: without the key stored
# passwords cannot be read back and have to be entered again.
#
# Run via (the host path MUST be mounted at the same path, see
# server_backup.sh):
#   docker run --rm -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
#     sh /opt/zeiterfassung/zeitralle/scripts/ensure_settings_key.sh
# Afterwards recreate the backend so the variable reaches the container:
#   docker compose ... up -d --no-deps --wait backend

set -u

ENV_FILE="${ENV_FILE:-/opt/zeiterfassung/data/deploy.env}"

fail() {
    echo "ensure_settings_key: FAILED - $*"
    exit 1
}

[ -f "$ENV_FILE" ] || fail "${ENV_FILE} missing"

# Fernet key: 32 random bytes as url-safe base64, 44 characters including
# one padding character
GUELTIG='^SETTINGS_ENCRYPTION_KEY=[A-Za-z0-9_-]{43}=$'

if grep -qE "$GUELTIG" "$ENV_FILE"; then
    echo "ensure_settings_key: OK - key already present"
    exit 0
fi
if grep -qE '^SETTINGS_ENCRYPTION_KEY=' "$ENV_FILE"; then
    # a malformed key would silently read every stored password as missing
    fail "${ENV_FILE} contains a malformed SETTINGS_ENCRYPTION_KEY (44 characters: A-Z a-z 0-9 - _ and one = at the end) - fix it by hand"
fi

# the padding stays: stripping it would make the key 43 characters and unusable
KEY="$(head -c 32 /dev/urandom | base64 | tr '+/' '-_' | tr -d '\n')"
echo "SETTINGS_ENCRYPTION_KEY=${KEY}" | grep -qE "$GUELTIG" || fail "key generation did not yield a valid key"

printf '\n# key for secrets of the settings page (never print it)\n' >> "$ENV_FILE" || fail "cannot write ${ENV_FILE}"
printf 'SETTINGS_ENCRYPTION_KEY=%s\n' "$KEY" >> "$ENV_FILE" || fail "cannot append to ${ENV_FILE}"
chmod 600 "$ENV_FILE" || fail "cannot restrict ${ENV_FILE}"
unset KEY

echo "ensure_settings_key: OK - key generated and appended (value not shown)"
