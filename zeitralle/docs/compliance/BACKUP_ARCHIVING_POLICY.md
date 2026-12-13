# TimeStamps - Backup & Archivierungs-Policy

**Version**: 1.0
**Datum**: 2025-01-19
**Status**: Produktiv
**Autor**: Ralle

---

## 🔒 Rechtliche Grundlage

### HGB §257 - Aufbewahrungspflicht
> **Aufbewahrung von Unterlagen: 10 Jahre**

Folgende Unterlagen sind 10 Jahre aufzubewahren:
- ✅ Zeiterfassungsdaten (Zeiteinträge)
- ✅ Arbeitszeitkonten
- ✅ Urlaubsanträge und Genehmigungen
- ✅ Audit-Logs

### HGB §283b - Strafvorschriften
> ⚠️ **Freiheitsstrafe bis zu 2 Jahren** oder Geldstrafe bei fehlender Aufbewahrung

### DSGVO Art. 17 - Recht auf Löschung
> **Löschpflicht nach Ablauf der Aufbewahrungsfrist**

Nach Ablauf der 10-Jahres-Frist müssen Daten DSGVO-konform gelöscht werden.

---

## 📦 Backup-Strategie

### 1. Backup-Frequenz & Retention

| Backup-Typ | Frequenz | Retention | Speicherort |
|------------|----------|-----------|-------------|
| **Täglich** | Jeden Tag um 01:00 AM | 30 Tage | S3 Bucket (verschlüsselt) |
| **Wöchentlich** | Sonntag um 02:00 AM | 3 Monate | S3 Glacier |
| **Monatlich** | 1. Tag des Monats um 03:00 AM | 12 Monate | S3 Glacier Deep Archive |
| **Jährlich** | 1. Januar um 04:00 AM | **10 Jahre** | Offsite Backup (HGB §257) |

### 2. Backup-Verschlüsselung

**Standard**: AES-256 Verschlüsselung

```bash
# Beispiel: Backup mit Verschlüsselung
pg_dump zeitralle_db | openssl enc -aes-256-cbc -salt -out backup.sql.enc
```

**Key Management**:
- Schlüssel rotieren: Jährlich
- Schlüssel-Backup: Separater Tresor
- Zugriff: Nur Admin + DevOps Lead

### 3. Backup-Speicherorte

#### Production Backups
- **Primary**: AWS S3 (eu-central-1)
- **Secondary**: AWS S3 (eu-west-1) - Geo-Redundanz
- **Offsite**: Hetzner Storage Box (Langzeitarchiv)

#### Wichtig: 3-2-1 Backup-Regel
- ✅ **3** Kopien der Daten
- ✅ **2** verschiedene Medientypen
- ✅ **1** Kopie offsite (nicht gleicher Server!)

---

## 🗄️ Archivierungs-Strategie

### 1. Produktions-Daten vs. Archive

```
┌─────────────────────────────────────────────────────────────┐
│                    DATENLEBENSZYKLUS                        │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  [0-12 Monate]  → Production-Tabellen (schneller Zugriff)  │
│                                                             │
│  [1-10 Jahre]   → Archive-Tabellen (Read-Only)             │
│                                                             │
│  [>10 Jahre]    → DSGVO-konforme Löschung                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 2. Archivierungs-Prozess

#### Monatliche Archivierung (1. Tag des Monats)

```sql
-- Automatisch via PostgreSQL 16 Cron
SELECT archive_old_data(
    tenant_id,
    CURRENT_DATE - INTERVAL '1 year'
)
FROM tenants
WHERE is_active = true;
```

**Was wird archiviert?**
- ✅ Zeiteinträge älter als 1 Jahr
- ✅ Anträge älter als 1 Jahr
- ✅ Arbeitszeitkonten älter als 1 Jahr

**Archiv-Eigenschaften**:
- ❌ Kein UPDATE erlaubt (Read-Only)
- ❌ Kein DELETE erlaubt (nur via Admin-Funktion)
- ✅ Nur SELECT für Admins
- ✅ Checksummen für Integrität

#### Jährliche 10-Jahres-Löschung (1. Januar)

```sql
-- Automatisch via PostgreSQL 16 Cron
SELECT delete_old_archived_data(
    tenant_id,
    10  -- Retention: 10 Jahre (HGB §257)
)
FROM tenants
WHERE is_active = true;
```

### 3. Archive-Integritätsprüfung

**Quartalsmäßig**: Prüfe Checksummen

```sql
SELECT * FROM verify_archive_integrity(tenant_id, 'zeiteintrag');
```

**Bei Fehler**:
1. ⚠️ Alert an Admins
2. 🔍 Restore aus Backup
3. 📝 Incident-Report erstellen

---

## 🔄 Restore-Prozess

### 1. Restore-Tests

**Frequenz**: Quartalsmäßig (alle 3 Monate)

**Testprotokoll**:
```
✅ Test 1: Tägliches Backup wiederherstellen
✅ Test 2: Wöchentliches Backup wiederherstellen
✅ Test 3: Monatliches Backup wiederherstellen
✅ Test 4: Jährliches Backup wiederherstellen
✅ Test 5: Archiv-Daten abrufen und exportieren
```

### 2. Disaster Recovery

**RTO (Recovery Time Objective)**: 4 Stunden
**RPO (Recovery Point Objective)**: 24 Stunden

#### Emergency Restore Procedure

```bash
# 1. Download Backup
aws s3 cp s3://zeitralle-backups/daily/backup_latest.sql.enc .

# 2. Entschlüsseln
openssl enc -aes-256-cbc -d -in backup_latest.sql.enc -out backup.sql

# 3. Restore
psql -h localhost -U postgres zeitralle_db < backup.sql

# 4. Verifizieren
psql -c "SELECT COUNT(*) FROM zeiteintrag;"
```

### 3. Point-in-Time Recovery (PITR)

PostgreSQL 16 bietet automatisch PITR für 7 Tage.

```sql
-- Restore zu bestimmtem Zeitpunkt
SELECT * FROM restore_to_point_in_time('2025-01-15 10:30:00');
```

---

## 📊 Monitoring & Alerts

### 1. Backup-Monitoring

**Daily Checks**:
- ✅ Backup erfolgreich durchgeführt?
- ✅ Backup-Größe plausibel?
- ✅ Backup-Upload zu S3 erfolgreich?

**Alerts**:
- ⚠️ Backup fehlgeschlagen → Email an DevOps
- ⚠️ Backup-Größe < 50% des Vorwerts → Email an DevOps
- ⚠️ S3-Upload fehlgeschlagen → Email an DevOps + SMS

### 2. Archiv-Monitoring

**Monatliche Checks**:
- ✅ Archivierung durchgeführt?
- ✅ Checksummen korrekt?
- ✅ Archive-Tabellen nicht modifiziert?

**Alerts**:
- ⚠️ Archivierung >30 Tage überfällig → Email an Admin
- 🚨 Checksumme ungültig → Email an Admin + DevOps (CRITICAL!)
- ⚠️ Archive-Tabelle wurde modifiziert → Email an Admin (Security-Incident!)

### 3. Compliance-Monitoring

**Jährliche Checks** (Audit):
- ✅ Alle Daten <10 Jahre archiviert?
- ✅ Alle Daten >10 Jahre gelöscht?
- ✅ Restore-Tests durchgeführt?
- ✅ Backup-Verschlüsselung aktiv?

---

## 🔐 Zugriffskontrolle

### 1. Backup-Zugriff

| Rolle | Backup erstellen | Backup herunterladen | Restore durchführen |
|-------|------------------|----------------------|---------------------|
| **Admin** | ❌ | ❌ | ❌ |
| **DevOps** | ✅ | ✅ | ✅ |
| **DevOps Lead** | ✅ | ✅ | ✅ |

### 2. Archiv-Zugriff

| Rolle | Archive lesen | Archive modifizieren | Archive löschen |
|-------|---------------|----------------------|-----------------|
| **Admin** | ✅ (nur eigener Tenant) | ❌ | ❌ |
| **Mitarbeiter** | ❌ | ❌ | ❌ |
| **System** | ✅ | ❌ | ✅ (nur 10-Jahres-Funktion) |

---

## 📝 Archivierungs-Log

Alle Archivierungsvorgänge werden geloggt:

```sql
SELECT * FROM archive_metadata
WHERE tenant_id = 'xxx'
ORDER BY archive_date DESC;
```

**Log-Felder**:
- `archive_date`: Wann wurde archiviert?
- `table_name`: Welche Tabelle?
- `record_count`: Anzahl archivierter Datensätze
- `checksum`: SHA256-Checksumme
- `status`: completed / failed
- `error_message`: Falls fehlgeschlagen

---

## 🚀 Automatisierung

### 1. PostgreSQL 16 Cron Jobs

```sql
-- Monatliche Archivierung (1. Tag des Monats um 2 AM)
SELECT cron.schedule(
    'monthly-archiving',
    '0 2 1 * *',
    $$
    SELECT archive_old_data(id, CURRENT_DATE - INTERVAL '1 year')
    FROM tenants WHERE is_active = true;
    $$
);

-- Jährliche 10-Jahres-Löschung (1. Januar um 3 AM)
SELECT cron.schedule(
    'yearly-10y-deletion',
    '0 3 1 1 *',
    $$
    SELECT delete_old_archived_data(id, 10)
    FROM tenants WHERE is_active = true;
    $$
);
```

### 2. Python Script

```bash
# Manuell ausführen
python /opt/zeitralle/scripts/archive_old_data.py

# Mit Dry-Run (Simulation)
python /opt/zeitralle/scripts/archive_old_data.py --dry-run

# Nur bestimmten Tenant
python /opt/zeitralle/scripts/archive_old_data.py --tenant-id <UUID>
```

### 3. Systemd Timer (Alternative zu Cron)

```ini
# /etc/systemd/system/zeitralle-archive.timer
[Unit]
Description=TimeStamps monatliche Archivierung

[Timer]
OnCalendar=monthly
OnCalendar=*-*-01 02:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

---

## 📋 Checklisten

### Monatliche Archivierungs-Checkliste

- [ ] Archivierung erfolgreich durchgeführt?
- [ ] Alle Tenants archiviert?
- [ ] Checksummen erstellt?
- [ ] Archive-Metadata erstellt?
- [ ] Report-Email an Admins gesendet?
- [ ] Archiv-Größe plausibel?
- [ ] Keine Fehler in Logs?

### Jährliche 10-Jahres-Löschung Checkliste

- [ ] 10-Jahres-Löschung durchgeführt?
- [ ] Anzahl gelöschter Datensätze dokumentiert?
- [ ] Audit-Log erstellt?
- [ ] Report an Datenschutzbeauftragten?
- [ ] Compliance-Check durchgeführt?

### Quartalsmäßige Restore-Test Checkliste

- [ ] Tägliches Backup getestet?
- [ ] Wöchentliches Backup getestet?
- [ ] Monatliches Backup getestet?
- [ ] Jährliches Backup getestet?
- [ ] Archiv-Zugriff getestet?
- [ ] RTO/RPO eingehalten?
- [ ] Test-Report erstellt?

---

## 📞 Kontakte & Verantwortlichkeiten

| Rolle | Name | Email | Telefon |
|-------|------|-------|---------|
| **DevOps Lead** | TBD | devops@zeitralle.de | +49 XXX XXXXXXX |
| **Datenschutzbeauftragter** | TBD | noreply@example.com | +49 XXX XXXXXXX |
| **Compliance Officer** | TBD | compliance@zeitralle.de | +49 XXX XXXXXXX |

---

## 📚 Weitere Dokumentation

- [PostgreSQL 16 Cron Setup](zeitralle/scripts/README_CRONJOB_SETUP.md)
- [Archive API Dokumentation](../api/ARCHIVE_API.md)
- [GoBD & EU-Compliance Report](./GOBD_EU_COMPLIANCE_REPORT.md)

---

## 🔄 Änderungshistorie

| Version | Datum | Autor | Änderungen |
|---------|-------|-------|------------|
| 1.0 | 2025-01-19 | Ralle | Initiale Version |

---

**⚠️ WICHTIG**: Diese Policy ist rechtlich bindend und muss von allen DevOps-Mitarbeitern befolgt werden. Verstöße können strafrechtliche Konsequenzen haben (HGB §283b).
