# TimeStamps - Risiko-Management & Fallback-Pläne

## KRITISCHE RISIKEN (aus Tech-Lead-Analyse)

Basierend auf der vorherigen Agent-Analyse wurden 3 kritische Risiken identifiziert:

1. **PostgreSQL RLS Performance bei 500+ Users**
2. **Rundungslogik-Manipulation durch Client**
3. **DSGVO-Compliance & Datenlöschung**

---

## RISIKO 1: PostgreSQL RLS PERFORMANCE

### Beschreibung
Row Level Security (RLS) Policies können bei hoher Last (500+ gleichzeitige User) zu Latenz-Problemen führen.

### Wahrscheinlichkeit
**MEDIUM** (30-40%)
- PostgreSQL RLS ist performant bis ~200 User
- Kritisch wird es bei komplexen Joins mit RLS
- Besonders kritisch: `zeiteintrag` Tabelle mit Millionen Einträgen

### Impact
**HIGH**
- API Response Times >2s unakzeptabel
- User-Frustration bei langsamem Clock-In
- Potentiell unbenutzbar bei Scale

---

### Früherkennung

**Metriken überwachen**:
```sql
-- Query Performance Monitoring
SELECT
    query,
    mean_exec_time,
    calls
FROM pg_stat_statements
WHERE mean_exec_time > 100  -- >100ms
ORDER BY mean_exec_time DESC
LIMIT 20;
```

**Schwellwerte**:
- WARNING: Durchschnittliche Query-Zeit >100ms
- CRITICAL: Durchschnittliche Query-Zeit >500ms
- EMERGENCY: API-Response-Zeit >2s

**Monitoring Tools**:
- PostgreSQL 16 Dashboard → Database → Performance
- Sentry Performance Monitoring
- Custom Prometheus Metrics

---

### Präventive Maßnahmen

#### 1. Optimierte Indexierung (SOFORT implementieren)
```sql
-- Migration: 004_performance_indexes.sql

-- Zeiterfassung: Composite Index für häufige Queries
CREATE INDEX CONCURRENTLY idx_zeiteintrag_user_tenant_timestamp
ON zeiteintrag(user_id, tenant_id, timestamp DESC);

-- Kolonnen-Zuordnung
CREATE INDEX CONCURRENTLY idx_zeiteintrag_kolonne_tenant
ON zeiteintrag(kolonne_id, tenant_id);

-- Anträge nach Status
CREATE INDEX CONCURRENTLY idx_antrag_tenant_status_created
ON antrag(tenant_id, status, created_at DESC);

-- Partial Index für aktive Einträge
CREATE INDEX CONCURRENTLY idx_zeiteintrag_active
ON zeiteintrag(tenant_id, timestamp)
WHERE timestamp > NOW() - INTERVAL '90 days';
```

#### 2. Query-Optimierung
```python
# FALSCH: N+1 Query Problem
for eintrag in zeiteintraege:
    user = get_user(eintrag.user_id)  # N separate Queries!

# RICHTIG: JOIN oder Eager Loading
zeiteintraege = (
    db.query(ZeitEintrag)
    .join(Mitarbeiter)
    .filter(ZeitEintrag.tenant_id == tenant_id)
    .all()
)
```

#### 3. Caching-Strategie
```python
# Redis Cache für Tenant Settings (ändern sich selten)
@cached(ttl=3600)  # 1 Stunde
async def get_tenant_settings(tenant_id: UUID):
    return await db.query(TenantSettings).filter_by(tenant_id=tenant_id).first()

# Redis Cache für Kolonnen-Liste
@cached(ttl=600)  # 10 Minuten
async def get_kolonnen(tenant_id: UUID):
    return await db.query(Kolonnen).filter_by(tenant_id=tenant_id).all()
```

---

### Fallback-Plan A: Query-Refactoring

**Trigger**: Query-Zeit >100ms konstant über 24h

**Maßnahmen**:
1. Identifiziere langsame Queries via `pg_stat_statements`
2. Refactor zu Materialized Views:
```sql
-- Materialized View für tägliche Summen (statt live calculation)
CREATE MATERIALIZED VIEW daily_work_summary AS
SELECT
    user_id,
    tenant_id,
    DATE(timestamp) as datum,
    SUM(EXTRACT(EPOCH FROM (timestamp_gerundet - LAG(timestamp_gerundet) OVER (PARTITION BY user_id ORDER BY timestamp)))) / 3600 as stunden
FROM zeiteintrag
WHERE typ IN ('kommen', 'gehen')
GROUP BY user_id, tenant_id, datum;

-- Refresh täglich um 02:00 Uhr
CREATE INDEX ON daily_work_summary(user_id, datum);
```

**Zeitaufwand**: 8-12 Stunden
**Risiko**: Medium (Breaking Changes möglich)

---

### Fallback-Plan B: RLS Bypass für Read-Only

**Trigger**: RLS Overhead >200ms bei SELECT Queries

**Maßnahmen**:
1. Service-Role Key für interne Queries (umgeht RLS)
2. Tenant-Filtering manuell im Application Code:
```python
# Statt RLS Policy
async def get_zeiteintraege(tenant_id: UUID, user_id: UUID):
    # Manueller Tenant-Check (kein RLS Overhead)
    query = (
        db.query(ZeitEintrag)
        .filter(ZeitEintrag.tenant_id == tenant_id)  # Manual Filter
        .filter(ZeitEintrag.user_id == user_id)
    )
    return await query.all()
```

**WICHTIG**: RLS bleibt aktiv für INSERT/UPDATE/DELETE (Sicherheit!)

**Zeitaufwand**: 4-6 Stunden
**Risiko**: LOW (nur Read-Queries betroffen)

---

### Fallback-Plan C: Database Sharding

**Trigger**: Keine Verbesserung durch Plan A + B, >1000 User

**Maßnahmen**:
1. Tenant-basiertes Sharding:
   - Shard 1: Tenants A-M
   - Shard 2: Tenants N-Z
2. Connection Pooling nach Tenant-ID:
```python
def get_db_shard(tenant_id: UUID):
    # Hash tenant_id to determine shard
    shard_id = int(tenant_id.hex[:8], 16) % NUM_SHARDS
    return db_pools[shard_id]
```

**Zeitaufwand**: 40-60 Stunden (MAJOR REFACTOR)
**Risiko**: HIGH (Komplexe Datenmigration)

---

### Fallback-Plan D: Migration zu dediziertem DB-Cluster

**Trigger**: PostgreSQL 16 Free/Pro Tier Limits erreicht

**Maßnahmen**:
1. Migration zu PostgreSQL 16 Enterprise (garantierte Performance)
2. ODER: Migration zu selbst-gehosteter Postgres + Hasura (GraphQL + RLS)
3. ODER: Migration zu PlanetScale (Vitess-basiert, auto-sharding)

**Kosten**:
- PostgreSQL 16 Enterprise: ~250€/Monat
- Self-Hosted: ~100€/Monat (Server) + Maintenance
- PlanetScale: ~30€/Monat (Hobby) bis ~250€/Monat (Scale)

**Zeitaufwand**: 60-80 Stunden
**Risiko**: VERY HIGH (Komplette DB-Migration)

---

## RISIKO 2: RUNDUNGSLOGIK-MANIPULATION

### Beschreibung
Client-seitige Rundung kann durch manipulierte Requests umgangen werden.

### Wahrscheinlichkeit
**HIGH** (60-80%)
- User könnten Browser DevTools nutzen
- Manipulierte API-Requests (z.B. via Postman)
- Ziel: Mehr Arbeitsstunden vortäuschen

### Impact
**CRITICAL**
- Finanzielle Verluste für Arbeitgeber
- Rechtliche Konsequenzen (Zeitbetrug)
- Vertrauensverlust in System

---

### Präventive Maßnahmen (MUSS IN PHASE 1!)

#### 1. Server-Side Rundung IMMER erzwingen

```python
# backend/app/api/v1/endpoints/zeiterfassung.py

@router.post("/clockin")
async def clock_in(
    request: ClockInRequest,
    db: Session = Depends(get_db),
    current_user: Mitarbeiter = Depends(get_current_user)
):
    # KRITISCH: NIEMALS Client-Timestamp vertrauen!
    server_timestamp = datetime.utcnow()  # Server-Zeit verwenden!

    # Tenant-Settings laden
    settings = await get_tenant_settings(current_user.tenant_id)

    # Server-seitige Rundung
    gerundet = rundung_service.runde_zeit(
        server_timestamp,
        RundungsTyp(settings.rundung)
    )

    # AUDIT LOG: Original + Gerundet
    await audit_log_service.log(
        aktion="clockin",
        entitaet_typ="zeiteintrag",
        user_id=current_user.id,
        alt_wert=None,
        neuer_wert={
            "timestamp_original": server_timestamp.isoformat(),
            "timestamp_gerundet": gerundet.isoformat(),
            "rundung": settings.rundung
        }
    )

    # In DB schreiben
    eintrag = ZeitEintrag(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        typ=request.typ,
        timestamp=server_timestamp,  # Original
        timestamp_gerundet=gerundet,  # Gerundet
        auftrag_id=request.auftrag_id,
        kolonne_id=request.kolonne_id
    )
    db.add(eintrag)
    await db.commit()

    return {"gerundet": gerundet}
```

#### 2. Audit Log für JEDE Zeiterfassung

```python
# NIEMALS editierbar ohne Audit Trail!
@router.put("/zeiterfassung/{eintrag_id}")
async def update_eintrag(
    eintrag_id: UUID,
    update: ZeitEintragUpdate,
    db: Session = Depends(get_db),
    current_user: Mitarbeiter = Depends(get_current_user)
):
    eintrag = await db.get(ZeitEintrag, eintrag_id)

    # Prüfe: Edit nur innerhalb erlaubter Tage
    erlaubte_tage = await get_tenant_settings(current_user.tenant_id).erlaubte_edit_tage
    if eintrag.timestamp < datetime.utcnow() - timedelta(days=erlaubte_tage):
        raise HTTPException(403, "Eintrag zu alt zum Bearbeiten")

    # Audit Log: ALT vs NEU
    await audit_log_service.log(
        aktion="edit_zeiteintrag",
        entitaet_typ="zeiteintrag",
        entitaet_id=eintrag_id,
        user_id=current_user.id,
        alt_wert=eintrag.dict(),
        neuer_wert=update.dict()
    )

    # Update mit RE-RUNDUNG (falls Rundungsregel geändert wurde)
    eintrag.timestamp = update.timestamp
    eintrag.timestamp_gerundet = rundung_service.runde_zeit(
        update.timestamp,
        RundungsTyp(tenant_settings.rundung)
    )
    eintrag.is_manual = True  # Flag für manuelle Änderung

    await db.commit()
    return eintrag
```

#### 3. Anomalie-Detektion

```python
# Erkenne verdächtige Muster
async def detect_anomalies(user_id: UUID, tenant_id: UUID):
    # Check: Zu viele Änderungen
    edits_last_7_days = await db.query(AuditLog).filter(
        AuditLog.user_id == user_id,
        AuditLog.aktion == "edit_zeiteintrag",
        AuditLog.timestamp > datetime.utcnow() - timedelta(days=7)
    ).count()

    if edits_last_7_days > 20:
        # Alert an Admin
        await notify_admin(
            tenant_id,
            f"User {user_id} hat 20+ Zeiteinträge in 7 Tagen geändert!"
        )

    # Check: Unrealistische Arbeitszeiten
    today_hours = await calculate_work_hours(user_id, date.today())
    if today_hours > 16:  # >16h pro Tag unrealistisch
        await notify_admin(
            tenant_id,
            f"User {user_id} hat {today_hours}h heute - Prüfen!"
        )
```

---

### Fallback-Plan: Immutable Time Logs

**Trigger**: Wiederholte Manipulationsversuche erkannt

**Maßnahmen**:
1. Zeiteinträge werden IMMUTABLE (nicht editierbar)
2. Korrekturen nur via "Storno + Neu-Eintrag":
```python
@router.post("/zeiterfassung/{id}/stornieren")
async def storniere_eintrag(eintrag_id: UUID):
    # Original-Eintrag bleibt, aber wird als storniert markiert
    eintrag = await db.get(ZeitEintrag, eintrag_id)
    eintrag.is_storniert = True

    # Neuer Eintrag mit korrekter Zeit
    neuer_eintrag = ZeitEintrag(...)
    neuer_eintrag.ersetzt_id = eintrag_id

    # Audit Log
    await audit_log_service.log("storno", ...)
```

**Vorteil**: Vollständiger Audit Trail, keine Manipulation möglich
**Nachteil**: Komplexere UX (Storno statt Edit)

---

## RISIKO 3: DSGVO-COMPLIANCE & DATENLÖSCHUNG

### Beschreibung
DSGVO erfordert Recht auf Datenlöschung ("Right to be Forgotten"), aber Zeiterfassung hat gesetzliche Aufbewahrungsfristen.

### Wahrscheinlichkeit
**MEDIUM** (40-50%)
- User verlassen Firma → Löschantrag
- DSGVO-Anfragen werden häufiger

### Impact
**CRITICAL**
- Bußgelder bis 20 Mio € oder 4% Jahresumsatz
- Rechtliche Klagen
- Reputationsschaden

---

### Rechtliche Grundlagen

**Konflikt**:
- DSGVO Art. 17: Recht auf Löschung
- HGB §257: Aufbewahrungspflicht 10 Jahre für Buchungsbelege
- ArbZG: Arbeitszeitaufzeichnungen 2 Jahre

**Lösung**: Pseudonymisierung statt Löschung

---

### Präventive Maßnahmen

#### 1. Pseudonymisierung-Funktion

```python
# backend/app/services/gdpr_service.py

async def pseudonymisiere_user(user_id: UUID, tenant_id: UUID):
    """
    Pseudonymisiert User-Daten, behält aber Zeiteinträge für Buchhaltung
    """
    user = await db.get(Mitarbeiter, user_id)

    # Pseudonymisiere personenbezogene Daten
    user.email = f"deleted_{user_id}@anonymized.local"
    user.name = f"Gelöschter Mitarbeiter {user_id[:8]}"
    user.vorname = None
    user.nachname = None
    user.telefon = None
    user.is_active = False

    # Zeiteinträge BLEIBEN (für Buchhaltung), aber ohne Personenbezug
    # Audit Log dokumentiert Pseudonymisierung
    await audit_log_service.log(
        aktion="gdpr_pseudonymisierung",
        entitaet_typ="mitarbeiter",
        entitaet_id=user_id,
        user_id=user_id,
        neuer_wert={"reason": "DSGVO Art. 17 Anfrage"}
    )

    await db.commit()
```

#### 2. Automatische Löschung nach Aufbewahrungsfrist

```python
# Cron Job: Täglich um 02:00 Uhr
@scheduler.scheduled_job('cron', hour=2)
async def auto_delete_expired_data():
    """
    Löscht Daten nach Ablauf der gesetzlichen Aufbewahrungsfrist
    """
    cutoff_date = datetime.utcnow() - timedelta(days=10*365)  # 10 Jahre

    # Lösche alte Zeiteinträge
    deleted_count = await db.query(ZeitEintrag).filter(
        ZeitEintrag.timestamp < cutoff_date,
        ZeitEintrag.is_storniert == False
    ).delete()

    logger.info(f"GDPR Auto-Delete: {deleted_count} Zeiteinträge gelöscht")

    # Lösche alte Audit Logs (nach 3 Jahren)
    audit_cutoff = datetime.utcnow() - timedelta(days=3*365)
    await db.query(AuditLog).filter(
        AuditLog.timestamp < audit_cutoff
    ).delete()
```

#### 3. DSGVO-Consent bei Registration

```typescript
// frontend/src/components/auth/RegisterForm.tsx

<Checkbox required>
  Ich stimme der Verarbeitung meiner Daten gemäß DSGVO zu.
  <a href="/datenschutz">Datenschutzerklärung</a>
</Checkbox>

<InfoBox>
  Deine Arbeitszeitdaten werden gemäß HGB §257 für 10 Jahre gespeichert.
  Nach dieser Frist werden alle Daten automatisch gelöscht.
</InfoBox>
```

---

### Fallback-Plan: Export vor Löschung

**Trigger**: User fordert sofortige Löschung (trotz Aufbewahrungspflicht)

**Maßnahmen**:
1. Generiere vollständigen Daten-Export (JSON + PDF)
2. Sende an Arbeitgeber-Admin zur Archivierung
3. Pseudonymisiere User in System
4. Dokumentiere in Audit Log

```python
@router.post("/users/{user_id}/gdpr-request")
async def handle_gdpr_request(
    user_id: UUID,
    request_type: Literal["export", "delete"],
    current_user: Mitarbeiter = Depends(get_current_user)
):
    if request_type == "export":
        # Generiere Export aller Daten
        export_data = await generate_user_data_export(user_id)
        return FileResponse(export_data, filename=f"daten_export_{user_id}.json")

    elif request_type == "delete":
        # Prüfe Aufbewahrungsfristen
        letzte_zeit = await db.query(ZeitEintrag).filter(
            ZeitEintrag.user_id == user_id
        ).order_by(ZeitEintrag.timestamp.desc()).first()

        if letzte_zeit.timestamp > datetime.utcnow() - timedelta(days=10*365):
            # Noch in Aufbewahrungsfrist → NUR Pseudonymisierung
            await pseudonymisiere_user(user_id, current_user.tenant_id)
            return {
                "status": "pseudonymisiert",
                "message": "Daten wurden pseudonymisiert, aber nicht gelöscht (Aufbewahrungspflicht HGB §257)"
            }
        else:
            # Nach Frist → Vollständige Löschung
            await delete_user_data(user_id)
            return {"status": "gelöscht"}
```

---

## MONITORING & ALERTING

### Kritische Metriken (MUSS überwacht werden)

```yaml
# Prometheus Metrics

# Performance
zeitralle_api_request_duration_seconds{endpoint="/clockin"} < 0.5
zeitralle_db_query_duration_seconds{query="zeiteintrag_insert"} < 0.1

# Sicherheit
zeitralle_audit_log_entries_total{aktion="edit_zeiteintrag"} rate() < 10/hour per user
zeitralle_failed_login_attempts_total{} rate() < 5/min

# DSGVO
zeitralle_gdpr_requests_total{type="delete"} counter
zeitralle_data_retention_days{table="zeiteintrag"} < 3650  # Max 10 Jahre

# Fehler
zeitralle_errors_total{} rate() < 1/min
zeitralle_rundung_errors_total{} == 0  # Rundungsfehler sind KRITISCH!
```

### Alert-Schwellwerte

| Metrik                     | WARNING   | CRITICAL  | Action                          |
|----------------------------|-----------|-----------|---------------------------------|
| API Response Zeit          | >500ms    | >2s       | Fallback Plan A aktivieren      |
| DB Query Zeit              | >100ms    | >500ms    | Index-Optimierung prüfen        |
| Edit-Häufigkeit pro User   | >10/Tag   | >20/Tag   | Anomalie-Check triggern         |
| Failed Logins              | >3/min    | >10/min   | IP blockieren (DDoS Protection) |
| Rundungsfehler             | >0        | >5/Tag    | SOFORT fixen (kritischer Bug!)  |
| Audit Log Fehler           | >0        | >10       | SOFORT fixen (Compliance!)      |

---

## BACKUP & DISASTER RECOVERY

### Backup-Strategie

```bash
# Tägliches PostgreSQL 16 Backup (automatisch via PostgreSQL 16 Pro)
# Zusätzlich: Manuelles Backup-Script

#!/bin/bash
# scripts/backup_db.sh

DATE=$(date +%Y-%m-%d)
BACKUP_DIR="/backups/zeitralle"

# PostgreSQL Dump
pg_dump $DATABASE_URL > "$BACKUP_DIR/zeitralle_$DATE.sql"

# Komprimieren
gzip "$BACKUP_DIR/zeitralle_$DATE.sql"

# Upload zu S3 (oder Backblaze B2)
aws s3 cp "$BACKUP_DIR/zeitralle_$DATE.sql.gz" s3://zeitralle-backups/

# Alte Backups löschen (>90 Tage)
find $BACKUP_DIR -name "*.sql.gz" -mtime +90 -delete
```

**Backup-Frequenz**:
- Täglich: Full Backup (02:00 Uhr)
- Stündlich: Incremental (via PostgreSQL 16 Point-in-Time Recovery)
- Retention: 90 Tage

### Disaster Recovery Plan

**RTO (Recovery Time Objective)**: 4 Stunden
**RPO (Recovery Point Objective)**: 1 Stunde (max. Datenverlust)

**Schritte bei Komplettausfall**:
1. Neues PostgreSQL 16 Projekt erstellen (15 min)
2. Letztes Backup einspielen (30 min)
3. Backend auf Railway neu deployen (20 min)
4. Frontend auf Vercel neu deployen (10 min)
5. DNS umleiten (5 min)
6. Validierung & Tests (2 Stunden)

**TOTAL**: ~3.5 Stunden

---

## ZUSAMMENFASSUNG: RISIKO-PRIORISIERUNG

| Risiko               | Wahrscheinlichkeit | Impact   | Priorität | Maßnahmen in Phase 1  |
|----------------------|--------------------|----------|-----------|-----------------------|
| RLS Performance      | MEDIUM             | HIGH     | **P1**    | Indexe + Monitoring   |
| Rundung-Manipulation | HIGH               | CRITICAL | **P0**    | Server-Side + Audit   |
| DSGVO-Compliance     | MEDIUM             | CRITICAL | **P0**    | Pseudonymisierung     |

**Investition in Phase 1**:
- Rundung + Audit: 12 Stunden (W2-T1, W2-T2)
- DSGVO-Pseudonymisierung: 6 Stunden (W4)
- Performance-Monitoring: 4 Stunden (W4)

**TOTAL Risiko-Mitigation**: 22 Stunden (bereits in Phase 1 Budget eingerechnet)
