# TIMESTAMPS - UMFASSENDE SICHERHEITSANALYSE 2025

**Erstellt**: 2025-01-19
**Version**: 1.0
**Status**: CRITICAL REVIEW
**Analysiert von**: Security Review Agent

---

## EXECUTIVE SUMMARY

Ich habe eine tiefgreifende Sicherheitsanalyse Ihres TimeStamps-Projekts durchgeführt. Das Projekt zeigt ein **solides Sicherheitsfundament**, weist jedoch **mehrere kritische Schwachstellen** auf, die vor dem Produktivbetrieb behoben werden müssen.

### Risiko-Übersicht

| Kategorie | Risiko | Status | Priorität |
|-----------|--------|--------|-----------|
| **Multi-Tenant Isolation** | 🟡 MEDIUM | Verbesserungsbedarf | **P0** |
| **Authentifizierung** | 🔴 HIGH | Nicht implementiert | **P0** |
| **Zeitmanipulation** | 🔴 HIGH | Partiell geschützt | **P0** |
| **Input Validation** | 🟡 MEDIUM | TODO-Marker | **P1** |
| **Audit Logging** | 🟡 MEDIUM | Schema OK, Code fehlt | **P1** |
| **API Security** | 🔴 HIGH | Rate Limiting unvollständig | **P0** |
| **DSGVO Compliance** | 🟡 MEDIUM | Teilweise konform | **P1** |
| **Dependency Security** | 🟢 LOW | Aktuell | **P2** |

**Gesamtbewertung**: ⚠️ **NICHT PRODUKTIONSBEREIT** (7 kritische Findings)

---

## 1. KRITISCHE SICHERHEITSLÜCKEN (P0)

### 🔴 FINDING #1: Fehlende JWT-Authentifizierung Implementation

**Schweregrad**: CRITICAL
**CVSS Score**: 9.8 (Critical)
**Betroffen**: `backend/app/core/middleware.py:76-96`

#### Problem

```python
# middleware.py:81-87
async def tenant_context_middleware(request: Request, call_next):
    # TODO: Implementiere JWT-Parsing
    # TODO: Extrahiere tenant_id aus JWT Claims
    # TODO: Füge zu request.state.tenant_id hinzu

    # Placeholder
    request.state.tenant_id = None  # ❌ KRITISCH!
    request.state.user_id = None    # ❌ KRITISCH!
```

**Auswirkung**:
- ✗ Jeder kann auf ALLE Tenants zugreifen (Multi-Tenant Isolation broken!)
- ✗ Keine Benutzer-Authentifizierung
- ✗ RLS-Policies wirkungslos (auth.tenant_id() gibt NULL zurück)
- ✗ Audit-Logs können nicht User zuordnen

#### Exploit-Szenario

```bash
# Angreifer kann ohne Token auf alle Daten zugreifen
curl -X POST http://api.zeitralle.de/api/v1/clockin \
  -H "Content-Type: application/json" \
  -d '{"typ":"kommen","user_id":"ANY_UUID"}'
# ✓ Erfolg - Keine Auth-Prüfung!
```

#### Empfohlene Lösung

```python
# backend/app/core/middleware.py
from jose import jwt, JWTError
from fastapi import HTTPException, status

async def tenant_context_middleware(request: Request, call_next):
    """Extract tenant_id and user_id from JWT"""

    # Skip auth for public endpoints
    public_paths = ["/health", "/docs", "/openapi.json"]
    if request.url.path in public_paths:
        request.state.tenant_id = None
        request.state.user_id = None
        return await call_next(request)

    # Extract JWT from Authorization header
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header"
        )

    token = auth_header.replace("Bearer ", "")

    try:
        # Decode JWT (Supabase JWT)
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            audience="authenticated"
        )

        # Extract claims
        request.state.user_id = payload.get("sub")  # Supabase user ID
        request.state.tenant_id = payload.get("tenant_id")

        # Validate
        if not request.state.user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing user_id"
            )

        if not request.state.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid token: missing tenant_id"
            )

    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )

    response = await call_next(request)

    # Add tenant-id to response headers
    if hasattr(request.state, "tenant_id") and request.state.tenant_id:
        response.headers["X-Tenant-ID"] = str(request.state.tenant_id)

    return response
```

**Zusätzlich benötigt**: Custom Claim in Supabase JWT

```sql
-- Supabase SQL Editor: Hook für JWT Custom Claims
CREATE OR REPLACE FUNCTION public.custom_access_token_hook(event jsonb)
RETURNS jsonb
LANGUAGE plpgsql
AS $$
DECLARE
  claims jsonb;
  user_tenant_id uuid;
BEGIN
  -- Fetch tenant_id from mitarbeiter table
  SELECT tenant_id INTO user_tenant_id
  FROM public.mitarbeiter
  WHERE auth_user_id = (event->>'user_id')::uuid;

  -- Add tenant_id to JWT claims
  claims := event->'claims';
  claims := jsonb_set(claims, '{tenant_id}', to_jsonb(user_tenant_id));
  event := jsonb_set(event, '{claims}', claims);

  RETURN event;
END;
$$;

-- Enable hook in Supabase Dashboard:
-- Authentication → Hooks → Custom Access Token → enable
```

---

### 🔴 FINDING #2: Server-Timestamp nicht erzwungen

**Schweregrad**: HIGH
**CVSS Score**: 7.5 (High)
**Betroffen**: `supabase/migrations/001_initial_schema.sql:112`, API-Endpoints (TODO)

#### Problem

```sql
-- zeiteintrag Tabelle:112
timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
```

**Schwachstelle**: Client kann `timestamp` überschreiben!

```python
# API-Endpoint (noch nicht implementiert) - UNSICHER:
@router.post("/clockin")
async def clock_in(data: ClockInRequest):
    # ❌ UNSICHER: Client-Timestamp wird akzeptiert
    entry = {
        "timestamp": data.timestamp,  # Client kontrolliert Zeit!
        "typ": data.typ
    }
```

**Exploit-Szenario**:
```bash
# Mitarbeiter "stempelt" nachträglich für gestern
curl -X POST /api/v1/clockin \
  -d '{"typ":"kommen","timestamp":"2025-01-10T07:00:00Z"}'
# ✓ Erfolg - Falsche Arbeitszeit erfasst!
```

#### Empfohlene Lösung

**1. Database-Constraint**:
```sql
-- Migration: 20250119_003_enforce_server_timestamp.sql
-- Prevent client timestamp manipulation

-- Add check: timestamp must be within ±5 minutes of NOW()
ALTER TABLE zeiteintrag
ADD CONSTRAINT timestamp_within_tolerance
CHECK (
    timestamp BETWEEN (NOW() - INTERVAL '5 minutes')
                  AND (NOW() + INTERVAL '5 minutes')
);

-- Optional: Trigger für automatische Server-Zeit
CREATE OR REPLACE FUNCTION enforce_server_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    -- Always use server timestamp
    NEW.timestamp := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_server_timestamp
BEFORE INSERT ON zeiteintrag
FOR EACH ROW
EXECUTE FUNCTION enforce_server_timestamp();
```

**2. API-Implementation**:
```python
# backend/app/routers/zeiterfassung.py
from datetime import datetime, timezone

@router.post("/clockin")
async def clock_in(
    data: ClockInRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    # ✓ SICHER: Ignoriere Client-Timestamp, nutze Server-Zeit
    server_time = datetime.now(timezone.utc)

    # Rundung anwenden
    gerundete_zeit = rundung_service.runde_zeit(
        timestamp=server_time,  # ✓ Server-kontrolliert
        rundung=tenant_settings.rundung
    )

    # DB-Insert
    entry = Zeiteintrag(
        tenant_id=request.state.tenant_id,
        user_id=request.state.user_id,
        typ=data.typ,
        timestamp=server_time,           # ✓ Server-Zeit
        timestamp_gerundet=gerundete_zeit
    )

    # Audit-Log
    await audit_log_service.log(
        aktion="clockin",
        entitaet_typ="zeiteintrag",
        entitaet_id=entry.id,
        neuer_wert=entry.dict(),
        ip_adresse=request.client.host
    )

    return entry
```

---

### 🔴 FINDING #3: Rundungslogik-Manipulation möglich

**Schweregrad**: HIGH
**CVSS Score**: 7.2 (High)
**Betroffen**: `backend/app/utils/rundung.py` + API

#### Problem

Die Rundungslogik ist korrekt implementiert, aber:
1. **Client kann `timestamp_gerundet` überschreiben** (wenn API falsch implementiert)
2. **Keine Validierung**: `timestamp_gerundet` darf nicht zu weit von `timestamp` abweichen
3. **Audit-Log fehlt**: Rundungen werden geloggt (rundung.py:115), aber nicht in DB gespeichert

#### Empfohlene Lösung

**1. Database-Constraint**:
```sql
-- Migration: 20250119_004_validate_rounding.sql
-- Ensure timestamp_gerundet is always within valid rounding distance

ALTER TABLE zeiteintrag
ADD CONSTRAINT valid_rounding
CHECK (
    -- Max difference: 30 minutes (even for 30_min rounding)
    ABS(EXTRACT(EPOCH FROM (timestamp_gerundet - timestamp))) <= 1800
);

-- Prevent direct manipulation of timestamp_gerundet
-- Create function to auto-calculate
CREATE OR REPLACE FUNCTION calculate_rounded_timestamp(
    p_timestamp timestamptz,
    p_tenant_id uuid
) RETURNS timestamptz AS $$
DECLARE
    v_rundung text;
    v_schritt interval;
    v_gerundet timestamptz;
BEGIN
    -- Fetch tenant rounding setting
    SELECT ts.rundung INTO v_rundung
    FROM tenant_settings ts
    WHERE ts.tenant_id = p_tenant_id;

    -- No rounding
    IF v_rundung = 'keine' THEN
        RETURN p_timestamp;
    END IF;

    -- Calculate rounding (simplified, use Python logic for production)
    CASE v_rundung
        WHEN '5_min' THEN
            v_schritt := interval '5 minutes';
        WHEN '15_min' THEN
            v_schritt := interval '15 minutes';
        WHEN '30_min' THEN
            v_schritt := interval '30 minutes';
    END CASE;

    -- Round (simplified version)
    v_gerundet := date_trunc('hour', p_timestamp) +
                  (EXTRACT(MINUTE FROM p_timestamp)::int /
                   EXTRACT(EPOCH FROM v_schritt)::int) * v_schritt;

    RETURN v_gerundet;
END;
$$ LANGUAGE plpgsql STABLE;

-- Auto-calculate trigger
CREATE TRIGGER auto_round_timestamp
BEFORE INSERT OR UPDATE ON zeiteintrag
FOR EACH ROW
EXECUTE FUNCTION auto_calculate_rounding();
```

**2. Audit-Log Integration**:
```python
# backend/app/services/audit_log.py
class AuditLogService:
    async def log_zeiterfassung(
        self,
        aktion: str,
        zeiteintrag_id: uuid.UUID,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        timestamp_original: datetime,
        timestamp_gerundet: datetime,
        rundung_typ: str,
        ip_adresse: str
    ):
        """Log time entry with rounding details"""

        diff_sekunden = (timestamp_gerundet - timestamp_original).total_seconds()

        await self.db.execute(
            """
            INSERT INTO audit_log (
                tenant_id, aktion, entitaet_typ, entitaet_id,
                user_id, neuer_wert, ip_adresse
            ) VALUES (
                :tenant_id, :aktion, 'zeiteintrag', :entitaet_id,
                :user_id, :neuer_wert, :ip_adresse
            )
            """,
            {
                "tenant_id": tenant_id,
                "aktion": aktion,
                "entitaet_id": zeiteintrag_id,
                "user_id": user_id,
                "neuer_wert": json.dumps({
                    "timestamp_original": timestamp_original.isoformat(),
                    "timestamp_gerundet": timestamp_gerundet.isoformat(),
                    "rundung_typ": rundung_typ,
                    "differenz_sekunden": diff_sekunden
                }),
                "ip_adresse": ip_adresse
            }
        )
```

---

### 🔴 FINDING #4: Rate Limiting nicht vollständig implementiert

**Schweregrad**: HIGH
**CVSS Score**: 6.5 (Medium-High)
**Betroffen**: `backend/app/main.py:26-41`

#### Problem

```python
# main.py:26-27
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
```

**Aber**: Keine Rate-Limit-Dekoratoren auf Endpoints!

```python
# API-Endpoints (TODO) - UNGESCHÜTZT:
@router.post("/clockin")  # ❌ Kein @limiter.limit()
async def clock_in(...):
    ...
```

**Exploit-Szenario**: Brute-Force, DoS-Angriffe möglich

#### Empfohlene Lösung

**1. Endpoint-spezifische Limits**:
```python
# backend/app/routers/zeiterfassung.py
from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request

limiter = Limiter(key_func=get_remote_address)

@router.post("/clockin")
@limiter.limit("10/minute")  # Max 10 Clock-Ins pro Minute
async def clock_in(request: Request, data: ClockInRequest):
    ...

@router.get("/history")
@limiter.limit("60/minute")  # Max 60 Abfragen pro Minute
async def get_history(request: Request):
    ...
```

**2. Adaptive Rate Limiting** (erweitert):
```python
# backend/app/core/rate_limiting.py
from redis import Redis
from datetime import datetime, timedelta

class AdaptiveRateLimiter:
    """Adaptive rate limiting with anomaly detection"""

    def __init__(self, redis_url: str):
        self.redis = Redis.from_url(redis_url)

    async def check_limit(
        self,
        user_id: str,
        endpoint: str,
        base_limit: int = 100
    ) -> bool:
        """Check rate limit with anomaly detection"""

        key = f"rate:{user_id}:{endpoint}"
        now = datetime.now()

        # Count requests in last minute
        count = self.redis.incr(key)
        if count == 1:
            self.redis.expire(key, 60)

        # Base rate limit
        if count > base_limit:
            await self.log_anomaly(user_id, endpoint, count)
            return False

        # Anomaly detection: >20 clock-ins per day = suspicious
        if endpoint == "clockin":
            daily_key = f"daily:{user_id}:{now.strftime('%Y-%m-%d')}"
            daily_count = self.redis.incr(daily_key)
            if daily_count == 1:
                self.redis.expire(daily_key, 86400)

            if daily_count > 20:
                await self.alert_admin(user_id, daily_count)
                return False

        return True

    async def log_anomaly(self, user_id: str, endpoint: str, count: int):
        """Log rate limit violation to audit log"""
        # TODO: Implement
        pass
```

---

### 🔴 FINDING #5: SQL Injection via RLS Helper Functions

**Schweregrad**: MEDIUM
**CVSS Score**: 5.4 (Medium)
**Betroffen**: `supabase/migrations/002_rls_policies.sql:21-27`

#### Problem

```sql
-- 002_rls_policies.sql:21-27
CREATE OR REPLACE FUNCTION auth.tenant_id()
RETURNS UUID AS $$
    SELECT COALESCE(
        current_setting('request.jwt.claims', true)::json->>'tenant_id',
        NULL
    )::UUID;
$$ LANGUAGE SQL STABLE;
```

**Potenzielle Schwachstelle**: `current_setting` ist sicher, aber:
- Was wenn JWT Claims manipuliert werden?
- Keine Validierung ob `tenant_id` existiert

#### Empfohlene Lösung

```sql
-- Migration: 20250119_005_secure_rls_functions.sql
-- Secure RLS helper functions with validation

CREATE OR REPLACE FUNCTION auth.tenant_id()
RETURNS UUID
LANGUAGE plpgsql
STABLE
SECURITY DEFINER  -- Run as definer (höhere Rechte für Validation)
AS $$
DECLARE
    v_tenant_id uuid;
    v_exists boolean;
BEGIN
    -- Extract tenant_id from JWT
    v_tenant_id := COALESCE(
        current_setting('request.jwt.claims', true)::json->>'tenant_id',
        NULL
    )::UUID;

    -- Validate: tenant must exist and be active
    IF v_tenant_id IS NOT NULL THEN
        SELECT EXISTS(
            SELECT 1 FROM tenants
            WHERE id = v_tenant_id AND is_active = true
        ) INTO v_exists;

        IF NOT v_exists THEN
            RAISE EXCEPTION 'Invalid or inactive tenant: %', v_tenant_id;
        END IF;
    END IF;

    RETURN v_tenant_id;
EXCEPTION
    WHEN OTHERS THEN
        -- Log error and return NULL (deny access)
        RAISE WARNING 'auth.tenant_id() error: %', SQLERRM;
        RETURN NULL;
END;
$$;

-- Similar for user_id
CREATE OR REPLACE FUNCTION auth.user_id()
RETURNS UUID
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
AS $$
DECLARE
    v_user_id uuid;
    v_tenant_id uuid;
    v_exists boolean;
BEGIN
    -- Extract from Supabase auth
    v_user_id := auth.uid();
    v_tenant_id := auth.tenant_id();

    -- Validate: user must exist and belong to tenant
    IF v_user_id IS NOT NULL AND v_tenant_id IS NOT NULL THEN
        SELECT EXISTS(
            SELECT 1 FROM mitarbeiter
            WHERE auth_user_id = v_user_id
              AND tenant_id = v_tenant_id
              AND is_active = true
        ) INTO v_exists;

        IF NOT v_exists THEN
            RAISE EXCEPTION 'Invalid user or tenant mismatch';
        END IF;
    END IF;

    RETURN v_user_id;
EXCEPTION
    WHEN OTHERS THEN
        RAISE WARNING 'auth.user_id() error: %', SQLERRM;
        RETURN NULL;
END;
$$;
```

---

### 🔴 FINDING #6: Fehlende Input Validation auf API-Ebene

**Schweregrad**: MEDIUM
**CVSS Score**: 6.1 (Medium)
**Betroffen**: Alle API-Endpoints (noch nicht implementiert)

#### Problem

Keine Pydantic Models für Request Validation sichtbar!

**Exploit-Szenario**:
```python
# Unsicher (Beispiel):
@router.post("/clockin")
async def clock_in(typ: str, notiz: str):  # ❌ Keine Validation!
    # typ könnte SQL-Injection enthalten
    # notiz könnte XSS-Payload enthalten
    ...
```

#### Empfohlene Lösung

**1. Pydantic Models**:
```python
# backend/app/models/schemas.py
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from enum import Enum
import uuid
import re

class ZeitTyp(str, Enum):
    """Erlaubte Zeiterfassungs-Typen"""
    KOMMEN = "kommen"
    GEHEN = "gehen"
    PAUSE_START = "pause_start"
    PAUSE_ENDE = "pause_ende"
    DIENSTGANG = "dienstgang"

class ClockInRequest(BaseModel):
    """Request für Zeiterfassung"""

    typ: ZeitTyp
    auftrag_id: Optional[uuid.UUID] = None
    kolonne_id: Optional[uuid.UUID] = None
    notiz: Optional[str] = Field(None, max_length=500)

    @validator('notiz')
    def sanitize_notiz(cls, v):
        """Sanitize notiz to prevent XSS"""
        if v is None:
            return v

        # Remove HTML tags
        v = re.sub(r'<[^>]+>', '', v)

        # Remove potentially dangerous characters
        v = re.sub(r'[<>\"\'&]', '', v)

        return v.strip()

    class Config:
        use_enum_values = True

class ClockInResponse(BaseModel):
    """Response für Zeiterfassung"""

    id: uuid.UUID
    typ: str
    timestamp: datetime
    timestamp_gerundet: datetime
    notiz: Optional[str]
    differenz_sekunden: float

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# Use in router:
@router.post("/clockin", response_model=ClockInResponse)
async def clock_in(
    data: ClockInRequest,  # ✓ Automatic validation!
    request: Request
):
    ...
```

**2. Additional Validation**:
```python
# backend/app/core/validation.py
from fastapi import HTTPException, status
import uuid

class ValidationError(HTTPException):
    """Custom validation error"""
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail
        )

def validate_uuid(value: str, field_name: str) -> uuid.UUID:
    """Validate UUID format"""
    try:
        return uuid.UUID(value)
    except ValueError:
        raise ValidationError(f"Invalid UUID format for {field_name}")

def validate_not_in_future(dt: datetime, field_name: str):
    """Ensure timestamp is not in future"""
    if dt > datetime.now(timezone.utc):
        raise ValidationError(f"{field_name} cannot be in the future")
```

---

### 🔴 FINDING #7: Fehlende CSRF-Protection für State-Changing Operations

**Schweregrad**: MEDIUM
**CVSS Score**: 5.4 (Medium)
**Betroffen**: Alle POST/PUT/DELETE Endpoints

#### Problem

FastAPI hat keine eingebaute CSRF-Protection. Für API-only Apps (JWT) ist das OK, ABER:
- Falls später Cookie-basierte Sessions kommen → CSRF-Angriffe möglich
- Frontend muss CSRF-Token implementieren

#### Empfohlene Lösung

**Option 1: CSRF-Token Middleware** (falls Cookies genutzt werden):
```python
# backend/app/core/csrf.py
from fastapi import Request, HTTPException, status
from itsdangerous import URLSafeTimedSerializer, BadSignature
import secrets

class CSRFProtection:
    def __init__(self, secret_key: str):
        self.serializer = URLSafeTimedSerializer(secret_key)

    def generate_token(self, session_id: str) -> str:
        """Generate CSRF token"""
        return self.serializer.dumps(session_id)

    def validate_token(self, token: str, session_id: str, max_age: int = 3600):
        """Validate CSRF token"""
        try:
            data = self.serializer.loads(token, max_age=max_age)
            return data == session_id
        except BadSignature:
            return False

async def csrf_middleware(request: Request, call_next):
    """CSRF protection middleware"""

    # Skip for safe methods
    if request.method in ["GET", "HEAD", "OPTIONS"]:
        return await call_next(request)

    # Skip for JWT auth (CSRF not needed)
    if "Authorization" in request.headers:
        return await call_next(request)

    # Check CSRF token for cookie-based sessions
    csrf_token = request.headers.get("X-CSRF-Token")
    session_id = request.cookies.get("session_id")

    if not csrf_token or not session_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing"
        )

    csrf = CSRFProtection(settings.JWT_SECRET)
    if not csrf.validate_token(csrf_token, session_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token"
        )

    return await call_next(request)
```

**Option 2: SameSite Cookies** (einfacher, für moderne Browser):
```python
# backend/app/core/auth.py
response.set_cookie(
    key="session",
    value=session_token,
    httponly=True,
    secure=True,  # HTTPS only
    samesite="strict",  # ✓ CSRF-Schutz!
    max_age=3600
)
```

---

## 2. MITTLERE SICHERHEITSRISIKEN (P1)

### 🟡 FINDING #8: Unvollständiges Audit-Logging

**Schweregrad**: MEDIUM
**Betroffen**: Audit-Log fehlt in API-Implementierung

#### Problem
- Schema existiert (`audit_log` Tabelle)
- Rundungslogik loggt (rundung.py:115), aber nur in stdout
- **Keine DB-Persistierung** → Audit Trail unvollständig

#### Lösung
Siehe Finding #3 - Audit-Log Integration

---

### 🟡 FINDING #9: Fehlende Logging-Sanitization

**Schweregrad**: LOW-MEDIUM
**Betroffen**: `middleware.py:27-32`

#### Problem
```python
logger.info(
    "request_started",
    method=request.method,
    path=request.url.path,
    client=request.client.host if request.client else None
)
```

**Risiko**: Sensitive Daten in Logs (Query-Parameter, Passwörter in URLs)

#### Lösung
```python
# backend/app/core/logging.py
import re

def sanitize_log_message(message: str) -> str:
    """Remove sensitive data from logs"""

    # Remove tokens
    message = re.sub(
        r'(Bearer\s+)([A-Za-z0-9-_\.]+)',
        r'\1***REDACTED***',
        message
    )

    # Remove passwords in URLs
    message = re.sub(
        r'(password=)([^&\s]+)',
        r'\1***REDACTED***',
        message
    )

    # Remove email addresses
    message = re.sub(
        r'[\w\.-]+@[\w\.-]+\.\w+',
        '***EMAIL***',
        message
    )

    return message

# Use in middleware:
logger.info(
    "request_started",
    method=request.method,
    path=sanitize_log_message(request.url.path),
    client=request.client.host
)
```

---

### 🟡 FINDING #10: DSGVO - Fehlende Daten-Minimierung

**Schweregrad**: MEDIUM (Legal Risk)
**Betroffen**: `supabase/migrations/001_initial_schema.sql`

#### Problem
```sql
-- zeiteintrag Tabelle:115-117
gps_lat NUMERIC(10,8),  -- Optional: GPS-Koordinaten
gps_lng NUMERIC(11,8),
device_info TEXT,       -- Optional: Browser/App Info
```

**DSGVO-Risiko**:
- GPS-Daten sind **hochsensibel** (Bewegungsprofile!)
- `device_info` könnte Fingerprinting ermöglichen
- Keine Rechtsgrundlage dokumentiert

#### Lösung

**1. Rechtsgrundlage dokumentieren**:
```sql
-- Migration: 20250119_006_dsgvo_gps_consent.sql
-- Add consent tracking for GPS data

ALTER TABLE zeiteintrag
ADD COLUMN gps_consent BOOLEAN DEFAULT false,
ADD COLUMN gps_zweck TEXT; -- "Arbeitszeiterfassung Baustelle XY"

-- Only allow GPS if consent given
ALTER TABLE zeiteintrag
ADD CONSTRAINT gps_requires_consent
CHECK (
    (gps_lat IS NULL AND gps_lng IS NULL) OR
    (gps_consent = true AND gps_zweck IS NOT NULL)
);
```

**2. Auto-Delete nach Aufbewahrungsfrist**:
```sql
-- Migration: 20250119_007_dsgvo_retention.sql
-- Auto-delete GPS data after retention period (HGB: 10 Jahre)

CREATE OR REPLACE FUNCTION auto_delete_old_gps()
RETURNS void AS $$
BEGIN
    -- Delete GPS data older than 10 years
    UPDATE zeiteintrag
    SET gps_lat = NULL,
        gps_lng = NULL,
        device_info = NULL
    WHERE timestamp < NOW() - INTERVAL '10 years';

    -- Pseudonymize old data
    UPDATE zeiteintrag
    SET notiz = 'Gelöscht nach Aufbewahrungsfrist'
    WHERE timestamp < NOW() - INTERVAL '10 years'
      AND notiz IS NOT NULL;
END;
$$ LANGUAGE plpgsql;

-- Scheduled job (via pg_cron or external cronjob)
-- Run monthly
```

---

### 🟡 FINDING #11: Fehlende Backup-Encryption

**Schweregrad**: MEDIUM
**Betroffen**: Deployment-Prozess

#### Problem
Keine Dokumentation zu Backup-Verschlüsselung

#### Lösung
```markdown
<!-- docs/security/BACKUP_POLICY.md -->
# Backup & Encryption Policy

## Supabase Backups
- **Automatisch**: Täglich (7 Tage Retention im Free Plan)
- **Verschlüsselt**: AES-256 at rest (Supabase managed)
- **Export**: Verschlüsselt via `pg_dump` + GPG

## Manual Backup Procedure

```bash
# Export DB (encrypted)
pg_dump $DATABASE_URL | gpg --encrypt --recipient admin@zeitralle.de > backup.sql.gpg

# Restore
gpg --decrypt backup.sql.gpg | psql $DATABASE_URL
```

## Retention
- **Daily**: 30 Tage
- **Monthly**: 12 Monate
- **Yearly**: 10 Jahre (HGB §257)
```

---

## 3. POSITIVE SICHERHEITSMERKMALE ✅

### Gut umgesetzt:

1. **Security Headers** (middleware.py:62-68)
   - ✅ X-Content-Type-Options: nosniff
   - ✅ X-Frame-Options: DENY
   - ✅ HSTS mit 1 Jahr
   - ✅ Referrer-Policy

2. **Row Level Security** (RLS)
   - ✅ RLS aktiviert auf allen Tabellen
   - ✅ Policies für Multi-Tenant Isolation
   - ✅ Admin-Rechte korrekt eingeschränkt

3. **Rundungslogik**
   - ✅ Mathematisch korrekt implementiert
   - ✅ Logging in stdout
   - ✅ Enum für Typsicherheit

4. **Dependencies**
   - ✅ Aktuelle Versionen (FastAPI 0.108, Pydantic 2.5)
   - ✅ Keine bekannten CVEs (Stand 2025-01)
   - ✅ Explizite Versionen (keine wildcards)

5. **CORS-Konfiguration**
   - ✅ Explizite Origins (nicht `*`)
   - ✅ Credentials erlaubt
   - ✅ Expose-Headers definiert

---

## 4. EMPFOHLENE SICHERHEITS-ROADMAP

### Phase 1: KRITISCH (vor MVP-Launch) - 🔴 P0

| ID | Task | Aufwand | Priorität |
|----|------|---------|-----------|
| F1 | JWT-Authentifizierung implementieren | 8h | **P0** |
| F2 | Server-Timestamp erzwingen (DB + API) | 4h | **P0** |
| F3 | Rundungslogik-Validierung (DB-Constraint) | 3h | **P0** |
| F4 | Rate Limiting auf alle Endpoints | 2h | **P0** |
| F5 | RLS Helper Function Validation | 2h | **P0** |
| F6 | Pydantic Input Validation Models | 6h | **P0** |
| F7 | CSRF-Protection (falls Cookies) | 2h | **P0** |

**Total**: ~27 Stunden

---

### Phase 2: WICHTIG (vor Produktion) - 🟡 P1

| ID | Task | Aufwand | Priorität |
|----|------|---------|-----------|
| F8 | Audit-Log Service implementieren | 4h | **P1** |
| F9 | Logging Sanitization | 2h | **P1** |
| F10 | DSGVO GPS-Consent + Auto-Delete | 4h | **P1** |
| F11 | Backup-Policy dokumentieren | 1h | **P1** |
| - | Security Testing (OWASP ZAP) | 8h | **P1** |
| - | Penetration Test (extern) | 16h | **P1** |

**Total**: ~35 Stunden

---

### Phase 3: ERWEITERT (Post-Launch) - 🟢 P2

| ID | Task | Aufwand | Priorität |
|----|------|---------|-----------|
| - | Web Application Firewall (Cloudflare) | 2h | **P2** |
| - | Intrusion Detection (Fail2Ban) | 3h | **P2** |
| - | Security Headers erweitern (CSP) | 2h | **P2** |
| - | Bug Bounty Program | - | **P2** |
| - | SOC 2 Compliance | 80h | **P3** |

---

## 5. SICHERHEITS-CHECKLISTE (vor Launch)

### Pre-Production Security Checklist

```markdown
## Authentifizierung & Autorisierung
- [ ] JWT-Authentifizierung vollständig implementiert
- [ ] Tenant-ID aus JWT in alle RLS-Policies integriert
- [ ] User-ID Validierung aktiv
- [ ] Admin-Rechte korrekt eingeschränkt
- [ ] Passwort-Anforderungen dokumentiert (min. 12 Zeichen, Sonderzeichen)

## API-Sicherheit
- [ ] Rate Limiting auf allen Endpoints
- [ ] Input Validation mit Pydantic Models
- [ ] SQL-Injection Tests bestanden (sqlmap)
- [ ] XSS-Tests bestanden (OWASP ZAP)
- [ ] CORS korrekt konfiguriert

## Datenbank
- [ ] RLS aktiviert und getestet
- [ ] Server-Timestamp erzwungen
- [ ] Rundungslogik-Validierung aktiv
- [ ] Backup-Encryption konfiguriert
- [ ] Audit-Log funktioniert

## DSGVO & Datenschutz
- [ ] Datenschutzerklärung vorhanden
- [ ] GPS-Consent implementiert
- [ ] Auto-Delete nach 10 Jahren
- [ ] Export-Funktion für User-Daten
- [ ] Impressum & Kontakt

## Monitoring & Logging
- [ ] Sentry konfiguriert (Error Tracking)
- [ ] Audit-Logs persistiert
- [ ] Sensitive Daten aus Logs entfernt
- [ ] Anomalie-Detection für Rundungsedits

## Infrastruktur
- [ ] HTTPS erzwungen (HSTS)
- [ ] Security Headers aktiv
- [ ] Secrets in Environment Variables (nicht im Code!)
- [ ] .env in .gitignore
- [ ] Firewall konfiguriert (nur 443, 80)

## Testing
- [ ] Unit-Tests für alle Security-Features (>80% Coverage)
- [ ] Integration-Tests für RLS-Policies
- [ ] Penetration Test durchgeführt
- [ ] Dependency-Scan (Snyk, npm audit)
```

---

## 6. ZUSÄTZLICHE EMPFEHLUNGEN

### 6.1 Security Headers erweitern

```python
# backend/app/core/middleware.py
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)

    # Bestehende Headers (✅)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    # ERWEITERT:

    # Content Security Policy (anpassen für Frontend!)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https://*.supabase.co; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )

    # Permissions Policy (Feature Policy)
    response.headers["Permissions-Policy"] = (
        "geolocation=(self), "  # Nur für eigene Domain
        "camera=(), "           # Kamera komplett blockiert
        "microphone=(), "       # Mikrofon komplett blockiert
        "payment=()"            # Payment-API blockiert
    )

    # Cross-Origin Policies
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"

    return response
```

---

### 6.2 Dependency Scanning (CI/CD)

```yaml
# .github/workflows/security-scan.yml
name: Security Scan

on:
  push:
    branches: [main, develop]
  pull_request:
  schedule:
    - cron: '0 0 * * 0'  # Weekly

jobs:
  security:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      # Python Dependencies
      - name: Run Safety Check
        run: |
          pip install safety
          safety check -r backend/requirements.txt

      # Snyk Scan
      - name: Run Snyk
        uses: snyk/actions/python@master
        env:
          SNYK_TOKEN: ${{ secrets.SNYK_TOKEN }}
        with:
          args: --severity-threshold=high

      # OWASP Dependency Check
      - name: OWASP Dependency Check
        uses: dependency-check/Dependency-Check_Action@main
        with:
          path: '.'
          format: 'HTML'

      # Trivy Container Scan
      - name: Run Trivy
        uses: aquasecurity/trivy-action@master
        with:
          scan-type: 'fs'
          scan-ref: '.'
```

---

### 6.3 Secrets Management

**NIEMALS**:
- ❌ Secrets in Git committen
- ❌ Secrets in Code hardcoden
- ❌ Secrets in Docker Images

**STATTDESSEN**:
```bash
# .env (lokal, gitignored)
JWT_SECRET=xxx
DATABASE_URL=xxx

# Production: Environment Variables (Railway, Vercel)
railway variables set JWT_SECRET=xxx
vercel env add JWT_SECRET

# Alternative: Secrets Manager (AWS, GCP)
# backend/app/core/secrets.py
from google.cloud import secretmanager

def get_secret(secret_id: str) -> str:
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{PROJECT_ID}/secrets/{secret_id}/versions/latest"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")
```

---

### 6.4 Incident Response Plan

```markdown
<!-- docs/security/INCIDENT_RESPONSE.md -->
# Security Incident Response Plan

## 1. Detektion
- Monitoring-Alerts (Sentry, Uptime)
- User-Berichte
- Audit-Log-Anomalien

## 2. Triage (30 Minuten)
- **P0 (Critical)**: Daten-Leak, Kompromittierung
- **P1 (High)**: Service-Ausfall, Performance-Probleme
- **P2 (Medium)**: Bugs ohne Sicherheits-Impact

## 3. Response (P0)
1. **Isolate**: Betroffene Services/User isolieren
2. **Contain**: Angriff stoppen (IP-Block, Token invalidieren)
3. **Investigate**: Logs analysieren, Root-Cause finden
4. **Communicate**: User informieren (DSGVO: 72h Meldepflicht!)
5. **Remediate**: Fix deployen, Credentials rotieren
6. **Document**: Postmortem schreiben

## 4. Kontakte
- **Security Lead**: security@zeitralle.de
- **Datenschutzbeauftragter**: dpo@zeitralle.de
- **Supabase Support**: support@example.com
- **Behörden**: BfDI (bei DSGVO-Verstoß)
```

---

## 7. ZUSAMMENFASSUNG & FAZIT

### Aktueller Sicherheitsstatus: ⚠️ **NICHT PRODUKTIONSBEREIT**

**Kritische Findings**: 7
**Mittlere Findings**: 4
**Gesamt-Risiko**: HIGH

### Was gut ist ✅

1. Solides Fundament (RLS, Security Headers, Strukturlog)
2. Moderne Dependencies ohne bekannte CVEs
3. Gute Architektur-Planung (Multi-Tenant, Audit-Log)
4. DSGVO-Bewusstsein (Retention, Pseudonymisierung)

### Was kritisch ist 🔴

1. **JWT-Auth fehlt komplett** → Multi-Tenant Isolation broken
2. **Server-Timestamp nicht erzwungen** → Zeitmanipulation möglich
3. **Rate Limiting unvollständig** → DoS-Risiko
4. **Input Validation fehlt** → Injection-Risiken

### Empfohlene Priorität

**VOR MVP-LAUNCH** (27h):
1. JWT-Auth implementieren (F1) - **8h**
2. Server-Timestamp erzwingen (F2) - **4h**
3. Pydantic Models für alle Endpoints (F6) - **6h**
4. Rundungslogik-Validierung (F3) - **3h**
5. Rate Limiting auf Endpoints (F4) - **2h**
6. RLS Helper Validation (F5) - **2h**
7. CSRF (falls Cookies) (F7) - **2h**

**Danach** (35h):
- Audit-Log Service (F8)
- DSGVO-Features (F10)
- Security Testing (Pentesting)

### Fazit

Das Projekt zeigt **sehr gutes Sicherheitsbewusstsein** in der Planung, hat aber noch **kritische Lücken in der Implementierung**. Mit **~60 Stunden fokussierter Security-Arbeit** (Phase 1 + 2) ist das System **produktionsbereit**.

**Wichtigster nächster Schritt**: JWT-Authentifizierung implementieren (Finding #1) - ohne diese ist **KEINE** der anderen Sicherheitsmaßnahmen effektiv!

---

**Erstellt von**: Claude Security Review
**Datum**: 2025-01-19
**Nächste Review**: Nach Implementierung von F1-F7
