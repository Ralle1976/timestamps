# Dependency Vulnerabilities Report

**Datum:** 2025-11-19
**Projekt:** Zeiterfassung Backend
**Status:** 🚨 KRITISCH - 11 Vulnerabilities gefunden

---

## Aktueller Stand (Audit 2026-11-26)

Neu gemessen mit `pip-audit 2.10.1` gegen `zeitralle/backend/requirements.txt`
und `npm audit` gegen `zeitralle/frontend/package-lock.json` (offline-fähiger
Lauf, keine Live-DB). Der historische Bericht unten bleibt als Zeitdokument
erhalten.

### Backend — behoben

| Paket | vorher | nachher | Grund |
|---|---|---|---|
| python-multipart | 0.0.18 | 0.0.31 | 12 Advisories: Path Traversal (UPLOAD_DIR), Parser-DoS |
| python-dotenv | 1.0.0 | 1.2.2 | PYSEC-2026-2270 (Symlink bei `set_key`) |
| pytest | 7.4.3 | 9.0.3 | PYSEC-2026-1845 (predictable `/tmp/pytest-of-<user>`) |
| pytest-asyncio | 0.23.2 | 1.5.0 | Kompatibilität mit pytest 9 |
| black | 24.10.0 | 26.10.1 | 4 Advisories (Cache-Datei / Action) |
| psycopg2-binary | 2.9.10 | 2.9.13 | Patch-Update, Wheels für neue Python-Versionen |
| aiohttp | 3.12.14 | entfernt | 81 Advisories, im Code nie importiert |
| pandas | 2.2.3 | entfernt | im Code nie importiert |
| openpyxl | 3.1.5 | entfernt | im Code nie importiert |

### Backend — verbleibend (kein Fix verfügbar)

| Paket | Advisory | Bewertung |
|---|---|---|
| python-jose 3.5.0 | PYSEC-2026-4298 | Betrifft asymmetrische Key-Validierung in der HMAC-Initialisierung. Die App verifiziert ausschließlich HS256 mit einem serverseitigen Secret; ein Angreifer kontrolliert den Key nicht. Kein Fix-Release. |
| ecdsa 0.19.2 | PYSEC-2026-1325 | Minerva-Timing-Angriff auf P-256. Die App nutzt keine ECDSA-Algorithmen; ecdsa ist nur eine harte Abhängigkeit von python-jose. Kein Fix-Release. |

Reproduzierbarer Nachweis (Exit 0, die zwei bewerteten Advisories explizit
ausgenommen — ein Blanket-Ignore gibt es nicht):

```bash
pip-audit -r zeitralle/backend/requirements.txt \
  --ignore-vuln PYSEC-2026-4298 \
  --ignore-vuln PYSEC-2026-1325
# No known vulnerabilities found, 3 ignored
```

### Frontend — behoben

`npm audit fix` (ohne `--force`) plus gezielte Updates:
- axios auf 1.21.1 (SSRF/Prototype-Pollution-Advisories),
- react-router-dom 6 → 7.18.7 (Open-Redirect/XSS-Advisories),
- postcss, brace-expansion, minimatch, nanoid, lodash u. a. innerhalb ihres
  Semver-Bereichs,
- ungenutzte Direkt-Dependencies entfernt: `react-hook-form`,
  `@hookform/resolvers`, `zod`, `workbox-window` (kein Import in `src/`).

### Frontend — verbleibend (Build-/Test-Tooling)

15 Advisories in `vite`, `vitest`/`tinypool`, `@typescript-eslint/*` und
deren transitiven Dev-Abhängigkeiten. Sie betreffen den Dev-Server bzw. den
Vitest-UI-Server und die Lint-Toolchain, nicht das ausgelieferte Bundle.
Die Fixes verlangen Major-Sprünge (vite 8, vitest 5, typescript-eslint 7)
und werden als eigener, separat verifizierter Upgrade-Schritt geführt.

---

## Executive Summary

GitHub hat **11 Sicherheitslücken** in den Backend-Dependencies gemeldet:
- **1 Critical** (CVE-2024-47874 - Starlette)
- **4 High** (aiohttp, python-multipart, python-jose)
- **5 Moderate** (aiohttp, python-jose)
- **1 Low**

**Empfohlene Aktion:** Sofortiges Update aller betroffenen Packages.

---

## 🔴 CRITICAL Vulnerabilities

### CVE-2024-47874 - Starlette Path Traversal (FastAPI Dependency)
- **Package:** starlette (über FastAPI)
- **Aktuelle Version:** Implizit via FastAPI 0.108.0
- **CVSS Score:** 8.7 (CRITICAL)
- **Veröffentlicht:** 15. Oktober 2024
- **Beschreibung:** Kritische Sicherheitslücke in Starlette, die alle FastAPI-Anwendungen betrifft
- **Impact:** Path Traversal Attacken möglich
- **Fix:** FastAPI >= 0.109.1 (beinhaltet Starlette >= 0.40.0)

---

## 🟠 HIGH Vulnerabilities

### CVE-2024-23334 - aiohttp Path Traversal
- **Package:** aiohttp
- **Aktuelle Version:** 3.9.1
- **CVSS Score:** 7.5 (HIGH)
- **Veröffentlicht:** 29. Januar 2024
- **Beschreibung:** Path Traversal Vulnerability bei static routes mit `follow_symlinks=True`
- **Impact:** Unautorisierter Zugriff auf Dateien außerhalb des static root directory
- **Exploitation:** Aktiv ausgenutzt durch ShadowSyndicate Ransomware
- **Fix:** aiohttp >= 3.9.2

### CVE-2024-30251 - aiohttp Security Bypass
- **Package:** aiohttp
- **Aktuelle Version:** 3.9.1
- **CVSS Score:** 7.5 (HIGH)
- **Fix:** aiohttp >= 3.9.4

### CVE-2024-24762 - python-multipart ReDoS
- **Package:** python-multipart
- **Aktuelle Version:** 0.0.6
- **CVSS Score:** HIGH
- **Veröffentlicht:** 12. Februar 2024
- **Beschreibung:** Regular Expression Denial of Service (ReDoS) im Content-Type Header Parsing
- **Impact:**
  - CPU-Ressourcen-Erschöpfung
  - Main Event Loop blockiert (Minuten oder länger)
  - Denial of Service für alle Requests
- **Betroffen:** FastAPI und Starlette Anwendungen mit Form-Daten
- **Fix:** python-multipart >= 0.0.7 (empfohlen: >= 0.0.20)

### CVE-2024-53981 - python-multipart DoS
- **Package:** python-multipart
- **Aktuelle Version:** 0.0.6
- **CVSS Score:** HIGH
- **Veröffentlicht:** 2. Dezember 2024
- **Beschreibung:** Denial of Service via crafted form data
- **Fix:** python-multipart >= 0.0.18

### CVE-2024-33663 - python-jose Algorithm Confusion
- **Package:** python-jose
- **Aktuelle Version:** 3.3.0
- **CVSS Score:** 6.5 (MEDIUM/HIGH)
- **Veröffentlicht:** 25. April 2024
- **Beschreibung:** Algorithm Confusion Error bei OpenSSH ECDSA Keys
- **Impact:**
  - Bypass der Signatur-Verifikation
  - HMAC verification mit asymmetrischen public keys
  - Unautorisierte Token-Erstellung und -Validierung
- **Ähnlich zu:** CVE-2022-29217
- **Fix:** python-jose >= 3.5.0

---

## 🟡 MODERATE Vulnerabilities

### CVE-2024-23829 - aiohttp
- **Package:** aiohttp
- **Aktuelle Version:** 3.9.1
- **CVSS Score:** 6.5 (MEDIUM)
- **Fix:** aiohttp >= 3.9.2

### CVE-2024-27306 - aiohttp
- **Package:** aiohttp
- **Aktuelle Version:** 3.9.1
- **CVSS Score:** 6.1 (MEDIUM)
- **Fix:** aiohttp >= 3.9.4

### CVE-2024-42367 - aiohttp
- **Package:** aiohttp
- **Aktuelle Version:** 3.9.1
- **CVSS Score:** 4.8 (MEDIUM)
- **Fix:** aiohttp >= 3.9.5

### CVE-2024-33664 - python-jose JWT Bomb
- **Package:** python-jose
- **Aktuelle Version:** 3.3.0
- **Beschreibung:** Denial of Service via JWT bomb (JWE token mit hoher compression ratio)
- **Impact:** Resource consumption während decode
- **Ähnlich zu:** CVE-2024-21319
- **Fix:** python-jose >= 3.5.0

---

## 📊 Dependency Update Overview

### Critical Updates Required

| Package | Current | Latest | CVEs | Severity |
|---------|---------|--------|------|----------|
| **fastapi** | 0.108.0 | 0.121.2 | CVE-2024-47874, CVE-2024-24762 | CRITICAL |
| **aiohttp** | 3.9.1 | 3.13.2 | 5 CVEs | CRITICAL |
| **python-multipart** | 0.0.6 | 0.0.20 | CVE-2024-24762, CVE-2024-53981 | HIGH |
| **python-jose** | 3.3.0 | 3.5.0 | CVE-2024-33663, CVE-2024-33664 | HIGH |

### All Recommended Updates

| Package | Current | Latest | Breaking Changes |
|---------|---------|--------|------------------|
| fastapi | 0.108.0 | 0.121.2 | ⚠️ Yes (siehe unten) |
| uvicorn[standard] | 0.25.0 | 0.38.0 | ✅ Kompatibel |
| pydantic | 2.5.3 | 2.12.4 | ⚠️ Minor (siehe unten) |
| pydantic-settings | 2.1.0 | 2.12.0 | ✅ Kompatibel |
| sqlalchemy | 2.0.23 | 2.0.44 | ✅ Kompatibel |
| alembic | 1.13.1 | 1.17.2 | ✅ Kompatibel |
| psycopg2-binary | 2.9.9 | 2.9.11 | ✅ Kompatibel |
| asyncpg | 0.29.0 | 0.30.0 | ✅ Kompatibel |
| PostgreSQL 16 | 2.3.0 | 2.24.0 | ⚠️ Zu prüfen |
| postgrest | 0.13.0 | 2.24.0 | ⚠️ Major Update |
| python-multipart | 0.0.6 | 0.0.20 | ✅ Kompatibel |
| bcrypt | 4.1.2 | 5.0.0 | ⚠️ Major Update |
| httpx | 0.26.0 | 0.28.1 | ✅ Kompatibel |
| aiohttp | 3.9.1 | 3.13.2 | ✅ Kompatibel |
| pandas | 2.1.4 | 2.3.3 | ⚠️ Zu prüfen |
| openpyxl | 3.1.2 | 3.1.5 | ✅ Kompatibel |
| python-json-logger | 2.0.7 | 4.0.0 | ⚠️ Major Update |
| structlog | 24.1.0 | 25.5.0 | ⚠️ Major Update |
| redis | 5.0.1 | 7.0.1 | ⚠️ Major Update |
| python-dotenv | 1.0.0 | 1.2.1 | ✅ Kompatibel |
| pytest | 7.4.3 | 9.0.1 | ⚠️ Major Update |
| pytest-asyncio | 0.23.2 | 1.3.0 | ⚠️ Major Update |
| pytest-cov | 4.1.0 | 7.0.0 | ⚠️ Major Update |
| black | 23.12.1 | 25.11.0 | ⚠️ Major Update |
| ruff | 0.1.9 | 0.14.5 | ✅ Kompatibel |
| mypy | 1.7.1 | 1.18.2 | ✅ Kompatibel |

---

## ⚠️ Breaking Changes

### FastAPI 0.108.0 → 0.121.2

#### 1. **v0.110.0 - Dependencies with `yield`**
- **Breaking:** Dependencies with `try/yield/except` müssen jetzt exceptions re-raisen
```python
# ❌ Alt (funktioniert nicht mehr)
def my_dep():
    try:
        yield
    except SomeException:
        pass  # Dies ist nicht mehr erlaubt

# ✅ Neu
def my_dep():
    try:
        yield
    except SomeException:
        raise  # Muss exception re-raisen
```

#### 2. **v0.112.0 - Installation Method**
- **Breaking:** FastAPI installiert nicht mehr automatisch CLI und Uvicorn
```bash
# ❌ Alt
pip install fastapi

# ✅ Neu (für vollständige Installation)
pip install "fastapi[standard]"
```

#### 3. **v0.118.0 - Yield Dependency Timing**
- **Changed:** Exit-Code von yield dependencies läuft jetzt **nach** Response-Versand
- **Betrifft:** `StreamingResponse` mit yield dependencies
- **Action:** Testen, ob Timing-sensitive Code betroffen ist

#### 4. **v0.121.0 - Dependency Scopes**
- **New Feature:** Support für `scope="request"` bei dependencies
- **Non-Breaking:** Opt-in Feature

### Pydantic 2.5.3 → 2.12.4

#### 1. **serialize_as_any Behavior Change**
- **Changed:** `serialize_as_any` Parameter verhält sich jetzt wie `SerializeAsAny` Annotation
- **Impact:** Mögliche Serialization Errors
- **Action:** Testen aller Serialization Calls

#### 2. **After Model Validator Signature**
- **Deprecated:** Bestimmte Class Method Signaturen für After Model Validators
- **Impact:** Deprecation Warnings
- **Action:** Warnings prüfen und Code aktualisieren

#### 3. **JSON Schema Changes**
- **Changed:** Kleinere Änderungen in generierten JSON Schemas
- **Impact:** Tests die JSON Schemas prüfen könnten fehlschlagen
- **Action:** JSON Schema Tests aktualisieren

---

## 🔧 Empfohlene Update-Strategie

### Phase 1: Kritische Security Fixes (SOFORT)
```bash
# Minimale Updates für Security Fixes
fastapi==0.109.1          # Fix: CVE-2024-47874, CVE-2024-24762
aiohttp==3.9.5            # Fix: 5 CVEs
python-multipart==0.0.20  # Fix: CVE-2024-24762, CVE-2024-53981
python-jose==3.5.0        # Fix: CVE-2024-33663, CVE-2024-33664
```

### Phase 2: Alle Updates (nach Tests)
- Siehe `requirements_updated.txt`

### Phase 3: Testing Checklist
- [ ] FastAPI app startet
- [ ] Pydantic validation funktioniert
- [ ] SQLAlchemy queries funktionieren
- [ ] JWT encoding/decoding funktioniert
- [ ] Form data uploads funktionieren
- [ ] Alle existing tests grün
- [ ] Security tests grün

---

## 📝 Migration Guide

### 1. Dependencies mit yield prüfen
```bash
# Suche alle Dependencies mit yield
grep -r "def.*yield" zeitralle/backend/
```

### 2. Exception Handling in Dependencies
```python
# Prüfe alle try/except blocks in Dependencies
# Stelle sicher, dass exceptions re-raised werden
```

### 3. Installation Commands aktualisieren
```bash
# Dockerfile/CI aktualisieren:
# RUN pip install fastapi
# →
# RUN pip install "fastapi[standard]"
```

### 4. Tests durchführen
```bash
cd zeitralle/backend
pytest tests/compatibility/test_dependency_updates.py
pytest tests/
```

---

## 🔒 Langfristige Maßnahmen

### 1. Automated Dependency Scanning
- GitHub Actions Workflow für wöchentliches Scanning
- Siehe: `.github/workflows/dependency-scan.yml`

### 2. Dependency Pinning
- Verwendung von `requirements.lock` für exakte Versionen
- Verhindert unbeabsichtigte Updates

### 3. Regelmäßige Updates
- Monatlicher Review-Prozess für Dependencies
- Automated PR creation via Dependabot

### 4. Security Monitoring
- Snyk/Safety Integration
- GitHub Security Alerts aktivieren
- Weekly Security Reports

---

## 📚 Referenzen

- [aiohttp CVE-2024-23334](https://github.com/advisories/GHSA-8qpw-xqxj-h4r2)
- [python-multipart CVE-2024-24762](https://github.com/advisories/GHSA-2jv5-9r88-3w3p)
- [python-jose CVE-2024-33663](https://github.com/advisories/GHSA-h4gh-qq45-vh27)
- [FastAPI Release Notes](https://fastapi.tiangolo.com/release-notes/)
- [Pydantic Changelog](https://docs.pydantic.dev/latest/changelog/)

---

**Erstellt am:** 2025-11-19
**Letzte Aktualisierung:** 2025-11-19
**Nächster Review:** 2025-12-19
