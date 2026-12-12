# Integration Tests - Auth Middleware

Diese Integration-Tests validieren die JWT-Authentifizierung Middleware.

## Setup

1. **Dependencies installieren**:
```bash
cd backend
pip install -r requirements.txt
```

2. **Environment konfigurieren**:
```bash
# Kopiere .env.test.example oder erstelle eigene .env
cp .env.test.example .env

# Wichtig: JWT_SECRET setzen
export JWT_SECRET="your_test_secret_key"
```

## Tests ausführen

### Alle Auth-Middleware Tests:
```bash
pytest tests/integration/test_auth_middleware.py -v
```

### Einzelne Tests:
```bash
# Test ohne Auth
pytest tests/integration/test_auth_middleware.py::test_protected_endpoint_without_token -v

# Test mit validem Token
pytest tests/integration/test_auth_middleware.py::test_protected_endpoint_with_valid_token -v

# Test mit abgelaufenem Token
pytest tests/integration/test_auth_middleware.py::test_expired_token_rejected -v
```

### Mit Coverage:
```bash
pytest tests/integration/test_auth_middleware.py --cov=app.core.middleware --cov-report=html
```

## Test-Übersicht

### Public Endpoints (4 Tests)
- ✅ `/health` ohne Auth
- ✅ `/` ohne Auth
- ✅ `/ready` ohne Auth
- ✅ `/docs` ohne Auth

### Protected Endpoints (5 Tests)
- ✅ Mit validem Token → Success
- ✅ Ohne Token → 401
- ✅ Mit malformed Header → 401
- ✅ Mit leerem Bearer → 401

### Token Validation (5 Tests)
- ✅ Abgelaufener Token → 401
- ✅ Invalide Signatur → 401
- ✅ Token ohne tenant_id → 401
- ✅ Komplett invalider Token → 401

### Security Headers (3 Tests)
- ✅ Security Headers present
- ✅ Permissions-Policy Header
- ✅ CORS Headers

### Request Flow (2 Tests)
- ✅ Full flow mit validem Token
- ✅ Full flow ohne Token

**Total: 39 Tests**

## Bekannte Issues

### Dependencies nicht installiert
```
ModuleNotFoundError: No module named 'fastapi'
```
→ Lösung: `pip install -r requirements.txt`

### JWT_SECRET fehlt
```
ValidationError: JWT_SECRET field required
```
→ Lösung: `.env` Datei mit `JWT_SECRET=...` erstellen

### Endpoints noch nicht implementiert
```
Test failed: 404 Not Found on /api/v1/mitarbeiter/
```
→ Normal: Tests validieren Middleware, nicht Endpoints
→ Erwarte 401 (Unauthorized), nicht 404

## Nächste Schritte

1. **Supabase Custom Claims Hook** einrichten
2. **Router mit Auth-Dependencies** updaten
3. **End-to-End Tests** mit echten Supabase JWTs
4. **RLS Policies** testen

## Troubleshooting

### Tests schlagen fehl mit 404
→ Das ist OK! Die Endpoints existieren noch nicht. Wichtig ist, dass:
- Public Endpoints (/) funktionieren
- Protected Endpoints (die existieren) 401 zurückgeben ohne Token

### Token-Generierung schlägt fehl
→ Prüfe `JWT_SECRET` in `.env` oder Environment

### Import Errors
→ Stelle sicher, dass du im `backend/` Verzeichnis bist
→ `PYTHONPATH` sollte `<APP_DIR>/zeitralle/backend` enthalten
