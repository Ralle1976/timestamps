# Blueprint-Erweiterung: Modulares GPS- & OpenStreetMap-Add-on (TimeStamps)

> **Basis:** `main @ 4c18305` · **Alembic-Vorläufer:** `w1a2b3c4d5e6` · **Stand:** 2026-12-12
> **Status:** Verbindlicher Architektur- & Produktvertrag vor Implementierung
> **Abgrenzung:** Modularer, mandantenweit schaltbarer Ausbau (Opt-in) auf Basis des Zwei-Schichten-Zeitmodells (`zeiteintrag` + `zeiteintrag_leistungen`), der bestehenden `gps_consent`-Persistenz (DSGVO Art. 7 Abs. 1) und der Abteilungs-/Kolonnen-RBAC (`app/core/abteilung_rbac.py`).

---

## 1. Produktziel & Leitprinzipien

Das GPS- & OpenStreetMap-Add-on ergänzt TimeStamps um eine ehrliche, baustellentaugliche Standorterfassung mit Mehrfach-Standorten je Auftrag, rollen- und abteilungsbezogener Sichtbarkeitssteuerung und interaktiver OpenStreetMap-Auswertung — ohne Überwachungszwang und ohne Fehlverdacht durch ungenaue Mobilfunk-/WLAN-Positionen.

Fünf Architektur-Regeln sind verbindlich:

1. **Non-Blocking Stempeln (ArbZG vor Sensor):** Ein fehlendes, verweigertes oder abgelaufenes GPS-Signal blockiert niemals `Kommen`, `Pause`, `Auftragswechsel` oder `Gehen`. Die Arbeitszeit wird immer erfasst; der technische oder benutzerseitige Grund wird ehrlich protokolliert.
2. **Ehrliche Browser- & Plattform-Telemetrie:** Web-/PWA-Clients kennen kein rohes Hardware-Flag „Satellit vs. Funkzelle“. Android `Fused Location`, iOS „Ungefährer Standort“ und Desktop-WLAN/GeoIP werden über `gps_accuracy_m`, `gps_platform` (`android | ios | desktop`) und `gps_source_hint` transparent klassifiziert.
3. **Unsicherheits-Schutz gegen Fehlverdacht:** Überschreitet `gps_accuracy_m` die konfigurierte Schwelle `gps_max_accuracy_m` oder schneidet der Konfidenzkreis (`distance_to_target_m - gps_accuracy_m <= radius_yellow_m`) die Auftragszone, wird der Stempel als `uncertain_accuracy` statt fälschlich als harter Geofence-Verstoß (`red`) bewertet.
4. **Serverseitige Sichtbarkeits- & Department-RBAC:** Ob und welche GPS-Koordinaten sichtbar sind, entscheidet ausschließlich der Server aus Mandanten-Sichtbarkeits-Matrix + `abteilung_rbac`. Verborgene Rollen erhalten redigierte Antworten (`gps_redacted = true`, Koordinaten `null`).
5. **DSGVO- & GoBD-Kopplung:** Jede Koordinatenerfassung erfordert eine dokumentierte Einwilligung (`gps_consent`); jede Admin-Änderung an GPS-Einstellungen oder Auftrags-Standortpins erzeugt atomar einen `audit_log`-Eintrag.

---

## 2. Modulares Add-on-Konzept & Mandanten-Konfiguration

Das Add-on wird auf `tenant_settings` konfiguriert und über `GET / PUT /api/v1/settings/gps` verwaltet (nur `admin` schreibend; kompakter Policy-Status `GET /api/v1/gps/policy` lesend für den Stempel-Flow):

| Feld (`tenant_settings`) | Typ / Wertebereich | Default | Bedeutung |
|---|---|---|---|
| `gps_addon_aktiv` | `BOOLEAN NOT NULL` | `false` | Master-Schalter für das Mandanten-Add-on (Opt-in). |
| `gps_modus` | `'aus' \| 'optional' \| 'aussendienst_pflicht' \| 'immer_pflicht_mit_consent'` | `'optional'` | Betriebsmodus im Stempelflow (`aus` = keine Erfassung). |
| `gps_default_radius_green_m` | `INTEGER` (`10..50000`) | `100` | Standard-Kernradius (Grün) um Auftrags-Standorte in Metern. |
| `gps_default_radius_yellow_m` | `INTEGER` (`> green_m`, `<= 50000`) | `300` | Standard-Toleranzradius (Gelb); darüber liegt `red` (sofern präzise). |
| `gps_max_accuracy_m` | `INTEGER` (`20..5000`) | `150` | Schwelle in Metern: darüber gilt ein Fix als ungenau / Fused-Verdacht. |
| `gps_retention_days` | `INTEGER` (`7..3650`) | `90` | Konfigurierbare Aufbewahrungsfrist für Standortkoordinaten (DSGVO). |
| `gps_sichtbar_admin` | `BOOLEAN NOT NULL` | `true` | Mandanten-`admin` darf Karten & Koordinaten aller Mitarbeiter sehen. |
| `gps_sichtbar_zentral_hr` | `BOOLEAN NOT NULL` | `true` | Zentrale HR (`sachbearbeiter_lohn` in zentraler Abteilung) & `pruefer_readonly`. |
| `gps_sichtbar_abteilungsleiter` | `BOOLEAN NOT NULL` | `true` | `disponent`, `projektleiter`, `kolonnenführer` (strikt eigene Abteilung/Kolonne). |
| `gps_sichtbar_mitarbeiter_eigene` | `BOOLEAN NOT NULL` | `true` | Mitarbeiter sehen eigene gestempelte GPS-Punkte in der Historie. |

### Verhalten nach `gps_modus`

- **`aus`** (oder `gps_addon_aktiv = false`): UI startet keine Geolocation-Abfrage; serverseitig wird ein ggf. gesendeter GPS-Block ignoriert/auf `disabled_by_policy` ohne Koordinaten reduziert.
- **`optional`**: Einmaliger oder pro-Sitzung bestätigter DSGVO-Hinweis; Mitarbeiter kann jederzeit mit oder ohne Standort stempeln (`skipped_by_user` bei Ablehnung).
- **`aussendienst_pflicht`**: Bei Buchung auf einen Kundenauftrag / Außendienst-Einsatz wird die Standorterfassung aktiv ausgelöst und bei verweigerter Browser-Berechtigung eine Plattform-Hilfe angezeigt; Fehlschläge (`permission_denied`, `timeout`, `signal_unavailable`, `not_supported`, `skipped_by_user`) bleiben non-blocking und werden im Stempelstatus sichtbar protokolliert.
- **`immer_pflicht_mit_consent`**: Standorterfassung wird bei jedem Schicht- und Auftragsstempel (`Kommen`, `Pause`, `Auftragswechsel`, `Gehen`) angefordert; Einwilligungs- und Fehlerstatus werden vollständig protokolliert, ohne ArbZG-Zeiterfassung zu blockieren.

---

## 3. Administrative Sichtbarkeits-Matrix (Department RBAC)

Die Sichtbarkeitsprüfung kombiniert die Mandanten-Matrix auf `tenant_settings` mit `resolve_department_scope()` aus `app/core/abteilung_rbac.py`:

| Rolle / Bereich | Mandanten-Schalter | Ziel-Scope (Server-seitig erzwungen) | Verhalten bei `false` |
|---|---|---|---|
| `admin` | `gps_sichtbar_admin` | Alle Mitarbeiter des Mandanten (`is_tenant_wide`) | Koordinaten & Karte redigiert (`gps_redacted = true`) |
| `sachbearbeiter_lohn` (Zentral-HR) | `gps_sichtbar_zentral_hr` | Mandantenweit bei `is_central_hr_abteilung(abteilung)` | Koordinaten & Karte redigiert |
| `pruefer_readonly` | `gps_sichtbar_zentral_hr` | Mandantenweit, strikt Read-Only | Koordinaten & Karte redigiert |
| `disponent`, `projektleiter`, `kolonnenführer`, bereichsgeb. `sachbearbeiter_lohn` | `gps_sichtbar_abteilungsleiter` | **Nur eigene Abteilung oder zugeordnete Kolonne(n)** + eigene User-ID; Fail-Closed (`403`) ohne Scope-Zuweisung | Fremde & eigene Team-Karten redigiert; fremde Abteilungen immer `403` |
| `mitarbeiter` (sowie eigene Stempel) | `gps_sichtbar_mitarbeiter_eigene` | **Strikt nur eigene `user_id`** (`403` bei Abruf fremder User-IDs) | Eigene Historie ohne Lat/Lng (`gps_redacted = true`), Art. 15 `/gdpr` bleibt aktiv |

**Wichtig:** Ein Abteilungsleiter (`disponent`, `projektleiter`, `kolonnenführer`) erhält beim Versuch, die Schicht-Route eines Mitarbeiters einer anderen Abteilung/Kolonne abzurufen, immer `HTTP 403` — unabhängig von den GPS-Sichtbarkeits-Flags.

---

## 4. W3C / iOS / Android-Status-Taxonomie & Sensor-Modell

### 4.1 Erlaubte Statuswerte (`gps_status`)

| Wert | Auslöser | Koordinaten gespeichert? |
|---|---|---|
| `captured_high_accuracy` | Fix erhalten, geschätzte Genauigkeit präzise (`<= 65 m` mobil bzw. `<= 25 m` Desktop) und `<= gps_max_accuracy_m` | Ja (`lat`, `lng`, `accuracy_m`) |
| `captured_coarse_or_fused` | Fix erhalten, aber grobe Genauigkeit (`> 65 m` mobil bzw. `> 25 m` Desktop) — typisch Android Fused / iOS „Ungefährer Standort“ / WLAN-GeoIP | Ja (`lat`, `lng`, `accuracy_m`) |
| `permission_denied` | W3C `GeolocationPositionError.PERMISSION_DENIED` (Code 1) | Nein (`null`) |
| `signal_unavailable` | W3C `POSITION_UNAVAILABLE` (Code 2) — z. B. Tiefgarage/Flugmodus | Nein (`null`) |
| `timeout` | W3C `TIMEOUT` (Code 3) nach Erfassungs-Timeout | Nein (`null`) |
| `not_supported` | Browser/Umgebung ohne `navigator.geolocation` oder unsicherer Kontext | Nein (`null`) |
| `skipped_by_user` | Nutzer lehnt Einwilligung ab oder stempelt explizit ohne GPS | Nein (`null`) |
| `disabled_by_policy` | Add-on aus oder `gps_modus = 'aus'` | Nein (`null`) |

### 4.2 Herkunfts- & Plattform-Felder

- **`gps_accuracy_m`** (`Numeric(8, 2)`): Gemeldete W3C-Genauigkeit `coords.accuracy` in Metern (`>= 0`).
- **`gps_source_hint`**:
  - `gnss_candidate`: Mobilgerät (`android` / `ios`) mit `gps_accuracy_m <= 65 m` (oder Desktop mit `<= 25 m`).
  - `fused_or_network_possible`: Fix vorhanden, aber `gps_accuracy_m > 65 m` (mobil) bzw. `> 25 m` (Desktop) oder `accuracy_m` fehlt trotz Koordinate.
  - `unavailable`: Keine Koordinaten erfasst.
- **`gps_platform`** (Request-Feld akzeptiert `gps_platform` und Alias `location_platform`): `android | ios | desktop`.

### 4.3 Geofence-Bewertung (`gps_zone_status`) & Anti-Fehlverdacht-Formel

Für jeden Stempel mit Koordinaten auf einen Auftrag werden alle aktiven Standorte (`auftrag_standort`) des Auftrags geprüft. Gewählt wird der Standort mit minimaler Haversine-Distanz $d$ (in Metern):

$$\text{eff\_green} = \text{standort.radius\_green\_m} \lor \text{tenant.gps\_default\_radius\_green\_m}$$
$$\text{eff\_yellow} = \text{standort.radius\_yellow\_m} \lor \text{tenant.gps\_default\_radius\_yellow\_m}$$

Auswertungsreihenfolge (verbindlich):
1. Keine Koordinaten oder kein aktiver Standort am Auftrag → **`unknown`** (`distance_to_target_m = null`).
2. `gps_accuracy_m is not None` und `gps_accuracy_m > gps_max_accuracy_m` → **`uncertain_accuracy`** (großer Streukreis / Fused-Verdacht).
3. $d > \text{eff\_yellow}$ **und** `gps_accuracy_m is not None` **und** $(d - \text{gps\_accuracy\_m}) \le \text{eff\_yellow}$ → **`uncertain_accuracy`** (Konfidenzkreis schneidet noch die zulässige Zone — kein harter Rot-Alarm!).
4. $d \le \text{eff\_green}$ → **`green`**.
5. $d \le \text{eff\_yellow}$ → **`yellow`**.
6. Sonst → **`red`**.

---

## 5. Datenmodell & Alembic-Migration (nach `w1a2b3c4d5e6`)

### 5.1 Erweiterung `tenant_settings`
Siehe § 2 (`gps_addon_aktiv`, `gps_modus`, `gps_default_radius_green_m`, `gps_default_radius_yellow_m`, `gps_max_accuracy_m`, `gps_retention_days`, die 4 `gps_sichtbar_*`-Flags) mit `CHECK`-Constraints auf gültige Modi und Radien (`gps_default_radius_green_m >= 10 AND gps_default_radius_yellow_m > gps_default_radius_green_m`).

### 5.2 Neue Tabelle `auftrag_standort` (Mehrfach-Standorte pro Auftrag)
- `id`: `UUID PK`
- `tenant_id`: `UUID NOT NULL FK tenants.id ON DELETE CASCADE`
- `auftrag_id`: `UUID NOT NULL FK auftraege.id ON DELETE CASCADE`
- `name`: `TEXT NOT NULL` (z. B. „Haupteingang“, „Lieferparkplatz Hinterhof“)
- `adresse`: `TEXT NULL`
- `lat`: `NUMERIC(10, 7) NOT NULL` (`-90..90`)
- `lng`: `NUMERIC(10, 7) NOT NULL` (`-180..180`)
- `radius_green_m`: `INTEGER NULL` (optionales Standort-Override)
- `radius_yellow_m`: `INTEGER NULL` (optionales Standort-Override)
- `is_primary`: `BOOLEAN NOT NULL DEFAULT false`
- `is_active`: `BOOLEAN NOT NULL DEFAULT true`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL`
- Indizes: `(tenant_id, auftrag_id)`, partielle/eindeutige Logik für genau einen `is_primary` je Auftrag (im Service atomar umgeschaltet).

### 5.3 Erweiterung `zeiteintrag` (Schicht A: Kommen, Pause, Dienstgang, Gehen)
Bestehende Spalten `gps_lat`, `gps_lng` bleiben erhalten. Neu hinzu:
- `gps_accuracy_m` (`NUMERIC(8, 2) NULL`)
- `gps_status` (`TEXT NULL` mit `CHECK` auf die 8 Taxonomie-Werte)
- `gps_source_hint` (`TEXT NULL` mit `CHECK` auf `gnss_candidate | fused_or_network_possible | unavailable`)
- `gps_platform` (`TEXT NULL` mit `CHECK` auf `android | ios | desktop`)
- `gps_zone_status` (`TEXT NULL` mit `CHECK` auf `green | yellow | red | uncertain_accuracy | unknown`)
- `distance_to_target_m` (`NUMERIC(10, 2) NULL`)
- `matched_standort_id` (`UUID NULL REFERENCES auftrag_standort(id) ON DELETE SET NULL`)

### 5.4 Erweiterung `zeiteintrag_leistungen` (Schicht B: Auftragsstart, Umstempeln, Auftragsende)
Erfasst Startpunkt (`start_gps_*`) bei `POST /zeitbuchungen` / `POST /zeitbuchungen/umstempeln` und Endpunkt (`end_gps_*`) bei `PATCH /zeitbuchungen/{id}/beenden` / `umstempeln`:
- `start_gps_lat`, `start_gps_lng`, `start_gps_accuracy_m`, `start_gps_status`, `start_gps_source_hint`, `start_gps_platform`, `start_gps_zone_status`, `start_distance_to_target_m`, `start_matched_standort_id`
- `end_gps_lat`, `end_gps_lng`, `end_gps_accuracy_m`, `end_gps_status`, `end_gps_source_hint`, `end_gps_platform`, `end_gps_zone_status`, `end_distance_to_target_m`, `end_matched_standort_id`

### 5.5 DSGVO Art. 17 Löschung (`gdpr_deletion.py`)
Bei Personen-Pseudonymisierung werden sowohl alle `zeiteintrag`-GPS-Felder als auch alle `start_gps_*`- und `end_gps_*`-Felder auf `zeiteintrag_leistungen` auf `NULL` gesetzt; Einwilligungs-Nachweise (`gps_consent`) bleiben mit Zweck/Zeitstempel nach Art. 7 Abs. 1 DSGVO erhalten.

---

## 6. API-Vertrag

1. **Mandanten-GPS-Einstellungen & Policy**
   - `GET /api/v1/settings/gps` (`require_tenant_admin`) → vollständige GPS-Add-on-Konfiguration inkl. Sichtbarkeits-Matrix.
   - `PUT /api/v1/settings/gps` (`require_tenant_admin`) → aktualisiert Einstellungen + schreibt atomar `AuditLog` (`aktion="gps_settings_update"`).
   - `GET /api/v1/gps/policy` (`get_current_user`) → leichtgewichtiger Stempel-Vertrag für jeden Mitarbeiter (`gps_addon_aktiv`, `gps_modus`, `can_view_own_map`, `default_radius_green_m`, `default_radius_yellow_m`, `max_accuracy_m`).
2. **Auftrags-Standorte (Multi-Pins) & OSM Geocoding**
   - `GET /api/v1/auftraege/{auftrag_id}/standorte` (`get_current_user` mit Kolonnen-/Abteilungs-Scope)
   - `POST /api/v1/auftraege/{auftrag_id}/standorte` (`require_tenant_admin`, optional `disponent`/`projektleiter` nur falls im Mandanten-Admin-Pattern — bleibt wie `auftraege.py` konsistent über `require_tenant_admin` oder definierte Backoffice-Berechtigung; `AuditLog` in derselben Transaktion)
   - `PATCH /api/v1/auftraege/{auftrag_id}/standorte/{standort_id}` + `DELETE /api/v1/auftraege/{auftrag_id}/standorte/{standort_id}` (`AuditLog`)
   - `GET /api/v1/auftraege/geocode?q=...` (serverseitiger Nominatim-Proxy mit `User-Agent`, Timeout und sauberer Fehlerbehandlung ohne SSRF-Oberfläche)
3. **Stempel-Pfade (Anstempeln, Umstempeln, Abstempeln)**
   - `POST /api/v1/zeiterfassung/clockin`: erweitert um optionale Felder `gps_accuracy_m`, `gps_status`, `gps_source_hint`, `gps_platform` (Alias `location_platform`). Berechnet serverseitig `gps_zone_status`, `distance_to_target_m`, `matched_standort_id` und protokolliert `GPSConsent` bei übermittelten Koordinaten (oder `consent_given=False` bei expliziter Verweigerung).
   - `POST /api/v1/zeitbuchungen` & `PATCH /api/v1/zeitbuchungen/{buchung_id}/beenden` & `POST /api/v1/zeitbuchungen/umstempeln`: erfassen Start- bzw. End-GPS-Wegpunkt auf `zeiteintrag_leistungen` inkl. Zonen-Auswertung gegen die Standorte des gebuchten Auftrags.
4. **Schicht-Wegpunkt- & Routen-Auswertung**
   - `GET /api/v1/gps/schicht-auswertung?user_id=...&von=...&bis=...`: liefert chronologische Wegpunkte eines Arbeitstags/Zeitraums (Schicht A `kommen`/`pause`/`dienstgang`/`gehen` + Schicht B Auftragsstarts/-wechsel/-enden), zugehörige Auftrags-Standorte (mit Grün-/Gelb-Zonen), Summen-Hinweis zu Fused-Streuung sowie `gps_redacted`-Status unter strikter Durchsetzung von `abteilung_rbac` und Sichtbarkeits-Matrix.

---

## 7. Frontend UI/UX & OpenStreetMap (`leaflet`)

Alle Oberflächen folgen `DESIGN.md` (Warmes Papier `#F7F5F0`, Graphit `#1C1B18`, Safety-Orange `#C2410C`, Barrierefreiheit über Icon + Form + Label, `>= 44 px` Touch-Ziele, `tabular-nums`, volle 6-Sprachen-Lokalisierung `de / en / pl / tr / el / ar` inkl. RTL):

1. **Admin-Einstellungen (`/einstellungen` → `GpsSettingsCard`):** Add-on-Schalter, `gps_modus`-Auswahl, Grün/Gelb/Max-Genauigkeits-Meter-Slider + Direkt-Eingabe (mit Live-Vorschau der Zonen), Aufbewahrungsfrist sowie Rollen-Sichtbarkeits-Matrix (`Admin`, `Zentral-HR & Prüfer`, `Abteilungsleitung (nur eigene Abteilung)`, `Mitarbeiter (eigene Stempel)`).
2. **Auftrags-Anlage & -Bearbeitung (`AuftragFormModal` / `AuftragStandortePanel` + `OsmPinPickerModal`):** Adresse eingeben → **„Adresse auf Karte suchen“** → interaktives OpenStreetMap-Kartenfenster mit gefundenem Pin und Grün-/Gelb-/Rot-Zonenkreisen → **Doppelklick übernimmt Pin sofort** oder **Klick/Drag verschiebt Nadel** exakt auf Hinterhof/Lieferparkplatz; Verwaltung mehrerer Standorte je Auftrag inkl. Primär-Markierung und standortspezifischer Radien.
3. **Mitarbeiter-Stempelflow (`ClockInButton`, `AuftragBuchungPanel`, `GpsConsentModal`):** Transparente DSGVO-Einwilligung + einsteigerfreundliche Plattform-Erlaubnishilfe (iOS Safari & Android Chrome) + non-blocking GPS-Capture-Statusbadge beim Anstempeln, Auftragswechsel (Umstempeln) und Abstempeln.
4. **Arbeitgeber-/Schicht-Auswertung (`/auswertung` → Tab „GPS & Route“ → `OsmRouteTimelineViewer`):** Synchronisierte Zwei-Spalten-Ansicht (2:1-Split): links durchklickbare Wegpunkt-Liste (Start, Auftragswechsel, Ende mit Uhrzeit, Abstand, Zonen-Badge & Fused-Hinweis), rechts interaktive Leaflet-OSM-Karte mit Polyline-Route, Auftrags-Standorten (Grün-/Gelb-Zonenkreise) und **halbtransparenten `±accuracy_m` Konfidenzkreisen**.
