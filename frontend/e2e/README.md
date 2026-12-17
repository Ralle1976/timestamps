# E2E-Tests (Playwright)

Playwright-Specs gegen den **deployten Stack** (Default:
`http://localhost:5174` bzw. konfigurierte `E2E_BASE_URL`). Es gibt absichtlich keinen
`webServer` — die Tests setzen voraus, dass Frontend + Backend live sind.
Ein neuer Frontend-Stand muss erst deployed werden (Tower-/Server-Deploy),
sonst laufen die Specs gegen den alten Stand.

## Vorbereitung

```bash
cd frontend
npm install
npx playwright install chromium
```

## Umgebung / Credentials

| Variable | Default | Bedeutung |
|---|---|---|
| `E2E_BASE_URL` | `http://localhost:5174` | Ziel-URL (z. B. lokaler Stack `http://localhost:5174` oder Staging/Live-URL) |
| `E2E_ADMIN_EMAIL` | `admin@demo.local` | Testkonto für die Abläufe (Tenant `demo`) |
| `E2E_ADMIN_PASSWORD` | — (kein Default) | **Pflicht** — Specs mit Login skippen ohne dieses Env. Nie committen. |
| `E2E_SETTINGS_EMAIL` | — | zweites Wegwerf-Konto **mit Admin-Rolle** (Einstellungen-Seite) |
| `E2E_SETTINGS_PASSWORD` | — | dazu; ohne beide überspringen die Einstellungen-Tests |

**Empfohlen: Wegwerf-Testkonten statt Admin.** `backend/scripts/e2e_user.py`
legt zwei Konten an und deaktiviert sie wieder: `e2e@demo.local` (Rolle
Mitarbeiter) für die Abläufe und `e2e-admin@demo.local` (Rolle Admin) für die
Admin-Seiten, beide mit demselben Passwort. So verlässt das echte Admin-Passwort
den Server für Browser-Tests nie. Auf dem Server als DB-Owner ausführen:

```bash
E2E_USER_PASSWORD='<zufällig erzeugt>' python scripts/e2e_user.py create
E2E_ADMIN_EMAIL=e2e@demo.local E2E_ADMIN_PASSWORD='<dasselbe>' \
E2E_SETTINGS_EMAIL=e2e-admin@demo.local E2E_SETTINGS_PASSWORD='<dasselbe>' npm run test:e2e
python scripts/e2e_user.py deactivate
```

```bash
# Beispiel (Git Bash):
export E2E_ADMIN_PASSWORD='...'   # nie committen
npx playwright test
```

## Login-Budget (Rate Limit)

Das Backend erlaubt **5 Logins pro Minute und Client**. Deshalb meldet sich
`e2e/global-setup.ts` einmal real an und speichert die Sitzung nach
`e2e/.auth/state.json` (gitignored, enthält Tokens); alle Specs außer
`auth.spec.ts` nutzen diese Sitzung. Nur der Auth-Spec (3 Logins) und der
Rate-Limit-Spec melden sich selbst an — zusammen mit dem Setup maximal 5 pro
Lauf. Der Login-Helper wartet bei einem 429 eine Minute und versucht es einmal
erneut.

## Ausführen

```bash
npm run test:e2e        # = npx playwright test
npm run test:e2e:ui     # Playwright UI Mode (Step-Debugging)
npx playwright test e2e/smoke.spec.ts            # nur Smoke
npx playwright test e2e/zeiterfassung.spec.ts    # nur Stempel-/Storno-Flow
npx playwright show-report                        # HTML-Report nach Lauf
```

## Specs

| Spec | Deckt ab |
|---|---|
| `smoke.spec.ts` | Live-URL + Titel, `/health` 200, Login-Page sichtbar, **Design geladen** (Stylesheet verarbeitet, >100 Regeln + berechneter Stil) |
| `auth.spec.ts` | Login korrekt/falsch (401-Fehlermeldung), Logout, Protected-Route-Redirect |
| `zeiterfassung.spec.ts` | kommen/pause_start/pause_ende/gehen stempeln, History, Storno mit Grund (min 5 Zeichen, ConfirmDialog), stornierter Eintrag verschwindet aus History |
| `antraege.spec.ts` | Krankmeldung → Badge `Angezeigt` (§5 EFZG), Urlaubsantrag → Badge `Offen` + Cleanup via Zurückziehen |
| `reset.spec.ts` | `/passwort-vergessen` generische Erfolgsmeldung (kein Enumeration), `/passwort-reset` ohne Token → Ungültiger-Link |
| `ratelimit.spec.ts` | Nach zu vielen Fehlanmeldungen zeigt das Formular „Zu viele Anfragen …" statt des rohen Axios-Texts |
| `settings.spec.ts` | Einstellungen-Seite als Admin (Projekt `chromium-admin`): Seite und Navigation, deutscher Hinweis bei ungültigem Servernamen, Mindestlohn speichern und zurücksetzen, Test-E-Mail gegen den aktiven Mailserver (bei leerem Formular) |
| `zugriff.spec.ts` | Mitarbeiter: kein „Einstellungen"-Link, `/einstellungen` → „Zugriff verweigert" |

Selektoren sind gegen die echten Komponenten verifiziert (Labels,
`aria-label`, Rollen); die visuellen Specs unten nutzen zusätzlich `data-testid`.

### Visuelle Specs (Mock-API, ohne Backend)

`e2e/visual/*.visual.spec.ts` laufen mit eigener Config gegen einen lokal
gestarteten Dev-Server. Alle API-Antworten werden im Browser-Kontext gemockt —
kein Login, kein Rate-Limit-Budget, keine Testdaten, kein Produktivsystem:

```bash
VISUAL_PORT=5211 npx playwright test -c playwright.visual.config.ts \
  e2e/visual/quick-stamp-dial-gate.visual.spec.ts --project=desktop
```

| Spec | Deckt ab |
|---|---|---|
| `quick-stamp-dial-gate.visual.spec.ts` | Schnellwahl-Kreis folgt dem Stempel-Gate (#94). Geführter Tagesablauf Kommen → Pause → Pause Ende → Dienstgang → Feierabend ohne einen einzigen `422`; ArbZG-§5-Ruhezeit (keine Arbeitsaufnahme, Feierabend bleibt, Überzeile nennt den Grund); Landscape-Dock. Die Mock-API in `fixtures/quickStampDial.ts` bildet beide Server-Gates nach (`_ERLAUBTE_FOLGETYPEN`, Ruhezeit) und protokolliert gesendete wie abgelehnte Stempel. `fixtures/quickStampDialGeometry.ts` liest die Boxen des geöffneten Kreises (Punkte, Zahnrad, Labels, Überzeile) und prüft Tippfläche (≥ 44 px), Viewport-Kontainment und Paar-Überlappung — auf Desktop, Smartphone und Landscape. |

Die Beweisbilder landen standardmäßig in `test-results/visual/` (gitignored,
wird bei jedem Lauf geleert). Mit `QA94_SHOT_DIR=visual-proof/qa-94-schnellwahl-stempelfolge`
schreibt die Spec direkt in den versionierten Nachweis-Ordner.

## Visuelle Beweise (`e2e-visual/`)

Die Specs unter `e2e-visual/` laufen gegen den Vite-Dev-Server mit gemockter
API (Projekte `desktop` und `mobil`, `playwright.visual.config.ts`) und legen
ihre Fotos nach `visual-proof/`. Wo eine Änderung Layout berührt, misst ein
Helfer die Geometrie der Seite (Überlappung, Clipping, Knopfhöhe).

```bash
VISUAL_PORT=5292 npx playwright test -c playwright.visual.config.ts \
  e2e-visual/fix-92-stempelfolge-fenster.spec.ts --reporter=list
```

| Spec | Deckt ab |
|---|---|
| `fix-92-stempelfolge-fenster.spec.ts` | #92: Stempelkarte, Kopfleiste und Cockpit zeigen den Status des Stempelfolge-Gates; geführter Stempelweg (Arbeit starten → Pause → Feierabend) trotz altem offenem Stempel, Nachtschicht über Mitternacht; Geometrie der Stempelkarte auf Desktop und Smartphone |

## Test-Daten & Cleanup (wichtig)

Die Specs laufen mit echten Credentials gegen echten Datenbestand:

- **Zeit-Einträge:** Stempeln erzeugt echte Einträge. Der Spec storniert nur
  den neuesten `gehen`-Eintrag (Nachweis des Storno-Flows). `kommen`- und
  Pausen-Einträge **bleiben im Tenant** — Storno-statt-DELETE ist der
  GoBD-Contract, physisches Löschen existiert bewusst nicht.
- **Krankmeldung:** bleibt dauerhaft im Tenant (Contract: krank kann nicht
  zurückgezogen werden, approve/withdraw → 409).
- **Urlaubsantrag:** wird am Testende zurückgezogen (hinterlässt sonst
  offene Arbeit für Genehmiger).

Läuft man mit dem Wegwerf-Testkonto (siehe oben), bleiben diese Spuren in
dessen eigener Historie statt in der des Admins.

**Stempel-Ablauf und Ruhezeit (ArbZG §5):** das Backend blockiert ein `kommen`
für 11 Stunden nach dem letzten `gehen`. Der Spec darf deshalb nicht „ausstempeln
und sofort wieder einstempeln". Er stempelt `kommen` nur, wenn kein Stempel-Button
„Gehen" anbietet (keine offene Schicht), und setzt sonst die offene Schicht fort
(Pause → Pause-Ende → Gehen → Storno). Nach jedem Lauf ist die Schicht dadurch
wieder offen. Steht das Konto trotzdem ausgestempelt (z. B. von einem älteren
Lauf), lässt sich das `gehen` per API mit Grund stornieren — die Schicht ist dann
wieder offen.

**Zwei Läufe direkt hintereinander:** das Login-Budget (5 pro Minute) ist durch
den vorigen Lauf aufgebraucht. Der Global-Setup wartet bei 429 eine Minute und
versucht es erneut — der zweite Lauf dauert dann etwa 1,4 Minuten.

## Konfiguration

`playwright.config.ts`: `workers: 1` (geteilter Test-Account, globaler
Stempel-Status — parallele Worker würden sich raced), `retries: 1`,
Trace `on-first-retry`, HTML-Report in `playwright-report/` (gitignored,
genauso `test-results/`).
