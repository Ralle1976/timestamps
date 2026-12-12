# Käufer-Veto-Prüfung MS 10 — TimeStamps vs. 123erfasst / Clockodo

**Datum:** 2026-12-08
**Meilenstein:** MS 10 (TimeStamps v2, Welle 2) — Leitstand-UX, A4/A3-Druck,
DSGVO-Zweitmonitor
**Ergebnis: PASS** — kein Käufer-Veto gegen TimeStamps. `123erfasst` ist der
ernsthafte Wettbewerber (eigene Plantafel + Geräte-Modul); `Clockodo` fällt im
geprüften Leitstand-Szenario durch (keine Plantafel/Schichtplanung). TimeStamps
gewinnt die Entscheidung über den **serverseitig erzwungenen DSGVO-Monitor**,
den **Aushang-Druck** und **Barrierefreiheit/Selbst-Hosting** — nicht über
„die anderen können das nicht".

---

## 1. Prüffrage

Ein Handwerksbetrieb-Käufer vergleicht TimeStamps mit `123erfasst` und
`Clockodo` für das Kern-Szenario:

> „Wochen-/Schicht-Leitstand im Büro und auf der Baustelle: Einsätze planen,
> filtern, als Aushang drucken und auf einem abkoppelbaren Monitor zeigen —
> ohne Krankheitsgründe oder Lohnsätze öffentlich zu machen."

Veto-Kriterium: **Darf der Käufer TimeStamps für dieses Szenario verwerfen?**
Wenn ja: FAIL.

---

## 2. Methodik (ehrlich: was hier beweisbar ist)

- **Backend:** 24 MS-10-Unit-Tests (Board-Konflikte, Filter, Zeitraum-Limit,
  Router-Atomarität, Monitor-Auth, **DSGVO-Leak-Test**) plus die vollständige
  Unit-Suite: **1099 passed, 27 skipped** (`pytest tests/unit`).
- **Frontend:** `tsc --noEmit` sauber, ESLint (MS-10-Dateien, `--max-warnings 0`)
  sauber, Produktions-Build inkl. CSS-Check grün (`npm run build`).
- **UI-Beweis:** Playwright (Headless Chromium) gegen den Vite-Dev-Server,
  Desktop 1440×900 und Mobil (Pixel 7). Die API-Antworten kommen aus
  `frontend/e2e-visual/ms10-fixtures.ts` (formgleich zu
  `planungstafel_schemas.py`), weil auf diesem Node **kein Docker/Postgres**
  verfügbar ist. Die Screenshots zeigen die echten Komponenten — kein Mockup.
- **DSGVO-Beweis am Payload:** Der Leak-Test prüft das serialisierte
  Monitor-JSON auf die verbotenen Begriffe `krank`, `krankheit`, `influenza`,
  `diagnose`, `grund`, `lohn`, `satz`, `urlaub`, `typ_label` — und auf die
  exakte Whitelist der Schlüssel. Ein kranker Mitarbeiter mit Diagnose-Text im
  Antrag erscheint ausschließlich als `label: "Abwesend"`.
- **Kein Prod-Deploy** in diesem Lauf (Auftragsvorgabe).

---

## 3. Evidenz (Screenshots, einzeln per `read_file` geprüft)

| Datei | Zustand | Beobachtung |
|---|---|---|
| `ms10-planer-woche.png` | Wochen-Leitstand, Hell/Status | 6 Mitarbeiter, Kolonnen, Einsätze je Slot, „Krankheit" nur in der Planer-Sicht, Konfliktringe auf Do (Anna) und Mo (Emil), Sonntag schraffiert, Filterzeile (Abteilung/Kolonne/Qualifikation/Maschine/Auftrag/Status/Konflikte) + „Ansicht laden". |
| `ms10-planer-stunde.png` | Zoom „Stunde (0–24)" | 24 Stundenspalten (Spaltenköpfe 00–23), Tag-Blöcke spannen 08–17, Nachtschicht 22–23 sichtbar; keine horizontale Seiten-Verschiebung. |
| `ms10-planer-kontrast.png` | Hochkontrast + Qualifikations-Farbmodus + kompakt | Schwarzer Tabellenrahmen, weiße Schrift, jede Zelle mit Symbol **und** Text („⚙ Kranführer", „⚙ Elektriker", „⚙ Ohne") — Farbe allein trägt keine Information. |
| `ms10-planer-mobil.png` | Mobil (Pixel 7) | Kopf, Filter und Tabelle nutzbar; die Tabelle scrollt nur im eigenen Container, `window.scrollX` bleibt 0 (Test-Assertion). |
| `ms10-druck-a4.png` | A4 Querformat, alle vier Dokumente | Wochen-Einsatzplan, Baustellen-Besetzung, Maschinen-Belegung, 4-Schicht-Plan; Kopfzeile „Ohne Lohn-/Kostensätze"; Abwesenheiten im Wochenplan nur als „Abwesend". |
| `ms10-druck-a3.png` | A3 Querformat umgeschaltet | `@page { size: A3 landscape }`, gleiche Dokumente, breitere Spalten. |
| `ms10-monitor-pin.png` | Zweitmonitor, Sperrschirm | **Vor** der PIN steht kein Board-Inhalt im DOM (Test-Assertion: „Anna Schmitt" nicht enthalten). |
| `ms10-monitor-live.png` | Zweitmonitor live, DSGVO-maskiert | Nur Name/Kolonne/Slot/Auftrag; Abwesenheiten ausschließlich „⛔ Abwesend"; kein Krankheitsgrund, kein Urlaubstyp, kein Lohn-/Stundensatz (Test-Assertion gegen `Krankheit|Urlaub|Diagnose|Stundensatz|€`). |

Zusätzlich als Regressionstests automatisiert:
`e2e-visual/ms10-visual.spec.ts` (6 passed über Desktop- und Mobil-Projekt).

---

## 4. Was der Monitor technisch wirklich maskiert

Kein UI-Filter, sondern **serverseitige Whitelist**:

- `MonitorBoardResponse` / `MonitorZeileOut` / `MonitorEinsatzOut` /
  `MonitorAbwesenheitOut` kennen die Felder `typ`, `grund`, `notiz`,
  `mitarbeiter_id`, `stundenlohn`, `satz` **nicht**. Der Monitor-Builder
  (`PlanungstafelService.monitor_board`) schreibt Abwesenheiten hart als
  `ABWESEND_LABEL = "Abwesend"`; der Grund wird nie angeladen.
- Auth: `X-Monitor-Token` (SHA-256-Hash in der DB, Klartext nur einmal bei
  Ausstellung, Ablaufdatum, jederzeit revokierbar) **oder** JWT. Kein dritter
  Weg; ungültiges Token → HTTP 401 (eigener Test).
- PIN: bcrypt-Hash in den Tenant-Settings; `/monitor/pin/verify` ist wie der
  Login rate-limited. Die UI verlangt die PIN **vor** dem ersten Board-Aufruf,
  sperrt nach 5 Minuten Inaktivität und entfernt die Daten beim Sperren aus dem
  DOM. Ist kein PIN gesetzt, bleibt der Token-Weg gültig und die UI zeigt einen
  Hinweis (PIN optional, in der Monitor-Verwaltung setzbar).
- Abwesenheiten werden im Monitor nur aus **genehmigten** Anträgen gebaut
  (`list_abwesenheiten`: `status == 'genehmigt'`).

---

## 5. Vergleich & Veto-Entscheid

Legende: ✔ = erfüllt/dokumentiert, ~ = teilweise, ✖ = fehlt,
? = öffentlich nicht belegt.

| Kriterium | 123erfasst | Clockodo | TimeStamps (MS 10) |
|---|---|---|---|
| Plantafel mit Drag & Drop (Personen/Kolonnen/Aufträge) | ✔ | ✖ (keine Schicht-/Plantafel) | ✔ (Ziehen = Serie, Verschieben, Verlängern) |
| Maschinen in der Planung | ✔ (eigenes Geräte-Modul) | ✖ | ✔ (Maschinen-CRUD, Belegungskonflikte, Druck) |
| Filter Abteilung/Kolonne/Qualifikation/Maschine/Auftrag/Status/Konflikte | ~ (Filter ja, Umfang nicht öffentlich) | ✖ | ✔ (7 Filter, serverseitig) |
| Gespeicherte Ansichten pro Nutzer | ? | ✖ | ✔ (Name + Konfig, nutzergebunden) |
| Zoomstufen Stunde/Tag/Woche/2 Wochen/Monat/Quartal | ~ (Tag/Woche/Langfrist) | ✖ | ✔ |
| Barrierefreie Farbmodi (Auftrag/Status/Qualifikation/Auslastung) mit Symbol + Text | ? | ? | ✔ (Pflicht-Badge in jeder Zelle) |
| Hell/Dunkel/Hochkontrast | ? | ~ (Dark Mode) | ✔ |
| A4/A3-Querformat-Druck: Wochenplan, Baustellen-Besetzung, Maschinen-Belegung, 4-Schicht-Plan | ~ (Plantafel-Export nicht öffentlich dokumentiert) | ✖ | ✔ (ohne Lohn-/Kostensätze) |
| DSGVO-Zweitmonitor (maskiert, Token, PIN, Inaktivitätssperre) | ✖ | ✖ | ✔ (serverseitige Whitelist + Tests) |
| ArbZG-Konflikte im Board (Ruhezeit, Doppelbelegung) | ? | ~ (Warnungen) | ✔ (§3b/§5 aus MS 8 + Board-Konflikte) |
| Self-Hosting / Datenhoheit in eigener Jurisdiktion | ✖ (SaaS) | ✖ (SaaS) | ✔ |
| Mobile Nutzung | ✔ (App, offline) | ✔ (App) | ~ (responsive PWA, MS 6 offline) |
| Modulpreise pro Nutzer | Modul „Planung" separat lizenzpflichtig | Tarif pro Nutzer | keine Nutzer-Lizenzen (Eigenbetrieb) |

**Veto-Entscheid:** Nein. `123erfasst` hält die Planung funktional mit (und ist
bei Geräte-Telematik/Wartung stärker — siehe Lücken), aber der Käufer kann
TimeStamps für den geprüften Leitstand **nicht verwerfen**: Der DSGVO-Monitor,
der Aushang-Druck und die barrierefreie Tafel sind belegbar, und die
Datenhoheit bleibt beim Betrieb. `Clockodo` scheidet im Leitstand-Szenario
mangels Plantafel aus.

---

## 6. Ehrliche Lücken (kein Verschweigen)

1. **Kein Geräte-Telematik-/Wartungsmodul.** 123erfasst trackt Betriebsstunden,
   Wartungen und GPS; TimeStamps plant Maschinen (Belegung, Konflikte), aber
   ohne Telemetrie.
2. **Kein nativer App-Store-Client.** TimeStamps ist installierbare PWA
   (Offline-Stempeln aus MS 6); Push/Widgets sind flacher als bei den Apps der
   Mitbewerber.
3. **Auslastungsmodus ist eine Stundenanzeige**, keine Kapazitätsbalken/
   Engpass-Grafik wie im 123erfasst-Planungsmodul.
4. **Druck ist Browser-PDF** (`window.print`, `@page A4/A3 landscape`) —
   vektorbasiert und ohne Lohnfelder, aber ohne serverseitigen PDF-Renderer
   (kein Briefkopf-Upload, keine Serien-Mails).
5. **UI-Beweis mit Fixtures, nicht mit Live-DB.** Auf diesem Node fehlt Docker/
   Postgres; die Serverschicht ist über Unit-Tests (inkl. Leak-Test) abgedeckt,
   ein Ende-zu-Ende-Lauf gegen die echte DB steht für die CI/Prod-Umgebung aus.
6. **Kein Filter-Durchreichen in den Druck.** Gedruckt wird der Zeitraum, nicht
   die aktuell gesetzte Filtermenge; für Aushänge ist die volle Woche meist
   gewünscht, bei Bedarf als nächster Ausbauschritt.

---

## 7. Welle 1 + 2 — Gesamtprüfung (Stand dieses Laufs)

| Prüfpunkt | Nachweis |
|---|---|
| DSGVO-Leak am Monitor-Endpoint | `test_monitor_board_leakt_keine_gesundheitsdaten`, `test_monitor_board_whitelist_keys_strikt`, `test_monitor_board_urlaub_wird_auch_maskiert` — grün |
| Monitor-Auth (Token/JWT/401, ungültiges Token) | 4 Router-Tests — grün |
| Board-Konflikte (Doppelbelegung, Abwesenheit, Maschine, inaktiver Auftrag) | 3 Service-Tests — grün |
| Filter + Zeitraum-Limit | 3 Tests — grün |
| Backend-Gesamtsuite | 1099 passed, 27 skipped |
| Frontend TypeScript / ESLint / Build / CSS-Check | alle grün |
| Playwright Desktop + Mobil + Monitor + Druck | 6 passed, 8 Screenshots gesichtet |
| Migration | Head `i1a2b3c4d5e6` (MS 10 Leitstand), `e2e_smoke.py` nachgezogen |
| Prod-Deploy | **nicht ausgeführt** (Auftragsvorgabe) |

---

## 8. Quellen (Stand 2026-12-08)

- Produktseiten und Modulbeschreibungen: `123erfasst.de`, `nevaris.com`
  (Module Personal/Projekte/Planung/Geräte; Plantafel mit Drag & Drop,
  Kolonnen, Geräten, Kapazitätsanzeige; Modul „Planung" separat lizenzpflichtig).
- `clockodo.com` sowie Vergleichsportale (PlainStaff, worktrackr, Kinmu):
  Clockodo ohne Schichtplanung/Plantafel; Schwerpunkt Projekt-/Anwesenheitszeit,
  Abwesenheiten mit Freigabe, DATEV über Export.
- Eigene Nachweise: `backend/tests/unit/test_planungstafel_*.py`,
  `frontend/e2e-visual/ms10-visual.spec.ts`,
  `frontend/visual-proof/ms10-*.png`.
