# TimeStamps — Deployment-, Migrations- & Backup-Runbook

Technisches Betriebs-Runbook für den Betrieb von **TimeStamps** auf einem eigenen Linux-VPS mit **Docker Compose v2**, **PostgreSQL 16**, **Redis 7** und **Nginx** (bzw. Caddy aus [`../SELF_HOSTING.md`](../SELF_HOSTING.md)). Alle Compose-, Nginx- und Betriebs-Skripte liegen im Repository-Root.

---

## 1. Übersicht der Deployment-Optionen

| Ziel | Compose-Datei | Reverse-Proxy / TLS |
|---|---|---|
| **5-Minuten-Self-Hosting (empfohlen)** | [`../docker-compose.selfhost.yml`](../docker-compose.selfhost.yml) | Integriertes Caddy (`Caddyfile.selfhost`, Auto-HTTPS) |
| **VPS hinter bestehendem Host-Nginx** | [`../docker-compose.server.yml`](../docker-compose.server.yml) | Host-Nginx (`nginx/timestamps.example.conf` + Certbot) |
| **Lokale Entwicklung** | [`../docker-compose.yml`](../docker-compose.yml) | Loopback (`127.0.0.1:5173` / `127.0.0.1:8000`) |
| **Isolierte Demo (`DEMO_MODE=true`)** | [`../docker-compose.demo.yml`](../docker-compose.demo.yml) | Getrennte DB, Redis & stündlicher Reset (`scripts/seed_demo.py --reset`) |

---

## 2. Host-Nginx & TLS (`docker-compose.server.yml`)

*(Befehle ab Repository-Root ausführen: `cd timestamps`)*

1. Vorlage [`../nginx/timestamps.example.conf`](../nginx/timestamps.example.conf) nach `/etc/nginx/sites-available/timestamps` kopieren und `zeit.example.com` durch die eigene Domain ersetzen.
2. `client_max_body_size 15m;` beibehalten, damit Bauakten-Belege bis 10 MB sauber hochgeladen werden können.
3. TLS-Zertifikat per Certbot (`certbot --nginx -d <IHRE-DOMAIN>`) einrichten und `nginx -t && systemctl reload nginx` ausführen.
4. Umgebungsdatei aus [`../.env.example`](../.env.example) erstellen (`chmod 600`, niemals committen) und Stack starten:

```sh
docker compose --env-file ./data/deploy.env -f docker-compose.server.yml up -d --build
```

---

## 3. Datenbank-Härtung & Migrationen

- **Least-Privilege-App-Rolle (`timestamps_app`):** Nach der Erstinstallation legt `scripts/harden_db_role.sh` eine eingeschränkte Datenbankrolle ohne Superuser-Rechte an (`REVOKE UPDATE, DELETE ON audit_log` für GoBD-Append-Only-Durchsetzung).
- **Mandanten-Einstellungsschlüssel:** `scripts/ensure_settings_key.sh` erzeugt einmalig den Fernet-Schlüssel `SETTINGS_ENCRYPTION_KEY` für verschlüsselte SMTP-Zugangsdaten (idempotent; Schlüssel zusammen mit den Backups getrennt sichern).
- **Schema-Migrationen (`Alembic`):** Migrationen laufen immer als DB-Owner (nie als `timestamps_app`):

```sh
# Gegen den laufenden Stack (aus dem Repository-Root, oder via scripts/run_migration.sh)
# Hinweis: Bei einer komplett leeren Datenbank legt alembic upgrade head das Basisschema automatisch mit an.
docker compose -f docker-compose.server.yml exec backend alembic upgrade head

# Erstes Admin-Konto + Mandant auf einer frischen DB anlegen (Login unter /admin/login):
docker compose -f docker-compose.server.yml exec \
  -e SEED_ADMIN_PASSWORD='<STARKES-PASSWORT>' \
  backend python scripts/seed_admin.py \
  --email admin@ihre-firma.de --tenant-slug meine-firma --tenant-name "Meine Firma GmbH"
```

Vor produktiven Migrationen empfiehlt sich eine Generalprobe gegen eine Dump-Kopie (`scripts/rehearsal_db.sh` -> `REHEARSAL_DB=timestamps-rehearsal-db sh scripts/run_migration.sh` -> Smoke-Check `scripts/e2e_smoke.py`). Siehe ergänzend [`../docs/deployment/RELEASE.md`](../docs/deployment/RELEASE.md).

### Rollback-Regel (verbindlich)

- `alembic downgrade` höchstens bis zur Revision `a8b9c0d1e2f3` (Schritt 52 von 58, Stand v1.5.0): `alembic downgrade a8b9c0d1e2f3`.
- Die Downgrades von Schritt 51 und 52 löschen Tabellen, Spalten und Zeilen; sie laufen nie. Alles, was tiefer zurück müsste, wird aus dem Dump wiederhergestellt (Abschnitt 4) oder aus leerem Schema neu aufgebaut (`DROP SCHEMA public CASCADE` einschließlich `alembic_version`, danach `upgrade head`).
- `downgrade base` mit anschließendem `upgrade head` ist kein Rollback-Weg: Die Alt-Tabellen vor Alembic bleiben stehen, der Aufbau ist nicht schema-identisch zu dem aus leerer Datenbank (Generalprobe: 28 Objekte fehlen).

---

## 4. Backup, Rotation & Restore-Verifikation (GoBD)

### 4.1 Self-Hosting-Stack (`docker-compose.selfhost.yml`)
- Der `backup`-Service erstellt täglich AES-256-verschlüsselte Dumps unter `./data/backups/timestamps_YYYYmmdd_HHMM.dump.enc` (14 Tage Rotation).
- Wiederherstellungsprüfung in eine temporäre Datenbank (aus dem Repository-Root):

```sh
./scripts/test-backup-restore.sh
```

### 4.2 Produktions-Host (`scripts/server_backup.sh` & `server_restore_test.sh`)
- `scripts/server_backup.sh` erzeugt tägliche Custom-Format-Dumps (`pg_dump -Fc`), rotiert nach Großvater-Vater-Sohn (14 täglich / 8 wöchentlich / 12 monatlich) und archiviert Monatsstände unverändert für die 10-jährige Aufbewahrungsfrist (HGB § 257).
- `scripts/server_restore_test.sh` prüft den neuesten Dump in einem Wegwerf-Container (`pg_restore --disable-triggers` zum byte-exakten Erhalt der gespeicherten Audit-Hashes) und verifiziert Tabellenzeilenzahlen sowie die SHA-256-Hash-Chain.
- Für 3-2-1-1-0 Offsite-Backups stehen `scripts/offsite_backup.sh` (verschlüsseltes `restic` über SFTP/S3) und `scripts/offsite_restore_test.sh` bereit.
- **Wichtig:** Die Umgebungsdatei (`.env` / `data/deploy.env` inkl. `SETTINGS_ENCRYPTION_KEY`) ist **nicht** Bestandteil des SQL-Dumps und muss separat verschlüsselt gesichert werden.

---

## 5. Pre-Deploy-Checkliste

- [ ] `python scripts/check_zero_leak.py --mode tree --fail-on-findings` -> `0 finding(s)`
- [ ] Backend Contract-Check & Tests grün (`backend/`)
- [ ] Frontend `npm run lint`, `npx tsc --noEmit`, `npm run test:run`, `npm run build` grün (`frontend/`)
- [ ] Aktuelles Backup vor Schema-Änderungen erstellt und Restore getestet
- [ ] `/health` antwortet mit HTTP 200 nach Start
