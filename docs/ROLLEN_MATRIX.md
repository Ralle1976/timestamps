# Rollen- & Berechtigungsmatrix (`TimeStamps`)

Verbindliche Einzelquelle für Backend-Guards, Frontend-Navigation/Routen und DSGVO-Datentrennung (Stand: 2026-12-11).

| Funktion / Bereich | `admin` | `kolonnenführer` | `mitarbeiter` | `pruefer_readonly` | Durchsetzung (Backend & Frontend) |
|---|---|---|---|---|---|
| **Eigenes Selbst-Stempeln** (`Kommen / Pause / Gehen`, `HeaderStampBar`, `MeineZeitPanel`, `/dashboard`, `/time-tracking`, `/stundenzettel`) | **Nein (403)** | **Ja** | **Ja** | **Nein (403)** | DB-CHECK `check_admin_readonly_kein_stempel`, `darf_stempeln()`, `require_stempel_berechtigung`, `useAuth().canStampTime` |
| **Auftragsbezogene Buchung** (laufende Arbeit auf bestehenden Auftrag buchen) | **Nein (403)** | **Ja** (inkl. eigene Kolonne) | **Ja** (nur eigene) | **Nein (403)** | `/zeitbuchungen/*`, Modus-Umschalter auf `/dashboard` |
| **Aufträge anlegen / bearbeiten / löschen** (`/auftraege`) | **Ja** | **Nein (403)** | **Nein (403)** | **Nein (403)** | `POST/PATCH/DELETE /auftraege` → `require_tenant_admin`; Frontend `requiredRole="admin"` |
| **Exporte (CSV, PDF, DATEV, Lohn-Export, Betriebsprüfung, Kundennachweis-PDF, Nachkalkulation)** | **Ja** | **Nein (403)** | **Nein (403)** | **Nein (403)** | `require_tenant_admin` auf `/analytics/export/*`, `/export/*`, `/lohn-export/*`, `/datev/*`, `/nachkalkulation/*`, `/stundenzettel/kundennachweis`; `ExportButtons` nur bei `isAdmin` |
| **Kolonnen & Team-Koordination** (`/teams`, Team-Kalender) | **Ja** (alle) | **Ja** (eigene Kolonne) | **Nein** | **Nein** | `require_admin`, Mandanten-/Kolonnen-Scope |
| **Auswertung (Anzeige ohne Export)** (`/auswertung`) | **Ja** (Mandant) | **Ja** (eigene Kolonne, **ohne Export-Buttons**) | **Ja** (nur eigene Zeiten, **ohne Export-Buttons**) | **Ja** (lesend) | `GET /analytics/*` rollenscoped; `ExportButtons` strikt ausgeblendet für Nicht-Admins |
| **Monatsabschluss, Sätze, Einstellungen, Audit, Integrationen, Kiosk-Verwaltung** | **Ja** | **Nein (403)** | **Nein (403)** | **Nein** (Audit lesend) | `require_tenant_admin` & `requiredRole="admin"` |
| **Admin-Portal Login** (`/admin/login` / `POST /auth/admin/login`) | **Pflicht** (`/auth/login` → 403) | regulärer Login (`/login`) | regulärer Login (`/login`) | regulärer Login (`/login`) | `settings.ADMIN_LOGIN_SEPARATE = True` |

## Grundprinzipien
1. **Strikte Admin-Trennung:** Wer im Admin-Konto verwaltet, stempelt dort **nicht** — eigene Arbeitszeiten werden über ein eigenständiges Mitarbeiter-Konto erfasst.
2. **DSGVO-Export-Sperre:** Keine personenbezogenen Sammel-Exporte (CSV, PDF, DATEV) für `kolonnenführer` oder `mitarbeiter`, weder in der UI noch über direkte API-Aufrufe.
3. **Auftragshoheit:** Reguläre Abrechnungsaufträge werden ausschließlich durch `admin` angelegt und geändert; Feldrollen wählen aus aktiven Aufträgen.
