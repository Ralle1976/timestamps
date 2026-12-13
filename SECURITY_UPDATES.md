# Security Updates – TimeStamps

## Übersicht

Dieses Dokument fasst die Sicherheitsarchitektur und durchgeführten Dependency-/Härtungsmaßnahmen von **TimeStamps** zusammen.

---

## Sicherheitsarchitektur (Self-Hosted)

- **Eigenständige Authentifizierung:** HS256-JWTs mit gepinntem Algorithmus, Zweckbindung (`access` / `refresh` / `mfa` / `password_reset`), `token_version`-Revocation bei Passwortwechsel/Logout, `bcrypt`-Passwort-Hashing, optionale TOTP-2FA und WebAuthn-Passkeys.
- **Mandanten- & Rollen-Isolation:** Serverseitige DB-Autorität (`app/core/identity.py` + `mitarbeiter.rolle`), strikte Trennung von Admin-Backoffice vs. Kiosk/Stempel-App, `pruefer_readonly`-Schreibsperre.
- **Rate-Limiting & Header-Härtung:** Zentrales Redis-Rate-Limiting (`slowapi`), Vertrauensprüfung für `X-Forwarded-For`, verschlüsselte Mandanten-SMTP-Geheimnisse (Fernet über `SETTINGS_ENCRYPTION_KEY`), `hide_parameters=True` in SQLAlchemy.
- **GoBD & Audit-Integrität:** Append-only `audit_log` mit SHA-256-Hash-Chain v2, Storno statt `DELETE` auf Zeiteinträgen und Bauakten-Dokumenten, unveränderlicher Änderungsspeicher (`audit_change_history`).

---

## Dependency-Hinweise

- **Backend (`zeitralle/backend/requirements.txt`):**
  - `fastapi>=0.115.7` / `starlette>=0.49.1` (CVE-Härtung)
  - `python-jose[cryptography]==3.5.0` / `cryptography==50.0.2` / `ecdsa>=0.19.1`
  - `python-multipart==0.0.31` (Upload-/Parser-Härtung)
  - `bcrypt==4.2.1` + `passlib[bcrypt]==1.7.4` (bewusster Pin für Passwort-Kompatibilität)
  - Externe Cloud-BaaS-Clients wurden vollständig entfernt (reines `SQLAlchemy asyncpg` + `PostgreSQL 16`).
- **Frontend (`zeitralle/frontend/package.json`):**
  - React 18, TypeScript 5, Vite 5+, React Router 7, Tailwind CSS, Axios `^1.20.0`, Leaflet `^1.9.4`.

---

## Kontinuierliche Sicherheits-Prüfungen

- **CI-Workflows:** `.github/workflows/unit-tests.yml`, `.github/workflows/security-tests.yml`, `.github/workflows/dependency-scan.yml`
- **Zero-Leak-Scanner:** `python zeitralle/scripts/check_zero_leak.py --mode all --fail-on-findings`
- **DB-Hardening:** `zeitralle/scripts/harden_db_role.sh` (Least-Privilege App-Rolle ohne Superuser/DDL-Rechte)
