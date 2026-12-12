# Welle 2 — Kapazitaet & Zeitmodelle (MS 7) — Spezifikation

> Stand: 2026-12-08 · Branch `fleet/job-mxetj166-396dda` · Migration `i1a2b3c4d5e6`
> Diese Spec beschreibt den implementierten Stand (Backend + Frontend) und die
> Schnittstellen fuer die Folge-Meilensteine (MS 8-10).

## Zweck & Scope

Welle 2 liefert die Kapazitaets-Basis fuer Soll/Ist-Vergleiche und
Arbeitszeitkalender:

1. **Pflicht-2FA (TOTP, RFC 6238)** — mandantenkonfigurierbare Zwei-Faktor-
   Pflicht je Rolle, Forced Enrollment an der Anmeldung, Recovery-Codes und
   technischer Vier-Augen-Reset.
2. **Zeitmodell-Engine** — mandanten-eigene Sollzeitmodelle (Woche, Monat,
   Jahr, Saison, Gleitzeit) mit zeitlich begrenzten Mitarbeiter-Zuweisungen
   (Ueberschneidungen werden DB-seitig abgelehnt) und Soll-Stunden-Prognose.
3. **feiertage.py-Export** — Feiertags-/Betriebsferien-Funktionen als
   Baustein fuer MS 9 (Kalender) und MS 10 (Uebersicht), inkl. Bundeslaender.

Nicht Teil dieser Welle: Darstellung des Arbeitszeitkalenders (MS 8/9),
Kapazitaets-Uebersicht (MS 10), Urlaubs-/Krank-Anrechnung auf Sollstunden.

## 1. Pflicht-2FA (TOTP, RFC 6238)

### 1.1 Datenmodell (Migration i1a2b3c4d5e6)

| Tabelle | Inhalt |
|---|---|
| `user_mfa_totp` | TOTP-Secret je Konto, **Fernet-verschluesselt** (`totp_secret_enc`, Schluessel `SETTINGS_ENCRYPTION_KEY` analog `smtp_password_enc`), `enabled`, `confirmed_at`, `last_used_step` (Replay-Schutz) |
| `user_mfa_recovery_codes` | 10 Einmal-Codes, **nur als SHA-256-Hash** (`code_hash`), `verbraucht_am` |
| `tenant_settings.mfa_pflicht_*` | `mfa_pflicht_aktiv` (bool, Default false), `mfa_pflicht_alle_rollen` (bool), `mfa_pflicht_rollen` (JSONB-Liste oder NULL) |

Design-Entscheidungen:
- Pflicht-Default ist **FALSE**: kein bestehendes Konto haengt beim Rollout an
  der Anmeldung; der Admin aktiviert die Pflicht bewusst je Mandant.
- `last_used_step` verhindert TOTP-Replay (Step darf nur steigen).
- Recovery-Codes werden nie im Klartext gespeichert; Anzeige nur einmalig
  direkt nach der Verifikation.

### 1.2 Policy & Enforcement

- Pflicht gilt pro Mandant fuer die konfigurierten Rollen (Default-Vorschlag
  im Backend-Seed: `admin`, `sachbearbeiter_lohn`, `projektleiter`).
- Login-Flow (`POST /auth/login`): Konto pflichtig aber 2FA nicht aktiv →
  Antwort statt Token-Pair: `{mfa_required: 'setup_required', mfa_token}`
  (Forced Enrollment). 2FA aktiv → `{mfa_required: 'totp', mfa_token}`.
  Der `mfa_token` ist kurzlebig und berechtigt NUR die MFA-Endpunkte.
- `mfa_required: 'setup_required'` fuehrt zwingend durch Setup + Verify,
  bevor ein Token-Pair ausgeloest wird (kein Umgehen, kein Lockout: das
  Setup benoetigt nur den mfa_token).

### 1.3 API-Kontrakte (`/api/v1/auth/mfa/*`, `/api/v1/settings/mfa-policy`)

| Endpunkt | Auth | Request → Response |
|---|---|---|
| `POST /auth/mfa/setup` | Access-Token **oder** mfa_token | `{secret, otpauth_uri}` |
| `POST /auth/mfa/verify` | Access- oder mfa_token | `{code}` → `{message, recovery_codes[10]}` |
| `POST /auth/mfa/verify-login` | mfa_token | `{mfa_token, code}` → Token-Pair (`LoginResponse`) |
| `POST /auth/mfa/recovery-login` | mfa_token | `{mfa_token, recovery_code}` → Token-Pair; Code wird verbraucht |
| `GET /auth/mfa/status` | Access-Token | `{pflicht, enabled, pflicht_rollen}` |
| `GET/PUT /settings/mfa-policy` | Admin | `{mfa_pflicht_aktiv, mfa_pflicht_alle_rollen, mfa_pflicht_rollen}` (422 bei unbekannter Rolle) |

Fehlerpfade: falscher Code 400 (`Code ungueltig`), verbrauchter Recovery-Code
400, Setup ohne pflichtigen Anlass mit fremdem mfa_token 401/403.

### 1.4 Vier-Augen-Reset

- `vier_augen_freigaben` CHECK um Aktion **`mfa_reset`** erweitert
  (Migration). Anforderung mit `payload: {mitarbeiter_id}`, Entscheidung und
  Ausfuehrung wie MS 4; **Selbstfreigabe bleibt DB-seitig unmoeglich**.
- Ausfuehren loescht `user_mfa_totp` + offene Recovery-Codes des Ziels;
  naechste Anmeldung eines Pflicht-Kontos laeuft erneut durch
  `setup_required`.
- UI: Aktion `mfa_reset` im bestehenden Vier-Augen-Formular (Saetze &
  Controlling → Freigaben).

### 1.5 Frontend-Integration

| Baustein | Ort |
|---|---|
| MFA-Challenge-Handling im Login | `authStore.login` wirft `MfaChallengeRequired`; `LoginForm` rendert `MfaGate` (`totp` → Code-/Recovery-Eingabe, `setup_required` → `MfaSetupFlow`); Erfolg via `completeMfaLogin` + Startroute je Rolle |
| Freiwilliges Setup + Status | `MfaStatusCard` auf `/einstellungen` (Status, Pflicht-Hinweis, „Jetzt einrichten") |
| Mandanten-Policy | `MfaPolicyCard` (Admin): Pflicht aktiv/alle Rollen/Rollen-Liste (6 Rollen-Enum-Werte) |
| Reset | Vier-Augen-Option `mfa_reset` in `FreigabenSection` |
| Hilfe | Modul-Guide „2FA" + FAQ in `src/data/helpContent.ts` (Single Source of Truth fuer `/hilfe`) |

## 2. Zeitmodell-Engine

### 2.1 Datenmodell

| Tabelle | Inhalt |
|---|---|
| `zeitmodelle` | `name` (unique je Mandant), `typ` CHECK (`woche|monat|jahr|saison|gleitzeit`), `konfiguration` JSONB (muss Objekt sein), `is_active` |
| `mitarbeiter_zeitmodelle` | Zuweisung Mitarbeiter↔Modell mit `gueltig_von`/`gueltig_bis` (NULL = offen), `grund` (GoBD-Nachweis, nicht leer), `angelegt_von` |

Ueberschneidungsschutz: MS-4-Trigger
`zeitfenster_ueberschneidung_verhindern` ist in der Migration auf
`(tenant_id, mitarbeiter_id)` von `mitarbeiter_zeitmodelle` angehaengt
(gesichert per `pg_proc`-Existenzpruefung). Ein Mitarbeiter hat zu jedem
Stichtag hoechstens ein gueltiges Modell.

### 2.2 Modell-Typen & Konfiguration (`pruefe_konfiguration`)

| Typ | Pflichtfelder | Optionen | Grenzen |
|---|---|---|---|
| `woche` | `soll_wochenstunden`, `arbeitstage` | `tagesstunden` | 0 < h ≤ 60 |
| `monat` | `soll_monatsstunden` | – | h ≤ 300 |
| `jahr` | `soll_jahresstunden` | – | h ≤ 3000 |
| `saison` | `sommer_wochenstunden`, `winter_wochenstunden`, `sommer_von`, `sommer_bis`, `arbeitstage` | – | `MM-DD`, Sommer muss nach Winter-Ende enden (Validierung im Service) |
| `gleitzeit` | `rahmenzeit_von`, `rahmenzeit_bis`, `kernzeit_von`, `kernzeit_bis`, `arbeitstage`, `soll_wochenstunden` | `kernzeit_tage` | `HH:MM`, Kern ⊆ Rahmen |

`arbeitstage` nutzt die Wochentag-Codes `mo di mi do fr sa so`
(`app/models/arbeitszeitkalender.py: WOCHENTAGE`). Ungueltige Konfiguration
→ 422 mit Feldnamen.

### 2.3 API-Kontrakte (`/api/v1/zeitmodelle`, Admin)

| Endpunkt | Verhalten |
|---|---|
| `GET /` | Modelle des Mandanten |
| `POST /` | Anlegen (Konfig-Validierung, 422 bei Verstoß) |
| `PUT /{modell_id}` / `DELETE /{modell_id}` | Mandanten-scoped |
| `GET /{modell_id}/zuweisungen` | Zuweisungsliste |
| `POST /{modell_id}/zuweisungen` | Anlegen; Overlap → 400 (DB-Trigger) |
| `GET /prognose?mitarbeiter_id&von&bis` | Soll-Stunden aus den im Zeitraum gueltigen Zuweisungen (Teilzeitraeume anteilig) |

### 2.4 Entkopplung vom Tenant-Kalender

Die starre `unique(tenant_id)`-Bindung auf `arbeitszeitkalender` faellt.
Soll-Zeiten kommen kuenftig pro Mitarbeiter aus dem zugewiesenen Modell; der
Tenant-Kalender bleibt als **Fallback** bestehen (MS 8/9 entschieden dort
die Prioritaet: Mitarbeiter-Zuweisung vor Mandanten-Kalender).

### 2.5 Frontend

- `ZeitmodellePage` (`/zeitmodelle`, Admin, Nav-Eintrag „Zeitmodelle"):
  Modell-Liste, Formular mit typ-abhaengigen Feldern (spiegelt 2.2),
  Zuweisungs-Panel je Modell (UUID-Eingabe wie im Vier-Augen-Formular,
  Backend kennt keinen Mitarbeiter-Listen-Endpoint fuer dieses UI),
  Overlap-400 wird als Fehlermeldung angezeigt, Soll-Stunden-Prognose.
- Hilfe: Modul-Guide „Zeitmodelle" + FAQ in `helpContent.ts`.

## 3. feiertage.py — Export fuer MS 9/10

`app/services/feiertage.py` (ohne DB-Zugriff, rein funktionale API):

| Funktion | Semantik |
|---|---|
| `feiertage_bundesland(jahr, bundesland)` | Alle Feiertage eines Jahres je Bundesland als `dict[date, str]` (inkl. Ostersonntag-Berechnung) |
| `ist_feiertag(datum, bundesland)` | Feiertagsname oder None |
| `ist_halber_feiertag(datum)` | Heiligabend/Silvester (halbtags) |
| `ist_betriebsferien(zeitraeume, datum)` | Mandanten-Betriebsferien-Check |

MS 9 (Kalender) und MS 10 (Kapazitaets-Uebersicht) bauen darauf auf: Feiertag
+ Wochenende + Zeitmodell-Arbeitstage ergeben den Sollstunden-Tagessatz.
Einheit gem. Orchestrator-Live-Umsteuerung (2026-12-08): Backoffice-Rollen
(admin, sachbearbeiter_lohn, projektleiter, pruefer_readonly) behalten
`erfasst_eigene_zeit = false` — Kapazitaet dieser Rollen wird nicht aus
Stempeldaten abgeleitet.

## 4. Migration & Rollout

- Revision `i1a2b3c4d5e6` (down: `h1a2b3c4d5e6`), idempotente DDL
  (`IF NOT EXISTS`), Downgrade raeumt Tabellen/Policy-Spalten und stellt den
  Kalender-Unique wieder her (nur fuer leere Tabellen garantiert).
- Rollout-Reihenfolge: Migration deployen → Policy je Mandant auf der
  Einstellungs-Seite aktivieren → Pflicht-Rollen melden sich einmal durch
  das Forced Setup. Kein Migrationsschritt aktiviert die Pflicht global.

## 5. Testabdeckung (Stand dieser Spec)

| Ebene | Ergebnis |
|---|---|
| Backend Full-Pytest | 1109 passed / 70 skipped / 3 deselected (Skips sind bestehende, dokumentierte Marker) |
| TOTP RFC-6238-Vektoren, MFA-Policy, Zeitmodell-Engine (Unit) | gruen |
| MFA-Flow + Zeitmodell-API (Integration, idempotent) | gruen |
| Frontend `tsc`/`vite build`/`check-css` | gruen |
| Frontend ESLint (`--max-warnings 0`) | gruen |
| Frontend vitest | 82 Tests / 15 Dateien gruen |
| Playwright Visual-Proof (desktop + mobil) | 8/8 gruen; Screenshots `frontend/test-results/visual/ms7-*.png` |

## 6. Offene Punkte (Folge-Meilensteine)

- **MS 8/9**: Tenant-Kalender mit Mitarbeiter-Modellen verschmelzen
  (Prioritaet Zuweisung > Mandanten-Fallback), Feiertagslogik aus
  `feiertage.py` einbinden, KI-Import-Templates.
- **MS 10**: Kapazitaets-Uebersicht (Soll aus Modellen vs. Ist inkl.
  Urlaub/Krank), Bundesland-Schalter auf Mandanten-Einstellungen.
- **Optional**: WebAuthn/Passkeys als zweiter Faktor, MFA-Reset-Info-Mail.
