# DESIGN.md — TimeStamps

> **Fassung 3 (Multi-Tenant Theme & Branding Update 2026-12-12).** Verbindlicher
> Design-Vertrag für **TimeStamps** (ehemals TimeStamps) mit dynamischen
> Mandanten-Themes (`--zr-*`), 5 Branchen-Presets, optionaler Markenfarbe +
> Header-Namen sowie hellem Tageslicht- und Nachtschicht-Dunkelmodus.

## Aesthetic Direction
- **Domain & Visual Reference:** Handwerk-, Bau- und Betriebs-Cockpit für
  Zeiterfassung, Schichtplan und prüfbare Lohnvorbereitung. Referenzen:
  Werkzeugbrett, Baucontainer, Planunterlage, Sicherheitskennzeichnung — kein
  Marketing-Dashboard.
- **Surface Mode:** Ruhige mineralische/warme Neutrale im Tageslicht-Modus;
  mattes Schiefer-Graphit im Nachtschicht-Dunkelmodus (`[data-theme="dark"]`).

## Dynamic Theme Tokens & 5 Presets
Alle Primärfarben (`primary.50`…`primary.900`) sowie Oberflächen-Tokens in
`frontend/tailwind.config.js` und `frontend/src/index.css`
werden dynamisch über `--zr-*` und `--zr-*-rgb` CSS Custom Properties gespeist
(Fallback-Defaults für JS-freie Render in `:root` und `[data-theme="dark"]`).

| Preset-Key | Name | Light (Canvas / Surface / Accent) | Dark (Canvas / Surface / Accent) |
|---|---|---|---|
| `bau_orange` | Bau-Orange | `#F7F5F0` / `#FFFFFF` / `#C2410C` | `#14161A` / `#1B1E23` / `#FB923C` |
| `industrie_blau` | Industrie-Blau | `#F4F7FA` / `#FFFFFF` / `#1D4ED8` | `#151619` / `#1D1F24` / `#60A5FA` |
| `buero_smaragd` *(Default)* | Büro-Smaragd | `#F4F8F6` / `#FFFFFF` / `#047857` | `#111513` / `#171D1A` / `#2EC492` |
| `obsidian_gold` | Obsidian-Gold | `#F9F7F2` / `#FFFFFF` / `#92600A` | `#141311` / `#1D1B18` / `#EAB308` |
| `alpin_graphit` | Alpin-Graphit | `#F6F7F9` / `#FFFFFF` / `#334155` | `#161617` / `#1F1F21` / `#A1A8B3` |

### Default-Tokens (`buero_smaragd` Licht)
- **Canvas / Surface / Sunken:** `#F4F8F6` / `#FFFFFF` / `#E6EFEA`
- **Border / Border Strong:** `#C7DBD0` (dekorativ) / `#6B8577` (interaktiv)
- **Text Primary / Muted:** `#111C17` / `#445B50`
- **Einziger Akzent (`--zr-accent`):** `#047857` Smaragd (5,48:1 mit Weiß) — nur
  Primäraktion, aktiver Zustand, Fokusnähe. Hover `#065F46`, Subtle `#ECFDF5`,
  Text-Ink `--zr-accent-text` (`#03664A`, `primary.ink`, `>= 5.5:1` auf Subtle & Surface;
  Dark `#43CA9D` `>= 5.5:1` auch auf `bg-primary-100`).
- **Custom Hex & WCAG-Schutz:** Eigene Mandanten-Akzentfarben (`brand_accent_hex`)
  müssen auf Weiß mindestens **WCAG AA `4.5:1`** erreichen; im Dark-Mode leitet
  `deriveAccentScale(hex, true)` automatisch eine kontraststarke helle
  Nachtschicht-Variante, `--zr-accent-text` sowie `--zr-accent-contrast`
  (`#111215` vs. `#FFFFFF`) ab.
- **Signale & Pills (nur Status):**
  - Success / läuft: `#15803D` (5,02:1 mit Weiß) | Dark `#86EFAC` (Kontrast `#0C0D10`, >= 10:1)
  - Warning / prüfen: `#A16207` (4,92:1 mit Weiß) | Dark `#FCD34D` (Kontrast `#0C0D10`, >= 10:1)
  - Danger / blockiert: `#B91C1C` (6,47:1 mit Weiß) | Dark `#FCA5A5` (Kontrast `#0C0D10`, >= 10:1)
  - Info / Violet: `--zr-info` (`#1D4ED8` / `#93C5FD`) & `--zr-violet` (`#6D28D9` / `#C4B5FD`)
  - Semantische Badges: `.zr-pill-success`, `.zr-pill-warning`, `.zr-pill-danger`, `.zr-pill-info`, `.zr-pill-violet`, `.zr-pill-neutral`, `.zr-pill-accent`.
- **Fokus:** `var(--zr-focus)`, `outline: 2px solid`, `offset: 2px`, nie entfernt.

## White-Label Branding
- `brand_name_override` (max. 64 Zeichen, leer = `TimeStamps`) steuert dynamisch
  den Header-Markennamen sowie `document.title` (`${brandName} - Zeiterfassung`).
- Mandanten-Branding wird unter `GET /api/v1/branding` für alle Rollen geladen
  und per `tenant_id` lokal zwischengespeichert, um Reload-Flackern zu vermeiden.

## Hell/Dunkel: eine Regel, ein Schalter (Wave 10A)
- **Rangfolge** — an vier Stellen identisch (`readStoredColorMode()` in
  `frontend/src/theme/context.ts`, Pre-Paint-Skript in
  `frontend/index.html`, Pre-Paint-Skript in
  `api-showcase/static/index.html`, `getStoredColorMode()` in
  `api-showcase/static/theme.js`): gespeicherter Wert
  `timestamps_color_mode` (`light` | `dark`) → `prefers-color-scheme` →
  `light`. Ist der Speicherzugriff gesperrt, entscheidet weiterhin das
  Betriebssystem. Das Skript setzt `data-theme` vor dem ersten Farbauftrag
  und im Dunkelmodus auch `meta[name="theme-color"]` auf `#111513`, React
  liest denselben Wert. Guard:
  `frontend/src/theme/__tests__/lightDarkMode.test.tsx`.
- **Schalter:** `ThemeModeToggle` (Icon + „Hell / Dunkel"), ein fester
  `aria-label`, `aria-pressed` = Dunkel aktiv, `title` nennt die Aktion,
  44×44, aktives Wort fett und mit Kante darunter (wie ein Tab; in der Sandbox
  auf allen drei Theme-Pfaden), inaktives `text-ink-muted` (≥ 4,5:1 in beiden
  Modi). Unter 640 px bleibt das Label nur dort sichtbar, wo die Kopfzeile
  Raum hat: Der `PublicHeader` (Login, Admin-Login, Rechtskompass,
  Demo-Videos) setzt `showLabelOnMobile`; Landingpage, Hauptnavigation und
  API-Sandbox sind auf dem Handy voll und zeigen nur das Icon. Die
  Hinweis-Glocke der Hauptnavigation nennt die Zahl der offenen (und darin
  kritischen) Hinweise in `aria-label` und `title`, nicht nur im Zähler.
- **Statische Blöcke = Default-Preset:** `:root` und `[data-theme="dark"]` in
  `index.css` spiegeln `buero_smaragd` genau (Dunkel: Canvas `#111513`, Surface
  `#171D1A`, Sunken `#0B0E0D`, Text `#EBF0EE`, Muted `#9FB0A8`, Akzent
  `#2EC492`, Border `#27352F` / `#637A70`, Fokus `#EBF0EE`). Sie gelten vor
  dem React-Mount und tragen verschachtelte dunkle Inseln. Guard:
  `frontend/src/theme/__tests__/themeParity.test.tsx`.
- **Dunkle Insel:** Nur was eine dunkle Bühne braucht (3D-Canvas im
  VR-Cockpit, `frontend/src/components/cockpit/VrStage.tsx`), trägt
  selbst `data-theme="dark"` und ist mit „3D-Bühne" beschriftet. Die
  Dunkel-Tokens des aktiven Mandanten stehen inline auf demselben Element
  (`buildThemeVariables(branding, 'dark')` in
  `frontend/src/theme/domTheme.ts`); ohne sie würde der statische
  Block ein anderes Preset oder eine eigene Akzentfarbe in der Insel
  überschreiben. Kopfzeile, Infobalken und Quick-Portals folgen dem aktiven
  Modus. Ohne erkanntes Headset sind VR- und AR-Button sekundäre Buttons und
  grauen auf 70 % ab (bei 50 % läge der Text im Hellmodus bei 3,3:1). Keine
  `slate-*`/`gray-*`-Umwege.
- **Seitenaufbau:** Die vier Module der Landingpage liegen in einem
  asymmetrischen Raster (7/5 und 5/7 von 12 Spalten), nicht in vier gleichen
  Kästen; der Abschnitt ist
  `frontend/src/components/landing/LandingPillars.tsx`, die
  Demo-Szenarien liegen in `landingScenarios.ts`. Die Schnellstart-Schritte
  der API-Sandbox sitzen auf einer gemeinsamen Linie mit kurzem
  Akzent-Segment (eine Folge: senden, abrufen); Micro-Labels stehen in
  Normalschreibung. Jedes Band der Landingpage beginnt auf derselben linken
  Kante wie die Marke: Das Seitenpolster liegt immer am zentrierten Container
  (`max-w-6xl px-4`), nie am randvollen Abschnitt — sonst rückt der Inhalt am
  Desktop um 16 px nach links.
- **Video-Anleitungen:** Bis zum Klick steht eine getheme Startfläche
  („Video abspielen"), der Player wird erst dann gemountet. Fehlt die Datei,
  erscheint ein Hinweis — ein fehlgeschlagenes `<source>`-Element erreicht
  den `onError` des `<video>` nie, deshalb liegt `src` direkt am Video. Die
  Anzahl im Titel zählt aus den Daten. Filter-Chips (Videos, Rechtskompass)
  sind 40 px hoch; das Suchfeld des Rechtskompass füllt am Handy die Zeile.
  Guard für Aufbau, Video-Fläche und ein Erscheinungsbild von Sandbox und App:
  `frontend/src/theme/__tests__/wave10aVisualGuards.test.tsx`.
- **Scrim:** Overlays nutzen `bg-scrim` (`--zr-scrim`: Hell
  `rgb(28 27 24 / 0.5)`, Dunkel `rgb(0 0 0 / 0.66)`) statt `bg-black/60`.
  Tailwind 3.3 kompiliert `bg-[var(--zr-x)]/NN` nicht — Alpha braucht die
  `--zr-*-rgb`-Kanäle oder einen eigenen Token.
- **Dialog-Flächen unter `<body>`:** Die Glas-Regel des Standarddesigns
  (`saas_modern`, `uiVariants.css`) gibt jedem `header`, jeder
  `bg-surface`-Fläche und jedem `[role="dialog"]` ein `backdrop-filter` — und
  eine Fläche mit `backdrop-filter` ist der Bezugspunkt ihrer
  `position: fixed`-Nachfahren. Ein `fixed inset-0`-Overlay, das an der
  Aufrufstelle in einer Karte rendert, deckt deshalb nur diese Karte (#218:
  Titel der Rückfrage auf dem Smartphone über dem Bild). `ConfirmDialog`
  rendert deshalb per `createPortal` direkt unter `<body>` (ohne `document`,
  am Server, an der Aufrufstelle), ebenso `GpsConsentModal`. Portale hängen
  in der Reihenfolge des Einhängens unter `<body>`: Ein Modal, das über
  einem anderen öffnet, ist das spätere im Dokument und bekommt Tab,
  Shift+Tab und Escape; der Dialog darunter holt den Fokus nicht zu sich
  (`istObersterDialog` in `ConfirmDialog.tsx`). Ein neues Overlay genauso
  bauen oder belegen, dass seine Aufrufstellen außerhalb von Glas-Flächen
  liegen; Wächter: `e2e-visual/antraege-genehmigen-dialog-issue218.spec.ts`
  und `e2e-visual/gps-freigabe-ueber-rueckfrage-issue218.spec.ts`.
- **API-Sandbox** (`/api-sandbox/`, ohne Build-Step): dieselben `--zr-*`-Werte
  in `theme.css` (`:root`, `[data-theme="dark"]` und ohne JS über
  `prefers-color-scheme`), derselbe Speicherschlüssel, derselbe Schalter;
  dessen Logik liegt in `theme.js`, nicht im API-Skript `app.js`. Sekundäre
  Buttons ruhen auf `--zr-sunken` und heben beim Hover auf den eigenen Token
  `--surface-hover` ab (Hell `#E5DFD3`, Dunkel `#1A1D23`). Sie soll wie die App
  aussehen, nicht wie eine Fremd-Site: derselbe Schrift-Stack
  (`Barlow → Segoe UI → system-ui`, `--font-sans`), dieselbe „TS"-Kachel wie
  `BrandMark` und der Haupt-Header, Radien 6 px an Bedienelementen und 8 px an
  Karten, DSGVO-Hinweis als eingezogener Kasten mit Warnkante statt
  Vollbreite-Streifen, Nav am Handy in drei Spalten. Das Stylesheet ist nach
  Verantwortung geteilt: `theme.css` (Tokens), `controls.css` (Bedienelemente,
  Schalter), `styles.css` (Seite).
- **Nicht enthalten:** ein Live-Listener auf `prefers-color-scheme` während
  der laufenden Sitzung (Neuladen genügt).

## Optische UI-Varianten & 5. Variante `brushed_graphite`
Schaltbare Varianten im bestehenden Design-Umschalter
(Einstellungen → Design & Kunden-Branding → Optische Oberflächen-Variante):
- `werkbank_klar` *(Klassisch)*: 8px-Kanten, ruhige Papier-/Graphit-Flächen, ausgewogene Dichte.
- `saas_modern` *(Standard · Modernes Glas-Studio)*: präzise 14px/10px-Radien, dezenter getönter Ambient-Canvas und Apple/Google-inspirierte Frost-Glas-Ebenen (`blur(16px) saturate(155%)`, `0.80`/`0.78` Opazität, 1px-Lichtkante in Light & Dark) ohne Neon- oder Glow-Slop. Regelwerk: `theme/uiVariants.css`, direkt nach `index.css` geladen.
  - **Rahmen der Glas-Flächen:** Die Haarlinie ersetzt nur neutrale Rahmen-Farben (`border`, `ink.border`, `ink.strong`), und nur dort, wo sie als Rahmen genutzt werden: Die Fläche setzt das nicht vererbte `--zr-frame` (`--zr-border-strong` bei `0.38`, Dark `rgba(255, 255, 255, 0.11)`), im `borderColor`-Maßstab von `tailwind.config.js` lösen diese drei Token darauf auf (`bg-ink-border` & Co. behalten den klaren Token-Wert). Ausdrücklich deklarierte Rahmenfarben gewinnen weiterhin (Akzent-Kanten wie `border-l-primary-600`, `zr-schichtkante-*`, Hover-/Focus-Rahmen). Wächter: `e2e-visual/rahmenfarben-guard.ts` (misst den Ruhezustand), eingesetzt in `theme-matrix-wcag.spec.ts` und im geführten Ablauf `saas-modern-rahmen.spec.ts` (deckt auch den Hover-Rahmen ab).
- `leitstand_kompakt`: 4px-Radien, verdichtete Kartenabstände (`0.75rem`/`1rem`), kompaktere `space-y-4`-Abstände und `@media (pointer: fine)` 38px-Desktop-Inputs bei >= 44px Touch.
- `kontrast_barrierefrei` *(Kontrast Plus)*: `17px`-Root-Schrift auf `:root`, 6px-Radien, 2px-Rahmen, verstärkte Fokus-Ringe und automatischer `textMuted`/`border`-Kontrast-Boost.
- `brushed_graphite` *(Brushed Graphite Satin-Chrom, Opt-in)*: Guard-Tests in `src/theme/__tests__/brushedGraphite.test.tsx`.

- **Kein heller Grund:** Graphite rendert immer auf der Dunkelbasis
  (`data-theme="dark"`, siehe `isDarkBase` in `theme/presets.ts`). Hell/Dunkel
  wechselt nur die Tiefe: Hell = *Satin* (angehobener Titanium-Schliff), Dunkel = *Graphit* (eloxiert).
  Das gewählte Farbschema bleibt erhalten. Auf der Design-Karte heißt der
  Schalter in diesem Zustand „Tiefe" (Satin heller / Graphit tiefer), und die
  Swatches der Farbschemata zeigen die neutrale Titanium-Graphit-Fläche statt ihrer Dunkeltöne.
- **Material statt Dekoration** (`theme/brushedGraphite.css`, jede Regel an
  `[data-ui-variant="brushed_graphite"]` gebunden, nach `index.css` geladen):
  feine horizontale Bürstung auf dem Canvas (SVG-Turbulence, Alpha `0.025`),
  Satin-Schimmer mit zweifarbiger Chrom-Lichtkante oben (`linear-gradient` + `border-top-color`),
  versenkte Eingabefelder. Kein Glow, keine Animation, keine `box-shadow`-Überschreibungen —
  Fokus-Ringe bleiben unangetastet.

| Token | Satin (Hell) | Graphit (Dunkel) |
|---|---|---|
| Canvas / Surface / Sunken | `#131519` / `#1B1E24` / `#0D0E12` | `#0A0B0E` / `#121418` / `#060709` |
| Border / Border Strong | `#2E333D` / `#7E8696` | `#262A32` / `#767E8E` |
| Text Primary / Muted | `#F1F3F6` / `#ABB2BF` | `#F1F3F6` / `#ABB2BF` |
| Success / Warning / Danger | `#4ADE80` / `#FBBF24` / `#F87171` | identisch |
| Info / Violet | `#60A5FA` / `#C4B5FD` | identisch |

- **Kontrast:** Text ≈ 15–16,6:1, Muted 7,8–9,2:1; Signale, Subtle-Flächen und die
  Akzente aller fünf Presets ≥ 4,5:1 auf Graphit — per Test für beide Tiefen
  abgesichert. Gefüllte Status-Buttons tragen dunkle Tinte
  (`--zr-graphite-ink: #090A0D`, >= 7:1), ihre Hover-Töne für Success (`#36C96C`) und Danger (`#EC5A5A`)
  kommen aus der CSS und werden mitgeprüft. Chips und Badges mit rohen Tailwind-Paaren
  folgen sowohl auf Graphit als auch über das `[data-theme="dark"]`-Sicherheitsnetz in `index.css` den semantischen `--zr-*`-Signal-Tokens.
- **Betrieb:** Das Backend kennt den Wert erst nach Migration `c8d9e0f1a2b3`
  (CHECK-Constraint `check_ui_variant_values`). Ohne Migration akzeptiert der
  Parser den Wert, das Speichern endet mit 500 — erst migrieren, dann das
  Frontend ausrollen. Ältere Bundles fallen auf `werkbank_klar` zurück.
- **Visual Proof:** `node scripts/visual-proof-graphite.mjs [baseUrl]` gegen
  `npm run preview`; PNGs in `frontend/visual-proof/graphite-*.png` für
  1440×900 und 390×844. Bricht bei Seitenfehler, nicht angewandter Variante
  oder horizontalem Überlauf ab.

## Typography
- **Familie:** Barlow (DIN-1451-nah, OFL), self-hosted variable WOFF2
  (400/500/600/700), Fallback `"Segoe UI", system-ui, sans-serif`.
  Kein Inter/Poppins als Monokultur.
- **Display:** 32/36, 600, `-0.02em`; **H2:** 24/30, 600; **H3:** 18/24, 600.
- **Body:** 16/24, 400; **Dense:** 14/20; **Label:** 13/18, 500.
- **Zahlen:** `font-variant-numeric: tabular-nums`, 600, rechtsbündig;
  Einheiten eine Stufe kleiner und `--zr-text-muted`.
- **Verboten:** gesperrte Großbuchstaben-Labels, Eyebrows, kursive
  Einzelwort-Betonung in Überschriften, Blocksatz.

## Layout & Elevation
- **Grid:** Desktop Rail 232 + Haupt max. 1120 + Kontext 320; Seite
  16/24/32; max. 1440. Mobil: Header 56, Bottom-Nav ≤ 5, Inhalt einspaltig.
- **Dichte:** Tabellenzeile 40 Desktop / 48 Mobil; Karten nur zur Gruppe,
  keine gleichförmigen 3er-Grids; asymmetrische Splits 2:1.
- **Radien:** 4 Inputs/Chips, 6 Buttons, 8 Panels, 12 nur Dialog.
- **Tiefe:** 1px-Kante + max. `0 1px 2px rgba(0,0,0,.06)`; Dialog darf
  größeren Schatten. Kein `shadow-xl`/`shadow-2xl`.
- **Bewegung:** 150ms `color`/`transform`, 200ms Overlay; nie
  `transition: all`; `prefers-reduced-motion` ist Pflicht.
- **Touch:** Primäraktion 48×48 (Mobil 56 hoch), Sekundär 44×44, 8–12 Abstand.
- **Symbol + Text:** Mindestens 4 px Luft zwischen Symbol und Beschriftung, in
  `Button` und `Chip` 4–8 px am Symbol (typisch `me-1`/`me-1.5`/`me-2` vor bzw.
  `ms-1`/`ms-1.5`/`ms-2` nach dem Text, logische Seiten für RTL; ohne starre
  Kopplung an die Symbolgröße). `Button` und `Chip` tragen kein `gap`; rohe
  `<button>` und `<Link>`/`<a>` tragen entweder denselben Abstand am Symbol oder
  ein eigenes `gap-*` (z. B. `gap-1.5` bis `gap-2.5`). Abgesichert über
  `buttonSymbolAbstand.test.ts`.
- **Breite Tabellen:** Scrollt eine Tabelle waagerecht, klebt die erste Spalte
  (Name, Ressource) links (`sticky left-0 z-10`, `border-r`, deckendes `bg-*` –
  nie halbtransparent, sonst scheint der gescrollte Inhalt hindurch) und trägt
  den Ton der Zeile (Hover, Bearbeitungszustand). Die Kopfzelle derselben
  Spalte klebt links und oben (`sticky left-0 top-0 z-30`), der `thead` darüber
  (`sticky top-0 z-20`). Vorbild: `AbwesenheitsMatrix.tsx`, `KontenTabelle.tsx`.
- **Signatur:** die **Schichtkante** — 3px links an Zeilen, Karten und
  Schichtblöcken, Träger des Status, immer mit Icon + Text gepaart.

## Multi-Device-Planer- & Arbeitsflächen-Standard (`<ResizableMaximizeCanvas>`)
- **Verbindliches Prinzip:** Jede komplexe Planungs-, Schicht-, Kalender-,
  Auswertungs- und Tabellen-Arbeitsfläche nutzt `<ResizableMaximizeCanvas>`
  (`frontend/src/components/common/ResizableMaximizeCanvas.tsx`), damit weder
  Container-Breiten (`max-w-[1440px]`, `max-w-5xl`) noch statische Höhen
  Inhalte abschneiden oder Doppel-Scrollbars erzeugen.
- **Desktop (`>= 1024 px`):**
  - Kopfzeile mit Titel, kompakten Arbeitsflächen-Steuerelementen und
    **Maximieren / Vollbild**-Schalter; **Doppelklick auf die Kopfzeile** oder
    Klick auf den Button öffnet ein fokus-sicheres Vollbild-Overlay
    (`fixed inset-3 z-40`), das sauber aus `MainLayout` ausbricht.
  - Schließen jederzeit per `Escape`, sichtbarem `Zurück / Schließen`-Button
    (`>= 44×44 px`) oder erneuten Doppelklick auf die Kopfzeile.
  - Ziehbare Höhen-Anfasser am unteren Rand (mit `localStorage`-Persistenz je
    `storageKey`) plus `Auto-Höhe`-Zurücksetzen-Button; optionaler
    `?fullscreen=1`-Popout-Knopf für dedizierte Vollbild-Tabs / Zweitmonitor.
- **Tablet (`768–1023 px`):**
  - Volle Container-Breite, saubere horizontale Scrollführung innerhalb der
    Arbeitsfläche mit festem (`sticky`) linkem Ressourcen-/Mitarbeiter-Kopf,
    mindestens `44×44 px` Touch-Zielen und optionalem Kompakt-Vollbild.
- **Smartphone (`< 768 px`):**
  - Keine abgeschnittenen Ränder und keine erzwungene Min-Höhe (`h-auto`);
    wo Tageskarten vorgesehen sind (z. B. Planer-Tageskarten,
    Mitarbeiter-Karten), bleiben diese primär, während Tabellen-/Matrix-Ansichten
    mit horizontalem Touch-Scroll und responsivem Vollbild (`fixed inset-3 z-40`)
    bedienbar sind.
- **A11y & Anti-Slop:** Alle Canvas-Steuerungen nutzen `--zr-*`-Tokens,
  `1 px`-Kanten ohne `shadow-xl`/`shadow-2xl`, `150–200 ms`-Übergänge ohne
  `transition-all` sowie `aria-expanded` / `role="dialog"` im Vollbild.

## Status-Rhythmik
| Zustand | Farbe | Textbeispiel |
|---|---|---|
| `ruht` | neutral | „Nicht gestempelt" |
| `läuft` | Success | „Arbeitszeit läuft" |
| `prüfen` | Warning | „Prüfen: Pause fehlt" |
| `blockiert` | Danger | „Gesperrt: Ruhezeit" |

Status steht überall an derselben Stelle, immer mit Icon **und** Text —
nie nur Farbe. Keine dekorativen Punkte, keine pulsierenden Elemente.

## Forbidden in This Repo (Anti-Slop Invariants)
- Zero blue/purple/indigo gradients, zero glow orbs, zero glass stacks,
  zero gradient text.
- Zero emoji-as-icon, zero `✨`-badges, zero Sparkle-Hero, zero
  three-equal-card feature grids.
- Zero `rounded-2xl` on nested containers, zero `shadow-xl`/`shadow-2xl`
  mush, zero `transition: all`.
- Zero hardcoded `primary.*` orange hexes in `tailwind.config.js`, zero
  icon-only buttons without accessible label, zero color-only status, zero
  placeholder-as-label.
- Zero uppercase tracked labels/eyebrows, zero decorative KPI counters or
  fake charts.

## Visual Proof (Merge-Gate)
Screenshots bei 1440×900 und 390×844 für Cockpit, Zeiterfassung,
Schichtplan, Einstellungen (Design & Kunden-Branding, Hell & Dunkel), Fehler-
und Leerzustand. Zero-Context-Kritiker (Goldfish) sieht nur die PNGs;
`REJECT: AI-SLOP` bei ≥ 2 Veto-Punkten. Kontrast- und 44px-Prüfung laufen
zusätzlich in CI.
Wave 10A: `frontend/visual-proof/wave10a-*.png` — Landingpage,
Login, Rechtskompass, Demo-Videos, API-Sandbox und VR-Cockpit (Bühne separat)
je Hell und Dunkel, 1440×900 und 390×844.
