# TimeStamps — UI/UX & Anti-Slop Design-Audit (Vorschläge für Stage 3)

> **Status & Scope-Hinweis (FEEDBACK ONLY):**
> Für dieses Audit wurde **kein Produktivcode geändert** — weder `.css`, `.tsx`, `.ts`, `tailwind.config.js` noch Backend-Dateien wurden angefasst. Alle nachfolgenden Befunde und Empfehlungen sind reine Design- und Architekturvorschläge und warten vor einer Umsetzung in Stage 3 (`W-C1`…`W-C7`) auf Freigabe durch den Auftraggeber.

---

## 1. Executive Summary & Goldfish-/Anti-Slop-Audit

### 1.1 Gesamtbewertung gegen `DESIGN.md` v2 & Wettbewerber

| Dimension | Bewertung (Ist) | Maßstab (`DESIGN.md` v2 / Benchmark) | Kurzbefund |
|---|---|---|---|
| **Token- & Farb-Disziplin** | **4 / 10** | Warmes Papier (`#F7F5F0`) + Graphit (`#1C1B18`) + Safety-Orange (`#C2410C`) | Teil-Migration: Shell/Cockpit/Stempeluhr nutzen neue Tokens, aber **243× `blue/indigo/purple/violet`** (93 Dateien), **1.158× kaltes `gray-*`** (136 Dateien) und **531× Roh-Hex** (24 Dateien) dominieren noch viele Fachseiten. |
| **Typografie & Barlow-Vertrag** | **3 / 10** | Self-hosted `Barlow` WOFF2 (400–700) + `tabular-nums` ohne `uppercase tracking-*` | `tailwind.config.js` nennt `Barlow`, es existiert jedoch **keine Font-Datei (`.woff2`) und kein `@font-face`**; zusätzlich **41× `uppercase` + `tracking-wide`** in 26 Dateien. |
| **Dark Mode (Nachtschicht)** | **0 / 10** | Vollständiges `--zr-*`-Set (`#14161A` / `#1B1E23` / `#FB923C`) | Im gesamten `zeitralle/frontend/src/` existieren **0 Dark-Mode-Tokens**; nur `boardStyles.ts` hat ein eigenes kaltes `slate-900`-Thema. |
| **Touch-Ziele & Mobil-Tauglichkeit** | **5 / 10** | `>= 48×48` Primär, `>= 44×44` Sekundär, kein Horizontal-Clip | **115 explizite `min-h-[20..43px]`-Treffer** in 27 Dateien; ältere Mobil-Tabellen (`Arbeitsunfälle`, `Planungstafel`) schneiden rechts ab. |
| **Barrierefreiheit (WCAG 2.1 AA)** | **6 / 10** | `focus-visible`, Icon+Text-Redundanz, `prefers-reduced-motion`, Grid-Tastatur | Guter Grundstein (`focus-visible` in `index.css`, `prefers-reduced-motion`, `Symbol+Text` im `BoardGrid`), aber inkonsistente Fokus-Ringe (`saetzeShared.ts`), fehlendes `role="grid"`-Pfeiltasten-Nav und fehlendes `EmptyState`-Pattern. |
| **Visual-Proof-Aktualität (Goldfish)** | **REJECT (veraltet)** | Aktuelle PNGs bei `1440×900` & `390×844` ohne Slop-/Layout-Defekte | Alle PNGs in `zeitralle/frontend/visual-proof/` und `docs/qa/screenshots/ms6/` zeigen noch den **alten Vor-Redesign-Stand** (SaaS-Blau, `Mehr (20)` / `Menü (24)`). |

### 1.2 Goldfish-Review der gerenderten Screenshots (Ist-Artefakte im Repo)

Eine kontextblinde Prüfung der tatsächlich im Repo liegenden PNG-Artefakte (`zeitralle/frontend/visual-proof/` und `docs/qa/screenshots/ms6/`) gegen `DESIGN.md` v2 führt aktuell zu **`REJECT: AI-SLOP / LAYOUT-DEFECT`**:

1. **Veraltete Visual-Proof-Basis:** Keine einzige PNG in `visual-proof/` zeigt den aktuellen Stage-3-Stand (6-Gruppen-Sidebar, Bottom-Nav, `#F7F5F0` Canvas, `#C2410C` Safety-Orange). Alle geprüften Screenshots zeigen noch die alte Topbar mit `Mehr (20)`-Dropdown (`ms11-sidebar-6-gruppen.png`) bzw. mobilem `Menü (24)` (`ms10-planer-mobil.png`, `ms15-unfall-liste-mobil.png`) und durchgängiges SaaS-Blau `#2563EB`.
2. **Cardocalypse & Uppercase-Eyebrows (`ms11-cockpit-kpi.png`, `ms11-cockpit-kpi-mobil.png`):** 13 gleichförmige weiße KPI-Karten mit versalen Labels (`MITARBEITER GESAMT`, `HEUTE IM DIENST`, …) plus 5 gleichförmige Sprung-Karten darunter; auf Mobil entsteht eine extrem lange, scroll-lastige Kartenwand ohne Priorisierung.
3. **Horizontal-Clip auf Smartphone (`ms15-unfall-liste-mobil.png`):** Die Tabelle schneidet die rechte Status-Spalte ab (`S...` statt `STATUS`, abgeschnittene Status-Pills).
4. **Filter-Lawine über dem Fold (`ms10-planer-mobil.png`):** 12 gestapelte Dropdowns/Buttons verdrängen die eigentliche Planungstafel fast vollständig aus dem ersten Viewport; Tagesspalten clippen bei `Sa 12.`.
5. **Schwache Leerzustände & Sprach-Mischmasch (`desktop-1440x900-1-time-tracking.png`, `ms13-stundenzettel-matrix.png`):** Drei gleichförmige `0 Std`-Karten über einem leeren weißen Kasten ohne Handlungsaufforderung; im Stundenzettel erscheint ein englischer Browser-Placeholder `Week --, ----` neben versalen Spaltenköpfen (`AUFTRAG MO DI MI DO FR SA SO SUMME`).

### 1.3 Benchmark-Einordnung gegen Marktführer

| Benchmark | Stärken des Benchmarks | Lücke bei TimeStamps (Ist) | Zielbild für TimeStamps |
|---|---|---|---|
| **Clockodo** | Laufende Uhr & Start/Stopp immer im ersten Blickfeld ohne Suchen; klare Trennung Tag vs. Projekt. | Auf `TimeTrackingPage` fehlt das `ClockInButton`-Panel komplett; `WorkDurationDisplay` zeigt 3 gleichgewichtete `0 Std`-Karten statt eines dominanten Zeitkörpers. | Ruhiger, dominanter Zeitkörper + 1-Klick-Stempel in `HeaderStampBar` und `Meine Zeit`, ohne doppelte Navigations-Umwege. |
| **123erfasst** | Baustellen-/Kolonnen-Kontext sofort greifbar; offline-sichere, grobmotoriktaugliche Mobile-Controls (`>= 48–56px`). | Sekundäre Filter-/Toolbar-Elemente unter `44px` (`30–38px`); Mobil-Filterstapel im Planer blockieren das Arbeitsfeld. | Durchgängig `48×48` (Mobil `56px`) für Primäraktionen, `>= 44×44` für alle Filter-/Nav-Controls, eingeklappte Mobil-Filter-Schublade. |
| **Craftnote** | Klare Akten-Struktur, saubere Mobil-Karten statt abgeschnittener Desktop-Tabellen. | Mehrere Desktop-Tabellen (`Arbeitsunfälle`, `Planungstafel`) laufen auf `390px` aus dem Viewport. | Responsives `DataTable` → Mobil-Karten-Pattern (`48px+` Zeilenhöhe) ohne horizontalen Überlauf bei `320–390px`. |
| **Personio** | Konsequente Status-Semantik, ruhige Dichte, einheitliche Formulare & Tabellen. | Stilbruch zwischen migrierten Seiten (`CockpitPage`) und Alt-Seiten (`PlanungPage`, `SaetzePage`, `AuditPage`, `TimeTrackingPage`). | Einheitliche `PageHeader`-, `FormField`-, `DataTable`- und `EmptyState`-Primitives auf allen 25+ Routen. |

---

## 2. Token-, Theme- & Hard-Ban-Gap-Analyse

Die automatische Code-Analyse über `zeitralle/frontend/src/` und `zeitralle/frontend/index.html` liefert folgende exakte Befunde:

### 2.1 Zentrale System-Lücken

| Bereich | Befund im Ist-Code | Beleg | Auswirkung / Risiko |
|---|---|---|---|
| **Barlow Self-Hosted Font fehlt** | `tailwind.config.js` deklariert `'Barlow'`, aber **0 `.woff2`/`.woff`/`.ttf`-Dateien** im Repo, kein `@font-face` in `index.css`, kein Font-Link in `index.html`. | `zeitralle/frontend/tailwind.config.js:54`, `zeitralle/frontend/index.html`, `zeitralle/frontend/src/index.css` | Die vorgesehene DIN-1451-nahe Schrift wird **nie geladen**; Browser rendern generisches `Segoe UI` / `system-ui`. |
| **Dark-Mode-Tokens fehlen komplett** | `:root` in `index.css` definiert nur die 14 Light-Tokens (`--zr-canvas` bis `--zr-focus`). **0 Treffer** für `dark:`, `data-theme` oder `prefers-color-scheme` in `src/`. `boardStyles.ts` nutzt stattdessen kaltes `bg-slate-900`. | `zeitralle/frontend/src/index.css:10-25`, `zeitralle/frontend/src/components/planungstafel/boardStyles.ts:37-45` | Nachtschicht-Modus aus `DESIGN.md` (§ Tokens Dunkel: `#14161A`, `#1B1E23`, `#FB923C`) ist nicht nutzbar. |
| **Tokens nicht verknüpft** | `--zr-*`-Variablen kommen **23× nur in `index.css`** vor. `tailwind.config.js` hardcodiert Hex-Werte statt `var(--zr-*)` zu referenzieren. | `zeitralle/frontend/tailwind.config.js:10-51`, `zeitralle/frontend/src/index.css:10-25` | Theme-Wechsel (Light ↔ Dark / High-Contrast) greift nicht automatisch auf Tailwind-Klassen wie `bg-surface` oder `text-ink`. |
| **Roh-Hex-Wildwuchs** | **531 Roh-Hex-Treffer in 24 Dateien**. Selbst neu migrierte Views nutzen direkte Hex-Werte statt Tokens. | Top-Dateien: `ZeitkartePanel.tsx` (125), `MonatsabschlussPage.tsx` (65), `AbwesenheitsMatrix.tsx` (55), `AuftragAktePage.tsx` (50), `UrlaubskontoPage.tsx` (49), `AbwesenheitenPage.tsx` (37), `PlanerPage.tsx` (26), `FilterBar.tsx` (22), `AnalyticsPage.tsx` (21) | Bricht Theme-Konsistenz und verstößt gegen `DESIGN.md` („Zero raw hex outside the token block“). |
| **Alt-SaaS-Blau & kaltes Grau** | **243× `blue/indigo/purple/violet-*`** in **93 Dateien**; **1.158× kaltes `gray-*`** in **136 Dateien**. | Top-Dateien Blau: `LoginForm.tsx` (12), `HilfePage.tsx` (8), `MfaGate.tsx` (8), `TimeEntryRow.tsx` (7), `AuftragBuchungPanel.tsx` (7); zudem `PlanungPage.tsx:193`, `SaetzePage.tsx:113`, `AuditPage.tsx:27`, `WorkDurationDisplay.tsx:38,48` | Halbe Seiten wirken noch wie ein generisches Blau/Grau-Template im direkten Kontrast zum Warm-Stone/Orange-Shell. |

### 2.2 Direkte Hard-Ban-Verstöße (`DESIGN.md` & `anti-slop-design`)

| Verbot laut `DESIGN.md` | Ist-Vorkommen im Code | Konkrete Belegstellen |
|---|---|---|
| **`transition: all` verboten** | **2 Treffer** in 1 Datei | `zeitralle/frontend/src/layouts/Navigation.tsx:182, 233` (`transition-all duration-150` auf Tablet-Rail & Desktop-Sidebar — sollte `transition-[width] duration-150` sein). |
| **Farbverläufe (Gradients) verboten** | **2 Treffer** in 2 Dateien | `zeitralle/frontend/src/pages/PasswortForgotPage.tsx:52` & `PasswortResetPage.tsx:68` (`bg-gradient-to-br from-blue-50 to-blue-100`). |
| **`shadow-xl` / `shadow-2xl` verboten** | **1× `shadow-xl`** (+ `shadow-lg` in Dialogen) | `zeitralle/frontend/src/components/planungstafel/EinsatzDialog.tsx:95` (`shadow-xl`). |
| **Pulsierende Elemente verboten** | **2× `animate-pulse`** + Tailwind-Preset | `DataBreachAlert.tsx:49` (`animate-pulse` bei Überfälligkeit), `KapazitaetsStreifen.tsx:63` (`animate-pulse` als Skeleton), `tailwind.config.js:65` (`pulse-slow`). |
| **Gesperrte Großbuchstaben-Labels** | **41 Treffer** in 26 Dateien | `Navigation.tsx:239, 289` (`uppercase tracking-wide` auf Gruppenköpfen) sowie weitere Tabellen-/Karten-Labels. |
| **Touch-Ziele `< 44px`** | **115 Treffer** in 27 Dateien (`min-h-[20..43px]`) | `DemoBanner.tsx:143,154` (`30px`), `PlanerPage.tsx:222,230,238,254,266` (`34–38px`), `FilterBar.tsx:42,107-108` (`36px`), `Navigation.tsx:191,247,314` (`36–40px`), `Header.tsx:54` (`40px`), `AnalyticsPage.tsx:175,190` (`40px`), plus `PlanungPage.tsx:161,168,176` ohne `min-h`. |
| **Fokus-Stil überschrieben** | Blauer Ring mit niedrigem Kontrast | `saetzeShared.ts:7-8` (`focus:outline-none focus:ring-2 focus:ring-blue-100 focus:border-blue-600`). |

---

## 3. Screen-by-Screen Verbesserungsvorschläge

### 3.1 Cockpit (`CockpitPage.tsx` & `CockpitKpiBlock.tsx`)

| Ist-Zustand | Konkreter Verbesserungsvorschlag | Priorität | Erwarteter Effekt |
|---|---|---|---|
| `CockpitKpiBlock.tsx` rendert bis zu **13 gleichrangige KPI-Kacheln** in einem uniformen Raster (`ms11-cockpit-kpi.png` zeigt 4×3 + 1 Waise). Im `DESIGN.md` ist eine ruhige 3–4er-Leitstand-Spitze gefordert, nicht 13 gleich große Kacheln. | Kennzahlen in **3 Prioritätsstufen** gliedern: (1) **Oben 4 Kern-Metriken** (Heute im Dienst, Offene Schichten, Offene Anträge/Korrekturen, Audit-Status), (2) darunter **kompakte 2-zeilige Betriebs-Leiste** für Monatsabschluss/Export/Resturlaub, (3) jede Kennzahl mit `3px` linker **Schichtkante** statt bloßer Icon-Kästchen. | **P1** | Sofortige Blickführung statt KPI-Tapete; eliminiert „Cardocalypse“ und spart auf Mobil ~60 % Scrollweg. |
| `CockpitPage.tsx:160-176` zeigt 5–6 gleichförmige Navigations-Karten („Arbeitsbereiche“), die faktisch die linke 6-Gruppen-Sidebar doppeln. | Redundante Navigations-Karten auf Desktop ab `xl` stark straffen oder in eine **Kontextspalte / Schnellaktionen („Jetzt prüfen“ mit direktem Zähler-Badge)** umwandeln, statt die Sidebar als Kacheln zu wiederholen. | **P2** | Weniger visuelles Rauschen, schnellerer Einstieg in echte offene Aufgaben statt statischer Modul-Links. |
| `CockpitPage.tsx:100` & `165-167` nutzt teils `bg-primary-50/40`, während der KPI-Block `KpiTone` `'blue'`/`'purple'` an `KpiKarte` übergibt (in `KpiKarte.tsx` auf neutral gemappt, semantisch aber irreführend). | `KpiTone` von Farbnamen (`blue`/`purple`) auf semantische Tokens (`neutral`, `accent`, `success`, `warning`, `danger`) umstellen und Status-Badges mit Icon + Text ausstatten. | **P2** | Klare Code-zu-Design-Semantik ohne Alt-Farbnamen. |
| `CockpitPage.tsx:87` blendet `MeineZeitPanel` für `isAdmin` aus (`!isAdmin`) und `CockpitPage.tsx:182` spricht noch von „ohne Stempel-Funktion im Admin-Konto“, obwohl der Seiten-Kommentar (Z. 3–7) `D-R1` („Ein Login, Selbst-Stempeln im Workspace“) beschreibt. | Produkt-/UX-Copy und Sichtbarkeitslogik zwischen `D-R1` (`BLUEPRINT_REDESIGN_PATCH.md`) und `CockpitPage` / `HeaderStampBar` / `navItems` abstimmen (falls Admin-Opt-in aktiv ist, muss der Text konsistent bleiben). | **P1** | Beseitigt widersprüchliche Produktversprechen zwischen Seitenkopf, Hilfe-Box und Stempel-Verhalten. |

### 3.2 Stempeln / Dashboard (`DashboardPage.tsx`, `TimeTrackingPage.tsx`, `WorkDurationDisplay.tsx`, `ClockInButton.tsx`, `TodayEntryList.tsx`)

| Ist-Zustand | Konkreter Verbesserungsvorschlag | Priorität | Erwarteter Effekt |
|---|---|---|---|
| `TimeTrackingPage.tsx:23-24` nutzt noch alte Klassen (`text-3xl font-bold text-gray-900`, `text-gray-600`) und rendert `WorkDurationDisplay` als **3 gleich große weiße Karten** (`Heute`, `Diese Woche`, `Dieser Monat`) mit **blauem `0 Std`-Wert** (`WorkDurationDisplay.tsx:38, 48`). | `TimeTrackingPage` auf `DESIGN.md` v2 (`text-ink`, `text-ink-muted`, `PageHeader`-Anatomie) umstellen. `WorkDurationDisplay` in ein **asymmetrisches 2:1-Split** oder eine kompakte **Zeit-Leiste** umbauen: links ein großer ruhiger Zeitkörper (`Heute` mit Arbeit/Pause), rechts kompakte Referenzwerte (`Woche`, `Monat`) in `--zr-text`. | **P1** | Entfernt das letzte SaaS-Blau auf der Kernseite der Mitarbeiter und bricht das 3-gleiche-Karten-Muster auf. |
| Auf `DashboardPage.tsx` stehen `WorkDurationDisplay` und `ClockInButton` vertikal gestapelt; der Modus-Umschalter (`Kommen / Gehen` vs. `Auftragsbezogen`) ist gut, hat aber auf Desktop keinen direkten Blick auf heutige Einträge neben der Stempelfläche. | Auf Desktop (`>= 1280px`) den **2:1-Split aus `DESIGN.md` §3.5** nutzen: Hauptbereich links = Stempel-Panel + Modus-Umschalter (`StampPanel`), rechte `320px`-Kontextspalte = laufende Tageszeit (`WorkDurationDisplay` kompakt) + letzte Buchungen (`TodayEntryList`). | **P2** | Primäraktion und laufende Zeit bleiben auf einen Blick zusammen; kein unnötiges Scrollen. |
| `ClockInButton.tsx:144` nutzt `hover:bg-red-800` statt Token `hover:bg-danger-700`, und `Notiz`-Feld (unten in `ClockInButton`) sollte auf Mobil mit `min-h-[44px]` und klarem `<label>` abgesichert werden. Auf Mobil fehlt eine optionale sticky Action Bar für den Primärstempel (`DESIGN.md`: `56px` hoch, volle Breite). | `ClockInButton`-Primäraktion auf `< 768px` als **sticky Action Bar** über der Bottom-Nav (mit `safe-area-inset-bottom`) anbieten, solange noch nicht eingestempelt/ausgestempelt; `hover:bg-red-800` durch semantisches Danger-Hover-Token ersetzen. | **P2** | Einhand-Bedienung auf der Baustelle ohne Suchen der Haupttaste. |
| `TodayEntryList.tsx:33-35` zeigt als Leerzustand nur grauen Zentrierttext (`Noch keine Einträge für heute`). | Durch strukturiertes `EmptyState`-Primitive ersetzen: Titel, 1 erklärender Satz + 1 direkte Aktion (z. B. Fokus/Scroll zum Stempel-Button oder „Nachtrag beantragen“). | **P2** | Keine toten weißen Flächen; neue Nutzer wissen sofort, was zu tun ist. |

### 3.3 Planungstafel & Ressourcenplaner (`PlanerPage.tsx`, `FilterBar.tsx`, `BoardGrid.tsx`, `PlanungPage.tsx`)

| Ist-Zustand | Konkreter Verbesserungsvorschlag | Priorität | Erwarteter Effekt |
|---|---|---|---|
| **`PlanungPage.tsx` (Alt-Planer `/planung`)** nutzt durchgehend kaltes `gray-*`, `red-*` und bei den Ansichts-Tabs (`Grobplanung`/`Feinplanung`, Z. 193) **hartes `bg-blue-600 text-white`**. Die Wochen-Pfeile & Input-Felder sind `< 44px` (`p-2`, `min-h-[36px]`). | Entweder `PlanungPage.tsx` vollständig auf `--zr-*`-Tokens (`bg-primary-600`, `border-ink-strong`, `min-h-[44px]`) migrieren oder mit `PlanerPage` konsolidieren, sodass keine visuell inkonsistente Parallel-Seite entsteht. | **P1** | Schließt die offensichtlichste Blau-Grau-Lücke in der Einsatzplanung. |
| **`PlanerPage.tsx` & `FilterBar.tsx`** mischen **48 Roh-Hex-Werte** (`#D8D2C6`, `#C2410C`, `#1C1B18`, `#5E5A50`, `#EFEBE3`), besitzen **keinen Dark-Mode-Support** und nutzen **`min-h-[34px]` / `min-h-[36px]` / `min-h-[38px]`** für fast alle Filter-, Navigations- und Aktionsbuttons. | Alle Inline-Hex-Werte durch Tailwind-Semantik (`border-border`, `text-ink`, `text-ink-muted`, `bg-primary-600`, `bg-surface-sunken`) bzw. `var(--zr-*)` ersetzen; alle Filter-Chips/Selects/Pfeile mindestens auf **`min-h-[44px]`** anheben. | **P1** | Einheitliche Token-Basis, Dark-Mode-Fähigkeit und WCAG-2.5.8-/DESIGN.md-Touch-Konformität. |
| **Mobile Planungstafel (`ms10-planer-mobil.png`)**: 4 Aktionsbuttons + Feiertage + 10 Filter/Ansichten stehen **offen über dem Board**, sodass das eigentliche Schichtraster auf dem Smartphone erst nach >600 px Scrollen beginnt und Spalten horizontal clippen. | Auf `< 768px` die Sekundäraktionen & Filter in ein **einklappbares „Filter & Ansicht (N aktiv)“-Panel** (min-h 44px) bündeln und für Mobil eine **Tages-/Mitarbeiter-Listenansicht (1 Tag je Karte mit Schichtkante)** als Standard anbieten statt eines 7-Tage-Rasters mit horizontalem Clip. | **P1** | Planungstafel wird auf dem Smartphone sofort nutzbar ohne Filter-Wand und Clipping. |
| `boardStyles.ts` nutzt für `THEMEN.dunkel` kaltes `slate-900/800/700` und für `PALETTE_HARM` gemischte Tailwind-Farben inkl. `indigo-700`/`violet-700`. | `THEMEN.dunkel` auf `DESIGN.md` Nachtschicht-Graphit (`#14161A` / `#1B1E23` / `#101216`) angleichen; Auftrags-/Qualifikationsfarben auf eine geprüfte, farbenblindheitssichere Handwerk-Palette (mit beibehaltenen Symbolen `✓/✕/•/▣/⚙`) umstellen. | **P2** | Konsistente Nachtschicht-Optik ohne Fremdfarben. |
| `BoardGrid.tsx` nutzt `onZellClick` + Pointer-Drag; ein explizites **`role="grid"` mit Pfeiltasten-Navigation** (Roving Tabindex laut `DESIGN.md` §3.8 `ShiftGrid`) fehlt noch. | Roving `tabIndex` + Pfeiltasten (`ArrowUp/Down/Left/Right`) auf Zellen ergänzen und fokussierte Zellen sichtbar mit `2px solid var(--zr-focus)` umrahmen. | **P2** | Vollständige Tastaturbedienbarkeit der Plantafel ohne Maus/Touch. |

### 3.4 Sätze / Qualifikationen, Auswertung & Audit (`SaetzePage.tsx`, `saetzeShared.ts`, `AnalyticsPage.tsx`, `AuditPage.tsx`)

| Ist-Zustand | Konkreter Verbesserungsvorschlag | Priorität | Erwarteter Effekt |
|---|---|---|---|
| `SaetzePage.tsx:66-70, 88, 103, 113` nutzt `text-gray-900`, `border-gray-200`, `bg-red-50` und aktive Tabs in **`border-blue-600 text-blue-600`**. `saetzeShared.ts:6-10` nutzt `focus:border-blue-600 focus:ring-blue-100` und `border-gray-300`. | Tabs auf `border-primary-600 text-primary-700 bg-primary-50/50` umstellen; `inputCls`/`labelCls` auf `border-ink-strong`, `text-ink`, `text-ink-muted` und globalen Fokus (`--zr-focus`) ohne blauen Ring umbauen. | **P1** | Saubere, kontraststarke Lohn-/Tarifformulare im einheitlichen Erscheinungsbild. |
| `SaetzePage` zeigt 7 Tabs nebeneinander (`Tarifgruppen`, `Stichtage`, `Mitarbeiter-Stundensätze`, `Zuschläge`, `Vier-Augen`, `Nachkalkulation`, `Änderungshistorie`), was auf schmalen Viewports stark umbricht. | Tabs mit horizontalem `overflow-x-auto` + klarer aktiver `3px`-Unterkante (oder Gruppierung in 4 Haupttabs + Historie-Button) ausstatten; Zahlen in Tabellen strikt rechtsbündig mit `tabular-nums`. | **P2** | Ruhiger Kopfbereich auf Tablet/Mobil; bessere Vergleichbarkeit von Euro-/Stundenbeträgen. |
| `AnalyticsPage.tsx` mischt **21 Roh-Hex-Werte** (`#D8D2C6`, `#C2410C`, `#1C1B18`, `#5E5A50`) und **40px-Tabs** (`min-h-[40px]`, Z. 175, 190); `AuditPage.tsx` nutzt noch `text-blue-600` auf dem Schild-Icon (Z. 27) und `text-gray-900`/`gray-600`/`gray-500`. | `AnalyticsPage`-Tabs auf `min-h-[44px]` und Tokens umstellen; `AuditPage` (GoBD-Prüfansicht) auf `PageHeader` + `3px`-Schichtkante und `text-primary-600`/`text-ink` migrieren, sodass auch Prüfer (`pruefer_readonly`) dieselbe ruhige Papier-/Graphit-Ästhetik sehen. | **P2** | Durchgängige Gestaltungsqualität bis ins Controlling und den GoBD-Prüferbereich. |

### 3.5 Mobile Navigation, Header & Banner (`MainLayout.tsx`, `Header.tsx`, `HeaderStampBar.tsx`, `Navigation.tsx`, `DemoBanner.tsx`)

| Ist-Zustand | Konkreter Verbesserungsvorschlag | Priorität | Erwarteter Effekt |
|---|---|---|---|
| `Navigation.tsx:182, 233` verwendet **`transition-all duration-150`** (Hard Ban!) und **`uppercase tracking-wide`** (Z. 239, 289, Hard Ban!). Mehrere Nav-Buttons unterschreiten `44px` (`min-h-[36px]` Z. 247, `min-h-[40px]` Z. 191, 314). | `transition-all` durch `transition-[width]` ersetzen; `uppercase tracking-wide` entfernen (ruhiges `text-xs font-semibold text-ink-muted` in Normalschreibung); Desktop-Item & Collapse-Buttons auf `min-h-[44px]` (`min-w-[44px]`) setzen; aktive Sidebar-Markierung auf `border-s-[3px]` (Schichtkante) vereinheitlichen. | **P1** | Beseitigt alle 3 Hard-Ban-/Vertragsverstöße in der Kern-Shell. |
| `Navigation.tsx:129` nutzt rohes `bg-amber-50 text-amber-900` für das mobile Backoffice-Hinweisbanner; `DemoBanner.tsx:116-155` nutzt ebenfalls rohes `amber-*`/`emerald-*` und Buttons mit **`min-h-[30px]`** (deutlich unter `44px`). | Beide Banner auf `InlineAlert`-Semantik (`--zr-warning` / `--zr-surface-sunken` + `3px` Schichtkante) und `min-h-[44px]`-Buttons umstellen; in `DemoBanner` auf schmalen Displays (`390px`) kompakten Zweizeiler statt langer Textwand erzwingen. | **P1** | Touch-Bedienbarkeit auf Mobil und mehr Platz über dem Fold im Demo-Modus. |
| `Header.tsx:54` hat `min-h-[40px]` am Sprach-Switcher (`locale-switcher`); auf `390px` Mobil konkurrieren Logo, `HeaderStampBar`, Sprach-Switcher, `HinweisBell` und `Abmelden` um knappe Breite. | Sprach-Switcher auf `min-h-[44px]` heben; auf `< 640px` sekundäre Header-Controls (`Abmelden`-Text bereits ausgeblendet, Sprache ggf. nur `DE`/`EN` oder ins Konto-Menü auslagern), damit `HeaderStampBar` (`Arbeit starten` / `Feierabend` + Status) nie gequetscht wird. | **P2** | Klarer, atembarer Mobile-Header ohne horizontale Enge, besonders bei längeren Status-Labels (`Pause beenden`). |
| `HeaderStampBar.tsx` + `MainLayout.tsx`: Auf `852×393` (Phone Landscape) verbrauchen `DemoBanner` + `Header` (`60px`) + `mobile-backoffice-banner` + fixe `Bottom-Nav` (`64px`) zusammen > 180 px der 393 px Gesamthöhe! | Dedizierte Landscape-Regel (`@media (max-height: 450px) and (orientation: landscape)`): Header auf `48px` komprimieren, `Bottom-Nav` auf `48px` (ohne zweizeilige Labels) oder seitliche `56px`-Rail umschalten und `DemoBanner` im Querformat einzeilig klappbar machen. | **P1** | Verhindert eingeklemmten Inhaltsbereich auf quer gehaltenen Smartphones (`852×393`). |

### 3.6 Empty States, Error States & Auth-Einstieg (`TodayEntryList.tsx`, `ErrorBanner.tsx`, `LoginForm.tsx`, `PasswortForgotPage.tsx`, `PasswortResetPage.tsx`)

| Ist-Zustand | Konkreter Verbesserungsvorschlag | Priorität | Erwarteter Effekt |
|---|---|---|---|
| `PasswortForgotPage.tsx:52` und `PasswortResetPage.tsx:68` verwenden **`bg-gradient-to-br from-blue-50 to-blue-100`** (Hard Ban: Blau-Verlauf!) und blaue Links/Buttons; `LoginForm.tsx` hat **12× `blue-*`**-Treffer. | Alle Auth-Seiten auf warmes Papier (`bg-surface-canvas`) mit klar umrandeter Graphit-/Papier-Karte (`1px` Kante, `3px` Safety-Orange-Schichtkante links) und `primary-600` CTAs umstellen. | **P1** | Erster Eindruck beim Login entspricht sofort der Handwerk-Cockpit-Identität statt Standard-SaaS-Blau. |
| Es existiert **kein zentrales `EmptyState`-Primitive** in `src/components/common/`. Leerzustände sind uneinheitlich (z. B. `TodayEntryList.tsx:33` nur grauer Text; `ms13-stundenzettel-leer.png` und `desktop-1440x900-1-time-tracking.png` zeigen leere Karten ohne Handlungsanstoß). | Gemeinsame Komponente `EmptyState` laut `DESIGN.md` §3.8 einführen (`Titel + 1 erklärender Satz + 1 Primär-/Sekundäraktion`, ohne dekorative Illustrationen) und in `TodayEntryList`, `HistoryEntryList`, `StundenzettelPage`, `ZertifikatePage`, `HinweisePage` einsetzen. | **P2** | Konsistente Führung bei leeren Listen und Erstnutzung. |
| `ErrorBanner.tsx:22` nutzt nur rohes `bg-red-50 text-red-700` ohne Icon, ohne `1px`-Rahmen/Schichtkante und ohne optionalen „Erneut versuchen“-Button; `DataBreachAlert.tsx:49` nutzt **`animate-pulse`** (Hard Ban). | `ErrorBanner` zu `InlineAlert` (`3px` linke `danger`/`warning`-Schichtkante, Icon + klarer Fehlertext + optionaler Retry-Button `min-h-[44px]`, `role="alert"`) aufwerten; `animate-pulse` in `DataBreachAlert` durch statische, kontraststarke Signal-Kante + klares Frist-Badge ersetzen. | **P1** | Fehlerzustände sind sofort erkennbar, barrierefrei, nicht-nervös und direkt behebbar. |

---

## 4. Barrierefreiheit (WCAG 2.1 AA) & Dichte-Empfehlungen

### 4.1 WCAG 2.1 AA, Farbenblindheits-Sicherheit & Motorik

1. **Farbunabhängigkeit (Non-Reliance on Color):**
   - Positiv: `HeaderStampBar`, `ClockInButton` und `BoardGrid`/`boardStyles` koppeln Status bereits an **Icon/Symbol + Text** (`Arbeitszeit läuft`, `In Pause`, `✓`, `✕`, `▣`, `⚙`).
   - Nachzubessern: In `PlanerPage` (`Abwesenheit`) und einigen Tabellen-Badges (`Arbeitsunfälle`, `Inbox`) sowie in `KpiKarte` darf die Farbe nicht als primärer Unterscheider fungieren — jede Statuszelle bzw. jeder Statuschip sollte die einheitliche 4-Stufen-Rhythmik (`ruht` / `läuft` / `prüfen` / `blockiert`) mit Icon + Text abbilden.
2. **Kontrast (4,5:1 Text / 3,0:1 UI-Grenzen):**
   - Die definierten Tokens in `DESIGN.md` erfüllen AA (Text `15,70:1` / `6,29:1`, Akzent `#C2410C` auf Weiß `5,18:1`, `--zr-border-strong` `#8A8375` `3,45:1`).
   - Problem im Ist-Code: Viele Inputs und Rahmen nutzen noch `#D8D2C6` (`border-ink-border`, dekorativ, `< 3:1`!) oder `border-gray-200`/`300` als interaktive Grenze. **Vorschlag:** Interaktive Controls (`input`, `select`, `checkbox`, Sekundär-Buttons) konsequent auf `--zr-border-strong` (`#8A8375`, `>= 3,45:1`) legen, reine Container-Trennlinien auf `--zr-border` (`#D8D2C6`).
3. **Tastatur & Fokus (`2.4.7`, `2.4.11`):**
   - `saetzeShared.ts` und vereinzelte Dialoge dürfen `:focus-visible` nicht mit `focus:outline-none` unterdrücken.
   - `scroll-margin-bottom: 80px` (wegen fixer Mobile-Bottom-Nav `64px`) und `scroll-margin-top: 72px` (Header) global für fokussierte/angesprungene Elemente ergänzen, damit der Fokus beim Tabben nie hinter Sticky-Leisten verschwindet (WCAG 2.4.11).
   - `BoardGrid` & `DataTable` für Pfeiltasten-Navigation (`role="grid"`) ausbauen.
4. **Bewegung (`prefers-reduced-motion`):**
   - `index.css:113-122` setzt bereits `animation-duration: 0.01ms !important` und `transition-duration: 0.01ms !important`. Ergänzend müssen `animate-pulse` (`DataBreachAlert`, `KapazitaetsStreifen`) und `pulse-slow` in `tailwind.config.js` komplett entfernt werden.

### 4.2 Dichte, Tabellen & Responsive Transformation

- **Desktop 3-Zonen-Architektur (`>= 1280px`):** `MainLayout` hat aktuell nur Rail (`232–256px`) + Hauptbereich (`max-w-[1440px]`), aber noch keine optionale `320px`-Kontextspalte. Empfehlung: `PageShell`-Layout-Variante mit optionalem `aside` (`320px`) für `DashboardPage` („Meine Zeit“ + Heute-Buchungen) und `PlanerPage` (Konfliktliste), während der Hauptarbeitsbereich bei `max-w-[1120px]` ruhig lesbar bleibt.
- **Tabellenzeilen & Mobil-Umbruch (`320–390px`):** Statt horizontal überlaufender Tabellen (`ms15-unfall-liste-mobil.png`) ein gemeinsames `DataTable`-Primitive mit zwei Ansichten: Desktop-Tabelle (`40px` Zeilenhöhe, `tabular-nums` rechtsbündig, `scope="col"`) und automatische Mobil-Karten (`min-h-[48px]`, `3px` Schichtkante links, Status-Chip oben links).
- **Barlow Self-Hosting:** `Barlow` Variable oder statische Gewichte `400/500/600/700` als lokale WOFF2-Dateien unter `zeitralle/frontend/public/fonts/` (oder `@fontsource/barlow` lokal gebündelt, ohne externes CDN wegen DSGVO & Offline-PWA) per `@font-face` einbinden, damit Bau-Werkzeug-Typografie tatsächlich greift.

---

## 5. Empfohlene Umsetzungsreihenfolge (Stage 3 `W-C1`…`W-C7`)

1. **`W-C1` (Tokens, Barlow & Dark Mode):** Self-hosted `Barlow` WOFF2 + `@font-face`, vollständige `:root`- & `[data-theme="dark"]`-/`prefers-color-scheme`-Tokens in `index.css`, Tailwind-Config auf `var(--zr-*)` umstellen, `pulse-slow` entfernen.
2. **`W-C2` (Shell & Mobil-Navigation):** `Navigation.tsx` (`transition-all` & `uppercase tracking-wide` raus, `44px`-Ziele, `3px`-Schichtkante), `Header.tsx` + `DemoBanner.tsx` (`44px`, Phone-Landscape-Regel `852×393`, `scroll-margin-bottom`).
3. **`W-C3` & `W-C5` (Primitives & Kern-Stempel):** `EmptyState` & `InlineAlert` (ersetzt `ErrorBanner` + `animate-pulse`), `FormField` (löst `saetzeShared.ts`-Blau ab), `WorkDurationDisplay` (2:1 / kein 3-Card-Blau), Auth-Seiten ohne Blau-Gradient.
4. **`W-C4` (Fachflächen & Datenraster):** `PlanungPage`, `PlanerPage`/`FilterBar` (Roh-Hex raus, `>= 44px`, Mobil-Filter-Schublade, `role="grid"`), `SaetzePage`, `AuditPage`, `ZeitkartePanel`/`MonatsabschlussPage` tokenisieren.
5. **`W-C7` (Visual Proof Gate — zwingend nach Migration):** Vollständiger frischer Screenshot-Satz in `zeitralle/frontend/visual-proof/` bei `1440×900`, `390×844` **und** `852×393` (Cockpit, Stempeln, Planungstafel, Sätze, Fehler- & Leerzustand, Dark Mode) plus automatischer Kontrast-/44px-Check und neuer kontextblinder Goldfish-Abnahme.
