# Release-Zyklus (Standard)

> Gültig ab 2026-11-24. Jedes Release mit Migration oder Backend-Änderung läuft
> über eine **Generalprobe auf einer Kopie der Produktions-DB**, bevor die
> Produktion angefasst wird. Alle Server-Schritte sind versionierte Scripte in
> `scripts/`.

Ziel: Produktive Domain auf Ziel-Host, Repo `/opt/zeiterfassung`,
Compose-Netz `timestamps_default`. Server-Befehle laufen über den Control Tower
(`exec_on_server`, Allowlist `docker`/`ls`) bzw. den Bridge-Client (siehe Skill).

## Ablauf

| Schritt | Was | Wie |
|---|---|---|
| 1 | Lokal grün | Backend-Suite, `python -m alembic heads` (genau ein Kopf), Frontend `npm run build` (bricht bei leerem Stylesheet ab) + `npm run lint` |
| 2 | Ausliefern | Feature-Branch und `main` pushen, Server-Repo auf den SHA setzen |
| 3 | Image bauen | getrennt vom laufenden Container (`docker run -d … docker:cli compose … build backend`) |
| 4 | Backup | `docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli sh /opt/zeiterfassung/scripts/server_backup.sh` |
| 5 | Probe-DB | wie 4, aber `scripts/rehearsal_db.sh` (neuester Dump, throwaway-Passwörter, kein Port) |
| 6 | Migration gegen die Kopie | wie 4, zusätzlich `-e REHEARSAL_DB=timestamps-rehearsal-db`, Script `scripts/run_migration.sh` |
| 7 | Gates gegen die Kopie | `docker run --rm --network timestamps_default -e DATABASE_URL=postgresql+asyncpg://zeiterfassung:rehearsal_only@timestamps-rehearsal-db:5432/zeiterfassung --entrypoint python timestamps-backend scripts/check_schema_drift.py` und `… scripts/check_sql_objects.py` |
| 8 | Rechte gegen die Kopie | wie 4, zusätzlich `-e REHEARSAL=1 -e DB_CONTAINER=timestamps-rehearsal-db`, Script `scripts/harden_db_role.sh` → `13/13` |
| 9 | Smoke gegen die Kopie | Probe-Backend als `timestamps_app` starten, `e2e_smoke.py`, `e2e_routes.py`, `openapi_sweep.py`, `e2e_settings.py` aus `scripts/` nach `/tmp` kopieren, `python /tmp/e2e_smoke.py` |
| 9a | Mailweg in der Probe | SMTP-Sink starten: `docker run -d --name zeiterfassung-mailhog --network timestamps_default mailhog/mailhog`; das Probe-Backend mit `SETTINGS_ENCRYPTION_KEY=<Wegwerf-Schlüssel>` und `SMTP_ALLOW_PRIVATE_HOSTS=true` starten; den Smoke mit `E2E_MAIL_SINK=zeiterfassung-mailhog E2E_REHEARSAL=1` ausführen. Dann speichert er einen Mailserver, schickt eine Testmail und eine echte Reset-Mail in den Sink |
| 10 | Produktion | `scripts/run_migration.sh` (ohne `REHEARSAL_DB`) → Container tauschen (`compose up -d --no-deps --wait <dienst>`) → Smoke intern und mit `E2E_BASE=https://<IHRE-DOMAIN>` |
| 11 | Aufräumen | `docker rm -f -v zeiterfassung-rehearsal-backend timestamps-rehearsal-db zeiterfassung-mailhog`, `/tmp` im Backend-Container leeren |

Nur Frontend: Schritte 1–3, Tausch von `frontend`, danach die Playwright-Suite
(enthält den Design-Check).

**Einmalig auf einer frischen, leeren Datenbank:**
- `alembic upgrade head` (bzw. `scripts/run_migration.sh`) erkennt fehlende Kerntabellen automatisch und spielt zuerst das Basisschema aus `backend/migrations/base_sql/*.sql` idempotent ein.
- Danach das erste Admin-Konto + Mandant anlegen (idempotent; Login über `/admin/login`):
  ```bash
  docker compose -f docker-compose.server.yml exec \
    -e SEED_ADMIN_PASSWORD='<STARKES-PASSWORT>' \
    backend python scripts/seed_admin.py \
    --email admin@ihre-firma.de --tenant-slug meine-firma --tenant-name "Meine Firma GmbH"
  ```

**Einmalig: Schlüssel für die Einstellungen-Seite.** Ohne
`SETTINGS_ENCRYPTION_KEY` nimmt die Seite kein SMTP-Passwort an (503).

```bash
docker run --rm -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli \
  sh /opt/zeiterfassung/scripts/ensure_settings_key.sh
```

Das Script erzeugt den Schlüssel auf dem Server und hängt ihn an
`data/deploy.env` (Wert wird nicht ausgegeben); der nächste Tausch des Backends
bringt ihn in den Container. Eine Kopie von `deploy.env` gehört zu den
Backups – ohne den Schlüssel sind gespeicherte Passwörter nicht mehr lesbar
und müssen auf der Seite neu eingegeben werden.

**Mailversand:** Admins pflegen den Mailserver ihres Mandanten selbst unter
„Einstellungen". Es gelten nur öffentliche Zieladressen und verschlüsselte
Verbindungen; `SMTP_ALLOW_PRIVATE_HOSTS=true` (Compose-Variable) ist nur für
ein eigenes Netz mit internem Relay gedacht.

## Warum diese Reihenfolge

- **Migration als Eigentümer:** die App verbindet sich als `timestamps_app` und darf
  keine Funktionen/Views anlegen. Neue Objekte müssen außerdem vom Eigentümer
  erzeugt werden, sonst greifen die Default-Privilegien für die App-Rolle nicht.
  `run_migration.sh` liest das Passwort auf dem Server aus `data/deploy.env`.
- **Restore mit `--disable-triggers`:** der Audit-Trigger würde beim Wiederherstellen
  die gespeicherten Hashes neu berechnen und die Kette „brechen".
- **Migration vor dem Tausch:** neue Migrationen sind mit dem laufenden alten Code
  kompatibel halten (nur Hinzufügen); so gibt es kein Zeitfenster ohne Funktion.
- **Öffentlicher Smoke:** nur über den nginx werden Weiterleitungs-Header und die
  Sperren so geprüft, wie Clients sie treffen (u. a. der Check gegen gefälschte
  `X-Forwarded-For`).

## Gates, die ein Release blockieren

| Gate | Wo | Fängt |
|---|---|---|
| `test_layer_contracts` | Backend-Suite | Router ruft eine Methode, die nicht existiert |
| `test_migration_chain` | Backend-Suite | zwei Alembic-Köpfe / fehlender Vorfahre |
| `check_schema_drift.py` | Smoke (und Schritt 7) | Modellspalte fehlt in der DB |
| `check_sql_objects.py` | Smoke (und Schritt 7) | Roh-SQL nennt Relation/Funktion, die nie angelegt wurde |
| `check_lock.py` | CI („Backend Lock File Installable“); Offline-Kopie in der Backend-Suite (`test_lock_is_what_pip_resolved`) | `requirements.lock` ist nicht auflösbar (`#98`), sagt etwas anderes als `requirements.txt` (`#257`) oder wurde von Hand geändert |
| Skip-Budget | Backend-Suite (`test_skip_budget`, liest `tests/integration` als Quelltext) | ein neuer Skip in `tests/integration` ohne Entscheidung, ein Skip ohne Begründung, ein nicht-striktes `xfail`, ein Skip am Modul, ein Skip in einer Form, der das Budget nicht folgen kann (in einer Variable, aus einem Helper, in einer Parameterliste, unter unittest), ein umbenanntes `pytest`, ein laufender Test ohne Körper (`#257`) |
| OpenAPI-Sweep | Smoke | 5xx auf einer der gemounteten Routen |
| `scripts/check-css.mjs` | `npm run build` | Stylesheet ohne Tailwind-Utilities |
| Design-Test | Playwright (`e2e/smoke.spec.ts`, Desktop + Pixel 7) | ungestylte Auslieferung; das Design einer UI-Variante fehlt im Stylesheet (Radius je Variante gegen eine Tabelle im Spec, `#258`) |

## nginx

Der Vhost `/etc/nginx/sites-available/zeiterfassung` entspricht der Vorlage
`nginx/timestamps.example.conf` und überschreibt
`X-Forwarded-For` für `/api/` (`$remote_addr`). Änderungen: Vorlage im Repo
pflegen, auf dem Host mit Sicherungskopie + `nginx -t` + Reload übernehmen.
