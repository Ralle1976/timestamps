# TimeStamps API Endpoints Documentation

**Version:** 1.0
**Base URL:** `/api/v1`
**Authentication:** JWT Bearer Token (required for all endpoints except `/health` and `/ping`)

---

## Table of Contents

1. [Authentication](#authentication)
2. [Zeiterfassung Endpoints](#zeiterfassung-endpoints)
3. [Anträge Endpoints](#anträge-endpoints)
4. [Kolonnen Endpoints](#kolonnen-endpoints)
5. [Aufträge Endpoints](#aufträge-endpoints)
6. [Auftrags-Leistungen Endpoints](#auftrags-leistungen-endpoints)
7. [DATEV Endpoints](#datev-endpoints)
8. [Data Breach Endpoints](#data-breach-endpoints)
9. [Rate Limits](#rate-limits)
10. [Error Responses](#error-responses)

---

## Authentication

All API endpoints require JWT authentication via Bearer token in the `Authorization` header:

```http
Authorization: Bearer <your-jwt-token>
```

**Tenant Isolation:** Multi-tenant system - users can only access data within their tenant.

---

## Zeiterfassung Endpoints

### POST `/zeiterfassung/clockin`

Clock in/out for authenticated user.

**Authentication:** Required
**Rate Limit:** 10 requests/minute per IP

**Request Body:**
```json
{
  "typ": "kommen",                    // Required: "kommen", "gehen", "pause_start", "pause_ende", "dienstgang"
  "auftrag_id": "uuid",               // Optional: Project UUID
  "kolonne_id": "uuid",               // Optional: Team UUID
  "notiz": "string",                  // Optional: Note (max 500 chars, XSS sanitized)
  "gps_lat": 52.5200,                 // Optional: Latitude (-90 to 90)
  "gps_lng": 13.4050,                 // Optional: Longitude (-180 to 180)
  "gps_consent": true,                // Required if GPS provided
  "gps_zweck": "Zeiterfassung"        // Required if GPS provided (max 200 chars)
}
```

**Response:** `201 Created`
```json
{
  "id": "uuid",
  "typ": "kommen",
  "timestamp": "2025-01-15T08:30:00Z",
  "timestamp_gerundet": "2025-01-15T08:30:00Z",
  "notiz": "string",
  "differenz_sekunden": 0.0,
  "auftrag_id": "uuid",
  "kolonne_id": "uuid"
}
```

**Security Features:**
- ✅ Server-controlled timestamp (client cannot manipulate)
- ✅ XSS sanitization in notiz field
- ✅ GPS consent validation (GDPR compliant)
- ✅ Automatic rounding calculation
- ✅ Audit logging

---

### GET `/zeiterfassung/history`

Get time entry history for authenticated user.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Query Parameters:**
- `von_datum` (date, optional): Start date (YYYY-MM-DD)
- `bis_datum` (date, optional): End date (YYYY-MM-DD)
- `typ` (string, optional): Filter by type
- `limit` (int, optional, default=100): Max results (1-1000)
- `offset` (int, optional, default=0): Pagination offset

**Response:** `200 OK`
```json
[
  {
    "id": "uuid",
    "user_id": "uuid",
    "typ": "kommen",
    "timestamp": "2025-01-15T08:30:00Z",
    "timestamp_gerundet": "2025-01-15T08:30:00Z",
    "notiz": "string",
    "auftrag_id": "uuid",
    "kolonne_id": "uuid",
    "is_manual": false,
    "created_at": "2025-01-15T08:30:00Z"
  }
]
```

**Validation:**
- `bis_datum` must be after `von_datum`
- `limit` must be between 1 and 1000
- `offset` must be non-negative

---

### PATCH `/zeiterfassung/entries/{entry_id}`

Update time entry (restricted to notiz only).

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Request Body:**
```json
{
  "notiz": "Updated note"
}
```

**Response:** `200 OK`
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "typ": "kommen",
  "timestamp": "2025-01-15T08:30:00Z",
  "timestamp_gerundet": "2025-01-15T08:30:00Z",
  "notiz": "Updated note",
  "auftrag_id": "uuid",
  "kolonne_id": "uuid",
  "is_manual": false,
  "created_at": "2025-01-15T08:30:00Z"
}
```

**Security Features:**
- ✅ Only notiz can be updated (NOT timestamp!)
- ✅ Entry must belong to authenticated user
- ✅ Check edit window (erlaubte_edit_tage setting)
- ✅ Audit logging with old/new values

---

### DELETE `/zeiterfassung/entries/{entry_id}`

Delete time entry (only recent entries or admin).

**Authentication:** Required
**Rate Limit:** 10 requests/minute

**Response:** `204 No Content`

**Security Features:**
- ✅ Only owner can delete
- ✅ Only entries <24h old (unless admin)
- ✅ Audit logging

---

## Anträge Endpoints

### POST `/antraege`

Create a new leave/absence request.

**Authentication:** Required
**Rate Limit:** 30 requests/minute

**Request Body:**
```json
{
  "typ": "urlaub",                    // Required: "urlaub", "krank", "gleitzeit", "sonderurlaub", "unbezahlt"
  "von_datum": "2025-01-20",          // Required: Start date
  "bis_datum": "2025-01-25",          // Required: End date
  "grund": "string"                   // Optional: Reason (max 1000 chars, XSS sanitized)
}
```

**Response:** `201 Created`
```json
{
  "id": "uuid",
  "typ": "urlaub",
  "von_datum": "2025-01-20",
  "bis_datum": "2025-01-25",
  "dauer_stunden": 40.0,
  "grund": "string",
  "status": "offen",
  "genehmigt_von": null,
  "genehmigt_am": null,
  "ablehnungsgrund": null,
  "created_at": "2025-01-15T10:00:00Z"
}
```

**Validation:**
- `bis_datum` must be after or equal to `von_datum`
- Cannot create requests >30 days in the past
- XSS sanitization in `grund` field

---

### GET `/antraege`

List all leave requests for current user.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Query Parameters:**
- `status_filter` (string, optional): Filter by status ("offen", "genehmigt", "abgelehnt", "zurückgezogen")

**Response:** `200 OK`
```json
[
  {
    "id": "uuid",
    "typ": "urlaub",
    "von_datum": "2025-01-20",
    "bis_datum": "2025-01-25",
    "dauer_stunden": 40.0,
    "grund": "string",
    "status": "offen",
    "genehmigt_von": null,
    "genehmigt_am": null,
    "ablehnungsgrund": null,
    "created_at": "2025-01-15T10:00:00Z"
  }
]
```

---

### GET `/antraege/{antrag_id}`

Get single leave request by ID.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK` (same schema as POST)

**Security:**
- User can only see their own requests (unless admin)

---

### PATCH `/antraege/{antrag_id}/approve`

Approve or reject a leave request (Admin or Kolonnenführer only).

**Authentication:** Required (Admin/Kolonnenführer role)
**Rate Limit:** 100 requests/minute

**Request Body:**
```json
{
  "status": "genehmigt",              // Required: "genehmigt" or "abgelehnt"
  "ablehnungsgrund": "string"         // Required if status = "abgelehnt"
}
```

**Response:** `200 OK` (same schema as POST)

**Security:**
- Role check: Admin or Kolonnenführer
- Rejection requires reason (`ablehnungsgrund`)
- Audit logging with old/new status

---

### PATCH `/antraege/{antrag_id}/withdraw`

Withdraw a leave request (owner only, only if status is OFFEN).

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK` (same schema as POST)

**Security:**
- Only owner can withdraw
- Only if status is OFFEN

---

## Kolonnen Endpoints

### GET `/kolonnen`

List all kolonnen (crews/teams).

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Query Parameters:**
- `is_active` (bool, optional, default=true): Filter by active status

**Response:** `200 OK`
```json
[
  {
    "id": "uuid",
    "name": "Kolonne A",
    "beschreibung": "string",
    "kolonnenführer_id": "uuid",
    "is_active": true,
    "created_at": "2025-01-01T00:00:00Z"
  }
]
```

---

### POST `/kolonnen`

Create a new kolonne (Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 30 requests/minute

**Request Body:**
```json
{
  "name": "Kolonne A",                // Required: Alphanumeric (max 100 chars)
  "beschreibung": "string",           // Optional: Description (max 500 chars)
  "kolonnenführer_id": "uuid"         // Optional: Leader UUID
}
```

**Response:** `201 Created` (same schema as GET)

**Validation:**
- Name must be alphanumeric (letters, numbers, spaces, hyphens, underscores)
- Whitespace is trimmed

---

### GET `/kolonnen/{kolonne_id}`

Get single kolonne by ID.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK` (same schema as POST)

---

### PATCH `/kolonnen/{kolonne_id}`

Update kolonne (Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 60 requests/minute

**Request Body:** (same as POST)

**Response:** `200 OK` (same schema as POST)

**Security:**
- Audit logging with old/new values

---

### DELETE `/kolonnen/{kolonne_id}`

Deactivate kolonne (soft delete, Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 10 requests/minute

**Response:** `204 No Content`

**Security:**
- Soft delete (sets `is_active = false`)
- Preserves historical data integrity

---

### GET `/kolonnen/{kolonne_id}/members`

List all members of a kolonne.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK`
```json
[
  {
    "id": "uuid",
    "name": "string",
    "email": "string",
    "rolle": "mitarbeiter"
  }
]
```

---

## Aufträge Endpoints

### GET `/auftraege`

List all aufträge (projects/jobs).

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Query Parameters:**
- `is_active` (bool, optional, default=true): Filter by active status
- `status_filter` (string, optional): Filter by status

**Response:** `200 OK`
```json
[
  {
    "id": "uuid",
    "name": "Projekt Alpha",
    "nummer": "PRJ-001",
    "beschreibung": "string",
    "kunde": "Customer Name",
    "adresse": "Project Address",
    "start_datum": "2025-01-01",
    "ende_datum": "2025-12-31",
    "status": "offen",
    "budget_stunden": 1000.0,
    "is_active": true,
    "created_at": "2025-01-01T00:00:00Z"
  }
]
```

---

### POST `/auftraege`

Create a new auftrag (Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 30 requests/minute

**Request Body:**
```json
{
  "name": "Projekt Alpha",            // Required: Name (max 200 chars, XSS sanitized)
  "nummer": "PRJ-001",                // Optional: Number (alphanumeric, max 50 chars)
  "beschreibung": "string",           // Optional: Description (max 1000 chars, XSS sanitized)
  "kunde": "Customer Name",           // Optional: Customer (max 200 chars, XSS sanitized)
  "adresse": "Project Address",       // Optional: Address (max 500 chars, XSS sanitized)
  "start_datum": "2025-01-01",        // Optional: Start date
  "ende_datum": "2025-12-31",         // Optional: End date
  "budget_stunden": 1000.0            // Optional: Budget in hours (>= 0)
}
```

**Response:** `201 Created` (same schema as GET)

**Validation:**
- Name, kunde, adresse: XSS sanitized
- Nummer: Alphanumeric only
- Budget hours: Must be >= 0

---

### GET `/auftraege/{auftrag_id}`

Get single auftrag by ID.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK` (same schema as POST)

---

### PATCH `/auftraege/{auftrag_id}`

Update auftrag (Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 60 requests/minute

**Request Body:** (same as POST)

**Response:** `200 OK` (same schema as POST)

**Security:**
- Audit logging with old/new values

---

### PATCH `/auftraege/{auftrag_id}/status`

Update auftrag status (Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 60 requests/minute

**Request Body:**
```json
{
  "new_status": "in_bearbeitung"      // "offen", "in_bearbeitung", "abgeschlossen", "abgebrochen"
}
```

**Response:** `200 OK` (same schema as POST)

---

### DELETE `/auftraege/{auftrag_id}`

Deactivate auftrag (soft delete, Admin only).

**Authentication:** Required (Admin role)
**Rate Limit:** 10 requests/minute

**Response:** `204 No Content`

**Security:**
- Soft delete (sets `is_active = false`)
- Preserves historical data integrity

---

### GET `/auftraege/{auftrag_id}/stats`

Get statistics for an auftrag.

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK`
```json
{
  "total_hours": 250.5,
  "total_employees": 12,
  "budget_hours": 1000.0,
  "budget_used_percent": 25.05,
  "last_activity": "2025-01-15T16:30:00Z"
}
```

---

## Auftrags-Leistungen Endpoints

Leistungsverzeichnis-Zeilen je Auftrag (MS 6). Zeilen entstehen über den
GAEB-Import oder manuell; sie sind immer an einen Auftrag und Tenant gebunden.

### GET `/auftraege/{auftrag_id}/leistungen`

List all Leistungs-Zeilen of an auftrag (sorted by Pos-Nr).

**Authentication:** Required
**Rate Limit:** 60 requests/minute

**Response:** `200 OK`
```json
[
  {
    "id": "uuid",
    "auftrag_id": "uuid",
    "pos_nummer": "01.002",
    "kurztext": "Erdarbeiten",
    "langtext": "Aushub ...",
    "menge": 120.5,
    "einheit": "m³",
    "einzelpreis": 45.0,
    "gesamtpreis_netto": 5422.5,
    "quelle": "gaeb_d86",
    "gaeb_phase": "DA86",
    "import_lauf_id": "uuid"
  }
]
```

**Errors:** `404` if the auftrag does not exist in the tenant.

---

### POST `/auftraege/{auftrag_id}/leistungen/import`

Import a GAEB file (D81/D83/D86 — XML `.X81/.X83/.X86` or ASCII
`.D81/.D83/.D86`) into the auftrag's Leistungsverzeichnis.

**Authentication:** Required (tenant admin)
**Rate Limit:** 100 requests/minute (admin tier)

**Request:** `multipart/form-data`
- `datei` (file, required): GAEB file (`.X81/.X83/.X86/.D81/.D83/.D86`)

**Behavior:**
- **Replace semantics:** existing rows of the auftrag are replaced atomically
  (including an audit entry). A failed import leaves the old rows untouched.
- Duplicate positions numbers within the file collapse to the first row
  (reported as warning).
- `.D8x` ASCII files are converted to XML first (parser `gaeb_import_gaeb90`).

**Response:** `200 OK`
```json
{
  "quelle": "gaeb_d86",
  "gaeb_phase": "DA86",
  "import_lauf_id": "uuid",
  "importierte_positionen": 42,
  "warnings": ["Doppelte Positionsnummer 01.002 - erste Zeile behalten"]
}
```

**Errors:**
- `422` — file is not a readable GAEB format (parse error detail in `detail`)
- `403` — caller is not a tenant admin
- `404` — auftrag not found in tenant

---

### DELETE `/auftraege/{auftrag_id}/leistungen`

Delete all Leistungs-Zeilen of an auftrag.

**Authentication:** Required (tenant admin)
**Rate Limit:** 100 requests/minute (admin tier)

**Response:** `204 No Content`

---

## DATEV Endpoints

Lohn-Importdatenservice integration (MS 6). Uses the DATEV
`hr:files` REST API (OAS3) with OAuth 2.0 client credentials
(scope `datev:hr:payrolldataupload`). Uploads are chunked at
3 MiB (DATEV limit). All endpoints are tenant-admin only; the
client secret is stored encrypted (tenant key) and is never part
of any response.

### GET `/datev/status`

Current DATEV configuration state of the tenant.

**Authentication:** Required (tenant admin)
**Rate Limit:** 100 requests/minute (admin tier)

**Response:** `200 OK`
```json
{
  "konfiguriert": true,
  "umgebung": "sandbox",
  "client_id": "string",
  "customer_id": "string",
  "token_url": "https://sandbox-...datev.de/...",
  "upload_url": "https://sandbox-...datev.de/..."
}
```
`konfiguriert: false` returns `null` values until `PUT /datev/einstellungen` was called.

---

### PUT `/datev/einstellungen`

Store DATEV credentials for the tenant (audit-logged).

**Authentication:** Required (tenant admin)
**Rate Limit:** 100 requests/minute (admin tier)

**Request Body:**
```json
{
  "client_id": "string (4-255 chars)",
  "client_secret": "string (8-512 chars)",
  "customer_id": "string (1-64 chars)",
  "umgebung": "sandbox",                  // "sandbox" | "produktion"
  "token_url": "https://...",             // optional override
  "upload_url": "https://..."             // optional override
}
```

**Security Features:**
- ✅ Secret encrypted at rest (tenant encryption key, like mail passwords)
- ✅ URL overrides are pinned to `*.datev.de` (fail-closed before commit) — prevents SSRF via settings
- ✅ Audit logging (`datev_einstellungen_gespeichert`, secret never logged)

**Errors:** `422` if a URL override is not a `*.datev.de` host.

---

### POST `/datev/upload`

Upload a payroll data package to DATEV.

**Authentication:** Required (tenant admin)
**Rate Limit:** 100 requests/minute (admin tier)

**Request:** `multipart/form-data`
- `datei` (file, required): payroll data file (e.g. `EXTF` CSV)

**Behavior:**
- Local format validation (`pruefe_format`) runs **before** any network
  call; a failed check means the file is **not** uploaded (fail-closed).
- Valid packages are chunked at ≤ 3 MiB and uploaded via DATEV `hr:files`;
  the response is DATEV's job status.

**Response:** `200 OK` — DATEV job status object (echoed from the DATEV API).

**Errors:**
- `422` — format validation failed; `detail` contains `meldung` + `findings`
- `502` — DATEV API unreachable or rejected (DatevKonfigFehler detail)
- `409`/`403` — tenant not configured / not admin

---

## Data Breach Endpoints

Register of personal data breaches (Art. 33/34 GDPR). Every route works only on
breaches of the caller's tenant; a breach of another tenant answers `404`.

| Method | Path | Role | Success | What it guarantees |
|---|---|---|---|---|
| `POST` | `/data-breach/report` | Admin | `201` `DataBreachResponse` | stored with status `DETECTED`; `deadline_72h` = report time + 72 h; `estimated_affected_users` is stored as the number of affected people |
| `GET` | `/data-breach/list` | Admin, auditor | `200` `BreachListResponse` | `total`, `open_breaches`, `overdue_breaches` count **all** rows of the tenant, not the page; query `page`, `page_size`, optional `status`; the answer carries `page` and `page_size` |
| `GET` | `/data-breach/{id}` | Admin, auditor | `200` `DataBreachResponse` | unknown or foreign tenant → `404` |
| `POST` | `/data-breach/{id}/classify` | Admin | `200` `RiskClassificationResponse` | heuristic below; an optional body with `justification` is stored as the reason |
| `POST` | `/data-breach/{id}/notify-authority` | Admin | `200` `NotificationRecordResponse` | documentation step: sets `authority_notified_at`, status `NOTIFICATION_DONE`, timeline event `AUTHORITY_NOTIFIED` |
| `POST` | `/data-breach/{id}/notify-users` | Admin | `200` `List[NotificationRecordResponse]` | one real delivery attempt per person, an honest status per entry |
| `POST` | `/data-breach/{id}/remediation` | Admin | `200` `RemediationLogResponse` | honours `closes_breach` (same closing as `/close`) |
| `POST` | `/data-breach/{id}/close` | Admin | `200` `DataBreachResponse` | body `ClosureRequest` (`closure_reason` 3–1000 characters, `lessons_learned` ≤ 4000, optional); status `CLOSED`; reason and lessons are in the timeline event `BREACH_CLOSED` and in the audit log |
| `GET` | `/data-breach/{id}/timeline` | Admin, auditor | `200` `BreachTimelineResponse` | readable from the report on, chronological |

**Classification:** a category that names sensitive data (`financial`, `health`)
→ `CRITICAL`; otherwise by the number of affected people
(`approximate_data_subjects_count`): > 1000 `HIGH`, > 100 `MEDIUM`, else `LOW`.

**Errors (all routes):**

| Situation | Answer |
|---|---|
| unknown or foreign breach | `404` `Datenpanne nicht gefunden` |
| not allowed in this state | `409`, message with the code in brackets: `(AUTHORITY_NOTIFICATION_MISSING)`, `(RISK_NOT_CLASSIFIED)`, `(RISK_TOO_LOW)`, `(ALREADY_CLOSED)` |
| no delivery route configured | `409` `(DELIVERY_NOT_CONFIGURED)` — no entry with `SUCCESS` is created |
| invalid model input | `422`; the existing `400` for empty `user_ids` remains |
| unexpected error | `400` without details — never `500` with an inside view |

**Notifying affected people (Art. 34):** delivery is e-mail through the
existing e-mail service. Demo mode delivers nothing and records `SIMULATED`
(no `409`). Exactly one notification per person (`user_ids` are deduplicated),
each with its own id in the answer **and** in the register. Status per entry:
`SUCCESS` delivered, `FAILED` with `error` not delivered. Audit and timeline
record how many were delivered and how many failed.

**Overdue:** `is_overdue` is true when the 72-hour deadline has passed **and**
neither the authority was notified nor the breach closed **and** it is not known
that no notification is needed (`LOW`). `notification_required` is `None` before
the classification.

---

## Rate Limits

| Endpoint Type        | Rate Limit                  |
|----------------------|-----------------------------|
| Clock In/Out         | 10 requests/minute per IP   |
| History/Read         | 60 requests/minute          |
| Create               | 30 requests/minute          |
| Update               | 60 requests/minute          |
| Delete               | 10 requests/minute          |
| Admin Operations     | 100 requests/minute         |

**Rate Limit Headers:**
```http
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 59
X-RateLimit-Reset: 1642262400
```

**Rate Limit Exceeded:**
```json
{
  "detail": "Rate limit exceeded"
}
```
Response Code: `429 Too Many Requests`

---

## Error Responses

### 400 Bad Request
```json
{
  "detail": "Validation error",
  "errors": [
    {
      "loc": ["body", "gps_lat"],
      "msg": "GPS consent required for location tracking",
      "type": "value_error"
    }
  ]
}
```

### 401 Unauthorized
```json
{
  "detail": "Not authenticated"
}
```

### 403 Forbidden
```json
{
  "detail": "Insufficient permissions"
}
```

### 404 Not Found
```json
{
  "detail": "Resource not found"
}
```

### 422 Unprocessable Entity
```json
{
  "detail": [
    {
      "loc": ["body", "von_datum"],
      "msg": "Cannot create request more than 30 days in the past",
      "type": "value_error"
    }
  ]
}
```

### 500 Internal Server Error
```json
{
  "detail": "Internal Server Error"
}
```

---

## Security Features

All endpoints implement the following security features:

✅ **JWT Authentication** - Required for all endpoints
✅ **Tenant Isolation** - every query is filtered by the tenant of the resolved identity (application layer); see "Tenant isolation" below
✅ **Rate Limits** - Per-IP and per-endpoint limits
✅ **Pydantic Input Validation** - Type checking and validation
✅ **XSS Protection** - Automatic sanitization of user inputs
✅ **Server-Controlled Timestamps** - Client cannot manipulate time
✅ **GDPR Compliance** - GPS consent validation
✅ **Audit Logging** - All state-changing operations logged
✅ **RBAC** - Role-based access control (Admin, Kolonnenführer, Mitarbeiter)

### Tenant isolation — what enforces it today (measured 2026-12-21, #282)

- **Application layer:** every repository query filters by the `tenant_id` of
  the resolved identity — the `mitarbeiter` row decides, a wrong tenant claim in
  the JWT does not (`app/core/identity.py`). With the current application role
  this is the only isolation in effect.
- **Database (Row Level Security):** 17 of 94 tenant tables carry a policy
  (40, all permissive; none restrictive, no table has `FORCE ROW LEVEL
  SECURITY`). They isolate a role without `BYPASSRLS` only when the transaction
  sets `request.jwt.claims`, `app.current_tenant_id` and `app.current_user_id`
  together. `app.current_tenant_id` alone has no effect.
- **Prepared, not switched:** `get_db` binds all three per transaction behind
  `DB_RLS_TENANT_BINDING` (default off). The path is covered by integration
  tests under the role `timestamps_test_rls`
  (`tests/integration/test_rls_isolation.py`, `tests/integration/test_tenant_binding.py`).
- **Open before a switch-over:** login and API-key resolution before the token,
  health checks and background jobs (no tenant), 77 tables without RLS,
  youth-protection policies bound to the role `authenticated`, archive policies
  that need the optional column `mitarbeiter.auth_user_id`. The decisions are
  listed in `docs/adr/ADR-001-isolation-architecture.md`.

---

## Interactive Documentation

**Swagger UI:** `/api/v1/docs` (Development only)
**ReDoc:** `/api/v1/redoc` (Development only)
**OpenAPI Schema:** `/api/v1/openapi.json`

---

**Last Updated:** 2026-12-21
**API Version:** 1.0
