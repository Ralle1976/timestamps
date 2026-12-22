# E2E-Tests (Playwright)

Playwright-Specs gegen den **deployten Stack** (Default:
`http://localhost:5174` bzw. konfigurierte `E2E_BASE_URL`). Es gibt absichtlich keinen
`webServer` — die Tests setzen voraus, dass Frontend + Backend live sind.
Ein neuer Frontend-Stand muss erst deployed werden (Tower-/Server-Deploy),
sonst laufen die Specs gegen den alten Stand. Nur der Smoke braucht weder
Testkonto noch Deploy: er läuft auch gegen einen lokalen Stack (Rezept unten).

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
| `E2E_ADMIN_PASSWORD` | — (kein Default) | **Pflicht für die Projekte mit Login** — das Setup-Projekt und diese Specs skippen ohne dieses Env; der Smoke braucht keins. Nie committen. |
| `E2E_SETTINGS_EMAIL` | — | zweites Wegwerf-Konto **mit Admin-Rolle** (Einstellungen-Seite) |
| `E2E_SETTINGS_PASSWORD` | — | dazu; ohne beide überspringen die Einstellungen-Tests |
| `E2E_CHANNEL` | — (Playwright-Chromium) | `chrome` = alle Projekte im installierten Google Chrome statt im mitgelieferten Chromium |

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

**Urlaubskonto der Reise.** Die Reise „Urlaubsantrag stellen und zurückziehen"
(`antraege.spec.ts`) braucht ein Urlaubskonto des Mitarbeiterkontos für die
Jahre des Antragszeitraums (nächster Montag bis Freitag; am Jahreswechsel zwei
Jahre). `e2e_user.py create` legt es mit an (30 Tage, laufendes und folgendes
Jahr; ein vorhandenes Konto bleibt). Ohne Konto bleibt die Reise rot – das
Backend antwortet dann 400 „Kein Urlaubskonto für Jahr … vorhanden. Bitte Konto
anlegen lassen."

```bash
# Beispiel (Git Bash):
export E2E_ADMIN_PASSWORD='...'   # nie committen
npx playwright test
```

## Login-Budget (Rate Limit)

Das Backend erlaubt **5 Logins pro Minute und Client**. Deshalb meldet sich
das Setup-Projekt `setup` (`e2e/auth.setup.ts`) einmal real an und speichert
die Sitzung nach `e2e/.auth/state.json` (gitignored, enthält Tokens); die
Projekte `chromium` und `chromium-admin` hängen an ihm (`dependencies`) und
nutzen diese Sitzung. Playwright führt das Setup nur aus, wenn eines dieser
Projekte Tests im Lauf hat: Ein Smoke-Lauf allein startet es nicht – er meldet
sich nie an, auch nicht bei gesetztem `E2E_ADMIN_PASSWORD` –, und ein falsches
Passwort oder ein verbrauchtes Budget kann den Smoke nicht stoppen. Nur der
Auth-Spec (3 Logins) und der Rate-Limit-Spec melden sich selbst an — zusammen
mit dem Setup maximal 5 pro Lauf. Der Login-Helper wartet bei einem 429 eine
Minute und versucht es einmal erneut.

## Ausführen

```bash
npm run test:e2e        # = npx playwright test
npm run test:e2e:ui     # Playwright UI Mode (Step-Debugging)
npx playwright test e2e/smoke.spec.ts            # nur Smoke: Desktop + Pixel 7, ohne Testkonto
E2E_CHANNEL=chrome npx playwright test e2e/smoke.spec.ts   # dieselben Läufe im installierten Google Chrome
npx playwright test e2e/zeiterfassung.spec.ts    # nur Stempel-/Storno-Flow
npx playwright show-report                        # HTML-Report nach Lauf
```

## Smoke gegen einen lokalen Stack (#258)

Der Smoke ist das Gate für Desktop **und** Smartphone. Er läuft gegen einen
Stack auf dem eigenen Rechner – ohne Produktivsystem, ohne Testkonto:

```bash
# 1. Backend gegen eine lokale Testdatenbank (aus backend)
DATABASE_URL='postgresql+asyncpg://<nutzer>:<kennwort>@127.0.0.1:<port>/<test-db>' \
JWT_SECRET='<platzhalter>' ENVIRONMENT=development \
  python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# 2. Frontend wie im Image bauen (leeres VITE_API_BASE_URL = API auf dem eigenen
#    Ursprung) und ausliefern; vite preview reicht /api und /health an
#    localhost:8000 durch, wie es Vhost und Caddyfile tun
VITE_API_BASE_URL="" npm run build
npx vite preview --host 127.0.0.1 --port 5174 --strictPort
# 3. Smoke, einmal im mitgelieferten Chromium und einmal im installierten Chrome
npx playwright test e2e/smoke.spec.ts
E2E_CHANNEL=chrome npx playwright test e2e/smoke.spec.ts
```

Der Smoke liest `/health` als 200 ohne HTML: Vhost, Caddy und `vite preview`
leiten den Pfad ans Backend, das Frontend-nginx der Container-Auslieferung
beantwortet ihn statisch mit `OK`. Reichte der Preview den Pfad nicht durch,
antwortete die SPA mit ihrer Seite — genau diesen blinden 200 verwirft der Test.

Jeder Lauf legt das Bild der Login-Seite unter
`test-results/*-desktop-smoke/login-page.png` und
`test-results/*-mobile-smoke/login-page.png` ab.

## Specs

| Spec | Deckt ab |
|---|---|
| `smoke.spec.ts` | Live-URL + Titel, `/health` 200 und keine Seite (der Web-Host allein beantwortet ihn), Backend antwortet unter `/api` (`/api/health` und eine App-Route ohne Sitzung; der Build ruft das Backend unter `/api/v1`), Login-Page sichtbar und ohne seitlichen Überlauf, **Design geladen** (Stylesheet verarbeitet, >100 Regeln) und **Radius je UI-Variante** (#258): „Anmelden" trägt bei `rounded-md` den Wert einer Tabelle im Spec – 10 px bei `saas_modern`, 4 px bei `leitstand_kompakt`, 6 px bei `kontrast_barrierefrei`, je 6 px bei `werkbank_klar` und `brushed_graphite`. Abgemeldet zeigt die Login-Seite immer `saas_modern` (das Branding eines Mandanten kommt mit der Anmeldung); die übrigen Varianten schaltet ein zweiter Test am Attribut `data-ui-variant` um. Läuft abgemeldet in den Projekten `desktop-smoke` und `mobile-smoke` (Pixel 7) |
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
| `urlaubskonto-halbtage.visual.spec.ts` | #226: Halbe Tage sind die kleinste Einheit der Urlaubskonten – Anlage mit Vierteltagen (30,25 / 0,75) bleibt im Formular (kein `POST`), Übertrag allein (0,75) ebenso, halbe Tage (28,5 / 3,5) gehen unverändert raus; Bearbeitung mit 30,3 bleibt im Formular, 32,5 / 4,5 werden gespeichert; antwortet die API mit ihrer `422`, steht der deutsche Text ohne den Präfix „Value error, “ im Formular. Misst in Hell und Dunkel die Anordnung (Meldung über den Feldern, Knopf darunter, keine paarweise Überlappung, nichts beschnitten oder verdeckt, kein Seitenüberlauf) und schreibt die Werte nach `test-results/visual/urlaubskonto-226-layout-*.json`. Mock-API aus `ms12.mock.ts`; `POST`/`PATCH` werden aufgezeichnet. |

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
| `fix-122-jahresfeld-422.spec.ts` | #122: Jahresfeld auf Urlaubskonto, Abwesenheiten und Monatsabschluss – Leeren löst keine Anfrage aus, ein neues Jahr lädt erst als vollständiges Jahr (2000–2100), Verlassen stellt das letzte Jahr her; die englischen `422`-Texte von Pydantic erscheinen auf Deutsch (Ledger-Formular), ein `500` beim Jahreswechsel räumt den alten Stand ab. Die Mock-API in `fix-122-fixtures.ts` bildet die Jahres-Validierung der Router nach und protokolliert jede Anfrage mit ihrem `jahr`. |
| `e2e-visual/urlaubskonto-fenster-issue117.spec.ts` | #117: Beschäftigungsfenster der Urlaubskonten folgt dem Mitarbeiterstamm – geführter Weg aus Austritt im Drawer (Datum), Wiedereintritt, erneutem Austritt, Korrektur am Konto und Konto-Anlage ohne Datum; dazu der Race-Fall „Inaktive zeigen“ zweimal schnell hintereinander. Die Mock-API in `urlaubskonto-fenster-issue117-fixtures.ts` antwortet mit einem Mitschnitt des echten Backends (`…-daten.ts`); `ISSUE117_OHNE_SYNC=1` antwortet wie vor dem Fix, `TIMESTAMPS_E2E_TOKEN` schaltet auf das echte Backend durch. |
| `urlaubskonto-zeitraum-issue120.spec.ts` | #120: Umgekehrter Zeitraum in der Kollisionsprüfung – Hinweis direkt im Prüf-Kasten, keine Anfrage; „Keine Kollisionen“ und Serverfehler gehören zum geprüften Zeitraum, überholte Antworten bleiben außen vor. Die Mock-API in `urlaubskonto-zeitraum-issue120-fixtures.ts` bildet die Zeitraum-Regel nach und protokolliert jede Anfrage. |
| `urlaubskonto-vertreter-issue215.spec.ts` | #215: Die Kollisionsprüfung listet die Vertretung aus dem Urlaubskonto mit „Ihr Vertreter“ zuerst, obwohl sie in keiner Kolonne steht; die Hilfe „Urlaubskonto“ beschreibt diese Richtung. Geometrie von Prüfabschnitt und Hilfe-Karte auf Desktop und Smartphone. Teilt sich die Mock-API des #120-Specs; die Regel selbst prüfen die Backend-Tests. |
| `e2e-visual/urlaubskonto-vorjahr-issue225.spec.ts` | #225: Konten abgeschlossener Jahre zählen ihren Übertrag bis Jahresende – geführter Weg als Admin (Jahr der Seite aufs Vorjahr → die Zeile von Nina geht von 15 auf 20 Tage → Bearbeiten → Änderungen speichern → zurück ins laufende Jahr) und als Nina die eigene Karte fürs Vorjahr (20 + 5 − 5 = 20; Kontrast und Verdeckung gemessen bei 1440 px, 1024 px, Pixel 7 und 390 px). Die Mock-API in `urlaubskonto-vorjahr-issue225-fixtures.ts` antwortet mit einem Mitschnitt des echten Backends (`…-daten.ts`); `ISSUE225_MIT_HEUTE=1` antwortet wie vor dem Fix, `TIMESTAMPS_E2E_TOKEN` und `TIMESTAMPS_E2E_TOKEN_MITARBEITER` schalten auf das echte Backend durch – dort muss `VITE_API_BASE_URL` auf den Dev-Server und `VITE_API_URL` auf das Backend zeigen (Aufruf im Nachweis `docs/qa/urlaubskonto-vorjahr-225/job-mxsuy3cz-074fe2`). |
| `e2e-visual/urlaubskonto-kollision-issue214.spec.ts` | #214: Kollisionsliste nennt den Grund statt der Kennung – geführter Weg über die Zeitraum-Prüfung auf `/urlaubskonto` und „Team-Kollisionen“ im Prüf-Panel (`/antraege`); je Fläche hell und dunkel, Desktop & Mobil, an zwei Breiten gemessen (fettes Namensfeld, Kontrast, Verdeckung, seitlicher Überlauf). Die Mock-API in `urlaubskonto-kollision-issue214-fixtures.ts` antwortet wie nach dem Fix; `ISSUE214_ALT=1` antwortet wie vor dem Fix (Kennung als Name), `TIMESTAMPS_E2E_TOKEN` schaltet auf das echte Backend durch – dort reproduziert der Weg den Fall nur bis zum Stand vor `#216`: Seitdem listet die Prüfung die fremde Person als Kolonnenmitglied nicht mehr (eine Antwort mit nur „Kim Kollegin“); den Grund für Einträge ohne Stammsatz im eigenen Mandanten prüfen die Backend-Tests (`tests/integration/test_urlaubskonten_kollision.py`). |
| `e2e-visual/urlaubskonto-vertreter-222.spec.ts` | #222: Ein ausgeschiedener Vertreter bleibt sichtbar und wird so gespeichert, wie er gewählt ist – geführter Weg als Admin auf `/urlaubskonto`: Die Zeile von Nina nennt „Vertreter: Ben Bande (ausgeschieden)“, das Anlageformular führt Ben nicht mehr, „Bearbeiten“ zeigt ihn als erste Wahl „Ben Bande (ausgeschieden)“; Speichern unverändert sendet Ben, Tom Teilzeit sendet Tom, „— kein Vertreter —“ sendet `null` und nimmt die Zeile weg. Dazu Kontrast, Verdeckung, Box im Bildschirm und Seitenbreite der Vertreterzeile, des Zusatzes, des Selects und der Speichern-Schaltfläche bei 1440 px, 1024 px, Pixel 7 und 390 px sowie der Hilfe-Karte. Die Mock-API in `urlaubskonto-vertreter-222-fixtures.ts` antwortet mit einem Mitschnitt des echten Backends (`…-daten.ts`); `ISSUE222_VOR_DEM_FIX=1` antwortet ohne `vertreter_name`/`vertreter_aktiv` wie vor dem Fix, `TIMESTAMPS_E2E_TOKEN` schaltet auf das echte Backend durch – dort muss `VITE_API_BASE_URL` auf den Dev-Server und `VITE_API_URL` auf das Backend zeigen, und die Datenbank einmal mit `live_stack.py vorbereiten` gesetzt sein (Aufruf im Nachweis `docs/qa/urlaubskonto-vertreter-ausgeschieden-222/job-mxt74nzs-f28d38`); `startzustand` im Fixture setzt Ninas Konto vor jedem Test auf Ben zurück, darum reicht ein Seed für beide Projekte. |
| `issue219-symbol-abstand.spec.ts` | #219: Luft zwischen Symbol und Beschriftung, im DOM gemessen (4–8 px; Messhelfer `issue219-helfer.ts`), in „Zeitraum prüfen“, „Löschen“, „Betriebsferien anlegen“, den Umschalt-Knöpfen des Abwesenheitskatalogs, den Statuszeilen des Monatsabschlusses, den Zeitraum-, Filter- und Export-Knöpfen und dem „Σ“ der Spaltenwahl im Wunschbericht sowie den Zeitraum-Knöpfen der Forensik-Zeitachse; geht die Abläufe dabei bis zum Ende (Kollisionsliste, Betriebsferien anlegen und löschen, Katalog umschalten, Periode wechseln, Zeitraum verschieben und zurück, Wunschbericht bis zum Ergebnis, Forensik-Liste lädt neu). Die Mock-API in `issue219-fixtures.ts` liefert Admin-Konto, Katalog, Betriebsferien und Periode-Cockpit; Wunschbericht und Forensik laufen über die allgemeine Mock-API von `wave11-fixtures.ts`. |
| `antraege-genehmigen-dialog-issue218.spec.ts` | #218: Die Rückfrage vor „Genehmigen“ auf `/antraege` deckt das Fenster statt der Prüf-Karte – geführter Weg (Antrag mit Warnhinweisen → Dialog → Tab bleibt im Dialog → Seite hinter dem Dialog sperrt → Escape → Abbrechen → Genehmigen mit zurückgehaltener Antwort → nächster Antrag → Dialog ohne Warnhinweise), je Desktop und Pixel 7. Der Helfer `antraege-genehmigen-dialog-issue218-geometrie.ts` misst Overlay, Dialogfläche und Titel, prüft die vier Fensterecken und die Titelmitte per `elementFromPoint`, Fokus und Knopfhöhen. Die Mock-API in `antraege-genehmigen-dialog-issue218-fixtures.ts` setzt auf die des #127-Specs auf, schaltet das Design auf `saas_modern` (nur dort trägt die Karte `backdrop-filter`) und hält die Antwort auf `approve` zurück, um den Ladezustand zu prüfen. |
| `gps-freigabe-ueber-rueckfrage-issue218.spec.ts` | #218 (Geschwister): „Buchung wechseln?“ bleibt offen und gesperrt, während die GPS-Freigabe gefragt wird – die Freigabe liegt über der Rückfrage. Gemessen wird die Lage im Dokument (beide Overlays direkt unter `<body>`, die Freigabe nach der Rückfrage) und die Treffbarkeit von „Überspringen“ per `elementFromPoint`; Tab erreicht die Freigabe, nach „Überspringen“ geht der Wechsel durch (genau ein `umstempeln`-Aufruf). Je Desktop und Pixel 7; Mock-API aus `e2e/visual/fixtures/notizEditorKundenrelevant.ts`, die GPS-Richtlinie für diesen Lauf eingeschaltet. |
| `urlaubskonto-namensspalte-issue230.spec.ts` | #230: Die Namensspalte der Kontenliste „Urlaubskonten aller Mitarbeiter“ klebt beim waagerechten Scrollen – im DOM gemessen (Messhelfer `messe` in `urlaubskonto-namensspalte-issue230-fixtures.ts`: Bounding-Boxes, `elementFromPoint`, berechneter Hintergrund), auf Desktop und Smartphone, hell und dunkel, dazu 360 px; geht den Ablauf bis zum Ende (nach rechts scrollen → Ehemaligen bearbeiten → Anspruch ändern → speichern → neuen Stand in der Zeile lesen) und prüft den Kopf beim Senkrecht-Scrollen. Die Mock-API liefert 13 Konten (vier Zeilen aus `fix-125-urlaubskonto-format-fixtures.ts`, neun Kolonnen) und bildet `PATCH /urlaubskonten/{id}` zustandsbehaftet nach. |
| `auth-sitzungspruefung-issue237.spec.ts` | #237: Sitzungsprüfung bei API-Ausfall – geführter Weg als Admin: `/cockpit` öffnen, während der Server nicht erreichbar ist → Hinweis „Anmeldung konnte nicht geprüft werden“ mit „Erneut versuchen“, Anmeldung und Tokens bleiben → erneut bei weiter fehlendem Server → Server zurück → „Erneut versuchen“ → Cockpit ohne neuen Login → Neuladen ohne Hinweis. Varianten: nur `/auth/me` antwortet `500`; abgelaufenes Access-Token, der anschließende Refresh scheitert vorübergehend; eine `401` beendet die Sitzung weiterhin; Altlast (Tokens ohne gespeicherte Anmeldung) online und bei Ausfall; die App über `/` geöffnet, mit und ohne gespeicherte Anmeldung, auch während eine Anfrage hängt; laufende Sitzung bleibt bei Ausfall auf der Seite (nur Desktop). Der Helfer `auth-sitzungspruefung-issue237-nachweis.ts` misst Lage, Knopfhöhe, Kontrast und seitlichen Überlauf der Hinweiskarte auf Desktop (hell) und Pixel 7 (dunkel). Die Mock-API in `auth-sitzungspruefung-issue237-fixtures.ts` kennt die Lagen `online`, `ausfall` (keine Antwort) und `{ me, refresh }` (`refresh: 'ausfall'` lässt den Refresh ohne Antwort); `haengt` in `sitzungEinrichten` hält einzelne Pfade ohne Antwort und legt den Cache des Mandanten-Brandings an, wie ihn ein zurückkehrender Nutzer hat – sonst stünde nach einem Ausfall beim Öffnen das Standarddesign. Die Läufe der Spec gehen gegen den Dev-Server (`VISUAL_PORT=5xxx`) und gegen den Produktions-Preview-Build (`VISUAL_SERVER=preview`). |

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
wieder offen. Die Stempelkarte zeigt „Kommen", bis der Store die Antwort von
`GET /zeiterfassung/meine/status` verarbeitet hat (die Seite fragt den Endpunkt
zweimal). Der Spec wartet deshalb auf den Button, der zum Status des Servers
gehört, sonst würde ein zweiter Lauf in derselben offenen Schicht auf den
Standardwert klicken statt die Schicht fortzusetzen.

**Zwei Läufe direkt hintereinander:** das Login-Budget (5 pro Minute) ist durch
den vorigen Lauf aufgebraucht. Das Setup-Projekt wartet bei 429 eine Minute und
versucht es erneut — der zweite Lauf dauert dann etwa 1,4 Minuten.

## Konfiguration

`playwright.config.ts`: `workers: 1` (geteilter Test-Account, globaler
Stempel-Status — parallele Worker würden sich raced), `retries: 1`,
Trace `on-first-retry`, HTML-Report in `playwright-report/` (gitignored,
genauso `test-results/`).

Projekte: `setup` (`e2e/auth.setup.ts`: die eine Anmeldung, nur wenn
`chromium` oder `chromium-admin` im Lauf sind); `desktop-smoke` und
`mobile-smoke` (Pixel 7, 412 × 915) führen nur `smoke.spec.ts` aus, abgemeldet
und ohne Testkonto; `chromium-auth` (das Login-Formular, immer abgemeldet),
`chromium` (Abläufe des Mitarbeiterkontos) und `chromium-admin`
(Einstellungen) nutzen die gespeicherten Sitzungen. `E2E_CHANNEL=chrome` legt
alle Projekte auf das installierte Google Chrome um.
