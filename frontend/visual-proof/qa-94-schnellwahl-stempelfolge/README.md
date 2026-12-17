# QA-Nachweis #94 — Schnellwahl-Kreis folgt dem Stempel-Gate

| | |
|---|---|
| **Job** | `job-mxrr9px7-b0b48a` · Branch `fleet/job-mxrr9px7-b0b48a` · Basis `e48b4d5` |
| **Issue** | Ralle1976/Zeiterfassung#94 — `[qa-key:stempeln:schnellwahl-zustandsunabhaengig]` |
| **Stand** | Lokal gegen Mock-API. **Kein Deploy, kein Zugriff auf Produktivdaten oder -Container.** |
| **Datum** | 2026-12-17 |

## Prüfgegenstand

`QuickStampDial` (Stern-Knopf ★ unten rechts) bot in jedem Stempelzustand dieselben
Aktionen an und sendete sie ungeachtet des Zustands. Seit dem Stempelfolge-Gate (#90)
antwortet der Server darauf mit `422`:

- „Nicht eingestempelt“ + „Feierabend“ → `gehen` → `422` „Bereits ausgestempelt bzw. noch nicht eingestempelt.“
- „Arbeitszeit läuft“ + „Kommen“ → `422` „Bereits eingestempelt …“

Kreis und Stempelkarte widersprachen sich; die Karte (und die Header-Leiste) zeigen
längst nur zustandsgültige Stempel.

## Fix

- `src/components/time/quickStampDialConfig.ts` (neu, 198 Zeilen): Gate-Spiegel als reine Logik.
  - `dialStamp(id, status)` — was eine Aktion sendet (`pause` → `pause_start`/`pause_ende`).
  - `NEXT_STAMP_ALLOWED` — Spiegel von `_ERLAUBTE_FOLGETYPEN` (`clockin_service.py`, #90), nach `ClockStatus` gruppiert.
  - `ARBEITSAUFNAHME` — Spiegel von `ARBEITSAUFNAHME_TYPEN` (`schichtpaarung.py`, ArbZG §5).
  - `visibleDialActions(...)` — bietet nur Stempel, die beide Gates annehmen; reine Navigation bleibt.
  - `ruhezeitHinweis(...)` — Text der Ruhezeit-Überzeile („Ruhezeit bis HH:MM — Stempeln gesperrt“).
- `src/components/time/quickStampDialLayout.ts` (neu, 48 Zeilen): Bogen-Geometrie als reine Funktion.
- `src/components/time/useQuickStampDialDock.ts` (neu, 115 Zeilen): Dock-Seite, Landscape-Dock,
  Maximiert-Zustand des Canvas — unverändert aus der Komponente herausgelöst.
- `src/components/time/QuickStampDial.tsx`: nutzt `useMeineZeitStatus` für `ruhezeit_aktiv`,
  `visibleDialActions` für die Anzeige und `dialStamp` + `STAMP_SUCCESS_TEXT` für den Versand —
  **eine Quelle für das, was gezeigt und gesendet wird**. 587 → 412 Zeilen.

Entwurfentscheidungen:

- **Ausblenden statt Ausgrauen** — wie Karte und Header.
- **Niemals leer**: Enthält die gespeicherte Auswahl nichts Gültiges, fällt der Kreis auf alle
  gültigen Aktionen zurück.
- **Unbekannter Zustand → kein Stempel**: Der Kreis hängt im Layout jeder Seite; ohne bekannten
  Status bietet er nur Navigation (fail closed).
- **`ruhezeitAktiv` ohne Zustands-Einschränkung** (abweichend von der Karte): Das Server-Gate
  kennt den Frontend-Zustand nicht, die Sperre gilt immer, wenn `ruhezeit_aktiv` gesetzt ist.

### Layout nach der Kritik

Das Gate lässt die Punktzahl schwanken (1–4). Drei Änderungen, damit das aussieht und nicht zerfällt:

- **Feste Plätze bis vier Punkte.** Bis vier Punkte steht der Nachbarabstand fest; schrumpft oder
  wächst das Menü, verschwinden oder erscheinen nur die äußeren Punkte, die übrigen bleiben stehen.
  Vorher verteilte der Bogen jede Punktzahl über die volle Spanne: ein Punkt stand mittig über dem
  Stern, zwei an den äußersten Enden.
- **Ein Radius (186 px) für jede Punktzahl.** Vorher 150 px bis vier Punkte. Im Browser gemessen
  ragte dabei das Label „Feierabend“ (62 px breit) fünf Pixel in den „Dienstgang“-Punkt — das
  bestand im alten Vier-Punkte-Bogen genauso. Jetzt haben alle Labels Abstand (Unit-Test gegen die
  gemessenen Label-Maße). Das Zahnrad rückte von (−82, −22) auf (−70, −26): vorher 9,5 px vom
  Label des zweiten Platzes.
- **Ruhezeit-Überzeile.** Solange die Ruhezeit jedes Stempeln sperrt, steht über dem Menü der Grund
  (`role="note"`, `data-testid="dial-ruhezeit-hinweis"`): „Ruhezeit bis HH:MM — Stempeln gesperrt“
  oder „Gesetzliche Ruhezeit — Stempeln gesperrt“. Im Bogen rechnet `captionBottom` den Abstand
  zu Zahnrad und höchstem Punkt aus (12 px), im Landscape-Dock steht sie über dem Dock — dort hat
  das Menü einen positionierenden Rahmen bekommen, damit die Zeile neben dem `role="menu"` liegt.
  Ein erster Entwurf setzte den Hinweis neben die Stern-Taste; die Sichtprüfung zeigte die Kollision
  mit dem Label des ersten Punkts (Desktop 1 px Luft, Smartphone 5 px Überlappung).

Mit aktivem Gate zeigt der Kreis nie mehr als vier Punkte: `kommen_gehen` hat fünf Aktionen und
verliert in jedem Zustand mindestens eine, die anderen Modi haben höchstens vier. Der alte
Fünf-Punkte-Bogen mit seinen Label-Kollisionen (in den Vorher-Bildern sichtbar) ist damit nicht mehr
erreichbar.

## Angebotene Aktionen je Zustand (Modus `kommen_gehen`, Standardauswahl)

| Stempelkarte | Kreis vorher | Kreis nachher |
|---|---|---|
| Nicht eingestempelt | Kommen, Pause, Dienstgang, Feierabend, Vortag | **Kommen, Dienstgang, Vortag** |
| Arbeitszeit läuft | Kommen, Pause, Dienstgang, Feierabend, Vortag | Pause, Dienstgang, Feierabend, Vortag |
| In der Pause | Kommen, Pause, Dienstgang, Feierabend, Vortag | **Pause Ende**, Feierabend, Vortag |
| Ruhezeit aktiv, nicht eingestempelt | Kommen, Pause, Dienstgang, Feierabend, Vortag | **Vortag** + Überzeile |
| Ruhezeit aktiv, in der Pause | Kommen, Pause, Dienstgang, Feierabend, Vortag | **Feierabend**, Vortag + Überzeile |
| Ruhezeit aktiv, Arbeitszeit läuft | Kommen, Pause, Dienstgang, Feierabend, Vortag | Pause, Feierabend, Vortag + Überzeile |
| Zustand unbekannt (noch geladen) | Kommen, Pause, Dienstgang, Feierabend, Vortag | Vortag |

## Methode

1. **Rote E2E gegen den unfixierten Stand** — dieselbe finale Spec gegen die Komponente aus `HEAD`
   (`git show HEAD:… > QuickStampDial.tsx`, danach byte-identisch zurück): `3 failed`.
   - `spec.ts:26` (ruht): erwartet `[kommen, dienstgang, vortag]`, zusätzlich erhalten `pause`, `gehen`
   - `spec.ts:66` (Ruhezeit): zusätzlich erhalten `kommen`, `pause`, `dienstgang`, `gehen`
   - `spec.ts:98` (Landscape): zusätzlich erhalten `pause`, `gehen`
2. **Gegen den Fix**: `3 passed (11.9 s)`; `server.gesendet = [kommen, pause_start, pause_ende, dienstgang, gehen]`,
   `server.abgelehnt = []`.
3. **Unit + Paritätstest** (`quickStampDialConfig.test.ts`, 11 Tests): liest `_ERLAUBTE_FOLGETYPEN`
   und `ARBEITSAUFNAHME_TYPEN` aus dem Python-Quellcode und vergleicht sie mit dem Angebot des Kreises.
   Zwei absichtliche Verstellungen (Tabelle ohne `dienstgang`, Liste ohne `pause_ende`) schlagen den Test rot an.
4. **Layout-Unit-Tests** (`quickStampDialLayout.test.ts`, 9 Tests): fester Nachbarabstand (87–89 px),
   Präfix-Eigenschaft, Punkte und Zahnrad berühren sich nie (1–6 Punkte, beide Seiten), jedes Label
   frei von den anderen Punkten, Überzeile frei von Kreis, Labels und Stern. Label-Maße und
   Überzeile (244 × 34 px) sind im Browser gemessen.
5. **Geometrie im E2E** (`fixtures/quickStampDialGeometry.ts`): Tippfläche ≥ 44 px, vollständig im
   Viewport, keine paarweise Überlappung von Punkten, Zahnrad, Labels und Überzeile — nach jedem
   Viewport-Wechsel erst, wenn der Kreis still steht (zwei gleiche Messungen in Folge). Desktop
   1440×900, Smartphone 393×852, Landscape 852×393.
6. **Gates**: `npm run lint` ✓ · `npx tsc --noEmit` ✓ · Vitest `108` Dateien / `722` Tests ✓ (vorher
   107 / 711) · `npm run build` ✓ (`check-css: OK`) · `wave4-nav-zoom-sig`: `4 passed` (die 4 Skips
   sind die dort absichtlich übersprungenen `mobil`-Läufe).
7. **Sichtprüfung**: alle 17 Beweisbilder selbst geöffnet und Zustand für Zustand mit der Stempelkarte
   im selben Bild abgeglichen.

## Unabhängige Prüfung

- **Code-Review (`react-spa`-Subagent, ohne Kontext des Fix):** „Keine BLOCKER und keine MAJOR
  gefunden.“ Gate-Spiegel exakt, Paritätstest nicht leer, keine Regressionen.
  - MINOR (nicht umgesetzt, siehe Grenzen): Frontend-Statusfenster gegen das unbegrenzte Server-Gate
    bei sehr alten offenen Stempeln; Kreis ignoriert `letzter_eintrag_typ` des Servers.
  - MINOR (dokumentiert): Die Verdrahtung der Komponente prüft nur die lokale E2E — CI führt keine
    visuellen Specs, jsdom ist nicht installiert.
  - Umgesetzt: Kommentar zum Lade-Fenster; Ruhezeit in der Fixture wie im Backend
    (`letztes_schichtende`: jüngste Schichtgrenze muss `gehen` sein); stabiles Warten statt
    pauschal 150 ms; Dateigröße (Positionierung in den Hook ausgelagert).
  - Offen gelassen: `STAMP_SUCCESS_TEXT` wiederholt die Texte der Stempelkarte.
- **Kontextfreier visueller Kritiker (generischer Subagent):** „Reject as AI-SLOP: Nein“; Logik und
  „Ausblenden statt Ausgrauen“ bestätigt. Zur Freigabe verlangt: Bogen mit ein bis zwei Punkten
  („nicht freigabefähig“) und ein Grund in der Ruhezeit — beides umgesetzt (siehe Layout).

## Screenshots

Vorher (unfixierter Stand `HEAD`, gleiche Mock-API):

| Bild | Zeigt |
|---|---|
| `qa94-kreis-vorher-ruht-desktop.png` / `-mobil.png` | „Nicht eingestempelt“, Kreis bietet trotzdem Pause und Feierabend; Labels auf den Nachbarpunkten |
| `qa94-kreis-vorher-ruhezeit-desktop.png` / `-mobil.png` | Ruhezeit gesperrt, Kreis bietet trotzdem Kommen, Dienstgang, Pause |

Nachher (Fix):

| Bild | Zeigt |
|---|---|
| `qa94-kreis-ruht-desktop.png` / `-mobil.png` / `-landscape.png` | Kommen, Dienstgang, Vortag |
| `qa94-kreis-laeuft-desktop.png` / `-mobil.png` / `-landscape.png` | Pause, Dienstgang, Feierabend, Vortag — Labels frei |
| `qa94-kreis-pause-desktop.png` / `-mobil.png` | Pause Ende, Feierabend, Vortag |
| `qa94-kreis-ruhezeit-ruht-desktop.png` / `-mobil.png` / `-landscape.png` | nur Vortag + Überzeile (Karte sperrt „Arbeit starten“) |
| `qa94-kreis-ruhezeit-pause-desktop.png` / `-mobil.png` | Feierabend, Vortag + Überzeile (Karte sperrt „Pause beenden“) |

## Reproduzieren

```bash
cd frontend
npx vitest run src/components/time/__tests__/quickStampDialConfig.test.ts src/components/time/__tests__/quickStampDialLayout.test.ts
QA94_SHOT_DIR=visual-proof/qa-94-schnellwahl-stempelfolge VISUAL_PORT=5211 \
  npx playwright test -c playwright.visual.config.ts e2e/visual/quick-stamp-dial-gate.visual.spec.ts --project=desktop
```

## Grenzen und Folgehinweise

- **Lade-Fenster**: Bis `/zeiterfassung/meine/status` geantwortet hat (oder direkt nach einem
  Statuswechsel noch der alte Wert steht), kann der Kreis kurz eine Aktion bieten, die der Server
  ablehnt. Die Stempelkarte hat dasselbe Fenster; der Server bleibt der Richter.
- **Dritter Abrufer**: Kreis, Karte und Header-Leiste fragen `/meine/status` jetzt getrennt ab
  (vorher zwei). Folgewürdig: ein gemeinsamer Store/Context für den Status.
- **`alt-offen` (Review-MINOR, bewusst nicht umgesetzt)**: Der Frontend-Zustand kommt aus der
  Historie seit `statistik_fenster().von`, das Server-Gate aus dem letzten Eintrag ohne Begrenzung.
  Bei einem alten offenen `kommen` bietet die *Karte* „Arbeit starten“ an, obwohl das Gate ablehnt.
  Keine Regression dieses Fixes, mit der Karte geteilt; eine billige Lösung im Kreis würde im
  Hauptablauf einen kurzzeitigen Stale-Zustand erzeugen. Braucht eine Entscheidung über den
  Status-Vertrag (Server-Status statt abgeleitetem Frontend-Status).
- **Verdrahtung nur lokal geprüft** (Review-MINOR): CI lintet, testet und baut, führt aber keine
  visuellen Specs aus; die Komponente selbst hat keinen Unit-Test (kein jsdom im Projekt, für einen
  minimalen Fix keine neue Abhängigkeit).
- **`STAMP_SUCCESS_TEXT`** wiederholt die Erfolgstexte der Stempelkarte (Review-NIT): Folgewürdig
  ein gemeinsamer Ort.
- **Dienstgang vor dem Einstempeln**: Der Kreis bietet ihn an, die Karte nicht. Das Server-Gate
  behandelt `dienstgang` als Schichtbeginn und nimmt ihn an — der Kreis bildet den Server ab,
  nicht die Karte.
- **Nur die `end`-Seite in der E2E**: Die Geometrie beider Dock-Seiten ist unit-getestet; die E2E
  öffnet den Kreis nur rechts (`end`). Links (`start`, wenn rechts interaktive Elemente stehen)
  beginnt der Bogen oben statt außen — vorbestehend, kein exaktes Spiegelbild.
- **Dateigröße**: `QuickStampDial.tsx` liegt weiter über dem 300-Zeilen-Signal (vorher 587, jetzt 412).
- **Vorbestehendes Styling** (nicht geändert, um den Fix minimal zu halten): Im Hochformat liegt der
  Bogen über der Stempelkarte und ihren Tasten (Kritiker: Liste statt Kreis + Scrim vorschlagen); der
  Stern zeigt geöffnet ein „+“ (um 45° gedrehtes ×) statt eines Sterns; „Pause Ende“ teilt Tassen-Symbol
  und Farbe mit „Pause“; die Header-Leiste hängt an der Karte nach; `auftrag`/`fahrt`/`vortag`/`kolonne`
  nutzen rohe Tailwind-Palette (`sky-700`, `indigo-700`, `amber-700`, `slate-800`) statt Theme-Tokens —
  `amber-700` („Vortag“) ist im Preset `bau_orange` kaum vom Primärton zu unterscheiden; die radialen
  Labels stehen auf 10 px.

## Nicht verfügbar auf diesem Node

- **OmniParser V2** (`C:\tools` fehlt, Host ist nicht `NVME2M_1000`): Ersatz — programmatische
  Geometrie-Checks im E2E plus Sichtprüfung der PNGs.
- **SubQ (`subq-snap-latest`, `subq_analyze_paths`) / TypeSafe / Gate S / EGM-Goldfish-Plugin**:
  Ersatz — manuelle Gegenprüfung von Nachbarrouten und Gates, unabhängiger Code-Review per Subagent,
  kontextfreier Kritiker per generischem Subagent (MiniMax-Kritiker nicht konfiguriert).
