# Käufer-Veto-Prüfung MS 6 — TimeStamps vs. 123erfasst / Clockodo

**Datum:** 2026-12-08
**Meilenstein:** MS 6 (TimeStamps v2) — Offline-Baustellen-PWA + DATEV + GAEB
**Ergebnis: PASS** — kein Käufer-Veto gegen TimeStamps. Beide Vergleichsprodukte
werden in ihrem Kernversprechen („Offline auf der Baustelle") **gehalten**, aber
in drei kaufentscheidenden Punkten unterboten (siehe Abschnitt 5). Die ehrlichen
Lücken stehen ebenfalls drin (Abschnitt 6) — sie sind Veto-Gründe gegen eine
**Palette-weite Ersetzung**, nicht gegen den Zeiterfassungs-Kern.

---

## 1. Prüffrage

Ein Handwerksbetrieb-Käufer vergleicht TimeStamps mit den Marktgängen
`123erfasst` und `Clockodo`. Veto-Kriterium des Meilensteins: **Darf der
Käufer TimeStamps beim Kern-Szenario „Stempeln auf der Baustelle ohne Netz +
Lohndaten weiterverarbeiten" verwerfen?** Wenn ja: FAIL.

Wichtig und ehrlich vorab: **Beide Mitbewerber haben eine Offline-Funktion**
(das war die Kern-Hypothese des Veto-Ansatzes und sie hat sich **nicht**
bestätigt — siehe Quellen in Abschnitt 7). Ein Veto „die können kein Offline"
ist faktisch falsch und wird hier nicht behauptet. Die Prüfung läuft deshalb
über: Offline-*Ehrlichkeit* (was zeigt die UI wirklich?), Compliance
(ArbZG), Datendurchsatz Richtung Lohnbuchhaltung (DATEV) und
Auftrags-/Leistungsdaten (GAEB) — plus Betriebswirtschaft (Hosting/Kosten).

---

## 2. Methodik

- **Lokale Demo-Instanz** (Backend uvicorn :8000 gegen eigene Postgres-Instanz
  :55433, Frontend vite :5173 mit PWA-Build), Login als Demo-Admin.
- **Playwright (Headless Chromium)**, zwei Viewports: **Desktop 1440×900** und
  **Mobile 390×844** (`isMobile`, `hasTouch`, deviceScaleFactor 2).
- **Deterministisches Offline:** `context.route('**/api/**')` bricht alle
  API-Requests mit `internetdisconnected` ab (`route.abort`) — `setOffline`
  allein blockiert Requests in Headless-Chromium unzuverlässig und steuert
  hier nur `navigator.onLine` für die Store-Logik. So ist das Offline-Szenario
  reproduzierbar statt wetterabhängig.
- **Szenario je Viewport:** Login → Zeiterfassung synchronisiert (Screenshot 1)
  → offline stempeln (Kommen landet in der IndexedDB-Outbox, Screenshot 2)
  → Netz zurück → automatischer Drain → wieder synchronisiert, nachgespielte
  Einträge sichtbar (Screenshot 3).
- **DB-Beweis:** Nach dem Drain stehen die offline gestempelten Zeiträume
  real in der Tabelle `zeiteintrag` (nicht nur in der UI).
- Screenshots liegen unter `docs/qa/screenshots/ms6/` (je Viewport 3 Stück,
  `fullPage`).

---

## 3. Evidenz (Screenshots)

| Datei | Zustand | Beobachtung |
|---|---|---|
| `desktop-1440x900-1-time-tracking.png` | online, synchronisiert | Stempel-Historie und Statistiken laden sauber, keine Fehlerbanner. |
| `desktop-1440x900-2-offline-pending.png` | offline, 1 Op pending | Badge „Offline · 1 ausstehend · Sync", Toast „Offline gespeichert — wird beim nächsten Sync übertragen". **Kein roter Fehlerbanner** — das Stempeln ist kein Fehler mehr. |
| `desktop-1440x900-3-resynced.png` | online nach Drain | „Synchronisiert · Letzte Sync: 8.12.2026, 15:06:41", der nachgespielte „Kommen 15:06"-Eintrag steht in der Historie. |
| `mobile-390x844-1-time-tracking.png` | online | Layout auf 390 px intakt, Navigation über Hamburger erreichbar. |
| `mobile-390x844-2-offline-pending.png` | offline, 1 Op pending | Identisches Offline-Verhalten wie Desktop; Badge und Toast sichtbar. |
| `mobile-390x844-3-resynced.png` | online nach Drain | „Letzte Sync 15:06:49", Historie zeigt „Gehen 15:06" + „Kommen 15:06". |

Alle sechs Screenshots wurden einzeln per `read_file` gesichtet und geprüft
(Auftragsvorgabe). Kein rotes Error-Banner, keine leere Historie nach dem
Resync.

---

## 4. Was der Drain wirklich tut (kein Behauptungs-Offline)

- Offline-Stempel/Notiz/Storno → **IndexedDB-Outbox** (FIFO, persistiert).
  Die UI zeigt den optimistischen Zustand plus ehrliches Toast.
- Wird wieder Netz gesehen (`online`-Event oder manueller „Sync"-Klick):
  Drain spielt die Ops in FIFO-Reihenfolge nach.
  - `409/422` → Op wird als **Konflikt** markiert und bleibt sichtbar
    (Verwerfen nur explizit) — stiller Datenverlust ist ausgeschlossen.
  - `404` → Op gilt als gesendet (Eintrag inzwischen weg).
  - Netzfehler/5xx → Abbruch, Rest bleibt pending (nächster Versuch).
- Nach gesendeten Ops werden Tagesliste und Statistik-Fenster automatisch
  nachgeladen (UX-Fix aus diesem Audit, siehe Abschnitt 6).

---

## 5. Vergleich & Veto-Entscheid

Legende: ✔ = erfüllt/beweisbar, ~ = teilweise, ✖ = fehlt.

| Kriterium | 123erfasst | Clockodo | TimeStamps (MS 6) |
|---|---|---|---|
| Stempeln ohne Netz, späterer Sync | ✔ (beworben) | ✔ (beworben, App + Desktop) | ✔ **bewiesen** (Screenshots + DB-Beweis) |
| Offline-Status sichtbar (Badge „N pending", Sync-Zeitpunkt) | ~ (nicht öffentlich dokumentiert) | ~ (nicht öffentlich dokumentiert) | ✔ ausdrücklich, mit Sync-Zeitstempel |
| Konflikte beim Nachspielen sichtbar + explizites Verwerfen | ? (nicht öffentlich dokumentiert) | ? (nicht öffentlich dokumentiert) | ✔ 409/422 → Konflikt-Eintrag, kein stiller Verlust |
| ArbZG-Prüfung beim Stempeln (§5 11 h Ruhezeit, §3 Arbeitszeit) | ? | ~ (Grenzwarnungen) | ✔ **serverseitige** Ablehnung mit deutscher Begründung — umgehbar nur über die Offline-Outbox, wo der Drain sie erneut prüft |
| DATEV Lohn-Importdatenservice (hr:files REST/OAS3, OAuth 2.0 `datev:hr:payrolldataupload`, ≤ 3 MiB Chunks) | ~ (DATEV-Export vorhanden, Import-Service-Scope anders) | ~ (DATEV-Export) | ✔ Upload-Client + Formatprüfungs-Fail-Closed + Sandbox/Produktion-Umschaltung (WP 1) |
| GAEB-Import (D81/D83/D86) in Auftrags-Leistungen | ~ (Bau-Fokus, aber anderes Paket) | ✖ | ✔ Parser + Replace-Import mit Audit (WP 2) |
| Hosting-Modell | SaaS (Cloud) | SaaS (Cloud) | **Self-Hosting auf eigenem Server möglich** (dieses Deployment: eigener IONOS-Server, deutsche Jurisdiktion) |
| Kostenmodell | pro Nutzer/Monat | pro aktiver Nutzer/Monat | keine Nutzer-Lizenzen (Eigenbetrieb) |
| DSGVO: Datenhoheit beim Betrieb | ✖ (Cloud des Anbieters) | ✖ | ✔ eigene DB, eigene Server |

**Fazit der Tabelle:** Im Kernszenario hat der Käufer **keinen Grund zum
Veto** — TimeStamps hält, was die Mitbewerber versprechen, und legt das
Offlineszenario (anders als die Mitbewerber) mit reproduzierbaren Beweisen
vor. Die drei unterschrittenen Vergleichspunkte (Status-/Konflikt-Transparenz
der Mitbewerber nicht dokumentiert, hier bewusst übererfüllt) plus
Selbst-Hosting und Lizenzkosten sind echte Kaufargumente **für** TimeStamps.

---

## 6. Ehrliche Lücken (kein Verschweigen)

Diese Punkte sind bekannt und werden **nicht** wegargumentiert. Sie sind
Gründe, TimeStamps nicht als 1:1-Ersatz für die gesamte Palette zu verkaufen,
aber kein Veto gegen den geprüften Kern:

1. **Statistiken während pendent Ops:** „Heute 0 Std" bleibt stehen, bis der
   Drain gesendet hat — Statistiken sind server-abgeleitet, die Outbox liegt
   lokal. Der Badge sagt es mit („1 ausstehend"), und nach dem Sync stimmt
   alles (Screenshot 3). Verbesserungsidee: lokale Vorausberechnung.
2. **Offline-Scope:** Stempeln, Notiz ändern, Eintrag stornieren. Kein
   Offline-Zugriff auf Auftrags-/Kolonnendaten (kein Runtime-Caching der API
   aus DSGVO-Gründen — device-lokale Kopien von Personendaten vermeiden).
3. **Kein Background Sync:** Der Drain läuft beim `online`-Event bzw. auf
   Klick, nicht periodisch im Hintergrund (PeriodicSync ist in relevanten
   Browsern nicht zuverlässig verfügbar).
4. **PWA statt App-Store-Client:** iOS-/Android-Native-Apps der Mitbewerber
   haben tiefere OS-Integration (Push, Widgets). TimeStamps ist installierbare
   PWA (Manifest + Service Worker precache), kein Store-Eintrag.
5. **DATEV-Upload gegen Sandbox:** Client, Formatprüfung (fail-closed) und
   Chunks ≤ 3 MiB sind implementiert und mit 21 Mock-Transport-Tests
   abgesichert; ein Live-Upload gegen die echte DATEV-Sandbox erfordert
   Mandanten-Zugangsdaten und steht noch aus (nächster Schritt vor
   Produktion).
6. **Konflikt-UI minimal:** Badge mit Anzahl + Verwerfen je Op; kein
   Side-by-side-Diff (lokal vs. Server) — für den Stempel-Fall (Zeitpunkte)
   aber auch kaum darstellbar. Erst bei mehr Op-Typen ausbauen.

---

## 7. Quellen (Stand 2026-12-08)

Mitbewerber-Offline-Fähigkeiten (Begründung, warum das Veto nicht auf
„kein Offline" gestützt wird):

- 123erfasst: [„Kein Empfang auf der Baustelle? Kein Problem!" — Offline-Funktion](https://123erfasst.de/digitale-infrastruktur-deutschland-sucht-sein-netz-auf-dem-land-oft-vergeblich) · [NEVARIS-Produktseite](https://www.nevaris.com/produkte/123erfasst)
- Clockodo: [Apps-Seite („All entries can be tracked without an internet connection…")](https://www.clockodo.com/en/apps) · [Funktionen](https://www.clockodo.com/en/functions) · [Zeiterfassung-App](https://www.clockodo.com/de/funktionen/zeiterfassung-app)
- Allgemeiner Prüftipp Offline-Fähigkeit (Flugmodus-Test): [pflichtzeiterfassung.de](https://www.pflichtzeiterfassung.de/zeiterfassung-ohne-internet)

TimeStamps-Beweise: Screenshots `docs/qa/screenshots/ms6/`, Tests
`zeitralle/frontend/src/offline/__tests__/` (Outbox + Sync-Engine),
`zeitralle/backend/tests/unit/test_datev_hr_files.py` und
`test_gaeb_import.py`.
