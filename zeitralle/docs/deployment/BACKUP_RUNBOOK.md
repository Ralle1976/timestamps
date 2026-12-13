# Backup & Restore Runbook (Production Host, GoBD)

Gilt für das Self-Hosted-Deployment unter `/opt/zeiterfassung`
(Production Host, Container `zeiterfassung-db` = postgres:16-alpine, DB/User
`zeiterfassung`, siehe `zeitralle/docker-compose.server.yml`).
Zugehörige Dateien:

| Datei | Zweck |
|---|---|
| `zeitralle/scripts/server_backup.sh` | Täglicher pg_dump + Rotation (cron 03:15) |
| `zeitralle/scripts/server_restore_test.sh` | Restore-Gate-Test gegen Wegwerf-DB |
| `zeitralle/scripts/zeiterfassung-backup.cron` | cron.d-Job-Definitionen |

Policy-Referenz: `zeitralle/docs/compliance/BACKUP_ARCHIVING_POLICY.md`
(HGB §257: 10 Jahre Aufbewahrung).

Alle Befehle sind absichtlich reine `docker`-Aufrufe, weil die
MCP-exec-Allowlist auf dem Server nur `docker` und `ls` zulasst. Shell-Arbeit
erfolgt immer über `docker run ... alpine sh -c '...'` bzw. `docker:cli`
(wenn Docker-in-Docker via Socket nötig ist).

## 1. Installation (einmalig, nach Repo-Sync)

Voraussetzung: Server-Repo enthält die Scripts (Deploy-Pfad wie in
SKILL.md: alpine/git-Container + Deploy-Key, Checkout des Commit-SHA).
Danach prüfen, dass die Scripts LF-Zeilenenden haben (kein CRLF!):

```sh
docker run --rm -v /opt/zeiterfassung:/repo alpine sh -c 'if grep -q "$(printf "\r")" /repo/zeitralle/scripts/server_backup.sh /repo/zeitralle/scripts/server_restore_test.sh; then echo CRLF-ERROR; else echo OK-LF; fi'
```

Scripts ausführbar machen, cron.d installieren (wichtig: Zieldatei ohne
Punkt im Namen, cron.d ignoriert Dateien mit Punkten), Verzeichnisse anlegen:

```sh
docker run --rm -v /opt/zeiterfassung:/repo -v /etc/cron.d:/cron alpine sh -c 'mkdir -p /repo/data/backups/monthly && chmod +x /repo/zeitralle/scripts/server_backup.sh /repo/zeitralle/scripts/server_restore_test.sh && cp /repo/zeitralle/scripts/zeiterfassung-backup.cron /cron/zeiterfassung-backup && chmod 644 /cron/zeiterfassung-backup && echo INSTALL-OK'
```

Konfigurationsdatei anlegen (Restore-Test default AUS, nur manuell/manuell
per Flag aktivieren):

```sh
docker run --rm -v /opt/zeiterfassung/data:/data alpine sh -c 'printf "# TimeStamps backup config\n# BACKUP_RESTORE_TEST=1 aktiviert den woechentlichen Restore-Test (So 04:00)\nBACKUP_RESTORE_TEST=0\n" > /data/backup.conf && chmod 600 /data/backup.conf && echo CONF-OK'
```

## 2. Manueller Erstlauf + Verifikation

Erstlauf (Backup-Script im docker:cli-Container mit Docker-Socket; läuft
identisch zum späteren cron-Lauf):

```sh
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli sh /opt/zeiterfassung/zeitralle/scripts/server_backup.sh
```

Erwartete Ausgabe: `server_backup: OK /opt/zeiterfassung/data/backups/zeiterfassung_YYYYmmdd_HHMM.dump (<N> bytes)`

Verifikation:

```sh
docker run --rm -v /opt/zeiterfassung/data:/data alpine ls -lh /data/backups
docker run --rm -v /opt/zeiterfassung/data:/data alpine tail -n 10 /data/backups/backup.log
```

Prüfen: Dump-Datei existiert, Größe plausibel (> 0, im Log verzeichnet),
Log-Zeile `OK backup ... size=... rc=0`. Fehlerfall: Log enthält
`ERROR ...`, Script-Exit-Code != 0 (cron mailt optional an root).

Danach Restore-Test einmal manuell ausführen (Abschnitt 3) und erst nach
PASS in `backup.conf` auf `BACKUP_RESTORE_TEST=1` stellen:

```sh
docker run --rm -v /opt/zeiterfassung/data:/data alpine sh -c 'sed -i "s/^BACKUP_RESTORE_TEST=.*/BACKUP_RESTORE_TEST=1/" /data/backup.conf && grep BACKUP_RESTORE_TEST /data/backup.conf'
```

## 3. Restore-Test (Gate)

Prüft: neuester Dump ist restorierbar, Row-Counts aller public-Tabellen
identisch zur Quelle, Audit-Hash-Chain-Stichprobe (2 neueste Einträge,
Nachrechnen von `calculate_audit_hash` gegen gespeicherten `current_hash`)
stimmt. Exit 0 = PASS.

```sh
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v /opt/zeiterfassung:/opt/zeiterfassung docker:cli sh /opt/zeiterfassung/zeitralle/scripts/server_restore_test.sh
```

Erwartete Ausgabe (Auszug): `COUNT-OK <tabelle>: <n>` je Tabelle,
`HASH-TRANSFER-OK`, `HASH-CHAIN-OK 2/2`, abschließend `RESULT: PASS ...`.
Container `zeiterfassung-restore-test` + Volume werden in jedem Fall
(auch bei FAIL) aufgeräumt.

Technischer Hinweis: Der Restore läuft mit `pg_restore --disable-triggers`,
damit der `audit_log_hash_before_insert`-Trigger die gespeicherten Hashes
nicht mit evtl. abweichender Session-Timezone neu berechnet. Die
Nachrechnung erzwingt `SET timezone='UTC'` — Produktions-Hashes entstehen
unter UTC (postgres:16-alpine-Default). Sollte der Hash-Check dauerhaft
FAILen bei ansonsten identischen Counts: Timezone-Differenz prüfen.

Wöchentlicher Cron-Lauf (So 04:00) schreibt dasselbe nach
`data/backups/restore_test.log` — nur aktiv wenn `BACKUP_RESTORE_TEST=1`.

## 4. Rotation & Archiv-Policy (GoBD)

`server_backup.sh` rotiert automatisch in `data/backups/`:

| Klasse | Regel | Behalten |
|---|---|---|
| Täglich | Alter < 14 Tage | 14 Dumps |
| Wöchentlich | Sonntags-Dumps, älter als 14 Tage | 8 neueste |
| Monatlich | 1. des Monats, älter als 14 Tage | 12 neueste |

GoBD-Langzeitarchiv: einmal pro Monat wird der neueste Dump nach
`data/backups/monthly/` gespiegelt (idempotent — fehlende Monate heilen
sich beim nächsten Lauf nach). Diese Dateien werden vom Script NICHT
rotiert (10 Jahre Aufbewahrung, HGB §257). Die monatlichen GoBD-Exporte
(CSV) liegen bereits auf dem persistenten Volume unter `data/exports/`.

Bekannte Grenze: Alle Kopien liegen auf derselben Platte desselben Servers
(verstoßt gegen die 3-2-1-Regel aus der Backup-Policy). Empfehlung:
`data/backups/monthly/` + `data/exports/` regelmäßig offsite synchronisieren
(z. B. Storage-Box/rsync). Vor Implementierung Disk- und Verschlüsselungs-
Anforderungen aus der Policy klären.

## 5. Disaster Recovery (DB-Totalausfall)

RPO: 24 h (tägliches Backup 03:15). Ziel: frischer DB-Container aus Dump,
danach Stack normal hochziehen.

1. Kaputte pgdata beiseiteschieben (nicht löschen — Beweismittel erhalten):

```sh
docker run --rm -v /opt/zeiterfassung/data:/data alpine sh -c 'mv /data/pgdata /data/pgdata_defekt_$(date +%s) && echo PGDATA-MOVED'
```

2. Frischen DB-Container leer hochziehen (Compose erzeugt neue pgdata,
   Credentials aus `data/deploy.env`):

```sh
docker run -d --name zeiterfassung-deploy -v /var/run/docker.sock:/var/run/docker.sock -v /opt/zeiterfassung:/repo -w /repo/zeitralle docker:cli compose --env-file /repo/data/deploy.env -f docker-compose.server.yml up -d db
```

3. Auf Bereitschaft warten, dann neuesten Dump einspielen:

```sh
docker exec zeiterfassung-db pg_isready -U zeiterfassung -d zeiterfassung
docker cp /opt/zeiterfassung/data/backups/<DUMP>.dump zeiterfassung-db:/tmp/dr.dump
docker exec zeiterfassung-db pg_restore -U zeiterfassung -d zeiterfassung --no-owner --no-privileges --disable-triggers /tmp/dr.dump
```

4. Rest des Stacks hochziehen (Wiederverwendung des Deploy-Containers aus
   Schritt 2) und verifizieren (Login-Test als Admin, Zeilen-Counts,
   `RESULT: PASS` vom Restore-Test gegen den DR-Dump):

```sh
docker exec -w /repo/zeitralle zeiterfassung-deploy compose --env-file /repo/data/deploy.env -f docker-compose.server.yml up -d
```

`DATABASE_URL` muss nicht geändert werden — Container-Name/Volume/Pfad
bleiben identisch, nur der Datenstand kommt aus dem Dump. Erst wenn der
Restore nachweislich PASS ist, `pgdata_defekt_*` entsorgen (GoBD:
Löschentscheid dokumentieren).

**Nicht im Dump: `data/deploy.env`.** Die Datei liegt außerhalb der Datenbank
und enthält alle Zugangsdaten des Stacks (Datenbank, JWT, App-Rolle) sowie den
Schlüssel `SETTINGS_ENCRYPTION_KEY`, mit dem die auf der Einstellungen-Seite
hinterlegten SMTP-Passwörter verschlüsselt sind. Gehört sie nicht zum
Offsite-Backup, ist nach einem Totalausfall alles neu zu erzeugen — und die
SMTP-Passwörter müssen von den Admins erneut eingegeben werden. Die Datei
separat und verschlüsselt sichern (siehe Policy, Abschnitt Offsite).

## 6. Disk-Prune (sichere Aufräumarbeiten)

Disk war zuletzt bei ~81% — vor Docker-Builds aufräumen. Vorher/Nachher
messen:

```sh
docker run --rm alpine df -h /
docker image prune -f
docker builder prune -f
docker run --rm alpine df -h /
```

Verboten auf diesem Host (zerstören persistente Daten / den Stack):
`docker system prune -a`, `docker volume prune`, `docker compose down -v`.
pgdata und backups sind Bind-Mounts unter `/opt/zeiterfassung/data/` —
niemals von Hand löschen; Rotation übernimmt ausschließlich
`server_backup.sh`.
