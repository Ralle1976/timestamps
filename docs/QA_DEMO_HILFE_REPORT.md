# QA- & Release-Readiness-Report: `DEMO_MODE`, `/hilfe` & `InfoTooltip`

**Basis:** `origin/main @ bffb1f8` · **QA-Branch:** `fleet/job-mx9bogcd-82b828` · **Datum:** 2026-12-04

---

## 1. Gesamtergebnis

| Bereich | Status | Ergebnis / Umfang |
|---|---|---|
| Backend (`zeitralle/backend`) | **PASS** | `pytest`: **818 passed**, 70 skipped (DB-/Redis-/POSIX-gebundene Integrations-Checks), 2 deselected, 0 failed |
| Frontend Type-Check & Lint | **PASS** | `tsc --noEmit` (0 Fehler), `eslint` (`--max-warnings 0`, 0 Warnungen) |
| Frontend Unit-Tests (`vitest`) | **PASS** | **10 Testdateien, 56 Tests passed** |
| Frontend Build & CSS-Guard | **PASS** | `vite build` + `scripts/check-css.mjs` (`check-css: OK index-BYa4iCik.css`, 27.774 Bytes) |
| Playwright Visual-Proof (`1280x720` & `390x844`) | **PASS** | Keine horizontalen Überläufe (`scrollWidth === clientWidth`), keine JS-Page-Errors, alle Interaktionen verifiziert |
| `DEMO_MODE`-Sicherheits- & Guard-Audit | **PASS** | Nachgehärtet (`password-reset-confirm` + `seed_demo.py`-Prod-Guard) |

---

## 2. Geprüfte Features & Befunde

### 2.1 `InfoTooltip` (`zeitralle/frontend/src/components/common/InfoTooltip.tsx`)
- **Befund 1 (behoben): Klick-/Fokus-Rennen bei Maus/Touch**
  - *Problem:* Beim Klick auf den Tooltip-Button feuerte `onFocus` vor `onClick`, öffnete den Tooltip und `onClick` (`setOpen(prev => !prev)`) schloss ihn sofort wieder (`afterClick: 0` im ersten Playwright-Lauf).
  - *Behebung:* `pointerDownRef` trennt Pointer-Interaktion von Tastatur-Fokus (`Tab`). Hover, Tastatur-Fokus, Klick/Tap, `Escape`, `Blur` und Outside-Click/Touch funktionieren nun alle konsistent (`afterClick: 1`, `hoverOpen: 1`, `focusOpen: 1`, `afterEscape: 0`).
- **Befund 2 (behoben): Icon-Kontrast**
  - *Problem:* `text-gray-400` (`#9ca3af` auf `#ffffff`) lag bei ~2.54:1 (unter WCAG 3.0:1 für UI-Komponenten).
  - *Behebung:* Auf `text-gray-500` (`#6b7280`, ~4.83:1 auf Weiß) angehoben.
- **Screenreader & Viewport:** `aria-label`, `aria-expanded`, `aria-describedby`, `role="tooltip"` vorhanden; Popover bleibt auf `390x844` vollständig im Viewport (`x: 117..373px`).

### 2.2 `/hilfe` (`zeitralle/frontend/src/pages/HilfePage.tsx`, `src/data/helpContent.ts`)
- **Desktop (`1280x720`) & Mobile (`390x844`):**
  - Keine Überlappungen, kein horizontaler Overflow (`scrollWidth === clientWidth`).
  - Vollständige deutsche Beschriftung (Rollen & Berechtigungen, Compliance-Regeln, Modul-Schnellstart, FAQ).
  - Suchfilter (`ArbZG` → 3 Treffer) und FAQ-Akkordeon (`aria-expanded="true"`) interaktiv geprüft.
  - Rücksprung über Hauptnavigation sowie direkte `Öffnen ->`-Links in den Modulkarten verifiziert.

### 2.3 `DEMO_MODE=true` & `docker-compose.demo.yml`
- **Geprüfte Schutzmechanismen:**
  - `DEMO_MODE` ist per Default `False` (`app/core/config.py`).
  - `POST /api/v1/auth/demo-login` liefert `404 Not Found`, sobald `DEMO_MODE=False`.
  - `send_email` (`app/services/email_service.py`) blockiert jeden SMTP-Versand bei `DEMO_MODE=True`.
  - `POST /api/v1/settings/mail/test` gibt im Demo-Modus eine sichere Vorschau ohne SMTP-Versand zurück.
  - `POST /api/v1/auth/change-password` und `POST /api/v1/auth/admin/reset-password` liefern `403 Forbidden`.
  - `docker-compose.demo.yml` trennt DB (`5434`), Backend (`8002`), Frontend (`5175`), Redis und Volumes strikt von der Produktion (`SMTP_HOST=` leer, `ENVIRONMENT=demo`, `DEMO_MODE=true`).
- **Befund 3 (behoben): `password-reset-confirm` in `DEMO_MODE`**
  - `zeitralle/backend/app/routers/password_reset.py` blockierte `/password-reset-confirm` im Demo-Modus noch nicht mit `403`. Ergänzt und per Unit-Test in `tests/unit/test_demo_mode.py` abgesichert.
- **Befund 4 (behoben): `seed_demo.py` Produktions-Guard**
  - `zeitralle/scripts/seed_demo.py` prüft nun zu Beginn `settings.ENVIRONMENT == "production" or not settings.DEMO_MODE` und bricht mit klarer Fehlermeldung ab, um versehentliches Seeden/Löschen außerhalb von `DEMO_MODE` zu verhindern.
- **Frontend-Darstellung (`DemoBanner` & `LoginForm`):**
  - Banner (`Öffentliche Live-Demo — automatischer Reset stündlich`) und 1-Klick-Rollenbuttons (`Admin`, `Kolonnenführer`, `Mitarbeiter` für `Mustermann Bau GmbH`) auf `1280x720` und `390x844` visuell und funktional (Demo-Login → `/dashboard`) geprüft.
