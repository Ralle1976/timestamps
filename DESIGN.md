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
`zeitralle/frontend/tailwind.config.js` und `zeitralle/frontend/src/index.css`
werden dynamisch über `--zr-*` und `--zr-*-rgb` CSS Custom Properties gespeist
(Fallback-Defaults für JS-freie Render in `:root` und `[data-theme="dark"]`).

| Preset-Key | Name | Light (Canvas / Surface / Accent) | Dark (Canvas / Surface / Accent) |
|---|---|---|---|
| `bau_orange` *(Default)* | Bau-Orange | `#F7F5F0` / `#FFFFFF` / `#C2410C` | `#14161A` / `#1B1E23` / `#FB923C` |
| `industrie_blau` | Industrie-Blau | `#F4F7FA` / `#FFFFFF` / `#1D4ED8` | `#11151C` / `#181E29` / `#60A5FA` |
| `buero_smaragd` | Büro-Smaragd | `#F4F8F6` / `#FFFFFF` / `#047857` | `#101715` / `#16201D` / `#34D399` |
| `obsidian_gold` | Obsidian-Gold | `#F9F7F2` / `#FFFFFF` / `#92600A` | `#111215` / `#181A1F` / `#EAB308` |
| `alpin_graphit` | Alpin-Graphit | `#F6F7F9` / `#FFFFFF` / `#334155` | `#121417` / `#191C21` / `#94A3B8` |

### Default-Tokens (`bau_orange` Licht)
- **Canvas / Surface / Sunken:** `#F7F5F0` / `#FFFFFF` / `#EFEBE3`
- **Border / Border Strong:** `#D8D2C6` (dekorativ) / `#8A8375` (3,76:1, interaktiv)
- **Text Primary / Muted:** `#1C1B18` (17,22:1 auf Weiß) / `#5E5A50` (6,31:1 auf Canvas)
- **Einziger Akzent (`--zr-accent`):** `#C2410C` Safety-Orange (5,18:1 mit Weiß) — nur
  Primäraktion, aktiver Zustand, Fokusnähe. Hover `#9A3412`, Subtle `#FDF0E7`.
- **Custom Hex & WCAG-Schutz:** Eigene Mandanten-Akzentfarben (`brand_accent_hex`)
  müssen auf Weiß mindestens **WCAG AA `4.5:1`** erreichen; im Dark-Mode leitet
  `deriveAccentScale(hex, true)` automatisch eine kontraststarke helle
  Nachtschicht-Variante sowie `--zr-accent-contrast` (`#111215` vs. `#FFFFFF`) ab.
- **Signale (nur Status):**
  - Success / läuft: `#15803D` (5,02:1 mit Weiß) | Dark `#86EFAC`
  - Warning / prüfen: `#A16207` (4,92:1 mit Weiß) | Dark `#FCD34D`
  - Danger / blockiert: `#B91C1C` (6,47:1 mit Weiß) | Dark `#FCA5A5`
- **Fokus:** `var(--zr-focus)`, `outline: 2px solid`, `offset: 2px`, nie entfernt.

## White-Label Branding
- `brand_name_override` (max. 64 Zeichen, leer = `TimeStamps`) steuert dynamisch
  den Header-Markennamen sowie `document.title` (`${brandName} - Zeiterfassung`).
- Mandanten-Branding wird unter `GET /api/v1/branding` für alle Rollen geladen
  und per `tenant_id` lokal zwischengespeichert, um Reload-Flackern zu vermeiden.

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
- **Signatur:** die **Schichtkante** — 3px links an Zeilen, Karten und
  Schichtblöcken, Träger des Status, immer mit Icon + Text gepaart.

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
