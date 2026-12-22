# ADR-001 — Dreisäulen-Isolationsarchitektur (WASI, MicroVM/gVisor, RLS + Selective WebCrypto)

- **Status:** PoC / Evaluierung (nicht produktionsaktiv; kein Eingriff in den Live-Betrieb)
- **Datum:** 2026-12-18 (Nachführung & Härtung 2026-12-19, Issues `#288`–`#291`)
- **Kontext:** TimeStamps (Zeiterfassung) verarbeitet mandantengetrennte Arbeitszeit-, ArbZG- und Bauakten-Daten im Multi-Tenant-Self-Hosting-Betrieb. Um künftige Rechenkerne, Worker-Laufzeiten und sensible Bauakten-Anhänge über die bestehende Anwendungs- und SQLAlchemy-Mandantenfilterung hinaus abzusichern, wurden drei unabhängige Isolations-Bausteine als nicht-invasive Proofs of Concept (PoC) erarbeitet.

## Entscheidung

Die Isolations-Härtung wird in **drei getrennte, unabhängig evaluierbare Säulen** aufgeteilt, die ohne Änderungen am aktiven Produktions-Stack aufgebaut, getestet und erst nach separater Freigabe schrittweise übernommen werden:

1. **Säule 1 — WebAssembly / WASI Sandbox PoC (`backend/sandbox_poc/`):**
   Ausführung deterministischer ArbZG-/Nettozeit-Rechenkerne (`i32`-ABI) in einer Deny-by-Default-`wasmtime`-Sandbox ohne Host-Umgebung, ohne Dateisystem-Mounts, ohne Netzwerk-Imports (`sock_*`), ohne Host-Stdio, mit Fuel-Metering, statischer Vorprüfung aller Speicher (max. 1 linearer Speicher, definiert oder importiert) sowie geschlossenem Fehlervertrag (`WasiSandboxError` / `ValueError`).
2. **Säule 2 — gVisor & KVM MicroVM Runtime-Isolation PoC (`infra/microvm_poc/`):**
   Nicht-invasives Laufzeit-Overlay für Linux-Staging-Hosts in zwei Stufen: Stufe A (`gVisor`/`runsc`, Read-Only-Rootfs, `cap_drop: [ALL]`, `internal: true` ohne Internet-Egress, OCI-Seccomp-Allowlist `seccomp-worker.json`) und Stufe B (`Firecracker` KVM MicroVM mit Read-Only-Rootfs und `vsock` ohne Netzwerkkarte), begleitet von einer portablen Host-Diagnose (`check_runtime_capabilities.py`).
3. **Säule 3 — PostgreSQL Row-Level Security (RLS) PoC & Selective WebCrypto Escrow (`backend/app/core/rls_poc.py`, `frontend/src/security/selectiveWebCrypto*.ts`):**
   Fail-closed PostgreSQL-RLS-DDL- und Transaktionskontext-Helfer (`NULLIF(current_setting('app.current_tenant_id', true), '')::uuid = tenant_id`, strikte SQL-Identifier-Whitelist) sowie optionale selektive Ende-zu-Ende-Verschlüsselung (`AES-256-GCM` + `ECDH P-256` + `HKDF-SHA256`) für sensible Bauakten-Inhalte mit verpflichtendem Multi-Recipient-Escrow (`user` + `tenant_admin_recovery`).

## Status je Säule

| Säule | Status | Produktionsaktiv? | Maßgebliche Artefakte | Nachvollziehbare Commits auf `main` |
|---|---|---|---|---|
| **Säule 1: WASI Sandbox** | PoC verifiziert & gehärtet (`#288`–`#291`) | **Nein** (`wasmtime` nicht in `requirements.txt`; kein Produktiv-Router importiert `sandbox_poc`; `Dockerfile` kopiert zwar `COPY . .`, aktiviert aber nichts) | `backend/sandbox_poc/` (`README.md`, `wasi_host.py`, `wasm_inspect.py`, `wasm_builder.py`, `reference.py`, `calc_poc.wasm`, `loop_trap.wasm`), `scripts/check_sandbox_parity.py`, `tests/unit/test_wasi_*.py`, `tests/unit/test_sandbox_parity_check.py` | `f467dea7`, `567febd9`, `ee1de824`, `bbbef647`, `8974b0ea`, `d7f98cc3`, `eb2d523a`, `3ca69db2`, `0886ff80` (`#288`–`#291`) |
| **Säule 2: gVisor & KVM MicroVM** | PoC / Staging-Overlay | **Nein** (nicht in Live-Compose eingebunden; nur separates Staging-Overlay) | `infra/microvm_poc/` (`README.md`, `docker-compose.gvisor.yml`, `seccomp-worker.json`, `firecracker-vm-profile.json`, `check_runtime_capabilities.py`), `tests/unit/test_microvm_sandbox_policy.py` | `789b4c53`, `2bd48456` |
| **Säule 3: PostgreSQL RLS & Selective WebCrypto** | PoC / Vertrags- & Unit-Tests | **Nein** (keine Live-Migration / kein Produktiv-Endpoint umgestellt; bestehende Mandantentrennung läuft weiter über SQLAlchemy-Filter) | `backend/app/core/rls_poc.py`, `frontend/src/security/selectiveWebCrypto*.ts`, `tests/unit/test_rls_and_webcrypto_contract.py` | `08afca4b`, `017c3251`, `49f42f0b`, `17391079` |

## Konsequenzen & offene Voraussetzungen vor Produktiv-Übernahme

- **Kein Einfluss auf den laufenden Betrieb:** Alle drei Säulen sind rein additiv. Ein fehlendes `wasmtime`-Paket oder ein Host ohne `runsc`/`/dev/kvm` bricht weder Tests noch das Produktiv-Backend.
- **Säule 1 (vor Produktion):** Einführung einer positiven WASI-Import-Allowlist (der statische Gate blockt aktuell alle Nicht-WASI-Module und `sock_*`, lässt aber sonstige `wasi_snapshot_preview1`-Imports wie `random_get`, `clock_time_get`, `sched_yield` und `proc_exit` durch), Entscheidung über `wasmtime`-Packaging/CI-Ausführung (aktuell laufen alle Checks manuell, da GitHub Actions per `#140` deaktiviert ist) sowie Messung auf dem Ziel-Linux-Server.
- **Säule 2 (vor Produktion):** Staging-Abnahme auf dem Ziel-Host inkl. `check_runtime_capabilities.py`, Last-/Latenz-Vergleich unter `runsc` und Rollback-Probe.
- **Säule 3 (vor Produktion):** Alembic-Migrationspfad inkl. Non-Superuser-DB-Rolle (ohne `BYPASSRLS`), Session-Bindung in `get_db` und Schlüssel-/Recovery-Lebenszyklus für Tenant-Admin-Escrow.

## Nachtrag 2026-12-21 — das installierte RLS unter einer Rolle ohne `BYPASSRLS` (#282)

Gemessen an der Testdatenbank des Repositories (PostgreSQL 16) mit einer Rolle, die der
Anwendungsrolle gleicht, aber weder Superuser noch `BYPASSRLS` ist. Dieses ADR beschreibt das
**Ziel**; installiert ist Folgendes — **umgeschaltet wird nichts**.

### Katalog

- **17 von 94 Mandantentabellen** tragen eine Policy: `antrag`, `antrag_archive`,
  `arbeitszeitkonto`, `arbeitszeitkonto_archive`, `archive_metadata`, `audit_log`, `auftraege`,
  `deletion_requests`, `jugendschutz_profil`, `jugendschutz_restriktion`, `jugendschutz_verstoss`,
  `kolonnen`, `mitarbeiter`, `tenant_settings`, `tenants`, `zeiteintrag`, `zeiteintrag_archive`.
- **40 Policies, alle permissiv**, keine restriktive; **keine** Tabelle hat
  `FORCE ROW LEVEL SECURITY`. Der Tabellenbesitzer steht damit über jeder Policy.
- Die Policies der Kern-Tabellen lesen über drei Helfer: `auth.tenant_id()` nimmt den
  Mandanten **nur** aus `request.jwt.claims`; `auth.uid()` nimmt den Benutzer zuerst aus
  `app.current_user_id`, sonst aus dem Claim `sub`; `auth.is_admin()` sucht
  `mitarbeiter.rolle` zu `auth.uid()`. Direkt (ohne Helfer, ohne `NULLIF`) lesen nur die
  Policies auf `audit_log` und `deletion_requests` `app.current_tenant_id` /
  `app.current_user_id`. Das Ziel-Prädikat dieses ADR
  (`NULLIF(current_setting('app.current_tenant_id', true), '')::uuid`) ist in keiner
  installiert Policy.
- `BYPASSRLS` ist ein Rollenattribut; über `GRANT app_role TO rls_role` wird es nicht vererbt.
  Die Test-Rolle ist mit `WITH SET FALSE` Mitglied der App-Rolle (ab PostgreSQL 16): sie erbt
  die Tabellenrechte, `SET ROLE` zur App-Rolle wird mit 42501 verweigert — über die Mitgliedschaft
  führt kein Weg zurück zum Bypass. Policies mit `auth.is_admin()` brauchen `USAGE ON SCHEMA auth`.
- Keine installierte Policy liest eine Rolle aus dem Token. `auth.is_admin()` liest
  `mitarbeiter.rolle` der Zeile zu `auth.uid()` — ohne eigene Mandantenbedingung; die
  SELECT-Policy auf `mitarbeiter` begrenzt die Suche trotzdem auf den gebundenen Mandanten
  (Tabelle unten, „Benutzer eines anderen Mandanten").

### Verhalten der Rolle ohne `BYPASSRLS`

| Kontext der Transaktion | Ergebnis |
|---|---|
| nichts gesetzt | jede RLS-Tabelle 0 Zeilen, kein Fehler; `urlaubskonten` und `api_tokens` (ohne RLS) zeigen fremde Zeilen |
| nur `app.current_tenant_id` (setzt heute allein `demo_sandbox_service`) | **wirkungslos**: 0 Zeilen überall |
| `request.jwt.claims` bzw. alle drei Settings | Kern-Tabellen isolieren: Mitarbeiter sieht nur eigene Zeiteinträge, Admin den eigenen Mandanten; fremder Mandant 0 Zeilen (Lesen, Ändern, Löschen) |
| Mandant ohne Benutzer (`app.current_user_id` leer, Claims ohne `sub`) | `mitarbeiter` des Mandanten bleiben sichtbar (3 Zeilen), `zeiteintrag` liefert 0 Zeilen |
| Benutzer eines anderen Mandanten (die Bindung prüft das Paar nicht) | dort kein Admin: Einträge und Audit-Log des fremden Mandanten 0 Zeilen, obwohl `auth.is_admin()` nur nach `id` sucht; sichtbar bleibt, was der Mandant ohne Benutzer sieht (die Mitarbeiterliste) |
| nach einer gebundenen Transaktion, nun ohne Bindung | Settings sind `''`: `audit_log`, `deletion_requests` und alle Legacy-Tabellen werfen **22P02** statt leer zu liefern |
| sitzungsweit (`set_config(..., false)`) | bleibt auf der gepoolten Verbindung für den nächsten Request |

Die Policies tragen außerdem Anwendungslogik: INSERT für einen anderen Benutzer desselben
Mandants wird mit 42501 abgelehnt, `kolonnen`/`mitarbeiter` schreibt nur ein Admin, Löschen in
`zeiteintrag` ist Benutzern und Admins verweigert. Unter RLS liefert der „Datenbank gewinnt"-Pfad
aus `resolve_mitarbeiter` 0 Zeilen: ein falscher Claim endet in 401 statt in der Identität der DB.

### Was vorbereitet ist

- `scripts/testdb/roles.py` legt `timestamps_test_rls` an (App-Rolle ohne `BYPASSRLS`).
- `DB_RLS_TENANT_BINDING` (`app/core/config.py`, Standard aus): `get_db` bindet dann alle drei
  Settings je Transaktion (`app/db/tenant_binding.py`); die Bindung übersteht einen Rollback auf
  einen Savepoint (`ROLLBACK TO SAVEPOINT` stellt die Settings des Savepoints wieder her — das
  Modul hört auf `after_soft_rollback` und bindet neu). Ein Request ohne Mandant bekommt die
  Nil-UUID und leere Claims `{}` statt gar keinen Kontext: er sieht 0 Zeilen und kein Fehler,
  während die ungebundene Verbindung aus der Tabelle oben mit 22P02 antwortet.
- `tests/integration/test_rls_isolation.py` und `test_tenant_binding.py` laufen unter der Rolle
  ohne `BYPASSRLS` gegen das echte `get_db`, jede Isolationsprüfung mit Positivkontrolle.

### Offene Entscheidungen vor dem Umschalten — zwei Rollen (Anfrage vs. System)

| Ablauf | Ort | Warum es keinen Mandanten-Kontext hat | Offene Entscheidung |
|---|---|---|---|
| Anmeldung, Demo-Anmeldung, Token-Refresh | `POST /auth/login`, `/auth/admin/login`, `/auth/demo-login`, `/auth/refresh` (`app/routers/auth.py`) | vor der Anmeldung fehlt der Zugangstoken; `/auth/refresh` löst den Benutzer nur über `sub` des Refresh-Tokens auf | Identitäts-Lookup über eine Systemrolle; darunter nie Mandantendaten lesen |
| API-Key | `get_current_user` in `app/core/auth.py` | Mandant kommt aus dem Token; die Bindung ist bis dahin leer, danach wird sie nachgesetzt | Auflösung des Token-Eigentümers über die Systemrolle |
| Health, Ready | `check_db_connection` (eigene Engine, kein Request) | kein Request | Systemrolle oder `SELECT 1` |
| Sandbox-Cleanup, Audit-Monitoring | `app/main.py`, `app/services/audit_monitoring.py` (eigenes `get_session_factory()`) | kein Request | Systemrolle mit `BYPASSRLS`, eigener Pool — oder eigene Bindung |
| Demo-Sandbox | `/auth/demo-status`, `POST` und `DELETE /auth/demo-sandbox`, `POST /auth/demo-sandbox/reset` (`app/routers/auth.py`) → `demo_sandbox_service.py` | setzt nur `app.current_tenant_id` | auf die drei Settings umstellen oder entfernen |
| Skripte (`seed_admin`, `e2e_user`) | `scripts/` | ohne Request | Betriebsrolle |

### Blocker des Umschaltens (gemessen)

1. **77 Tabellen ohne RLS** — fremde Zeilen sind dort schreib- und löschbar (gemessen an
   `api_tokens`: UPDATE, INSERT; `urlaubskonten`: DELETE). Die Anwendung filtert weiter.
2. **Jugendschutz:** die Policies gelten `TO ROLE authenticated` und lesen `app.current_tenant`.
   Für die Anwendungsrolle trifft keine von ihnen zu (immer 0 Zeilen); für ein Mitglied von
   `authenticated` werfen sie 42704, solange das Setting nie gesetzt war, und isolieren erst mit ihm.
3. **Die `''`-Falle:** jeder Verbraucher einer gepoolten Verbindung muss binden, sonst 22P02 —
   auch die Sessions außerhalb von `get_db` (Tabelle oben). `clear_tenant_rls_context` in
   `app/core/rls_poc.py` setzt selber `''`; das Modul ist bisher nur von Tests importiert und
   vor einem Einsatz in der Anwendung anzupassen.
4. **Besitzer und Superuser** stehen über den Policies, solange kein `FORCE` gesetzt ist.
5. **Die vier Archiv-Policies vergleichen `mitarbeiter.auth_user_id` mit `auth.uid()`.** Die Spalte
   ist optional: `scripts/seed_admin.py` und `scripts/e2e_user.py` legen `NULL` an, und
   `resolve_mitarbeiter` (`app/core/identity.py`) fällt dann auf `mitarbeiter.id` zurück. Für
   diese Mitarbeiter matcht keine Archiv-Policy — `zeiteintrag_archive` bleibt unter RLS leer,
   solange die Spalte nicht gefüllt oder die Policies umgestellt sind (gemessen: mit
   `auth_user_id = NULL` 0 Zeilen im Archiv bei 5 Zeileinträgen des Mandanten).
6. **`harden_db_role.sh`** setzt die Produktionsrolle bewusst mit `BYPASSRLS`; das bleibt, bis
   1–5 entschieden sind.
