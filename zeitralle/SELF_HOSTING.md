# TimeStamps auf eigenem Server betreiben (5-Minuten-Self-Hosting)

> **Hinweis für Nicht-Techniker:** Diese Anleitung ist bewusst für Betriebe, Handwerksfirmen und Anfänger ohne DevOps-Vorkenntnisse geschrieben. Sie müssen keine Datenbanken manuell einrichten und keine kryptischen Serverbefehle selbst zusammenbauen — alle Passwörter und HTTPS-Zertifikate werden automatisch erzeugt.

---

## Lizenz- & Support-Abgrenzung (Bitte vorab lesen)

- **Lizenzstatus (Vormerkung bis zur öffentlichen Freigabe):** Die endgültige Open-Source-Lizenz wird beim Public-Release festgelegt *(Vormerkung: `ELv2` / Dual-License analog RustDesk/n8n — für den eigenen internen Betrieb in Ihrem Unternehmen kostenfrei nutzbar, kein Weiterverkauf als gehosteter SaaS-Dienst für Dritte ohne gesonderte Lizenzvereinbarung)*.
- **Community-Support:** Hilfe bei Fragen oder Fehlermeldungen erhalten Sie über öffentliche GitHub Issues / Discussions — es besteht kein Anspruch auf kostenlosen 1:1-Einrichtungs- oder Bereitschaftssupport.
- **Rechtlicher Hinweis:** Die Software unterstützt GoBD-konforme Protokollierung, ArbZG-Warnungen und DATEV-Exporte, ersetzt jedoch keine individuelle Rechts- oder Steuerberatung.

---

## Was Sie brauchen

- Einen Standard-Linux-Server (**mindestens 2 vCPU, 4 GB RAM, 20 GB SSD**, z. B. Ubuntu/Debian mit installiertem **Docker** & **Docker Compose v2**, ~5–8 €/Monat).
- Eine eigene Domain oder Subdomain (z. B. `zeit.ihre-firma.de`), deren DNS-Eintrag auf die IP-Adresse Ihres Servers zeigt *(für einen reinen lokalen Test genügt auch `localhost`)*.

---

## Schritt-für-Schritt-Start in 3 Befehlen

### 1. Projekt herunterladen
```sh
git clone <REPOSITORY-URL> timestamps
cd timestamps/zeitralle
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
Beim ersten Start läuft die Datenbank-Einrichtung (`alembic upgrade head`) automatisch durch. Nach ~1–2 Minuten ist Ihre Instanz unter `https://zeit.ihre-firma.de` erreichbar.

### Backup & Wiederherstellung prüfen
Ein Backup-Container sichert Ihre Datenbank jede Nacht um **02:30 UTC** AES-256-verschlüsselt nach `./data/backups/` (14 Tage Aufbewahrung). Ob sich das Backup wirklich wiederherstellen lässt, prüfen Sie jederzeit mit einem Befehl:
```sh
./scripts/test-backup-restore.sh
```

---

## Praxistipp: KI-gestützte Installation (Copy-&-Paste-Prompt)

Falls Sie für die Einrichtung einen KI-Assistenten auf Ihrem Server nutzen möchten, kopieren Sie diesen sicheren Prompt direkt in Ihren Chat:

```text
Bitte richte TimeStamps auf meinem Linux-VPS mithilfe von zeitralle/SELF_HOSTING.md ein.
Meine Domain lautet: <IHRE-DOMAIN>
Meine E-Mail für Let's Encrypt lautet: <IHRE-EMAIL>
Mein Bundesland lautet: <BUNDESLAND-KUERZEL, z. B. NW>

Wichtige Sicherheitsregeln fuer dich als Assistent:
1. Fuehre ./scripts/init-env.sh direkt lokal auf diesem Server aus (mit --domain, --email, --bundesland, --non-interactive).
2. Frage mich NIEMALS nach Klartext-Passwoertern und gib die erzeugten Secrets oder die Datei .env NIEMALS im Chat aus.
3. Starte den Stack per: docker compose -f docker-compose.selfhost.yml up -d --build
4. Pruefe danach /health, erstelle ein Test-Backup und fuehre ./scripts/test-backup-restore.sh aus.
5. Melde mir am Ende nur die erreichbare URL und den Gruen-Status ohne Geheimwerte.
```
