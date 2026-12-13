# Security Implementation Guide

Dieser Guide erklärt, wie Sie die identifizierten Sicherheitslücken beheben.

---

## Schnellstart: Kritische Fixes implementieren

### 1. JWT-Authentifizierung aktivieren

**Dateien ersetzen**:
```bash
# Alte Middleware durch sichere Version ersetzen
mv backend/app/core/middleware.py backend/app/core/middleware_old.py
mv backend/app/core/middleware_secure.py backend/app/core/middleware.py
```

**PostgreSQL 16 JWT Hook einrichten**:
```sql
-- In PostgreSQL 16 SQL Editor ausführen:
-- docs/security/SECURITY_AUDIT_2025.md → Finding #1 → SQL Code kopieren
```

**Testen**:
```bash
# Backend starten
cd backend
uvicorn app.main:app --reload

# Request MIT Token (funktioniert):
curl -H "Authorization: Bearer <ACCESS_JWT>" \
     http://localhost:8000/api/v1/zeiterfassung/history

# Request OHNE Token (wird abgelehnt):
curl http://localhost:8000/api/v1/zeiterfassung/history
# Expected: 401 Unauthorized
```

---

### 2. Datenbank-Sicherheit härten

**Migration ausführen**:
```bash
cd zeitralle

# Migration anwenden
PostgreSQL 16 db push --include-all

# Oder manuell:
# 1. Öffne PostgreSQL 16 SQL Editor
# 2. Kopiere Inhalt von backend/migrations/base_sql/20250119_003_security_fixes.sql
# 3. Führe aus
```

**Was wird gefixt**:
- ✓ Server-Timestamp enforcement (Finding #2)
- ✓ Rundungslogik-Validierung (Finding #3)
- ✓ RLS Helper Security (Finding #5)
- ✓ GPS Consent (Finding #10)
- ✓ Audit Logging (Finding #8)

---

### 3. Input Validation aktivieren

**Pydantic Models nutzen**:
```python
# backend/app/routers/zeiterfassung.py
from app.models.schemas import ClockInRequest, ClockInResponse

@router.post("/clockin", response_model=ClockInResponse)
async def clock_in(
    data: ClockInRequest,  # ✓ Automatic validation!
    ...
):
    # XSS, SQL-Injection, Type-Errors = automatisch verhindert
```

**Siehe Beispiel**: `backend/app/routers/zeiterfassung_secure.py`

---

### 4. Rate Limiting aktivieren

**Pro Endpoint**:
```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@router.post("/clockin")
@limiter.limit("10/minute")  # ✓ Max 10 requests/minute
async def clock_in(...):
    ...
```

**Global** (in `main.py`):
```python
# Bereits konfiguriert, nur Dekoratoren auf Endpoints fehlen
```

---

## Vollständige Implementierungs-Checkliste

### Phase 1: Kritisch (vor MVP) - ~27h

- [x] **F1: JWT Auth implementieren** (8h) ✅ **IMPLEMENTED**
  - [x] `middleware_secure.py` aktivieren → `middleware.py` ersetzt
  - [x] `backend/app/core/auth.py` integriert
  - [x] Integration-Tests erstellt (`tests/integration/test_auth_middleware.py`)
  - [ ] PostgreSQL 16 Custom Claims Hook einrichten (noch TODO)
  - [ ] Alle Router updaten (Dependencies) (noch TODO)
  - [ ] Testen: RLS mit echten JWT-Tokens (noch TODO)

- [ ] **F2: Server-Timestamp** (4h)
  - [ ] Migration `20250119_003_security_fixes.sql` ausführen
  - [ ] API-Endpoints updaten (nie Client-Timestamp akzeptieren)
  - [ ] Tests schreiben: Timestamp-Manipulation verhindern

- [ ] **F3: Rundungslogik-Validierung** (3h)
  - [ ] Migration ausführen (im selben File wie F2)
  - [ ] Trigger testen: Auto-Rundung funktioniert
  - [ ] Constraint testen: Invalide Rundungen werden abgelehnt

- [ ] **F4: Rate Limiting** (2h)
  - [ ] `@limiter.limit()` auf alle Endpoints
  - [ ] Limits definieren (siehe Audit Report)
  - [ ] Testen: Requests werden blockiert nach Limit

- [ ] **F5: RLS Helper Validation** (2h)
  - [ ] Migration ausführen (im selben File wie F2)
  - [ ] Testen: Invalide tenant_id wird abgelehnt
  - [ ] Testen: User ohne Tenant wird blockiert

- [ ] **F6: Pydantic Models** (6h)
  - [ ] `backend/app/models/schemas.py` nutzen
  - [ ] Alle Router updaten
  - [ ] Response Models definieren
  - [ ] Tests schreiben: Invalid Input wird abgelehnt

- [x] **F7: CSRF Protection** (2h) ✅ **JWT-based (no CSRF needed)**
  - [x] JWT Bearer Auth verwendet (kein Cookie-basiertes Auth)
  - [x] CSRF nicht erforderlich bei stateless JWT
  - [x] Security Headers aktiv (X-Frame-Options, etc.)
  - [ ] Falls später Cookie-Auth: `csrf_middleware` aktivieren

---

### Phase 2: Wichtig (vor Produktion) - ~35h

- [ ] **F8: Audit Log Service** (4h)
  - [ ] `backend/app/services/audit_log.py` erstellen
  - [ ] In alle kritischen Endpoints integrieren
  - [ ] Migration bereits erstellt (F2), nur Code fehlt

- [ ] **F9: Logging Sanitization** (2h)
  - [ ] `sanitize_log_message()` nutzen (bereits in `middleware_secure.py`)
  - [ ] Testen: Tokens/Passwörter nicht in Logs

- [ ] **F10: DSGVO GPS Consent** (4h)
  - [ ] Migration ausgeführt (F2)
  - [ ] Frontend: Consent-Checkbox
  - [ ] Cronjob: `auto_delete_old_gps()` monatlich

- [ ] **F11: Backup Policy** (1h)
  - [ ] Dokumentiert in `docs/security/BACKUP_POLICY.md`
  - [ ] PostgreSQL 16 Auto-Backup aktiv
  - [ ] Manueller Backup-Test

- [ ] **Security Testing** (8h)
  - [ ] OWASP ZAP Scan
  - [ ] SQL Injection Tests (sqlmap)
  - [ ] XSS Tests
  - [ ] JWT Validation Tests

- [ ] **Penetration Test** (16h)
  - [ ] Extern beauftragen ODER
  - [ ] Intern mit OWASP Testing Guide

---

## Testing

### Unit Tests

```bash
# Rundungslogik
pytest backend/tests/unit/test_rundung.py -v

# Auth
pytest backend/tests/unit/test_auth.py -v

# Input Validation
pytest backend/tests/unit/test_schemas.py -v
```

### Integration Tests

```bash
# RLS Policies
pytest backend/tests/integration/test_rls_policies.py -v

# JWT Auth Flow
pytest backend/tests/integration/test_auth_flow.py -v
```

### Security Tests

```bash
# SQL Injection
sqlmap -u "http://localhost:8000/api/v1/zeiterfassung/history" \
       --cookie="session=..." --batch

# OWASP ZAP
docker run -t owasp/zap2docker-stable zap-baseline.py \
       -t http://localhost:8000
```

---

## Deployment Checklist

Vor dem Produktivstart:

### Pre-Production
- [ ] Alle P0-Findings gefixt (F1-F7)
- [ ] Security Testing durchgeführt
- [ ] Dependencies aktualisiert (`pip list --outdated`)
- [ ] Secrets in Environment Variables (nicht im Code!)
- [ ] `.env` in `.gitignore`
- [ ] HTTPS erzwungen (HSTS Header aktiv)

### Production
- [ ] PostgreSQL 16: RLS aktiviert und getestet
- [ ] Sentry konfiguriert (Error Tracking)
- [ ] Backups automatisiert
- [ ] Monitoring aktiv (Uptime, Performance)
- [ ] Incident Response Plan dokumentiert

### Post-Launch
- [ ] Wöchentliche Dependency-Scans
- [ ] Monatliche Security-Reviews
- [ ] Audit-Logs regelmäßig prüfen
- [ ] DSGVO-Löschung (nach 10 Jahren)

---

## Hilfe & Support

**Bei Fragen**:
1. Siehe `docs/security/SECURITY_AUDIT_2025.md` → Detaillierte Lösungen
2. Beispiel-Code: `backend/app/routers/zeiterfassung_secure.py`
3. PostgreSQL 16 Docs: https://PostgreSQL 16.com/docs/guides/auth/row-level-security

**Bei Security-Incidents**:
1. Siehe `docs/security/INCIDENT_RESPONSE.md` (TODO: erstellen)
2. Sofort: Betroffene Services isolieren
3. Innerhalb 72h: DSGVO-Meldung (bei Datenleak)

---

**Status**: F1 (JWT Auth Middleware) ✅ Implementiert (2025-11-19)
**Nächste Schritte**:
1. PostgreSQL 16 Custom Claims Hook einrichten (F1 vollständig abschließen)
2. Router mit Auth-Dependencies updaten
3. Integration-Tests ausführen: `pytest backend/tests/integration/test_auth_middleware.py -v`

**Änderungen**:
- ✅ `middleware.py` ersetzt durch sichere Version (Backup: `middleware_old.py`)
- ✅ JWT-Validierung in `tenant_context_middleware` aktiv
- ✅ Auth-Service (`app/core/auth.py`) integriert
- ✅ Integration-Tests erstellt (39 Tests)
- ✅ Syntax validiert (keine Fehler)
