# MS 6 Handover — DATEV, GAEB-Import, Offline-Baustellen-PWA

**Branch:** `fleet/job-mxep2a57-740324` (Fleet-Job `job-mxep2a57-740324`)
**Stand:** 2026-12-08 · Alle Änderungen liegen auf diesem Branch, **kein
Merge auf `main`, kein Prod-Deploy** (Red Line: Prod-Deploy erfordert Go von
Tango).

---

## 1. Was neu ist

### Backend (WP 1 + WP 2)

| Teil | Datei(en) | Inhalt |
|---|---|---|
| DATEV hr:files Client | `app/services/datev_hr_files.py` | OAuth-2.0-Client-Credentials gegen DATEV Token-URL, Scope `datev:hr:payrolldataupload`, Upload in Chunks ≤ 3 MiB, URL-Pinning auf `*.datev.de` (SSRF-Schutz, fail-closed) |
| DATEV Formatprüfung | `app/services/datev_paket.py` | `pruefe_format()` — lokale Validierung des Lohn-Pakets **vor** jedem Upload (fail-closed: findings → 422, kein Netzaufruf) |
| DATEV Settings + Router | `app/schemas/datev.py`, `app/routers/datev.py` | `GET /api/v1/datev/status`, `PUT /api/v1/datev/einstellungen` (Secret verschlüsselt via Tenant-Key, nie im Response), `POST /api/v1/datev/upload` — alles Tenant-Admin, Audit geloggt |
| GAEB-Parser | `app/services/gaeb_import.py`, `app/services/gaeb_import_gaeb90.py` | GAEB-XML (D81/D83/D86) + GAEB-90-ASCII (`D8x` → XML-Vorkonvertierung), 28 Unit-Tests mit Fixtures in `tests/fixtures/gaeb/` |
| Auftrag-Leistungen | `app/models/auftrag_leistung.py`, `app/schemas/leistung.py`, `app/repositories/leistung_repo.py`, `app/routers/auftrag_leistungen.py` | Leistungsverzeichnis je Auftrag; `POST …/leistungen/import` mit Replace-Semantik (atomar + Audit), Dedup pos_nummer mit Warnings; `DELETE …/leistungen` |
| Migrationen | `migrations/versions/g1a2b3c4d5e6_ms6_gaeb_leistungen.py`, `h1a2b3c4d5e6_ms6_datev_settings.py` | **Neuer Alembic-Head: `h1a2b3c4d5e6`** |

### Frontend (WP 3)

| Teil | Datei(en) | Inhalt |
|---|---|---|
| Outbox | `src/offline/outbox.ts` | IndexedDB-Store (FIFO), Zähler, Konflikt-Markierung; Verwerfen nur explizit |
| Sync-Engine | `src/offline/syncEngine.ts` | Drain in FIFO-Reihenfolge; 409/422 → Konflikt sichtbar, 404 → als gesendet entfernt, Netzfehler/5xx → Abbruch (Rest pending) |
| Sync-Status-Hook | `src/hooks/useSyncStatus.ts` | 5 Statuswerte (Konflikt > Offline > Synchronisiere > Ausstehend > Synchronisiert), Auto-Drain beim `online`-Event, manuelles `syncNow`; **nach gesendeten Ops werden Tagesliste + Statistik-Fenster automatisch nachgeladen** |
| Store-Integration | `src/store/timeEntryStore.ts` | Offline-Fallback in alle Mutationspfade (Stempel, Notiz, Storno) → Outbox statt Fehlerbanner; History-Fetchs halten den Stand offline (kein rotes Banner) |
| UI | `src/components/sync/SyncStatusIndicator.tsx`, `src/components/time/ClockInButton.tsx`, `src/pages/TimeTrackingPage.tsx` | Badge + Sync-Knopf + Sync-Zeitpunkt; ehrliches Offline-Toast („Offline gespeichert — wird beim nächsten Sync übertragen") |
| Tests | `src/offline/__tests__/outbox.test.ts`, `syncEngine.test.ts`, erweiterte Store-Tests | 9 neue Tests, Frontend-Suite 65/65 grün |

Kein API-Runtime-Caching im Service Worker (bewusste DSGVO-Entscheidung:
keine device-lokalen Kopien von Personendaten; Offline läuft ausschließlich
über die Outbox).

### Bugfix unterwegs (echter Dev-Bug, Regression abgesichert)

**CORS-Preflight:** `tenant_context_middleware` liegt außerhalb von
`CORSMiddleware` und hat OPTIONS-Requests ohne Authorization-Header mit 401
**ohne CORS-Header** beantwortet → Browser blockte jeden Preflight in
Cross-Origin-Dev-Setups (lokal: vite :5173 → API :8000). Fix: OPTIONS wird
anonym durchgereicht (`app/core/middleware.py`), Tests in
`tests/unit/test_middleware.py::TestCorsPreflight`. In Prod (same-origin)
unsichtbar gewesen.

---

## 2. Verifikationsstand

- Backend: **866 Tests passed** (`JWT_SECRET=x DATABASE_URL=postgresql://…@127.0.0.1:55433/… ENVIRONMENT=test`; Details Abschnitt 4)
- Frontend: **65/65** Vitest, `tsc --noEmit`, ESLint, `npm run build` — alle grün
- E2E-Smoke-Skript: `ALEMBIC_HEAD`-Pin in `scripts/e2e_smoke.py` auf `h1a2b3c4d5e6` aktualisiert (4/4)
- Visuelles Audit: 6 Screenshots Desktop 1440×900 + Mobile 390×844 in
  `docs/qa/screenshots/ms6/`, einzeln gesichtet; Käufer-Veto-Dok:
  `docs/qa/KAEUFER_VETO_MS6.md` (**PASS**)
- API-Doku: `docs/api/ENDPOINTS.md` um Auftrags-Leistungen + DATEV erweitert

### UX-Fixes aus dem Audit (bereits im Branch enthalten)

1. Rotes „Server nicht erreichbar"-Banner im Offline-Modus → Offline-Guards in
   `setHistoryRange`/`loadMoreHistory`.
2. Nach dem Drain zeigten Liste/Statistiken den Offline-Stand → Post-Drain-
   Refresh in `useSyncStatus` (visuell verifiziert: nachgespielte Einträge
   erscheinen).
3. Offline-Stempel toastete fälschlich „Erfolgreich eingestempelt" → ehrliches
   Offline-Toast.

Bekannte (dokumentierte, nicht gefixte) Limitation: Statistiken zeigen „0
Std", solange Ops pending sind (server-abgeleitet); der Sync-Badge kontextua-
lisiert das. Siehe Käufer-Veto-Dok, Abschnitt 6.

---

## 3. Merge-Risiken (bitte vor dem Merge lesen!)

1. **`auftrag_leistungen` kollidiert wahrscheinlich mit dem MS-2-Branch.**
   Beide Zweige touching `app/models/__init__.py`, `app/models/auftrag*` und
   ggf. `app/api/v1/api.py`. Vor Merge: MS-2-Branch holen, `git merge`
   Probelauf, Konflikte in genau diesen Dateien erwarten; Router-Registrierung
   (`api.py` Zeilen ~99–107) manuell zusammenführen.
2. **Dateigrößen nahe der 300-Zeilen-Grenze** (Repo-Governance: >300 =
   Refactor-Signal): `app/core/middleware.py` **304 Zeilen** und
   `app/models/tenant.py` **302 Zeilen** — beim nächsten fachlichen Anlass
   splitten (Middleware: Preflight/Logik trennen; Tenant: Settings-Block in
   eigenes Mixin/Modell).
3. **`frontend/package.json` + `package-lock.json`** geändert
   (`fake-indexeddb` als Dev-Dependency) → normale Lock-Konflikte möglich.

---

## 4. Lokale Testumgebung (Reproduktion)

Diese Session nutzte eine **eigene Postgres-Instanz auf Port 55433** (pgserver
aus dem Backend-venv, Datadir `/tmp/zeit-pg-ms6`) — **nicht** die
Standard-Instanz. Beim Aufräumen stoppen und Datadir löschen, falls nicht
weitergebraucht:

```bash
# Instanz stoppen (PID-File im Datadir) und aufräumen
/tmp/zeit-pg-ms6 ist flüchtig (/tmp) — nach Reboot weg.
```

Regeln, die beim Nachbauen der Test-DB wichtig sind (Session-Erkenntnisse):

- Baseline-Schema kommt aus `scripts/bootstrap_test_db.py`, **nicht** aus
  Alembic allein (`alembic upgrade head` auf leere DB schlägt fehl).
- Auf der pgserver-Instanz ist die Superuser-Rolle **`test`/`test`** (nicht
  `postgres`): `PG_SUPERUSER=test PG_SUPERUSER_PASSWORD=test python scripts/bootstrap_test_db.py …`
- DB-Namen müssen `test` oder `qa` enthalten (Bootstrap-Guard).
- **Extension-Shims:** Bei venv-Rebuild (`pip install` neu) müssen die Shims
  für `uuid-ossp`/`pgcrypto` erneut eingerichtet werden, bevor Bootstrap/Migrationen laufen.

Test-Commands:

```bash
# Backend (aus zeitralle/backend, .venv aktiv)
JWT_SECRET=x DATABASE_URL=postgresql://test:test@127.0.0.1:55433/zeitralle_test ENVIRONMENT=test \
  .venv/bin/python -m pytest -q

# Frontend (aus zeitralle/frontend)
npm run test:run && npx tsc --noEmit && npm run lint && npm run build
```

---

## 5. Nächste Schritte (Post-MS 6)

1. Merge-Fenster planen (siehe Merge-Risiken oben) — **nur mit Go von Tango**.
2. DATEV-Sandbox-Lauf mit echten Mandanten-Zugangsdaten (Konfiguration über
   `PUT /api/v1/datev/einstellungen`, Umgebung `sandbox`), danach
   Formatprüfung + Upload-Ende-zu-Ende verifizieren.
3. Konflikt-UI ausbauen, sobald mehr Op-Typen offline fähig werden
   (aktuell: Badge + explizites Verwerfen).
4. Optional: lokale Statistik-Vorausberechnung während pendent Ops.
