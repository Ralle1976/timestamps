# TimeStamps auf eigenem Server betreiben (5-Minuten-Self-Hosting)

> **Hinweis für Nicht-Techniker:** Diese Anleitung ist bewusst für Betriebe, Handwerksfirmen und Administratoren ohne tiefes DevOps-Vorwissen geschrieben. Sie müssen keine Datenbanken manuell einrichten und keine kryptischen Serverbefehle selbst zusammenbauen — alle Passwörter und HTTPS-Zertifikate werden automatisch erzeugt.

---

## Lizenz- & Support-Abgrenzung (Bitte vorab lesen)

- **Lizenzstatus:** Die öffentliche Clean-Room-Distribution (`Ralle1976/timestamps`) steht unter der **Elastic License 2.0 (ELv2)** — für den eigenen internen Betrieb in Ihrem Unternehmen kostenfrei nutzbar; kein Weiterverkauf als gehosteter SaaS-Dienst für Dritte ohne gesonderte Lizenzvereinbarung.
- **Community-Support:** Hilfe bei Fragen oder Fehlermeldungen erhalten Sie über GitHub Issues / Discussions — es besteht kein Anspruch auf kostenlosen 1:1-Einrichtungs- oder Bereitschaftssupport.
- **Rechtlicher Hinweis:** Die Software unterstützt GoBD-konforme Protokollierung, ArbZG-Warnungen und DATEV-Exporte, ersetzt jedoch keine individuelle Rechts- oder Steuerberatung.

---

## Was Sie brauchen

- Einen Standard-Linux-Server (**mindestens 2 vCPU, 4 GB RAM, 20 GB SSD**, z. B. Ubuntu/Debian mit installiertem **Docker** & **Docker Compose v2**, ~5–8 €/Monat).
- Eine eigene Domain oder Subdomain (z. B. `zeit.ihre-firma.de`), deren DNS-Eintrag auf die IP-Adresse Ihres Servers zeigt *(für einen reinen lokalen Test genügt auch `localhost`)*.

---

## Schritt-für-Schritt-Start in 3 Befehlen

### 1. Projekt herunterladen
```sh
git clone <REPOSITORY-URL> zeiterfassung
cd zeiterfassung/timestamps
```

### 2. Passwörter, Verschlüsselung & Domain automatisch einrichten
```sh
chmod +x scripts/init-env.sh scripts/test-backup-restore.sh
./scripts/init-env.sh
```
Das Skript fragt nur Ihre Domain, eine E-Mail-Adresse (für das kostenlose Let's-Encrypt-Zertifikat) und Ihr Standard-Bundesland ab. Alle Datenbank-Passwörter, JWT-Schlüssel, VAPID-Push-Keys und Backup-Passphrasen werden lokal mit starkem Zufall in `.env` (`chmod 600`) erzeugt.

### 3. Anwendung mit automatischem HTTPS & Nacht-Backup starten
```sh
docker compose -f docker-compose.selfhost.yml up -d --build
```
Beim ersten Start erkennt `alembic upgrade head` eine leere PostgreSQL-Datenbank automatisch, spielt das vollständige Basisschema (`backend/migrations/base_sql/*.sql`) idempotent ein und führt alle Migrationen bis `head` aus. Nach ~1–2 Minuten ist Ihre Instanz unter `https://zeit.ihre-firma.de` erreichbar.

### 4. Erstes Admin-Konto & Mandant anlegen
Nach dem ersten Start existiert noch kein Benutzerkonto. Legen Sie Ihren Mandanten und das erste Admin-Konto direkt im laufenden Backend-Container an (`scripts/seed_admin.py`, idempotent):

```sh
docker compose -f docker-compose.selfhost.yml exec \
  -e SEED_ADMIN_PASSWORD='<STARKES-PASSWORT-MIN-8-ZEICHEN-MIT-BUCHSTABEN-UND-ZAHLEN>' \
  backend python scripts/seed_admin.py \
  --email admin@ihre-firma.de \
  --tenant-slug meine-firma \
  --tenant-name "Meine Firma GmbH" \
  --name "Vorname Nachname"
```

- Ohne optionale Flags (`--email`, `--tenant-slug`, `--tenant-name`, `--name`) legt das Skript den Standard-Mandanten `demo` (`Demo-Betrieb`) mit `admin@demo.local` sowie einen Mo–Fr-40h-Arbeitszeitkalender an.
- Die Anmeldung als Administrator erfolgt anschließend über **`/admin/login`** (getrennt vom Mitarbeiter-Stempelportal `/login`).

### Backup & Wiederherstellung prüfen
Ein Backup-Container sichert Ihre Datenbank jede Nacht um **02:30 UTC** AES-256-verschlüsselt nach `./data/backups/` (14 Tage Aufbewahrung). Ob sich das Backup wirklich wiederherstellen lässt, prüfen Sie jederzeit mit einem Befehl:
```sh
./scripts/test-backup-restore.sh
```

---

## Praxistipp: Automatisierte Installation per Assistent

Falls Sie für die Einrichtung auf Ihrem eigenen Server eine strukturierte Checkliste nutzen möchten:

```text
Bitte richte TimeStamps auf meinem Linux-VPS mithilfe von SELF_HOSTING.md ein.
Meine Domain lautet: <IHRE-DOMAIN>
Meine E-Mail für Let's Encrypt lautet: <IHRE-EMAIL>
Mein Bundesland lautet: <BUNDESLAND-KUERZEL, z. B. NW>

Wichtige Sicherheitsregeln:
1. Fuehre ./scripts/init-env.sh direkt lokal auf diesem Server aus (mit --domain, --email, --bundesland, --non-interactive).
2. Gib die erzeugten Secrets oder die Datei .env niemals im Klartext aus.
3. Starte den Stack per: docker compose -f docker-compose.selfhost.yml up -d --build
4. Lege danach den Erst-Admin via scripts/seed_admin.py im backend-Container an (Passwort ueber Umgebungsvariable SEED_ADMIN_PASSWORD, niemals loggen).
5. Pruefe danach /health, erstelle ein Test-Backup und fuehre ./scripts/test-backup-restore.sh aus.
6. Melde am Ende nur die erreichbare URL und den Gruen-Status ohne Geheimwerte.
```
