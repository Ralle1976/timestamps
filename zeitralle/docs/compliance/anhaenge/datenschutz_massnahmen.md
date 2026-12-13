# ANHANG B: Datenschutzmaßnahmen (TOM)

**Technische und Organisatorische Maßnahmen gemäß Art. 32 DSGVO**

---

## Dokumenteninformationen

| **Attribut** | **Wert** |
|--------------|----------|
| **Dokumenttitel** | Technische und Organisatorische Maßnahmen (TOM) |
| **Version** | 1.0 |
| **Datum** | 2025-11-19 |
| **Gültigkeit** | TimeStamps Zeiterfassungssystem |
| **Rechtsgrundlage** | Art. 32 DSGVO |

---

## Inhaltsverzeichnis

1. [Zugangskontrolle](#1-zugangskontrolle)
2. [Zugriffskontrolle](#2-zugriffskontrolle)
3. [Trennungskontrolle](#3-trennungskontrolle)
4. [Pseudonymisierung](#4-pseudonymisierung)
5. [Verschlüsselung](#5-verschl%C3%BCsselung)
6. [Verfügbarkeit & Belastbarkeit](#6-verf%C3%BCgbarkeit--belastbarkeit)
7. [Wiederherstellbarkeit](#7-wiederherstellbarkeit)
8. [Evaluierung & Verbesserung](#8-evaluierung--verbesserung)

---

# 1. ZUGANGSKONTROLLE

**Ziel**: Unbefugten Zugang zu Datenverarbeitungsanlagen verhindern

## 1.1 Physische Zugangskontrolle

### Rechenzentrum (PostgreSQL 16, Railway)
- **Hosting**: EU-Central (Frankfurt) bei zertifizierten Anbietern
- **Zertifizierungen**:
  - ISO 27001 (Informationssicherheit)
  - SOC 2 Type II
  - GDPR-konform
- **Zugang**: Biometrische Kontrollen, Überwachung 24/7
- **Physische Sicherheit**:
  - Zugangskontrollsysteme
  - Videoüberwachung
  - Brandschutz
  - Redundante Stromversorgung (USV, Generatoren)

### Büro-Standorte
- **Server/NAS**: Keine (Cloud-only)
- **Arbeitsplätze**: Passwortgeschützte Workstations
- **Laptops**: Full-Disk-Encryption (BitLocker/FileVault)
- **Mobile Geräte**: PIN/Biometrie, Remote-Wipe-Funktion

---

## 1.2 Logische Zugangskontrolle

### Authentifizierung

#### JWT-basierte Authentifizierung
```
Login → JWT (30 Min) + Refresh-Token (7 Tage)
```

**Sicherheitsmaßnahmen**:
- ✅ HTTPS-only (TLS 1.3)
- ✅ Secure Cookies (HttpOnly, SameSite=Strict)
- ✅ Token-Rotation bei Refresh
- ✅ IP-basierte Anomalie-Erkennung (TODO)

#### Passwort-Richtlinien
- **Mindestlänge**: 8 Zeichen
- **Komplexität**: Buchstaben + Zahlen
- **Admin**: Mind. 12 Zeichen empfohlen
- **Speicherung**: Bcrypt-Hash (Self-Hosted JWT Auth)
- **Max. Login-Versuche**: 5 (dann: Account-Sperre für 15 Min)

#### 2FA (Optional, TODO)
- **Admin**: TOTP (Google Authenticator, Authy)
- **Kolonnenführer/Mitarbeiter**: Optional

---

### Session-Management

| **Komponente** | **Gültigkeit** | **Sicherheit** |
|----------------|----------------|----------------|
| **JWT Access Token** | 30 Minuten | HMAC-SHA256, nur HTTPS |
| **Refresh Token** | 7 Tage | Rotation bei Verwendung |
| **Cookie** | Session | HttpOnly, Secure, SameSite=Strict |

**Logout**:
- Client: JWT aus LocalStorage löschen
- Server: Refresh-Token in Blacklist (Redis)

**Auto-Logout**:
- Nach 30 Min Inaktivität (JWT-Ablauf)
- Bei kritischen Aktionen: Re-Authentifizierung

---

### Rate Limiting

```python
RATE_LIMITS = {
    "login": "5/minute",         # Max. 5 Login-Versuche
    "clockin": "10/minute",      # Max. 10 Clock-Ins
    "history": "60/minute",      # Max. 60 History-Anfragen
}
```

**Implementierung**: Redis-basiert (Token Bucket)
**Response bei Limit**: HTTP 429 Too Many Requests

---

# 2. ZUGRIFFSKONTROLLE

**Ziel**: Berechtigte können nur auf Daten zugreifen, für die sie autorisiert sind

## 2.1 Rollenbasierte Zugriffskontrolle (RBAC)

### Rollen
- **Mitarbeiter**: Eigene Daten
- **Kolonnenführer**: Eigene + Kolonnen-Daten
- **Administrator**: Alle Tenant-Daten

**Details**: Siehe Anhang A (Rollen & Berechtigungen)

---

## 2.2 Row Level Security (RLS)

### Multi-Tenant-Isolation

**Prinzip**: Jeder Tenant sieht nur eigene Daten

```sql
-- RLS aktivieren
ALTER TABLE zeiteintrag ENABLE ROW LEVEL SECURITY;

-- Policy: Nur eigener Tenant
CREATE POLICY "tenant_isolation"
    ON zeiteintrag FOR SELECT
    USING (tenant_id = auth.tenant_id());
```

**Test-Validierung**:
```sql
-- User von Tenant A
SET request.jwt.claims = '{"tenant_id": "tenant-a"}';
SELECT * FROM zeiteintrag WHERE tenant_id = 'tenant-b';
-- Result: EMPTY (korrekt!)
```

---

## 2.3 Attribut-basierte Zugriffskontrolle (ABAC)

### Ownership-Prüfung
```sql
-- Mitarbeiter: Nur eigene Einträge
CREATE POLICY "own_entries"
    ON zeiteintrag FOR SELECT
    USING (
        user_id = auth.user_id()
        AND tenant_id = auth.tenant_id()
    );
```

### Kolonnen-basierte Prüfung
```sql
-- Kolonnenführer: Eigene Kolonne
CREATE POLICY "kolonnenführer_kolonne"
    ON zeiteintrag FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND user_id IN (
            SELECT m.id FROM mitarbeiter m
            JOIN kolonnen k ON m.kolonne_id = k.id
            WHERE k.kolonnenführer_id = auth.user_id()
        )
    );
```

---

## 2.4 Least Privilege Principle

### Backend API
- **Public Endpoints**: Keine (außer Login)
- **Authenticated Endpoints**: JWT erforderlich
- **Admin Endpoints**: Rolle "admin" erforderlich

### Datenbank
- **Service Role**: Nur Backend (nicht im Frontend!)
- **Anon Key**: Öffentlich, aber RLS schützt Daten
- **Backend**: Verwendet Service Role für administrative Tasks

---

# 3. TRENNUNGSKONTROLLE

**Ziel**: Daten verschiedener Zwecke getrennt verarbeiten

## 3.1 Multi-Tenant-Architektur

### Datenbank-Ebene
- **Schema**: Shared (1 Datenbank für alle Tenants)
- **Isolation**: Row Level Security (RLS)
- **Tenant-ID**: Pflichtfeld in jeder Tabelle

```sql
-- Jede Tabelle hat tenant_id
CREATE TABLE zeiteintrag (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    ...
);

-- Indices für Performance
CREATE INDEX idx_zeiteintrag_tenant ON zeiteintrag(tenant_id);
```

---

### Application-Ebene
- **JWT**: Enthält `tenant_id`
- **Jede Query**: Filtert automatisch nach `tenant_id`
- **Cross-Tenant-Access**: Technisch unmöglich (RLS)

---

## 3.2 Zweckbindung

### Rechtsgrundlagen

| **Daten** | **Zweck** | **Rechtsgrundlage** |
|-----------|-----------|---------------------|
| **Zeiteinträge** | Lohnabrechnung, Arbeitszeitnachweis | Art. 6 Abs. 1 lit. b DSGVO (Vertrag) |
| **GPS-Daten** | Standort-Nachweis für mobile Arbeit | Art. 6 Abs. 1 lit. a DSGVO (Einwilligung) |
| **Audit-Logs** | Compliance, Sicherheit | Art. 6 Abs. 1 lit. f DSGVO (berechtigtes Interesse) |
| **Personaldaten** | Verwaltung, Kommunikation | Art. 6 Abs. 1 lit. b DSGVO (Vertrag) |

### Zweckänderung
- **Nicht erlaubt**: Verwendung für Zwecke außerhalb der Dokumentation
- **Neue Zwecke**: Erfordern neue Einwilligung oder Rechtsgrundlage

---

## 3.3 Datensparsamkeit (Datenminimierung)

**Prinzip**: Nur notwendige Daten erfassen

### Beispiel: Clock-In
```python
# Pflichtfelder (minimal)
required_fields = ["user_id", "tenant_id", "typ", "timestamp"]

# Optionale Felder (freiwillig)
optional_fields = ["notiz", "gps_lat", "gps_lng", "device_info"]
```

**GPS-Daten**: Nur mit expliziter Einwilligung
**Notizen**: Freiwillig, kein Zwang

---

# 4. PSEUDONYMISIERUNG

**Ziel**: Personenbezogene Daten ohne Zusatzinformationen nicht mehr bestimmten Personen zuordnen

## 4.1 DSGVO-Löschung (Art. 17)

### Account-Löschung
**Problem**: Zeiteinträge müssen 10 Jahre aufbewahrt werden (HGB §257)

**Lösung**: **Pseudonymisierung** statt Löschung

```sql
-- Pseudonymisierung von Personendaten
UPDATE mitarbeiter
SET
    email = 'deleted-' || id || '@anonymized.local',
    name = 'Gelöschter Benutzer',
    vorname = NULL,
    nachname = NULL,
    personalnummer = NULL,
    telefon = NULL,
    is_active = false
WHERE id = $user_id;

-- GPS-Daten sofort löschen
UPDATE zeiteintrag
SET
    gps_lat = NULL,
    gps_lng = NULL,
    device_info = NULL,
    notiz = NULL,
    gps_consent = false,
    gps_zweck = NULL
WHERE user_id = $user_id;

-- Zeiteinträge BEHALTEN (nur User-ID bleibt, pseudonymisiert)
-- zeiteintrag.user_id → verweist auf anonymisierten Mitarbeiter
```

---

## 4.2 Anonymisierung (nach 10 Jahren)

```sql
-- Nach 10 Jahren: Vollständige Anonymisierung
DELETE FROM zeiteintrag WHERE timestamp < NOW() - INTERVAL '10 years';
DELETE FROM audit_log WHERE timestamp < NOW() - INTERVAL '10 years';
```

---

# 5. VERSCHLÜSSELUNG

**Ziel**: Daten gegen unbefugten Zugriff schützen

## 5.1 Verschlüsselung in Transit (In-Transit Encryption)

### HTTPS/TLS
- **Protokoll**: TLS 1.3 (neueste Version)
- **Zertifikat**: Let's Encrypt (automatisch erneuert)
- **HSTS**: HTTP Strict Transport Security aktiviert
- **Cipher Suites**: Nur starke Verschlüsselung (AES-256-GCM)

```
https://zeitralle.de → TLS 1.3 → Backend (Railway)
Backend → TLS 1.3 → Datenbank (PostgreSQL 16)
```

---

### API-Kommunikation
- **Frontend → Backend**: HTTPS-only
- **Backend → Datenbank**: TLS-encrypted (PostgreSQL)
- **Backend → Redis**: TLS-encrypted

---

## 5.2 Verschlüsselung at Rest (At-Rest Encryption)

### Datenbank (PostgreSQL 16 PostgreSQL)
- **Encryption**: AES-256
- **Managed**: PostgreSQL 16 (automatisch)
- **Backups**: Verschlüsselt (AES-256)

### Backups (zusätzlich)
```bash
# Manuelles Backup: GPG-Verschlüsselung
pg_dump $DATABASE_URL | gpg --encrypt --recipient backup@zeitralle.de > backup.dump.gpg
```

---

### File Storage (PostgreSQL 16 Storage)
- **Encryption**: AES-256
- **Zweck**: AU-Bescheinigungen (PDF/JPG)
- **Zugriff**: Signed URLs (temporär, 1h Gültigkeit)

---

## 5.3 Passwort-Hashing

### Bcrypt
- **Algorithmus**: Bcrypt (Self-Hosted JWT Auth)
- **Work Factor**: 10 (Standard)
- **Salt**: Automatisch pro Passwort

```python
# Backend (Self-Hosted JWT Auth managed)
# Kein Klartext-Passwort gespeichert!
hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
```

---

## 5.4 JWT-Signierung

### HMAC-SHA256
- **Algorithmus**: HMAC-SHA256
- **Secret**: 256-bit zufällig (in Env-Variable)
- **Rotation**: Jährlich (TODO: Automatisierung)

```python
# JWT-Struktur
{
  "user_id": "uuid",
  "tenant_id": "uuid",
  "role": "mitarbeiter",
  "exp": 1732000000
}
# Signiert mit HMAC-SHA256(Header + Payload, SECRET)
```

---

# 6. VERFÜGBARKEIT & BELASTBARKEIT

**Ziel**: System verfügbar und belastbar bei Angriffen/Ausfällen

## 6.1 Hochverfügbarkeit

### Infrastruktur

| **Komponente** | **SLA** | **Redundanz** |
|----------------|---------|---------------|
| **Frontend (Vercel)** | 99.99% | Edge CDN (global) |
| **Backend (Railway)** | 99.9% | Auto-Scaling (EU-West) |
| **Datenbank (PostgreSQL 16)** | 99.95% | Multi-AZ (Frankfurt) |
| **Redis (Railway)** | 99.9% | Persistence (AOF + RDB) |

---

### Auto-Scaling
- **Backend**: Horizontal Scaling (Railway)
- **Datenbank**: Read-Replicas (PostgreSQL 16 Pro Plan, optional)
- **CDN**: Edge-Caching (Vercel)

---

## 6.2 DDoS-Schutz

### Cloudflare (optional, TODO)
- **Layer 3/4**: Netzwerk-Ebene (SYN Flood, UDP Flood)
- **Layer 7**: Application-Ebene (HTTP Flood)
- **Bot-Erkennung**: Challenge-Response

### Rate Limiting (Backend)
- **Login**: 5 Versuche/Minute
- **Clock-In**: 10 Requests/Minute
- **API**: 60 Requests/Minute

---

## 6.3 Monitoring & Alerting

### Sentry (Error Monitoring)
- **Errors**: Automatische Erfassung + Benachrichtigung
- **Performance**: Slow Queries, API-Latenz
- **Alerts**: Email/Slack bei kritischen Fehlern

### Uptime Monitoring (TODO)
- **Tool**: UptimeRobot oder Pingdom
- **Checks**: Jede Minute (HTTP 200 Status)
- **Alerts**: Bei 3× Downtime

---

# 7. WIEDERHERSTELLBARKEIT

**Ziel**: Daten nach Verlust/Angriff wiederherstellen

## 7.1 Backup-Strategie

### Täglich (30 Tage Retention)
- **Durchführung**: PostgreSQL 16 automatisch (PITR)
- **Zeit**: 03:00 Uhr UTC
- **Speicherort**: PostgreSQL 16 Backup Storage (EU-Central)
- **Verschlüsselung**: AES-256

### Monatlich (12 Monate Retention)
- **Format**: Custom Format (.dump)
- **Speicherort**: S3 Glacier Deep Archive
- **Test**: Wiederherstellung in Test-Environment

### Jährlich (10 Jahre Retention)
- **Format**: SQL + Custom Format
- **Speicherort**: Offline Storage (USB/Tape) + Cloud
- **Signatur**: SHA-256 Hash

**Details**: Siehe Verfahrensdokumentation Kapitel 5

---

## 7.2 Disaster Recovery Plan

### RTO/RPO

| **Szenario** | **RTO** | **RPO** |
|--------------|---------|---------|
| **Database-Ausfall** | 4 Stunden | 1 Stunde (PITR) |
| **Backend-Ausfall** | 1 Stunde | 0 (stateless) |
| **Frontend-Ausfall** | 15 Minuten | 0 (stateless) |
| **Komplett-Ausfall** | 24 Stunden | 24 Stunden |

---

### Wiederherstellungs-Prozedur
1. **Neues PostgreSQL 16-Projekt** erstellen
2. **Backup entschlüsseln**: `gpg --decrypt backup.dump.gpg > backup.dump`
3. **Restore**: `pg_restore --dbname=$NEW_DB_URL backup.dump`
4. **Validierung**: Tests durchführen (Login, Clock-In, Reporting)
5. **DNS-Switch**: Backend auf neue Datenbank umstellen

---

## 7.3 Wiederherstellungstests

**Turnus**: Quartalsweise
**Verantwortlich**: IT-Administrator

**Checkliste**:
- [ ] Backup abrufen (S3 Glacier)
- [ ] Entschlüsselung testen
- [ ] Restore in Test-Environment
- [ ] Validierung (Sample-Queries)
- [ ] Dokumentation aktualisieren

---

# 8. EVALUIERUNG & VERBESSERUNG

**Ziel**: Kontinuierliche Überprüfung und Verbesserung der TOM

## 8.1 Security Audits

### Interne Audits
- **Turnus**: Halbjährlich
- **Verantwortlich**: IT-Administrator + Datenschutzbeauftragter
- **Checkliste**:
  - [ ] Passwort-Richtlinien eingehalten?
  - [ ] RLS-Policies aktiv?
  - [ ] Backup-Tests erfolgreich?
  - [ ] Rate Limiting funktioniert?
  - [ ] Audit-Logs vollständig?

### Externe Audits (optional)
- **Turnus**: Jährlich (empfohlen für Enterprise)
- **Anbieter**: IT-Security-Firma
- **Umfang**: Penetration Testing, Code Review

---

## 8.2 Vulnerability Management

### Dependency Updates
- **Turnus**: Monatlich
- **Tool**: Dependabot (GitHub)
- **Kritische Updates**: Innerhalb 24h
- **Minor Updates**: Innerhalb 7 Tage

```bash
# Backend: requirements.txt
pip list --outdated

# Frontend: package.json
npm outdated
```

---

### CVE-Monitoring
- **Tool**: Snyk oder GitHub Security Alerts
- **Alerts**: Automatische Benachrichtigung bei CVEs

---

## 8.3 Penetration Testing (Optional)

### Umfang
- **Authentication**: JWT, Passwort-Reset
- **Authorization**: RLS, RBAC
- **Injection**: SQL-Injection, XSS
- **CSRF**: Cross-Site Request Forgery
- **Rate Limiting**: Brute-Force-Schutz

### Turnus
- **Erstmalig**: Vor Production-Launch
- **Regelmäßig**: Jährlich

---

## 8.4 Incident Response Plan

### Security-Incident-Kategorien

| **Kategorie** | **Beispiel** | **Reaktionszeit** |
|---------------|--------------|-------------------|
| **CRITICAL** | Daten-Leak, SQL-Injection | Sofort (15 Min) |
| **HIGH** | Brute-Force-Angriff erfolgreich | 1 Stunde |
| **MEDIUM** | Anomalie im Audit-Log | 4 Stunden |
| **LOW** | Fehlgeschlagene Login-Versuche | 24 Stunden |

---

### Incident-Response-Prozess

```mermaid
flowchart TD
    Incident([Security-Incident erkannt]) --> Kategorisierung[Schweregrad einordnen]
    Kategorisierung --> NotifyTeam[Team benachrichtigen:<br/>IT-Admin + DSB + Management]
    NotifyTeam --> Contain[Eindämmen:<br/>Account sperren, IP blocken]
    Contain --> Investigate[Untersuchen:<br/>Audit-Logs prüfen, Umfang ermitteln]
    Investigate --> Remediate[Beheben:<br/>Patch, Passwort-Reset, Config-Fix]
    Remediate --> Document[Dokumentieren:<br/>Incident-Report]
    Document --> Notify{Meldepflicht?<br/>DSGVO Art. 33}
    Notify -->|Ja| ReportDSB[Datenschutzbehörde melden<br/>innerhalb 72h]
    Notify -->|Nein| InternalOnly[Nur intern dokumentieren]
    ReportDSB --> NotifyUsers[Betroffene benachrichtigen<br/>DSGVO Art. 34]
    NotifyUsers --> Review[Post-Mortem:<br/>Lessons Learned]
    InternalOnly --> Review
    Review --> Improve[TOM verbessern]
    Improve --> End([Incident geschlossen])
```

---

### DSGVO-Meldepflicht (Art. 33)

**Binnen 72 Stunden** an Datenschutzbehörde melden bei:
- Verlust/Diebstahl personenbezogener Daten
- Unbefugter Zugriff auf Daten
- Daten-Leak (z.B. öffentlich zugänglich)

**Ausnahmen**: Wenn Risiko für Betroffene unwahrscheinlich

---

## 8.5 Security-Checkliste (Jährlich)

### Technische Maßnahmen

- [ ] **Zugangskontrolle**:
  - [ ] JWT-Secret rotiert?
  - [ ] 2FA aktiviert (Admin)?
  - [ ] Passwort-Richtlinien eingehalten?

- [ ] **Zugriffskontrolle**:
  - [ ] RLS-Policies aktiv?
  - [ ] Rollen korrekt zugewiesen?
  - [ ] Least Privilege eingehalten?

- [ ] **Verschlüsselung**:
  - [ ] TLS 1.3 aktiv?
  - [ ] HTTPS-only?
  - [ ] Backups verschlüsselt?

- [ ] **Verfügbarkeit**:
  - [ ] Backups funktionieren?
  - [ ] Wiederherstellungstest erfolgreich?
  - [ ] Monitoring aktiv?

### Organisatorische Maßnahmen

- [ ] **Schulungen**:
  - [ ] Mitarbeiter geschult (DSGVO, Security)?
  - [ ] Admins geschult (Incident Response)?

- [ ] **Dokumentation**:
  - [ ] Verfahrensdokumentation aktuell?
  - [ ] TOM aktualisiert?
  - [ ] Incident-Reports archiviert?

- [ ] **Audits**:
  - [ ] Internes Audit durchgeführt?
  - [ ] Penetration Testing (optional)?

---

# ZUSAMMENFASSUNG

## Compliance-Status

| **DSGVO-Artikel** | **Anforderung** | **Umsetzung** | **Status** |
|-------------------|-----------------|---------------|------------|
| **Art. 5** | Datenminimierung | Nur notwendige Daten | ✅ ERFÜLLT |
| **Art. 6** | Rechtsgrundlage | Vertrag (lit. b) + Einwilligung (lit. a) | ✅ ERFÜLLT |
| **Art. 15** | Auskunftsrecht | Datenexport-Endpoint | ⚠️ TODO (C-003) |
| **Art. 17** | Löschrecht | Pseudonymisierung | ⚠️ TODO (C-004) |
| **Art. 25** | Privacy by Design | RLS, Minimierung | ✅ ERFÜLLT |
| **Art. 32** | Sicherheit | TOM-Dokument | ✅ ERFÜLLT |
| **Art. 33** | Meldepflicht | Incident-Response-Plan | ✅ ERFÜLLT |

---

## Nächste Schritte

### P0 (Kritisch, vor Launch)
1. ✅ TOM-Dokument erstellen
2. ⚠️ Datenexport implementieren (C-003)
3. ⚠️ Pseudonymisierung implementieren (C-004)
4. ⚠️ 2FA für Admins aktivieren (optional)

### P1 (Wichtig, nach Launch)
5. ⚠️ Penetration Testing durchführen
6. ⚠️ Externe Security-Audit
7. ⚠️ Cloudflare DDoS-Schutz

### P2 (Nice-to-Have)
8. ⚠️ ISO 27001 Zertifizierung
9. ⚠️ SOC 2 Compliance

---

**Kontakt**:
- **Datenschutzbeauftragter**: dsb@zeitralle.de
- **IT-Sicherheit**: security@zeitralle.de
- **Incident-Meldung**: incident@zeitralle.de

---

**Ende Anhang B: Datenschutzmaßnahmen (TOM)**
