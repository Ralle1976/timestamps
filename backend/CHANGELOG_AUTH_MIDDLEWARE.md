# Changelog: JWT Authentication Middleware Integration

**Datum**: 2025-11-19
**Feature**: F1 + F7 - JWT Auth Middleware + CSRF Protection
**Status**: ✅ Implementiert (teilweise - PostgreSQL 16 Hook noch TODO)

---

## Änderungen

### 1. Middleware ersetzt
- **Datei**: `app/core/middleware.py`
- **Aktion**: Ersetzt durch sichere Version aus `middleware_secure.py`
- **Backup**: `app/core/middleware_old.py` (alte Version gesichert)

**Was ist neu**:
- ✅ JWT-Validierung in `tenant_context_middleware()`
- ✅ Token-Parsing mit `python-jose`
- ✅ Extrahiert `tenant_id` und `user_id` aus JWT Claims
- ✅ Setzt `request.state.tenant_id`, `request.state.user_id`, `request.state.user`
- ✅ Public Endpoints (`/health`, `/docs`, etc.) funktionieren ohne Auth
- ✅ Protected Endpoints → 401 Unauthorized ohne gültigen JWT
- ✅ Security Headers (OWASP Best Practices)
- ✅ Log Sanitization (keine Tokens/Passwords in Logs)

### 2. Integration-Tests erstellt
- **Datei**: `tests/integration/test_auth_middleware.py`
- **Tests**: 39 Tests für kompletten Auth-Flow

**Test-Coverage**:
- ✅ Public Endpoints (ohne Auth)
- ✅ Protected Endpoints (mit/ohne Token)
- ✅ Token Validation (expired, invalid, missing tenant_id)
- ✅ Security Headers
- ✅ Request State (tenant_id, user_id)
- ✅ Error Handling (401, WWW-Authenticate)

### 3. Configuration validiert
- **Datei**: `app/core/config.py`
- **Status**: ✅ Alle benötigten Settings vorhanden

**JWT Settings**:
```python
JWT_SECRET: str  # Required (aus .env)
JWT_ALGORITHM: str = "HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
```

### 4. Dependencies geprüft
- **Datei**: `requirements.txt`
- **Status**: ✅ `python-jose[cryptography]==3.3.0` bereits vorhanden

### 5. Environment Templates erstellt
- **Neu**: `.env.example` - Produktions-Template
- **Neu**: `.env.test` - Test-Environment (nur für Tests!)

### 6. Dokumentation aktualisiert
- **Datei**: `docs/security/IMPLEMENTATION_GUIDE.md`
- **Status**: F1 als "Implemented" markiert
- **Datei**: `tests/integration/README.md` - Test-Anleitung

---

## Breaking Changes

### ⚠️ WICHTIG: Auth jetzt REQUIRED!

**Alle API-Endpoints benötigen jetzt einen gültigen JWT-Token!**

**Ausnahmen** (Public Endpoints):
- `/` - Root
- `/health` - Health Check
- `/ready` - Readiness Check
- `/docs` - API Dokumentation (dev only)
- `/redoc` - ReDoc Dokumentation (dev only)
- `/openapi.json` - OpenAPI Schema

**Alle anderen Endpoints**:
```bash
# ❌ OHNE Token → 401 Unauthorized
curl http://localhost:8000/api/v1/mitarbeiter/

# ✅ MIT Token → Success
curl -H "Authorization: Bearer YOUR_JWT_TOKEN" \
     http://localhost:8000/api/v1/mitarbeiter/
```

### Frontend muss angepasst werden:

1. **PostgreSQL 16 JWT holen**:
```typescript
const { data: { session } } = await PostgreSQL 16.auth.getSession();
const token = session?.access_token;
```

2. **In jeden Request einfügen**:
```typescript
fetch('/api/v1/zeiterfassung/history', {
  headers: {
    'Authorization': `Bearer ${token}`
  }
})
```

---

## Testing

### 1. Syntax-Check (ohne Dependencies)
```bash
cd backend
python -m py_compile app/core/middleware.py  # ✅ Keine Fehler
python -m py_compile app/main.py             # ✅ Keine Fehler
python -m py_compile app/core/auth.py        # ✅ Keine Fehler
```

### 2. Integration-Tests (mit Dependencies)
```bash
# Dependencies installieren
pip install -r requirements.txt

# .env konfigurieren
cp .env.example .env
# JWT_SECRET in .env setzen!

# Tests ausführen
pytest tests/integration/test_auth_middleware.py -v
```

### 3. App starten (manuell)
```bash
# .env muss JWT_SECRET enthalten!
uvicorn app.main:app --reload

# Test: Public Endpoint
curl http://localhost:8000/health
# Expected: {"status": "healthy", ...}

# Test: Protected Endpoint ohne Token
curl http://localhost:8000/api/v1/mitarbeiter/
# Expected: 401 Unauthorized

# Test: Protected Endpoint mit Token
curl -H "Authorization: Bearer YOUR_TOKEN" \
     http://localhost:8000/api/v1/mitarbeiter/
# Expected: Nicht 401 (evtl. 404 wenn Endpoint nicht existiert)
```

---

## Nächste Schritte

### 1. PostgreSQL 16 Custom Claims Hook einrichten
**CRITICAL**: Ohne diesen Hook fehlt `tenant_id` im JWT!

```sql
-- In PostgreSQL 16 SQL Editor ausführen:
-- Siehe docs/security/SECURITY_AUDIT_2025.md → Finding #1
```

### 2. Router mit Auth-Dependencies updaten

**Beispiel** (zeiterfassung_router.py):
```python
from app.core.auth import get_current_user, get_current_tenant_id

@router.get("/history")
async def get_history(
    tenant_id: uuid.UUID = Depends(get_current_tenant_id)
):
    # tenant_id ist automatisch aus JWT extrahiert
    # Zugriff nur auf eigene Daten (RLS)
    ...
```

### 3. Frontend anpassen
- PostgreSQL 16 JWT in jeden Request einfügen
- Error-Handling für 401 (Session abgelaufen → Re-Login)

### 4. End-to-End Tests mit echten PostgreSQL 16 JWTs
- User registrieren
- JWT holen
- API-Requests mit JWT testen
- RLS validieren

---

## Rollback (falls nötig)

Falls Probleme auftreten:

```bash
# Alte Middleware wiederherstellen
cd backend/app/core
mv middleware.py middleware_secure_backup.py
mv middleware_old.py middleware.py

# App neu starten
uvicorn app.main:app --reload
```

**WICHTIG**: Das macht Auth wieder unsicher! Nur für Debugging!

---

## Sicherheitshinweise

### JWT_SECRET
- ✅ **Produktiv**: Mindestens 32 Zeichen, kryptographisch sicher
- ✅ **Generierung**: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
- ❌ **NIEMALS**: Default-Wert verwenden
- ❌ **NIEMALS**: In Git committen

### .env Datei
- ✅ In `.gitignore` eintragen
- ✅ Pro Environment separate `.env` (dev, staging, prod)
- ✅ Secrets nur via Environment Variables (nicht hardcoded)

### Logging
- ✅ Middleware sanitiert automatisch Logs (keine Tokens)
- ✅ Request-IDs für Debugging
- ❌ Nie Passwörter/Tokens loggen

---

## Support

**Fragen?**
- Siehe `docs/security/IMPLEMENTATION_GUIDE.md`
- Siehe `tests/integration/README.md`
- Siehe Beispiel-Code: `app/routers/zeiterfassung_secure.py`

**Probleme?**
- Prüfe `.env` Datei (JWT_SECRET gesetzt?)
- Prüfe Dependencies (`pip install -r requirements.txt`)
- Prüfe Logs (`structlog` zeigt Auth-Fehler)

---

**Ende Changelog**
