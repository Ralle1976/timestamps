# Audit Integrity Check Cronjob Setup

## Übersicht

Der `audit_integrity_check.py` Script prüft täglich die Integrität der Audit-Logs und sendet Alerts bei erkannter Manipulation.

## Installation

### 1. Script ausführbar machen

```bash
chmod +x <APP_DIR>/zeitralle/scripts/audit_integrity_check.py
```

### 2. Log-Verzeichnis erstellen

```bash
sudo mkdir -p /var/log/zeitralle
sudo chown www-data:www-data /var/log/zeitralle
```

### 3. Cronjob einrichten

**Als Root/Sudo**:
```bash
sudo crontab -e
```

**Füge folgende Zeile hinzu**:
```bash
# TimeStamps - Daily Audit Log Integrity Check (3:00 AM)
0 3 * * * /usr/bin/python3 <APP_DIR>/zeitralle/scripts/audit_integrity_check.py >> /var/log/zeitralle/audit_check.log 2>&1
```

**Alterativ als Systemd Timer** (empfohlen):

1. Erstelle Service-Datei:
```bash
sudo nano /etc/systemd/system/zeitralle-audit-check.service
```

```ini
[Unit]
Description=TimeStamps Audit Log Integrity Check
After=network.target postgresql.service

[Service]
Type=oneshot
User=www-data
Group=www-data
WorkingDirectory=<APP_DIR>/zeitralle
ExecStart=/usr/bin/python3 <APP_DIR>/zeitralle/scripts/audit_integrity_check.py
StandardOutput=append:/var/log/zeitralle/audit_check.log
StandardError=append:/var/log/zeitralle/audit_check_error.log

[Install]
WantedBy=multi-user.target
```

2. Erstelle Timer-Datei:
```bash
sudo nano /etc/systemd/system/zeitralle-audit-check.timer
```

```ini
[Unit]
Description=TimeStamps Audit Log Integrity Check Timer
Requires=zeitralle-audit-check.service

[Timer]
OnCalendar=daily
OnCalendar=*-*-* 03:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

3. Aktiviere Timer:
```bash
sudo systemctl daemon-reload
sudo systemctl enable zeitralle-audit-check.timer
sudo systemctl start zeitralle-audit-check.timer
```

4. Prüfe Status:
```bash
sudo systemctl status zeitralle-audit-check.timer
sudo systemctl list-timers --all | grep zeitralle
```

## Usage

### Täglicher Check (alle Tenants)

```bash
python3 audit_integrity_check.py
```

**Output**:
```
2025-01-19 03:00:00 - INFO - Starting daily audit log integrity check...
2025-01-19 03:00:01 - INFO - ✅ Audit log integrity OK for tenant Firma Müller GmbH (1523 entries)
2025-01-19 03:00:02 - INFO - ✅ Audit log integrity OK for tenant Bau AG (842 entries)
2025-01-19 03:00:03 - INFO - ✅ Daily integrity check completed: 25/25 OK
```

### Check für bestimmten Tenant

```bash
python3 audit_integrity_check.py --tenant-id=abc-123-def-456
```

### Forensischer Export

```bash
python3 audit_integrity_check.py --export --tenant-id=abc-123-def-456
```

**Output**:
```
Forensic export created: <APP_DIR>/zeitralle/forensic_exports/audit_log_forensic_firma-mueller_20250119_153045.json
```

### Dry-Run (keine Alerts)

```bash
python3 audit_integrity_check.py --dry-run
```

### Verbose Mode

```bash
python3 audit_integrity_check.py --verbose
```

## Monitoring

### Log-Rotation

**Erstelle Log-Rotation-Config**:
```bash
sudo nano /etc/logrotate.d/zeitralle
```

```
/var/log/zeitralle/*.log {
    daily
    rotate 30
    compress
    delaycompress
    notifempty
    create 0640 www-data www-data
    sharedscripts
    postrotate
        systemctl reload zeitralle-backend || true
    endscript
}
```

### Monitoring mit Prometheus

**Metrics-Endpoint**:
```bash
curl http://localhost:8000/metrics/prometheus
```

**Beispiel-Metriken**:
```
# HELP zeitralle_audit_log_total Total audit log entries
# TYPE zeitralle_audit_log_total gauge
zeitralle_audit_log_total{tenant_id="abc-123"} 1523

# HELP zeitralle_audit_log_integrity Audit log integrity percentage
# TYPE zeitralle_audit_log_integrity gauge
zeitralle_audit_log_integrity{tenant_id="abc-123"} 100.0

# HELP zeitralle_audit_log_tampering_detected Tampering detection (1 if detected)
# TYPE zeitralle_audit_log_tampering_detected gauge
zeitralle_audit_log_tampering_detected{tenant_id="abc-123"} 0
```

## Alert-Konfiguration

### Email-Alerts

**TODO: Konfiguriere SMTP in `app/core/config.py`**:
```python
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = "alerts@zeitralle.de"
SMTP_PASSWORD = "***"
ALERT_RECIPIENTS = ["admin@firma.de", "security@firma.de"]
```

### Slack-Alerts

**TODO: Konfiguriere Slack Webhook**:
```python
SLACK_WEBHOOK_URL = "https://hooks.slack.com/services/..."
SLACK_CHANNEL = "#security-alerts"
```

### SMS-Alerts (optional)

**TODO: Konfiguriere Twilio**:
```python
TWILIO_ACCOUNT_SID = "..."
TWILIO_AUTH_TOKEN = "..."
TWILIO_PHONE_NUMBER = "+49..."
ALERT_PHONE_NUMBERS = ["+49...", "+49..."]
```

## Troubleshooting

### Script läuft nicht

**Check Python Path**:
```bash
which python3
# Update cronjob with correct path
```

**Check Permissions**:
```bash
ls -la <APP_DIR>/zeitralle/scripts/audit_integrity_check.py
# Should be executable: -rwxr-xr-x
```

### Cronjob läuft nicht

**Check Cronjob Status**:
```bash
sudo systemctl status cron
sudo grep CRON /var/log/syslog
```

**Test Cronjob manually**:
```bash
sudo -u www-data /usr/bin/python3 <APP_DIR>/zeitralle/scripts/audit_integrity_check.py
```

### Logs leer

**Check Log Permissions**:
```bash
sudo chown www-data:www-data /var/log/zeitralle/*.log
sudo chmod 644 /var/log/zeitralle/*.log
```

## Best Practices

1. **Test regelmäßig**: Führe wöchentlich einen Test-Run aus
2. **Monitor Alerts**: Prüfe, ob Alerts ankommen (Test mit `--dry-run`)
3. **Backup vor Check**: Automatisches Backup vor Integrity Check
4. **Forensische Exporte**: Monatlich Exporte erstellen (als Backup)
5. **Log-Review**: Wöchentlich Logs prüfen

## Security

- **Restricted Access**: Nur Admins können Integrity Check ausführen
- **Audit Trail**: Alle Checks werden selbst im Audit-Log protokolliert
- **Immutable**: Script kann Audit-Logs NICHT ändern (nur lesen)
- **Encrypted Exports**: Forensische Exporte sollten verschlüsselt werden (TODO)

## MS 13: Pausenautomatik und Hinweis-Digest

Zwei weitere Läufe liegen in `ms13_cron.py`. Beide sind idempotent und ändern
nichts, was nicht durch die Mandanten-Einstellungen freigegeben ist.

```bash
cd /opt/zeiterfassung/zeitralle
python -m scripts.ms13_cron pausen     # Pausenautomatik je Mandant, gestern..heute
python -m scripts.ms13_cron hinweise   # Tagesdigest an Admins, nur wenn Hinweise offen
```

| Lauf | Wirkung | Voraussetzung |
|---|---|---|
| `pausen` | Ergänzt fehlende Pausen geschlossener Schichten als manuelle, gekennzeichnete `pause_start`/`pause_ende`-Einträge mit Audit | `tenant_settings.pause_automatisch = true` |
| `hinweise` | Mailt die offenen Hinweise an die aktiven Admins des Mandanten | Mailserver in den Mandanten-Einstellungen oder `SMTP_*` in der Umgebung |

Cron-Beispiel (täglich 06:00):

```cron
0 6 * * * cd /opt/zeiterfassung/zeitralle && python -m scripts.ms13_cron pausen  >> /var/log/zeitralle/ms13.log 2>&1
5 6 * * * cd /opt/zeiterfassung/zeitralle && python -m scripts.ms13_cron hinweise >> /var/log/zeitralle/ms13.log 2>&1
```

Ein Fehler je Mandant bricht den Lauf nicht ab; der Exit-Code ist 1, sobald
mindestens ein Mandant gescheitert ist (Monitoring kann darauf reagieren).
