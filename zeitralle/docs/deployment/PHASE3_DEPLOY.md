# Phase-3 Deploy-Runbook (Selfhost, <APP-SERVER>)

> Historisches Runbook des Phase-3-Rollouts. Für Folgereleases gilt
> [`RELEASE.md`](RELEASE.md): Migrationen laufen dort als Eigentümer über
> `scripts/run_migration.sh` nach einer Generalprobe auf einer DB-Kopie —
> `docker exec … alembic upgrade` funktioniert nicht mehr, seit die App die
> eingeschränkte Rolle `zeitralle_app` verwendet.

Stand: Branch `auto/executor-20260926-zeiterfassung`, geprüfter Code bis Commit
`9b98605` (475 Unit/Compat/Security-Tests grün, FE Build+Lint grün, Alembic-Kopf
`f4a3b2c1d0e5`). **Voraussetzung:** `infra-control-tower` MCP verbunden
(`exec_on_server` erlaubt nur `docker`/`ls`; Shell via `docker run --entrypoint sh alpine`).

Enthält: Security-Tests grün, S6 Redis-Rate-Limit, Storno statt DELETE (GoBD),
MiLoG §17, ArbZG §3/§6/§9-11, GPS-Consent (DSGVO), E-Mail-Password-Reset (S7),
Backup/Restore-Scripts.

## 0. Preflight (lokal, vor Deploy)
- [ ] Tests grün: `pytest tests/unit/ tests/compatibility/ tests/security/ -o addopts= --asyncio-mode=auto -p no:cacheprovider` (dotenv `.env.test.example`)
- [ ] Alembic-Einzelkopf `f4a3b2c1d0e5`
- [ ] FE Build+Lint grün (C:-Kopie)
- [ ] `docker compose -f zeitralle/docker-compose.server.yml config -q`

## 1. main-Merge (manuell/freigegeben)
```bash
# in <REPO_DIR>
git checkout main && git merge --ff-only auto/executor-20260926-zeiterfassung
git push origin main
git rev-parse HEAD   # -> DEPLOY_SHA
```
deploy.yml ist FROZEN (kein Auto-Deploy durch main-Push). CI unit-tests.yml läuft.

## 2. Server-Repo sync (Deploy-Key, read-only registriert)
```
docker run --rm --entrypoint sh -v /opt/zeiterfassung:/repo -v /root/.ssh:/keys:ro alpine/git -c \
 "export GIT_SSH_COMMAND='ssh -i /keys/id_deploy -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'; \
  git -C /repo fetch origin main && git -C /repo checkout -f <DEPLOY_SHA> && git -C /repo log --oneline -1"
```

## 3. Backup ZUERST (GoBD-Schutznetz vor DDL)
```
# Scripts installieren (LF-Check im Runbook BACKUP_RUNBOOK.md)
docker run --rm -v /opt/zeiterfassung:/repo -v /etc/cron.d:/cron alpine sh -c \
 'mkdir -p /repo/data/backups/monthly && chmod +x /repo/zeitralle/scripts/server_*.sh && \
  cp /repo/zeitralle/scripts/zeiterfassung-backup.cron /cron/zeiterfassung-backup && chmod 644 /cron/zeiterfassung-backup'
# Erstlauf (Dump vor Migration!)
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli sh /opt/zeiterfassung/zeitralle/scripts/server_backup.sh
```

## 4. Build + Up (Redis neu, Backend/Frontend rebuild)
```
docker run -d --name zeiterfassung-deploy -v /var/run/docker.sock:/var/run/docker.sock \
 -v /opt/zeiterfassung:/repo -w /repo/zeitralle docker:cli compose \
 --env-file /repo/data/deploy.env -f docker-compose.server.yml up -d --build
# Logs: docker logs zeiterfassung-deploy  (Timeout MCP 60s -> detached!)
```
Neu: `zeiterfassung-redis` (REDIS_URL=redis://redis:6379/0 im Backend).

## 5. Migrationen
```
docker exec zeiterfassung-backend alembic upgrade head   # -> f4a3b2c1d0e5
docker exec zeiterfassung-backend alembic current
```
Reihenfolge der neuen Revisionen: d6e5f4a3b2c1 (Storno) → e5f4a3b2c1d0 (MiLoG)
→ f4a3b2c1d0e5 (GPS). Alle additiv/idempotent.

## 6. Restore-Test (GoBD-Gate)
```
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli sh /opt/zeiterfassung/zeitralle/scripts/server_restore_test.sh
# RESULT: PASS erwartet (Row-Counts + Audit-Hash-Stichprobe). Bei PASS:
# BACKUP_RESTORE_TEST=1 in /opt/zeiterfassung/data/backup.conf für wöchentlichen Cron-Test.
```

## 7. E2E-Smoke (Herz und Nieren)
Via `docker exec zeiterfassung-backend python` (urllib gegen localhost:8000):
- [ ] POST /auth/login (admin@demo.local, Passwort aus data/initial-admin.txt) → 200
- [ ] POST /zeiterfassung/clockin kommen/pause_start/pause_ende/gehen → 200
- [ ] GET /zeiterfassung/history → Einträge
- [ ] DELETE /zeiterfassung/entries/{id}?grund=... → 200 Storno; ohne grund → 422; PATCH storniert → 409
- [ ] POST /arbeitszeitkonto/recalc → 200 + warnungen/hinweise (ArbZG-Report)
- [ ] GET /arbeitszeitkonto/monat?monat=YYYY-MM → Saldo
- [ ] GET /milog/status → MiLoG-Status
- [ ] POST /export/jobs + /process → COMPLETED, CSV auf /app/data/exports
- [ ] POST /auth/password-reset-request → 202 generisch
- [ ] Audit-Hash-Chain: SELECT count(*), count(current_hash) FROM audit_log
- [ ] PUBLIC: https://zeit.example.com/ → 200 (TimeStamps-Titel), /health → 200
- [ ] Rate-Limit: 10× schneller Request → 429 + X-RateLimit-Header (Redis)

## 8. SMTP für Reset-Mails (sonst nur admin-reset)
`SMTP_HOST/PORT/USER/PASSWORD/FROM` in `/opt/zeiterfassung/data/deploy.env` +
`zeitralle/.env` setzen (Server-Env, nicht im Git). Ohne SMTP loggt Reset
`email_not_configured`, Antwort bleibt generisch korrekt. FRONTEND_URL/
RESET_PASSWORD_PATH defaults passen zur Live-Route /passwort-reset.

## 9. Rollback
Bei Fehler: vorherigen erfolgreichen SHA checkout (Schritt 2) + `compose up -d`
(Images sind SHA-getaggt? aktuell :latest — Rollback via git-Checkout + rebuild).
DB-Migrationen sind additiv; Downgrade nur im Notfall (alembic downgrade -1),
Storno-/MiLoG-/GPS-Spalten bleiben kompatibel. Backup aus Schritt 3 als Restore.

## Bekannte Lücken (Phase 3 Rest)
- **Superuser/RLS-Härtung (GoBD-Berechtigungskonzept, WICHTIG):** App verbindet
  als `POSTGRES_USER=zeiterfassung` = Superuser → umgeht RLS (Append-Only-Logik
  wirkungslos, kein FORCE ROW LEVEL SECURITY). Deploy-Task: nicht-Superuser
  App-Rolle anlegen (GRANT nur nötige Tabellen), `FORCE ROW LEVEL SECURITY` auf
  audit_log/zeiteintrag, DATABASE_URL auf App-Rolle umstellen, Append-Only
  live verifizieren (UPDATE/DELETE auf audit_log muss scheitern). Braucht Live-DB.
- S4 Audit-Chain: v2-Hash (alt_wert + JSON-Framing + UTC) + hash_version +
  Fork-Lock + Verify-Fix + Chain-Anker (Trunkierungsschutz) — KEIN HMAC
  (Minimax: DB-residenter Key bei Superuser-App = Security-Theater).
- Offsite-Backup (3-2-1): lokale Rotation steht, externe Kopie offen (Kosten/Entscheid).
- Playwright-E2E: Browser-MCP instabil; API-E2E via Schritt 7 deckt Kern ab.
