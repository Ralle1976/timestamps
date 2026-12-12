# DESIGN.md — TimeStamps

> **Fassung 2 (Stage-2-Patch 2026-12-10).** Das ist der **Zielvertrag** für
> Stage 3 (W-C1…W-C7). Der Ist-Code nutzt bis zur Token-Migration weiter die
> Tailwind-Werte aus `zeitralle/frontend/tailwind.config.js`; Rohwerte in
> Komponenten werden erst mit W-C1 verboten. Vollständige Begründung:
> `docs/BLUEPRINT_REDESIGN_PATCH.md` §3.

## Aesthetic Direction
- **Domain & Visual Reference:** Handwerk-/Bau-Cockpit für Zeiterfassung,
  Schichtplan und prüfbare Lohnvorbereitung. Referenzen: Werkzeugbrett,
  Baucontainer, Planunterlage, Sicherheitskennzeichnung — nicht
  Marketing-Dashboard.
- **Surface Mode:** Warmes Papier + Graphit (Licht); mattes Graphit
  (Dunkel für Nachtschicht).

## Tokens (Licht)
- **Canvas / Surface / Sunken:** `#F7F5F0` / `#FFFFFF` / `#EFEBE3`
- **Border / Border Strong:** `#D8D2C6` (dekorativ) / `#8A8375` (3,45:1, interaktiv)
- **Text Primary / Muted:** `#1C1B18` (15,70:1) / `#5E5A50` (6,29:1)
- **Einziger Akzent:** `#C2410C` Safety-Orange (5,18:1 mit Weiß) — nur
  Primäraktion, aktiver Zustand, Fokusnähe. Hover `#9A3412`, Subtle `#FDF0E7`.
- **Signale (nur Status):**
  - Success / läuft: `#15803D` (5,02:1 mit Weiß)
  - Warning / prüfen: `#A16207` (4,92:1 mit Weiß)
  - Danger / blockiert: `#B91C1C` (6,47:1 mit Weiß)
- **Fokus:** `#1C1B18`, `outline: 2px solid`, `offset: 2px`, nie entfernt.

## Tokens (Dunkel)
- **Canvas / Surface / Sunken:** `#14161A` / `#1B1E23` / `#101216`
- **Border / Border Strong:** `#2E333A` (dekorativ) / `#6B7484` (3,84:1)
- **Text Primary / Muted:** `#ECEBE6` (15,17:1) / `#A8A69E` (7,43:1)
- **Akzent:** `#FB923C` (8,00:1 mit `#14161A`)
- **Signale:** Success `#86EFAC`, Warning `#FCD34D`, Danger `#FCA5A5`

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

## Forbidden in This Repo
- Zero blue/purple/indigo gradients, zero glow orbs, zero glass stacks,
  zero gradient text.
- Zero emoji-as-icon, zero `✨`-badges, zero Sparkle-Hero, zero
  three-equal-card feature grids.
- Zero `rounded-2xl` on nested containers, zero `shadow-xl`/`shadow-2xl`
  mush, zero `transition: all`.
- Zero raw hex outside the token block, zero icon-only buttons without
  label, zero color-only status, zero placeholder-as-label.
- Zero uppercase tracked labels/eyebrows, zero decorative KPI counters or
  fake charts.

## Visual Proof (Merge-Gate, W-C7)
Screenshots bei 1440×900 und 390×844 für Cockpit, Zeiterfassung,
Schichtplan, Fehler- und Leerzustand. Zero-Context-Kritiker (Goldfish)
sieht nur die PNGs; `REJECT: AI-SLOP` bei ≥ 2 Veto-Punkten. Kontrast- und
44px-Prüfung laufen zusätzlich in CI.
