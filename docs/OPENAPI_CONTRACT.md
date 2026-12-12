# OpenAPI-Vertrag — Enterprise-API

> **Zugehörig zu:** `docs/ENTERPRISE_BLUEPRINT.md`, Baustein D
> **Ist-Basis:** `main @ 9fc9a15` · **Stand:** 2026-12-09
> **Pfade sind relativ zum Repository-Root.**
> **Status:** Zielvertrag. Die mit „IST" markierten Endpunkte existieren.

---

## 0. Der eine Fehler, der alles andere bestimmt

Es gibt **zwei Wege zum selben Lohnformat**, und nur einer ist abgesichert:

| Weg | Absicherung | Status |
|---|---|---|
| `/lohn-export/*` → DATEV LODAS/LUG/INI | `require_admin` | abgesichert |
| `/analytics/export/datev` → DATEV-Lohnarten | nur `get_current_user` | **offen** |

Das ist die Ursache von P0-1 (`docs/GAP_AUDIT.md`). Die Konsequenz für den
Vertrag:

> **Jede fachliche Fähigkeit hat genau einen Endpunkt. Es gibt keine
> parallelen Wege.**

Wenn ein Datum in zwei Formaten gebraucht wird, ist das **ein** Endpunkt mit
einem Format-Parameter — nicht zwei Endpunkte mit eigener
Autorisierungslogik.

---

## 1. Versionierung

### 1.1 Das Modell

| Aspekt | Festlegung |
|---|---|
| **URL-Präfix** | `/api/v1` (IST: `app/core/config.py:22`) |
| **Header** | `X-API-Version: 2026-12-09` — jeder Response enthält die Version |
| **Format** | Datum, nicht Semver. Eine Version ist ein Vertrag mit einem Datum. |
| **Request-Header** | Optional. Fehlt er, gilt die Standardversion der Instanz. |
| **Mismatch** | `406` mit Angabe der unterstützten Versionen |
| **Deprecation** | `Deprecation`- und `Sunset`-Header, mindestens 12 Monate Vorlauf |
| **Breaking Change** | Nur über eine neue Version. Ein Feld darf nicht entfernt, nur ergänzt werden. |

**Warum Datum statt Semver:** Bei Semver muss der Aufrufer raten, was ein
Minor-Sprung bedeutet. Bei einem Datum weiß er, ab wann ein Vertrag gilt.
Personio pflegt v1 und v2 parallel (`docs/COMPETITOR_BENCHMARK.md` §2.6) —
das ist teuer. TimeStamps baut von Anfang an **eine** versionierte API.

### 1.2 Die OpenAPI-Spezifikation als Vertrag

| Aspekt | Festlegung |
|---|---|
| **Version** | OpenAPI 3.1 |
| **Quelle** | Automatisch aus dem Code generiert |
| **Ablage** | Als Datei im Repository, versioniert mit dem Code |
| **Prüfung** | CI-Gate: Die Implementierung muss die Spezifikation erfüllen |
| **ReDoc** | Verfügbar, auch in Produktion |
| **Swagger UI** | Verfügbar, auch in Produktion |
| **`llms.txt`** | Index mit Verweis auf die Spezifikation und die Doku-Seiten als Markdown |

**Heute:** Die Doku ist in Produktion abgeschaltet
(`app/main.py:46-54`, nur bei `ENVIRONMENT != production`). Ein
Integrationspartner hat damit keinen Vertrag, den er lesen kann. Das wird
geöffnet.

**Die Richtung der Prüfung:** Die Spezifikation ist der Vertrag, nicht die
Implementierung. Wenn ein Endpunkt sich ändert, ohne dass die Spezifikation
nachgezogen wird, schlägt die CI fehl — nicht umgekehrt.

### 1.3 Der Versions-Footer

Für **alle Rollen** sichtbar, auf jeder Seite:

```
TimeStamps 1.4.2 · API 2026-12-09 · Build a3f9c2e
```

**Heute:** Nicht vorhanden. Ein toter `Footer.tsx` wird nirgends importiert,
`vite.config.ts` hat kein `define`, `package.json:3` hat `version: "1.0.0"`,
das nicht ins Bundle injiziert wird (`docs/GAP_AUDIT.md` P2-8).

**Warum das Betriebsinfrastruktur ist, nicht Kosmetik:** Ohne
Versionsreferenz in einem Support-Ticket kann niemand sagen, welcher Stand
betroffen ist. Bei einem Rollout über mehrere Instanzen ist das die
Grundvoraussetzung für Fehleranalyse.

---

## 2. Authentifizierung und Autorisierung

### 2.1 Drei Wege, drei Zwecke

| Weg | Für | Wie |
|---|---|---|
| **JWT** | Menschen (UI) | `Authorization: Bearer <token>`, 24 h, Refresh-Rotation |
| **API-Key** | Maschinen (ERP, Lohnsystem) | `Authorization: Bearer zr_live_…`, mit Scopes |
| **Kiosk-Token** | Terminals | eigener Weg (IST: `app/models/kiosk_zugang.py`) |

**Heute:** Der ERP-Sync läuft über ein **menschliches Admin-JWT**
(`app/routers/integrations.py:9-11` sagt explizit „kein eigenes
API-Key-System"). Das ist für Maschine-zu-Maschine-Kommunikation das falsche
Modell — ein Mensch-Login für eine Integration zu benutzen heißt, dass die
Integration ausfällt, wenn der Mensch das Passwort ändert.

### 2.2 API-Keys

```
Authorization: Bearer zr_live_<BEISPIEL-PLATZHALTER-KEIN-ECHTER-KEY>
```

> **Hinweis:** Alle in diesem Dokument gezeigten Schlüssel, Secrets und
> Hashes sind **Platzhalter zur Illustration** und keine gültigen Werte.

| Aspekt | Festlegung |
|---|---|
| **Speicherung** | Nur der Hash. Der Klartext wird **genau einmal** zurückgegeben. |
| **Prefix** | `zr_live_` (Produktion), `zr_test_` (Test) — zur Erkennung in Logs |
| **Scopes** | Pflicht. Ein Key ohne Scopes darf nichts. |
| **Laufzeit** | Optional befristbar |
| **Widerruf** | Sofort wirksam, Key bleibt als Datensatz erhalten |
| **Mandantenbindung** | Immer. Es gibt keine mandantenübergreifenden Keys. |
| **Rate-Limit** | Eigenes Kontingent pro Key, getrennt vom IP-Limit |

### 2.3 Scopes

| Scope | Erlaubt |
|---|---|
| `orders:read` | Aufträge lesen |
| `orders:write` | Aufträge anlegen und ändern |
| `employees:read` | Mitarbeiter lesen |
| `employees:sync` | Mitarbeiter anlegen und ändern (ERP-Sync) |
| `articles:read` | Artikel lesen |
| `articles:write` | Artikel anlegen und ändern |
| `departments:read` | Abteilungen lesen |
| `departments:write` | Abteilungen anlegen und ändern |
| `payroll:read_approved` | **Nur freigegebene** Lohn-Perioden lesen und exportieren |
| `webhooks:manage` | Webhooks anlegen, ändern, löschen, testen |
| `bulk:write` | Bulk-Import ausführen |

**Die wichtigste Zeile:** `payroll:read_approved` liefert **nur** Daten von
Perioden, die die Freigabekette vollständig durchlaufen haben. Ein Entwurf ist
nicht abholbar. Das ist die technische Durchsetzung der Festschreibung — und
der Grund, warum P0-4 (`ist_festgeschrieben` ohne Aufrufer) **vor** der
Pull-API behoben werden muss.

**Referenz:** Personio nutzt dasselbe Muster — `personio:persons:read` vs.
`personio:persons:write`, `personio:webhooks:read` vs.
`personio:webhooks:write` (`docs/COMPETITOR_BENCHMARK.md` §2.6).

### 2.4 Fehlersemantik

| Status | Bedeutung | Was der Aufrufer tun soll |
|---|---|---|
| `400` | Anfrage ist syntaktisch falsch | Korrigieren, nicht wiederholen |
| `401` | Nicht authentifiziert | Token erneuern |
| `403` | Keine Berechtigung | Eskalieren, nicht wiederholen |
| `404` | Ressource existiert nicht (oder nicht sichtbar) | Prüfen, nicht wiederholen |
| `406` | API-Version nicht unterstützt | Version anpassen |
| `409` | Konflikt mit dem aktuellen Zustand (ETag, Idempotenz) | Zustand neu laden, entscheiden |
| `422` | Anfrage verständlich, aber inhaltlich falsch | Korrigieren, nicht wiederholen |
| `429` | Rate-Limit | `Retry-After` beachten, wiederholen |
| `500`/`502`/`503` | Serverfehler | Mit Backoff wiederholen |

**Die Unterscheidung, die zählt:** `403` (keine Berechtigung), `409`
(Konflikt) und `422` (inhaltlich falsch) müssen unterscheidbar sein. Ein
ERP-System muss entscheiden können, ob es wiederholen, korrigieren oder
eskalieren soll. Ein gemeinsames „Fehler" reicht nicht.

**Referenz:** Personio antwortet beim Löschen eines Projekts mit Attendances
mit `422` statt kaskadierend zu löschen
(`docs/COMPETITOR_BENCHMARK.md` §2.6). Übernehmen — kaskadierendes Löschen ist
still und unumkehrbar.

### 2.5 Fehlerkörper

```json
{
  "fehler": {
    "code": "validation_error",
    "message": "Personalnummer ist bereits vergeben",
    "details": [
      {
        "feld": "personalnummer",
        "code": "duplicate",
        "message": "Personalnummer 4711 existiert bereits",
        "hinweis": "Nutzen Sie external_id für Updates"
      }
    ],
    "trace_id": "8f2c1a9e-4b7d-4e3a-9c5f-2d8b1a6e4c7f",
    "api_version": "2026-12-09"
  }
}
```

**Die Regeln:**
- `code` ist stabil und maschinenlesbar. Er ändert sich nicht zwischen
  Versionen.
- `message` ist menschlich lesbar, auf Deutsch.
- `details` ist ein Array — ein Fehler kann mehrere Felder betreffen.
- `hinweis` sagt, was der Aufrufer tun kann. Optional, aber wertvoll.
- `trace_id` ist in jedem Fehler enthalten und im Server-Log auffindbar.

**Heute:** `getErrorMessage` im Frontend parst drei verschiedene
FastAPI-Formen (`string`, `{message, regel}`, Pydantic-Liste) — ein Hinweis
darauf, dass die Fehlerformate nicht einheitlich sind
(`zeitralle/frontend/src/services/api.ts:166-236`). Das Frontend ist robust
dagegen, aber ein ERP-System kann das nicht sein. **Ein einheitliches
Fehlerformat ist Voraussetzung für die Enterprise-API.**

---

## 3. ERP-Sync (Primär-Use-Case #1)

### 3.1 Die Architektur-Regel

Beide Richtungen laufen über **identische interne Services** — dieselben, die
auch die UI benutzt.

```
ERP ──► REST ──► API-Layer ──► AuftragsService / MitarbeiterService ◄── UI
```

**Warum das die Architektur bestimmt:** Wenn der ERP-Sync einen eigenen
Code-Pfad hat, entstehen zwei Wahrheiten über dieselben Regeln. Jede
Geschäftsregel muss dann zweimal implementiert und zweimal getestet werden.

**Heute:** Es gibt **keinen** `MitarbeiterService`, kein `MitarbeiterRepo` und
**keine** Mitarbeiter-CRUD-API. Mitarbeiter werden nur per Skript angelegt
(`scripts/seed_admin.py:72`, `scripts/e2e_user.py:63`) und in Routern direkt
per ORM angefasst (`docs/GAP_AUDIT.md` P1-2). Der Sync ist also nicht
erweiterbar, sondern **neu zu bauen**.

### 3.2 Aufträge

**IST:** `POST /integrations/orders/sync`
(`app/routers/integrations.py:35-90`) mit idempotentem Upsert über
`(extern_quelle, extern_id)` (`app/services/auftrag_inbound.py:96`) und
Unique-Index (`app/models/auftrag.py:101-113`). Das Muster ist gut.

**Ziel:**

| Methode | Pfad | Scope | Zweck |
|---|---|---|---|
| `GET` | `/api/v1/orders` | `orders:read` | Liste, cursor-paginiert |
| `GET` | `/api/v1/orders/{id}` | `orders:read` | Detail, mit ETag |
| `POST` | `/api/v1/orders` | `orders:write` | Anlegen |
| `PUT` | `/api/v1/orders/{id}` | `orders:write` | Vollständig ersetzen, mit If-Match |
| `PATCH` | `/api/v1/orders/{id}` | `orders:write` | Teilweise ändern, mit If-Match |
| `DELETE` | `/api/v1/orders/{id}` | `orders:write` | Stornieren (kein Löschen) |

### 3.3 Mitarbeiter

**Neu:**

| Methode | Pfad | Scope | Zweck |
|---|---|---|---|
| `GET` | `/api/v1/employees` | `employees:read` | Liste, cursor-paginiert |
| `GET` | `/api/v1/employees/{id}` | `employees:read` | Detail, mit ETag |
| `POST` | `/api/v1/employees` | `employees:sync` | Anlegen |
| `PUT` | `/api/v1/employees/{id}` | `employees:sync` | Ersetzen, mit If-Match |
| `PATCH` | `/api/v1/employees/{id}` | `employees:sync` | Teilweise ändern, mit If-Match |
| `POST` | `/api/v1/employees/{id}/deactivate` | `employees:sync` | Deaktivieren (kein Löschen) |

**Was der ERP-Sync schreiben darf und was nicht:**

| Feld | Schreibbar? | Warum |
|---|---|---|
| `external_id`, `external_system` | ja | Identifikation |
| Name, Kontaktdaten | ja | Stammdaten |
| `personalnummer` | ja | Stammdaten |
| `abteilung_id`, `kolonne_id`, `standort_id` | ja | Stammdaten |
| `stundenlohn_eur` | ja, mit Scope `employees:sync` | Lohnrelevant, aber Stammdatum |
| `sv_nummer`, `steuer_id` | ja | Lohnrelevant |
| **`rolle`** | **nein** | Berechtigung ist keine Stammdateneigenschaft |
| **`konto_typ`** | **nein** | Lizenz ist keine Stammdateneigenschaft |
| **`lizenz_id`** | **nein** | Lizenzverwaltung ist intern |
| **`erfasst_eigene_zeit`** | **nein** | Stempel-Berechtigung ist intern |
| **`gesperrt_am`** | **nein** | Kontosperre ist eine Sicherheitsaktion |

**Die Regel:** Der ERP-Sync darf Stammdaten schreiben, aber keine
Berechtigungen, Lizenzen oder Sicherheitszustände. Sonst wird ein
ERP-System zur Hintertür für Rechteeskalation.

### 3.4 Die Vertragsbestandteile

#### `external_id` + `external_system`

An **jedem** synchronisierbaren Stammdatum: Auftrag, Mitarbeiter, Artikel,
Abteilung, Kolonne, Leistung, Standort.

```
Unique-Index: (tenant_id, external_system, external_id)
              partial, nur wo external_id IS NOT NULL
```

**Heute:** Nur am Auftrag, und dort heißen die Felder `extern_quelle` /
`extern_id` (`app/models/auftrag.py:101-113`). Die Namensangleichung an
`external_system` / `external_id` ist eine **additive Migration**, kein
`ALTER … RENAME`.

#### Idempotency-Key

```
POST /api/v1/employees
Idempotency-Key: 7f3a9c2e-1b4d-4e8a-9c6f-3d2b1a5e8c4f
```

| Fall | Verhalten |
|---|---|
| Gleicher Key, gleicher Body | Gespeicherte Antwort wird wiederholt |
| Gleicher Key, anderer Body | `422` mit Code `idempotency_key_conflict` |
| Abgelaufener Key (> 24 h) | Wie ein neuer Key behandelt |
| Kein Key | Nicht idempotent — der Aufrufer entscheidet |

**Warum das nötig ist:** Ein Retry nach Netzabbruch darf kein Duplikat
erzeugen. Ohne Idempotency-Key muss der Aufrufer vor jedem Retry prüfen, ob
die erste Anfrage ankam — und das ist bei einem Netzabbruch genau nicht
möglich.

#### ETag / If-Match

```
GET /api/v1/employees/8f2c…
→ 200, ETag: "a3f9c2e"

PUT /api/v1/employees/8f2c…
If-Match: "a3f9c2e"
→ 200, ETag: "b7d1e4f"

PUT /api/v1/employees/8f2c…
If-Match: "a3f9c2e"     ← veraltet
→ 409 Conflict
{
  "fehler": {
    "code": "conflict",
    "message": "Der Datensatz wurde zwischenzeitlich geändert",
    "details": [{ "code": "etag_mismatch", "aktuell": "b7d1e4f" }]
  }
}
```

**Warum das nötig ist:** Zwei Systeme ändern dasselbe Objekt. Ohne ETag
gewinnt der Letzte — und der Verlust ist still. Mit ETag wird der Konflikt
sichtbar und der Aufrufer kann entscheiden.

**Heute:** Kein ETag, kein If-Match. Die Suche danach ist leer
(`docs/GAP_AUDIT.md` P1-7).

#### Cursor-Pagination

```
GET /api/v1/employees?limit=100&cursor=eyJpZCI6IjhmMmMifQ==
→ 200
{
  "items": [ … ],
  "next_cursor": "eyJpZCI6IjhmMmQifQ==",
  "has_more": true
}
```

**Warum Cursor statt Offset:** Offset wird bei großen Mengen langsam (die
Datenbank muss alle übersprungenen Zeilen zählen) und springt bei
Änderungen (wird eine Zeile gelöscht, verschiebt sich alles). Cursor ist
stabil und schnell.

**Referenz:** Personio nutzt Cursor-Pagination mit `limit` und `cursor`
(`docs/COMPETITOR_BENCHMARK.md` §2.6).

---

## 4. Lohn-Pull-API

### 4.1 Endpunkte

| Methode | Pfad | Scope | Zweck |
|---|---|---|---|
| `GET` | `/api/v1/payroll/periods` | `payroll:read_approved` | Freigegebene Perioden auflisten |
| `GET` | `/api/v1/payroll/periods/{id}` | `payroll:read_approved` | Status und Metadaten |
| `GET` | `/api/v1/payroll/periods/{id}/export?format=…` | `payroll:read_approved` | Daten im Format |
| `GET` | `/api/v1/payroll/periods/{id}/summary` | `payroll:read_approved` | Summen ohne Einzeldaten |
| `GET` | `/api/v1/payroll/periods/{id}/deltas` | `payroll:read_approved` | Deltas, die in dieser Periode landen (§4.6) |
| `GET` | `/api/v1/payroll/lohnarten` | `payroll:read_approved` | Lohnarten-Mapping des Mandanten (§4.5) |
| `PUT` | `/api/v1/payroll/lohnarten/{zielsystem}` | `payroll:manage_mapping` | Mapping setzen (§4.5) |

### 4.2 Formate

```
GET /api/v1/payroll/periods/2026-11/export?format=csv
```

| Format | Content-Type | Anmerkung |
|---|---|---|
| `csv` | `text/csv; charset=utf-8` | Semikolon, UTF-8-BOM, Dezimalkomma (wie heute) |
| `xml` | `application/xml` | |
| `json` | `application/json` | |
| `datev` | `text/csv; charset=utf-8` oder `windows-1252` | mit `encoding`-Parameter |

**Die Architektur:** Jedes Format ist ein **Adapter** hinter derselben
internen Datenstruktur. Die Geschäftslogik ist formatunabhängig. Ein neues
Format ist ein neuer Adapter, kein neuer Code-Pfad.

**Heute:** `datev_lohnarten_csv` und die Lohn-Export-Läufe
(`app/services/datev_export.py`, `app/routers/lohn_export.py`) sind
formatgebunden. Die Adapter-Schicht ist zu bauen.

### 4.3 Was `payroll:read_approved` zurückgibt

```
GET /api/v1/payroll/periods/2026-11
→ 200
{
  "periode": "2026-11",
  "status": "freigegeben",
  "freigegeben_am": "2026-12-03T14:22:10+01:00",
  "freigegeben_von": { "id": "…", "name": "M. Weber" },
  "mitarbeiter_anzahl": 42,
  "stunden_gesamt": 6412.5,
  "export_formate": ["csv", "xml", "json", "datev"],
  "pruefsumme": "sha256:3f9a…"
}
```

**Der Status `entwurf` ist nicht abrufbar** — `404`, nicht `403`. Warum: Ein
Aufrufer soll nicht erfahren, dass ein Entwurf existiert. Das ist
Informationsminimierung, kein Geheimnis.

### 4.4 Webhooks

#### Registrierung

```
POST /api/v1/webhooks
{
  "url": "https://lohn.example.com/hooks/zeitralle",
  "events": ["payroll.period.approved", "payroll.period.reopened"],
  "beschreibung": "Lohnsystem"
}
→ 201
{
  "id": "…",
  "signing_secret": "whsec_<BEISPIEL-PLATZHALTER-KEIN-ECHTES-SECRET>",
  "hinweis": "Dieses Secret wird nur einmal angezeigt. Speichern Sie es sicher."
}
```

#### Signatur

```
X-TimeStamps-Signature: t=1791446130,v1=5d41402abc4b2a76b9719d911017c592…
X-TimeStamps-Event: payroll.period.approved
X-TimeStamps-Delivery: 8f2c1a9e-…
```

**Berechnung:**

```python
payload = f"{timestamp}.{raw_body}"
signature = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
```

**Die Regeln:**

| Aspekt | Festlegung |
|---|---|
| **Zeitstempel** | Teil der Signatur —Replay-Angriffe fallen auf |
| **Zeitfenster** | 5 Minuten Toleranz |
| **Secret-Rotation** | Neues Secret aktiv, altes **7 Tage** weiter gültig, neues wird **genau einmal** zurückgegeben |
| **Versuche** | Mindestens 3 mit exponentiellem Backoff |
| **Nach Fehlschlag** | Status `exhausted`, kein endloses Wiederholen |
| **Redelivery** | Bis 30 Tage rückwirkend |
| **Ping** | `POST /api/v1/webhooks/{id}/ping` — Test-Event |
| **Aufbewahrung** | Zustellungen 30 Tage |

**Referenz:** Das Muster stammt aus der Personio-Dokumentation — Secret-
Rotation mit 7-Tage-Grace-Window, Redelivery, Ping-Event, Delivery-Activity,
Test-Event mit eigenem Payload (`docs/COMPETITOR_BENCHMARK.md` §2.6).

**Warum Grace-Window wichtig ist:** Ohne Grace-Window bricht eine Rotation
alle laufenden Integrationen. Ohne Rotation gibt es kein Verfahren bei einem
kompromittierten Secret. Beides zusammen ist die Minimalanforderung.

#### Die Event-Kette

```
1. Monat erreicht Stufe „lohn" (Freigabe durch Lohn-Überträger)
2. Festschreibung wird wirksam (Schreibsperre)
3. Event: payroll.period.approved
4. Webhook wird zugestellt, HMAC-signiert
5. Lohnsystem ruft GET /payroll/periods/{id}/export?format=…
6. Lohnsystem quittiert mit eigenem Idempotency-Key
```

**Die Reihenfolge ist nicht beliebig:** Erst die Festschreibung, dann das
Event. Ein Event ohne wirksame Festschreibung würde ein Lohnsystem dazu
bringen, Daten abzuholen, die sich noch ändern können — genau der Fehler, den
P0-4 heute erzeugt.

---

### 4.5 Lohnarten-Mapping

> **Stage-2-Nachtrag (2026-12-09):** Dieser Abschnitt fehlte in Stage 1. Ohne
> ihn ist die Lohn-Pull-API eine Dateiauslieferung, kein Lohn-Interface —
> Lexware, Addison, Agenda, Sage und SAP haben unterschiedliche
> Lohnartennummernkreise, also braucht jeder Kunde ohne Mapping einen
> Sonder-Connector. Siehe `docs/BLUEPRINT_EGM_VETO.md` §2.1.

**Endpunkte:**

| Methode | Pfad | Scope | Zweck |
|---|---|---|---|
| `GET` | `/api/v1/payroll/lohnarten` | `payroll:read_approved` | Mapping des Mandanten auflisten |
| `PUT` | `/api/v1/payroll/lohnarten/{zielsystem}` | `payroll:manage_mapping` | Mapping setzen (idempotent, mit `dry_run`) |
| `GET` | `/api/v1/payroll/lohnarten/{zielsystem}/unmapped` | `payroll:read_approved` | Zeitarten ohne Mapping — der Vollständigkeitscheck vor dem Export |

**Antwort:**

```
GET /api/v1/payroll/lohnarten/datev
→ 200
{
  "zielsystem": "datev",
  "mappings": [
    { "zeitart": "normal",              "lohnart_nummer": "1000", "bezeichnung": "Normalstunden",  "einheit": "STD" },
    { "zeitart": "ueberstunden",        "lohnart_nummer": "1001", "bezeichnung": "Ueberstunden",   "einheit": "STD" },
    { "zeitart": "nacht_arbzg",         "lohnart_nummer": "1010", "bezeichnung": "Nachtstunden",   "einheit": "STD" },
    { "zeitart": "zuschlag_3b_nacht",   "lohnart_nummer": "1040", "bezeichnung": "Nachtzuschlaege (3b, 20-04)", "einheit": "EUR" },
    { "zeitart": "zuschlag_3b_sonntag", "lohnart_nummer": "1060", "bezeichnung": "Sonntagszuschlaege (3b)",     "einheit": "EUR" }
  ]
}
```

**Die Regeln:**

| Aspekt | Festlegung |
|---|---|
| **Vollständigkeit** | Eine `zeitart` ohne Mapping wird **nicht** stillschweigend weggelassen, sondern als Fehler gemeldet. Ein stillschweigendes Weglassen erzeugt eine Lohnlücke |
| **Zwei Nachtarten** | `nacht_arbzg` (23:00–06:00, § 2 Abs. 3 ArbZG, Stunden) und `zuschlag_3b_nacht` (20:00–04:00, § 3b Abs. 1 EStG, **Betrag**) sind getrennte Zeitarten. Sie dürfen nie zusammenfallen |
| **Einheit** | Stundenarten liefern `STD`, Zuschlagsarten liefern `EUR`. Der Export kennt heute nur `STD` (`app/services/datev_export.py:108-116`) — das ist zu ändern |
| **Grundlohn** | Zuschlagsarten brauchen `grundlohn_stunde` und die Deckelung auf 50 €/h (§ 3b Abs. 2 S. 3 EStG). Beides ist im Export mitzuliefern |
| **Gültigkeit** | Mappings haben `gueltig_von`/`gueltig_bis` — Tarifänderungen sind nicht rückwirkend |

### 4.6 Delta-Semantik für Korrekturen nach Monatsfreigabe

> **Stage-2-Nachtrag (2026-12-09):** `ENTERPRISE_BLUEPRINT.md` E.3 sperrt
> festgeschriebene Monate, aber die Vier-Augen-Wiedereröffnung hat keinen
> Konsumenten (`docs/GAP_AUDIT.md` P1-6). Ohne die Semantik hier versagt die
> Pull-API beim ersten Korrekturfall nach dem Lohnlauf.

**Der Ablauf:**

```
1. Periode 2026-11 ist festgeschrieben und abgerechnet
2. Am 05.12. fällt auf: Stempelung vom 28.11. war falsch
3. Korrekturantrag → Vier-Augen-Freigabe
4. System erzeugt ein PayrollDelta:
   bezug_periode=2026-11, ziel_periode=2026-12,
   delta_stunden=+1.5, zeitart=normal, grund="Stempelung vergessen, Beleg liegt vor"
5. Event: payroll.period.delta_created
6. Lohnsystem ruft GET /payroll/periods/2026-12/deltas
7. Lohnsystem quittiert mit Idempotency-Key pro Delta
```

**Endpunkte:**

| Methode | Pfad | Scope | Zweck |
|---|---|---|---|
| `GET` | `/api/v1/payroll/periods/{id}/deltas` | `payroll:read_approved` | Deltas, die **in** dieser Periode landen |
| `GET` | `/api/v1/payroll/periods/{id}/delta-herkunft` | `payroll:read_approved` | Deltas, die **aus** dieser Periode stammen |

**Die Regeln, die nicht verhandelbar sind:**

| Aspekt | Festlegung |
|---|---|
| **Keine Periodenänderung** | Eine Korrektur an einer festgeschriebenen Periode ändert die Periode **nicht**. Sie erzeugt ein Delta für den Folgemonat |
| **Versionierung** | Jede Periode trägt `version` und `freigegeben_am`. Ein Export ist immer gegen eine konkrete Version quittierbar |
| **Kennzeichnung** | Jedes Delta trägt `ist_delta: true` und `bezug_periode`. Das Lohnsystem muss erkennen können, dass es eine Nachbuchung ist |
| **Vorzeichen** | `delta_stunden` ist vorzeichenbehaftet. Ein Storno ist ein negatives Delta, keine Löschung |
| **Grund** | Pflicht, ≥ 5 Zeichen — wie beim Storno |
| **Quittierung** | Idempotency-Key **pro Delta**, nicht pro Periode. Ein quittiertes Delta wird nie erneut geliefert |
| **Webhook** | `payroll.period.delta_created` — in `§4.4` zu ergänzen |

**Warum nicht einfach wiedereröffnen:** Der Lohnlauf ist bereits gelaufen.
Eine Wiedereröffnung würde die Abrechnung ändern, die das Lohnsystem schon
verbucht hat — das erzeugt eine zweite Wahrheit. Das Delta ist die
ehrlichere Antwort: der alte Stand bleibt, die Korrektur ist nachvollziehbar
als das, was sie ist.

---

## 5. Bulk-Import

### 5.1 Endpunkte

| Methode | Pfad | Scope | Ressource |
|---|---|---|---|
| `POST` | `/api/v1/bulk/orders` | `bulk:write`, `orders:write` | Aufträge |
| `POST` | `/api/v1/bulk/employees` | `bulk:write`, `employees:sync` | Mitarbeiter |
| `POST` | `/api/v1/bulk/articles` | `bulk:write`, `articles:write` | Artikel |
| `POST` | `/api/v1/bulk/departments` | `bulk:write`, `departments:write` | Abteilungen |
| `POST` | `/api/v1/bulk/time-models` | `bulk:write` | Zeitmodelle |

**IST:** Auftrags-Import als CSV/Excel mit Dry-Run existiert
(`app/routers/integrations.py:107-179`). Mitarbeiter-, Artikel-, Abteilungs-
und Zeitmodell-Import fehlt.

### 5.2 Semantik

```json
POST /api/v1/bulk/employees
{
  "dry_run": true,
  "on_error": "abort",
  "items": [ { … }, { … } ]
}
```

| Parameter | Werte | Bedeutung |
|---|---|---|
| `dry_run` | `true`/`false` | Prüfung ohne Schreibzugriff |
| `on_error` | `abort` | Bei erstem Fehler abbrechen, nichts schreiben |
| | `skip` | Fehlerhafte Zeilen überspringen, gültige schreiben |
| | `continue` | Fehler protokollieren, alle gültigen schreiben |

**Antwort:**

```json
{
  "dry_run": true,
  "zusammenfassung": {
    "gesamt": 300,
    "ok": 297,
    "fehler": 3
  },
  "fehler": [
    {
      "index": 42,
      "feld": "personalnummer",
      "code": "duplicate",
      "message": "Personalnummer 4711 existiert bereits",
      "hinweis": "Nutzen Sie external_id für Updates"
    }
  ],
  "geschrieben": 0
}
```

**Die Regeln:**
- **Eine Transaktion pro Modus**, nicht eine pro Zeile. `abort` ist
  all-or-nothing.
- Der Bericht ist **immer vollständig** — auch bei `abort` werden alle Fehler
  gemeldet, nicht nur der erste.
- `dry_run: true` schreibt **nichts** und gibt trotzdem den vollständigen
  Bericht.
- Die Antwort enthält `geschrieben` — bei `dry_run` ist das `0`.

**Warum der vollständige Bericht bei `abort`:** Ein Aufrufer, der 300
Mitarbeitende importiert und beim ersten Fehler abbricht, muss alle Fehler
sehen, nicht nur einen. Sonst korrigiert er einen Fehler, startet neu und
findet den nächsten.

---

## 6. Rate-Limiting

**IST:** slowapi mit Redis wenn `REDIS_URL` gesetzt, sonst Memory
(`app/core/limiter.py:29-36`). Kategorien in `app/core/rate_limits.py:29-60`.
429-Handler mit `X-RateLimit-*` (`app/core/limiter.py:39-60`).

**Ziel:**

| Kontingent | Limit | Begründung |
|---|---|---|
| **Lesen (GET)** | 120/min pro Key | Großzügig, weil ERP-Systeme viel lesen |
| **Schreiben** | 60/min pro Key | |
| **Bulk** | 10/min pro Key | Teure Operation |
| **Lohn-Export** | 5/min pro Key | Personenbezogene Daten |
| **Auth** | 10/min pro IP | Brute-Force-Schutz |

**Header:**

```
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 87
X-RateLimit-Reset: 1791446190
Retry-After: 30
```

**Die Regel:** `429` enthält **immer** `Retry-After`. Ein `429` ohne
`Retry-After` ist eine Warteschleife ohne Ausweg — der Aufrufer muss raten.

**Referenz:** Personio drosselt bei Überschreitung des Auth-Limits auf
1 Request/Sekunde für 60 Sekunden, statt abzulehnen
(`docs/COMPETITOR_BENCHMARK.md` §2.6). Das ist kundenfreundlicher als ein
hartes `429`. Für die Pull-API ist ein großzügiges Kontingent wichtiger als
ein niedriges.

**Heute fehlt:** `rate_limit_middleware`, `ip_whitelist_middleware` und
`AnomalyDetectionMiddleware` existieren, sind aber **nicht registriert** und
Platzhalter (`app/core/middleware.py:220-229, 232-256, 264-300`).

---

## 7. Idempotenz und Wiederholbarkeit

| Operation | Idempotent? | Wie |
|---|---|---|
| `GET` | ja | von Natur aus |
| `POST` mit `Idempotency-Key` | ja | gespeicherte Antwort |
| `POST` ohne Key | **nein** | der Aufrufer entscheidet |
| `PUT` mit `If-Match` | ja | gleicher Zustand → gleiches Ergebnis |
| `PATCH` mit `If-Match` | ja | |
| `DELETE` (Storno) | ja | zweiter Aufruf ändert nichts |
| `POST /bulk/*` mit Key | ja | |

**Die Regel für Storno:** Ein zweiter Storno-Aufruf auf einen bereits
stornierten Datensatz gibt `200` mit dem bestehenden Zustand zurück — nicht
`409`. Storno ist idempotent, weil „storniert" ein Endzustand ist.

---

## 8. Was heute fehlt — Übersicht

| Fähigkeit | Status | Beleg |
|---|---|---|
| API-Key-Authentifizierung | fehlt | `app/routers/integrations.py:9-11` |
| Scopes | fehlt | — |
| `X-API-Version` | fehlt | `app/core/config.py:22` |
| Deprecation-Policy | fehlt | — |
| OpenAPI als Vertrag im Repo | fehlt | — |
| Doku in Produktion | **abgeschaltet** | `app/main.py:46-54` |
| `llms.txt` | fehlt | — |
| Versions-Footer | fehlt | `docs/GAP_AUDIT.md` P2-8 |
| `external_id` für Mitarbeiter/Artikel/Abteilung | fehlt | Suche leer |
| Idempotency-Key | fehlt | Suche leer |
| ETag / If-Match | fehlt | Suche leer |
| Cursor-Pagination | fehlt | — |
| HMAC-Webhooks | fehlt | HMAC nur für Kiosk-Tokens |
| Webhook-Redelivery/Ping/Activity | fehlt | — |
| Secret-Rotation mit Grace-Window | fehlt | — |
| Lohn-Pull-API | fehlt | — |
| Format-Adapter (CSV/XML/JSON/DATEV) | fehlt | formatgebunden |
| Bulk-Import Mitarbeiter/Artikel/Abteilung | fehlt | nur Aufträge und Feiertage |
| `MitarbeiterService` / `MitarbeiterRepo` | fehlt | `docs/GAP_AUDIT.md` P1-2 |
| Einheitliches Fehlerformat | fehlt | drei Formen im Frontend |
| `Retry-After` bei `429` | teilweise | Frontend wertet aus, Backend setzt? |
| Rate-Limit-Middleware registriert | **nein** | `app/core/middleware.py:220-229` |

**Vorhanden und gut:**
- Idempotenter Auftrags-Upsert über `(extern_quelle, extern_id)`
- `quell_hash`-Idempotenz im Lohn-Export (`app/models/export_batches.py:167`)
- Zentrales Rate-Limiting mit Redis-Fähigkeit
- CSV/Excel-Import mit Dry-Run für Aufträge
- Formel-Injektionsschutz und `Cache-Control: no-store, private` bei Exporten
- `X-RateLimit-*`-Header im 429-Handler

---

## 9. Umsetzungsreihenfolge

| # | Schritt | Adressiert | Abhängigkeit |
|---|---|---|---|
| 1 | Rollenprüfung am DATEV-Export | P0-1 | keine |
| 2 | `ist_festgeschrieben` durchsetzen | P0-4 | keine — **Voraussetzung für Schritt 8** |
| 3 | Einheitliches Fehlerformat | — | keine |
| 4 | `X-API-Version` + Deprecation-Header | P2-1 | keine |
| 5 | OpenAPI-Spezifikation als Vertrag + CI-Gate | P2-1 | Schritt 3, 4 |
| 6 | Doku in Produktion öffnen, `llms.txt` | P2-1 | Schritt 5 |
| 7 | `MitarbeiterService` + CRUD-API | P1-2 | — |
| 8 | Lohn-Pull-API mit Format-Adaptern | Baustein D | **Schritt 2** |
| 9 | API-Keys + Scopes | P1-7 | Schritt 7 |
| 10 | `external_id` an allen Stammdaten | P1-7 | Schritt 7 |
| 11 | Idempotency-Key, ETag, Cursor-Pagination | P1-7 | Schritt 9 |
| 12 | Webhooks mit HMAC, Rotation, Redelivery | Baustein D | Schritt 9 |
| 13 | Bulk-Import für alle Ressourcen | Baustein D | Schritt 7, 10 |
| 14 | Rate-Limit-Middleware registrieren | P2-13 | keine |
| 15 | Versions-Footer | P2-8 | keine |

**Zur Reihenfolge:** Schritt 2 (Festschreibung) kommt **vor** Schritt 8
(Lohn-Pull-API). Eine Pull-API, die Daten liefert, die sich noch ändern
können, ist schlimmer als keine Pull-API — das Lohnsystem bekommt Zahlen, die
danach nicht mehr stimmen.

**Schritt 7 ist der größte Brocken:** `MitarbeiterService` ist kein Endpoint,
sondern eine neue Schicht. Er ist die Voraussetzung für den ERP-Sync (Schritt
9–13) und für den Kundenbetrieb (ein Kunde mit 300 MA muss seine Mitarbeiter
anlegen können).
