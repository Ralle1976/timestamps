# Dependency Update Guide

**Letzte Aktualisierung:** 2026-12-17
**Status:** ✅ Kritische CVEs behoben (`PyJWT[crypto]>=2.15.1` löst `python-jose`/`ecdsa` ab)

---

## 🎯 Schnellstart

### Phase 1: Kritische Security Fixes (SOFORT)

```bash
cd backend

# Backup der aktuellen requirements
cp requirements.txt requirements.txt.backup

# Kritische Security Fixes installieren
cat > requirements_critical.txt << 'EOF'
fastapi>=0.115.7
starlette>=0.49.1
python-multipart==0.0.31
PyJWT[crypto]>=2.15.1
EOF

# Installieren
pip install -r requirements_critical.txt

# Testen
pytest tests/compatibility/test_dependency_updates.py
```

### Phase 2: Alle Updates (nach Tests)

```bash
# Alle Updates installieren
pip install -r requirements_updated.txt

# Vollständige Tests
pytest tests/

# Bei Erfolg: requirements.txt aktualisieren
cp requirements_updated.txt requirements.txt
```

---

## 📋 Update-Übersicht

### Kritische Updates (Security)

| Package | Alt | Neu | CVEs | Severity |
|---------|-----|-----|------|----------|
| **fastapi** | 0.108.0 | 0.121.2 | CVE-2024-47874, CVE-2024-24762 | CRITICAL |
| **aiohttp** | 3.9.1 | 3.13.2 | 5 CVEs | CRITICAL |
| **python-multipart** | 0.0.6 | 0.0.20 | CVE-2024-24762, CVE-2024-53981 | HIGH |
| **PyJWT[crypto]** *(löst python-jose & ecdsa ab)* | python-jose 3.3.0 | >=2.15.1 | CVE-2024-33663, CVE-2024-33664 (abgelöst) | HIGH |

### Major Updates & bewusste Pins (Vorsicht)

| Package | Alt | Aktuell | Bemerkung |
|---------|-----|---------|-----------|
| bcrypt | 4.1.2 | 4.2.1 (Pin) | `passlib==1.7.4` verträgt `bcrypt>=5.0` nicht — in `requirements.txt` & `requirements.lock` auf `4.2.1` gepinnt |
| pytest | 7.4.3 | 9.0.1 | Test syntax changes möglich |
| redis | 5.0.1 | 7.0.1 | API changes möglich |
| black | 23.12.1 | 25.11.0 | Formatting rules changed |

---

## ⚠️ Breaking Changes Checklist

### FastAPI Updates

#### ✅ v0.110.0 - Dependencies mit yield

**Prüfen:**
```bash
grep -r "def.*yield" app/
```

**Fix:**
```python
# ❌ Alt
def my_dep():
    try:
        yield value
    except Exception:
        pass  # Silent fail

# ✅ Neu
def my_dep():
    try:
        yield value
    except Exception as e:
        logger.error(f"Dependency error: {e}")
        raise  # Muss re-raisen!
```

#### ✅ v0.112.0 - Installation Method

**Update in:**
- `Dockerfile`
- `requirements.txt` (Kommentare)
- CI/CD Scripts

```dockerfile
# ❌ Alt
RUN pip install fastapi

# ✅ Neu
RUN pip install "fastapi[standard]"
```

#### ✅ v0.118.0 - Yield Timing

**Test:** StreamingResponse mit yield dependencies
```python
# Prüfe ob Timing-sensitive Code betroffen ist
grep -r "StreamingResponse" app/
```

### Pydantic Updates

#### ✅ v2.12.0 - serialize_as_any

**Test:**
```python
# Prüfe alle Serialization Calls
grep -r "model_dump\|dict()\|json()" app/
```

**Bei Fehlern:**
```python
# Check serialization behavior
user = User(name="Test")
data = user.model_dump()  # Statt .dict()
```

### bcrypt Update

#### ✅ Password Verification Test

**KRITISCH:** Bestehende Passwort-Hashes müssen funktionieren!

```python
# Test mit echten Hashes aus der DB
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Test 1: Neue Hashes erstellen
new_hash = pwd_context.hash("test_password")
assert pwd_context.verify("test_password", new_hash)

# Test 2: Alte Hashes (aus Produktion)
old_hash = "$2b$12$..."  # Hash aus DB
assert pwd_context.verify("known_password", old_hash)
```

---

## 🧪 Testing Strategy

### 1. Unit Tests

```bash
cd backend

# Compatibility Tests
pytest tests/compatibility/test_dependency_updates.py -v

# Alle Tests
pytest tests/ -v --tb=short

# Mit Coverage
pytest tests/ --cov=app --cov-report=html
```

### 2. Integration Tests

```python
# tests/integration/test_auth.py
def test_user_login():
    """Test: Bestehende User können sich einloggen"""
    # Test mit echten DB-Daten

def test_jwt_token_generation():
    """Test: JWT tokens funktionieren"""
    # Test token creation und verification

def test_form_upload():
    """Test: File uploads funktionieren"""
    # Test CVE-2024-24762 fix
```

### 3. Manual Tests

**Pre-Deployment Checklist:**
- [ ] Login funktioniert
- [ ] Passwort-Reset funktioniert
- [ ] File Uploads funktionieren
- [ ] API responses korrekt
- [ ] WebSocket connections (falls verwendet)
- [ ] Rate Limiting funktioniert
- [ ] Redis connection funktioniert

---

## 🚀 Deployment Strategie

### Staging Deployment

```bash
# 1. Checkout deployment branch
git checkout staging

# 2. Merge dependency updates
git merge feature/dependency-updates

# 3. Build & Deploy
docker-compose build backend
docker-compose up -d backend

# 4. Smoke Tests
./scripts/smoke_test.sh

# 5. Monitor Logs
docker-compose logs -f backend | grep ERROR
```

### Production Deployment

```bash
# Nur nach erfolgreichen Staging-Tests!

# 1. Create deployment tag
git tag -a v1.x.x-security -m "Security updates: 11 CVEs fixed"

# 2. Backup Database
./scripts/backup_db.sh

# 3. Deploy with rollback plan
./scripts/deploy_production.sh

# 4. Monitor
./scripts/monitor_health.sh

# 5. Rollback bei Problemen
./scripts/rollback.sh v1.previous.version
```

---

## 🔄 Maintenance Workflow

### Wöchentlich (Automatisch)

GitHub Actions führt aus:
- Dependency Scanning (pip-audit)
- Check for outdated packages
- Security Advisory Check
- Erstellt Issue bei Findings

### Monatlich (Manuell)

```bash
# 1. Review outdated packages
pip list --outdated

# 2. Check für Updates
python scripts/check_updates.py

# 3. Update non-breaking packages
# Edit requirements_updated.txt

# 4. Run tests
pytest tests/compatibility/

# 5. Check the lock file (#98, #257): it must resolve and say the same as
#    requirements.txt. After a change to requirements.txt rewrite it first
#    (in python:3.12-slim; the full command is in the header of the lock):
#    python scripts/check_lock.py --write
#    --write also rewrites tests/fixtures/lock_pins.txt. Never edit the lock by
#    hand: the unit tests compare it with that copy and turn red.
python scripts/check_lock.py

# 6. Deploy to staging
# Test & Deploy to production
```

### Quartalsweise (Geplant)

- Major Version Updates
- Breaking Changes Review
- Security Audit
- Dependency Tree Analysis
- Performance Benchmarks

---

## 🔧 Troubleshooting

### Problem: Tests schlagen fehl

```bash
# 1. Check welche Tests
pytest tests/compatibility/ -v --tb=long

# 2. Isoliere Problem
pytest tests/compatibility/test_dependency_updates.py::TestFastAPICompatibility -v

# 3. Debug
pytest tests/compatibility/ -v --pdb
```

### Problem: Import Errors

```bash
# 1. Clear cache
pip cache purge

# 2. Reinstall clean
pip uninstall -y -r requirements.txt
pip install -r requirements_updated.txt

# 3. Verify
pip check
```

### Problem: Passwort-Login funktioniert nicht

```python
# Check bcrypt version compatibility
import bcrypt
print(bcrypt.__version__)

# Test password hashing
from passlib.context import CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Test mit bekanntem Hash
old_hash = "..."  # Aus DB
pwd_context.verify("known_password", old_hash)
```

### Problem: Dependency Conflicts

```bash
# 1. Show dependency tree
pip install pipdeptree
pipdeptree

# 2. Check conflicts
pip check

# 3. Resolve manually
# Edit requirements_updated.txt
# Pin conflicting versions

# 4. Check the lock file (#98, #257) - same rule as the CI job
#    "Backend Lock File Installable"
python scripts/check_lock.py
```

---

## 📚 Ressourcen

### Dokumentation
- [FastAPI Release Notes](https://fastapi.tiangolo.com/release-notes/)
- [Pydantic Changelog](https://docs.pydantic.dev/latest/changelog/)
- [SQLAlchemy Migration Guide](https://docs.sqlalchemy.org/en/20/changelog/)

### Security
- [DEPENDENCY_VULNERABILITIES.md](../../docs/security/DEPENDENCY_VULNERABILITIES.md)
- [GitHub Security Advisories](https://github.com/advisories)
- [PyPI Advisory Database](https://github.com/pypa/advisory-database)

### Testing
- [test_dependency_updates.py](./tests/compatibility/test_dependency_updates.py)
- [Pytest Documentation](https://docs.pytest.org/)

---

## 🆘 Support

### Bei Problemen

1. **Check Logs:**
   ```bash
   docker-compose logs backend | grep ERROR
   ```

2. **Check GitHub Issues:**
   - Suche nach ähnlichen Problemen
   - Erstelle neues Issue mit Template

3. **Rollback:**
   ```bash
   git checkout requirements.txt.backup
   pip install -r requirements.txt
   ```

4. **Kontakt:**
   - Team: backend-team@example.com
   - Security: security@example.com
   - On-Call: siehe Confluence

---

**Erstellt:** 2025-11-19
**Maintainer:** Backend Team
**Review:** Monatlich
