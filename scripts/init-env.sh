#!/bin/sh
# TimeStamps Self-Hosting Bootstrap — erzeugt sichere Zufalls-Secrets, VAPID-Keys & .env
# Keine Klartext-Defaults, keine externen Abhaengigkeiten ueber openssl/python3/urandom hinaus.
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT_DIR="$(CDPATH= cd -- "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${ROOT_DIR}/.env"

DOMAIN=""
ADMIN_EMAIL=""
BUNDESLAND="NW"
NON_INTERACTIVE=0
FORCE=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --domain) DOMAIN="${2:-}"; shift 2 ;;
    --email) ADMIN_EMAIL="${2:-}"; shift 2 ;;
    --bundesland) BUNDESLAND="${2:-NW}"; shift 2 ;;
    --non-interactive) NON_INTERACTIVE=1; shift ;;
    --force) FORCE=1; shift ;;
    *)
      echo "Unbekannte Option: $1" >&2
      echo "Verwendung: $0 [--domain example.com] [--email admin@example.com] [--bundesland NW] [--non-interactive] [--force]" >&2
      exit 1
      ;;
  esac
done

if [ -f "$ENV_FILE" ] && [ "$FORCE" -ne 1 ]; then
  echo "Hinweis: ${ENV_FILE} existiert bereits (mit --force neu erzeugen)." >&2
  exit 0
fi

if [ "$NON_INTERACTIVE" -ne 1 ] && [ -t 0 ]; then
  if [ -z "$DOMAIN" ]; then
    printf "Domain fuer TimeStamps (z. B. zeit.ihre-firma.de, Standard: localhost): "
    read -r DOMAIN || true
  fi
  if [ -z "$ADMIN_EMAIL" ]; then
    printf "E-Mail-Adresse fuer HTTPS-Zertifikate (Standard: admin@example.com): "
    read -r ADMIN_EMAIL || true
  fi
  printf "Standard-Bundesland (z. B. NW, BY, BW, BE — Standard: %s): " "$BUNDESLAND"
  read -r INPUT_BL || true
  if [ -n "${INPUT_BL:-}" ]; then
    BUNDESLAND="$INPUT_BL"
  fi
fi

DOMAIN="${DOMAIN:-localhost}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@example.com}"
BUNDESLAND="$(printf '%s' "$BUNDESLAND" | tr '[:lower:]' '[:upper:]')"

rand_hex() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$1"
  else
    od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'
  fi
}

rand_urlsafe_b64_32() {
  if command -v python3 >/dev/null 2>&1; then
    python3 -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
  elif command -v openssl >/dev/null 2>&1; then
    openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n'
  else
    rand_hex 32
  fi
}

generate_vapid() {
  if command -v python3 >/dev/null 2>&1; then
    python3 - <<'PY' 2>/dev/null || true
import base64
try:
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import serialization
except Exception:
    raise SystemExit(0)

priv = ec.generate_private_key(ec.SECP256R1())
priv_num = priv.private_numbers().private_value
priv_b64 = base64.urlsafe_b64encode(priv_num.to_bytes(32, "big")).decode().rstrip("=")
pub_raw = priv.public_key().public_bytes(
    serialization.Encoding.X962,
    serialization.PublicFormat.UncompressedPoint,
)
pub_b64 = base64.urlsafe_b64encode(pub_raw).decode().rstrip("=")
print(f"{pub_b64}|{priv_b64}")
PY
  fi
}

DB_PASSWORD="$(rand_hex 24)"
JWT_SECRET="$(rand_hex 32)"
SETTINGS_ENCRYPTION_KEY="$(rand_urlsafe_b64_32)"
BACKUP_PASSPHRASE="$(rand_hex 24)"

VAPID_PAIR="$(generate_vapid)"
VAPID_PUBLIC_KEY=""
VAPID_PRIVATE_KEY=""
if [ -n "$VAPID_PAIR" ]; then
  VAPID_PUBLIC_KEY="$(printf '%s' "$VAPID_PAIR" | cut -d'|' -f1)"
  VAPID_PRIVATE_KEY="$(printf '%s' "$VAPID_PAIR" | cut -d'|' -f2)"
fi

mkdir -p "${ROOT_DIR}/data/pgdata" "${ROOT_DIR}/data/redis" "${ROOT_DIR}/data/exports" "${ROOT_DIR}/data/backups" "${ROOT_DIR}/data/bauakte"

SCHEME="https"
if [ "$DOMAIN" = "localhost" ] || [ "$DOMAIN" = "127.0.0.1" ]; then
  SCHEME="http"
fi
FRONTEND_URL="${SCHEME}://${DOMAIN}"

umask 077
cat > "$ENV_FILE" <<EOF
# Automatisch erzeugt durch scripts/init-env.sh — niemals committen!
TIMESTAMPS_DOMAIN=${DOMAIN}
ADMIN_EMAIL=${ADMIN_EMAIL}
FRONTEND_URL=${FRONTEND_URL}
BACKEND_CORS_ORIGINS=["${FRONTEND_URL}"]
DEFAULT_BUNDESLAND=${BUNDESLAND}
DEFAULT_MINDESTLOHN_EUR=13.90
ENVIRONMENT=production
DEMO_MODE=false

# Datenbank & Verschluesselung
DB_PASSWORD=${DB_PASSWORD}
# Optional nach Haertung via scripts/harden_db_role.sh aktivieren:
# APP_DB_USER=timestamps_app
# APP_DB_PASSWORD=
JWT_SECRET=${JWT_SECRET}
SETTINGS_ENCRYPTION_KEY=${SETTINGS_ENCRYPTION_KEY}
BACKUP_PASSPHRASE=${BACKUP_PASSPHRASE}

# Web-Push (VAPID P-256)
VAPID_PUBLIC_KEY=${VAPID_PUBLIC_KEY}
VAPID_PRIVATE_KEY=${VAPID_PRIVATE_KEY}
VAPID_SUBJECT=mailto:${ADMIN_EMAIL}

# Optional: SMTP fuer Passwort-Reset / Warn-Mails
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
EMAIL_FROM=TimeStamps <${ADMIN_EMAIL}>
EOF
chmod 600 "$ENV_FILE"

echo "OK: ${ENV_FILE} mit Zufalls-Secrets erzeugt (chmod 600)."
echo "Naechster Schritt: docker compose -f docker-compose.selfhost.yml up -d --build"
