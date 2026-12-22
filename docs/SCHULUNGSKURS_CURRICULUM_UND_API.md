# Schulungskurs, Einrichtungs-Leitfaden & REST-API-Handbuch (TimeStamps / TimeStamps)

Dieses Handbuch bildet den vollständigen **2-stufigen Schulungs- und Einführungskurs** sowie die technische API-Dokumentation der Anwendung ab (synchron zur Live-Hilfe unter `/hilfe`).

---

## Stufe 1 · Ersteinweisung & Schnellstart (Neukunden & Ersteinrichtung)

### 1.1 Oberfläche & Rollentrennung kennenlernen
- **Verwaltung & Controlling (`/cockpit`):** Zentrale Übersicht für `admin`, `disponent`, `projektleiter`, `sachbearbeiter_lohn` und `pruefer_readonly`. Verwaltungskonten und Prüfer stempeln aus Revisionsgründen **nicht** im selben Konto.
- **Mitarbeiter & Teamleitung („Meine Zeit“ `/dashboard`):** Zeigt den exklusiv zugewiesenen Stempelmodus:
  1. `kommen_gehen`: Klassische Anwesenheit (Kommen, Pause Start/Ende, Dienstgang, Gehen).
  2. `auftragsbezogen`: Direkte Einzelbuchung auf Aufträge und 4-Quadranten-Tätigkeiten.
  3. `kolonne` / `multikolonne`: Kollektives Team-Stempeln inkl. individueller Abwahl einzelner Kollegen.
  - Diese Modi schließen sich auf der Benutzeroberfläche strikt aus (`erfassungsmodus`), sodass niemand versehentlich zwei widersprüchliche Abläufe gleichzeitig bedient.
- **Stern-Schnellwahl (`★` `QuickStampDial`):** Schwebender Schnellzugriff (unten rechts) für alle stempelnden Rollen — angepasst an den aktiven Erfassungsmodus und an den aktuellen Stempelzustand: Der Kreis zeigt nur Stempel, die das Server-Gate annimmt (Stempelfolge `#90`, ArbZG-§5-Ruhezeit), also z. B. vor dem Einstempeln kein Feierabend und in der Ruhezeit kein Kommen; „Vortag nachholen“ bleibt immer erreichbar.
- **Kiosk (`/kiosk`) & Zweitmonitor (`/planer/monitor`):** Stationäre Endgeräte ohne Nutzer-Login (Kiosk per Mandanten-UUID + PIN/Badge; Zweitmonitor per Monitor-Token + PIN, DSGVO-maskiert).

### 1.2 Verbindliche Einrichtungs-Reihenfolge (Abhängigkeiten)
Damit Mitarbeiter- und Auftragsdaten sofort konsistent greifen, gilt beim Mandantenaufbau zwingend diese Reihenfolge:

1. **Zeitmodelle & Arbeitstage (`/zeitmodelle`):** Zuerst Wochen-, Monats-, Jahres-, Saison- oder Gleitzeitmodelle samt Arbeitstagen anlegen (Voraussetzungs-Check zeigt offenen Bedarf direkt auf `/mitarbeiter`).
2. **Qualifikationen & Stundensätze (`/saetze`):** Tarif-/Qualifikationsgruppen (z. B. Meister, Facharbeiter, Auszubildender) und zeitlich versionierte Verrechnungs-/Stundensätze definieren.
3. **Flexible Merkmale (`/merkmale` – optional):** Kundenspezifische Attribute festlegen (z. B. Mitarbeiter: *Konfektionsgröße*, *Arbeitsschuhgröße*; Auftrag: *Kranzugang*).
4. **Mitarbeiter anlegen (`/mitarbeiter`):** Personalnummer (Schnittstellen), Namenskürzel, Abteilung & Stammabteilung, Qualifikation, Start-Zeitmodell, Rolle, exklusiven `erfassungsmodus` und Kolonne zuweisen.
5. **Kolonnen (`/teams`) & Aufträge (`/auftraege`):** Kolonnenführer und -mitglieder synchronisieren; Kundenaufträge inklusive 4-Quadranten-Leistungen (`Produktiv/Unproduktiv × Bezahlt/Unbezahlt`) und optionaler Bauakte/Standort-Geofences anlegen.

---

## Stufe 2 · Vollumfänglicher A–Z Fachkurs

### 2.1 Mitarbeiter-Stammdaten, Lebenszyklus & Datenschutz
- **Stammdaten-Tiefe:** `personalnummer`, `namenskuerzel`, `abteilung`, `stammabteilung`, `qualifikation_id`, `eintrittsdatum`, `austrittsdatum`, geschäftliches `telefon`.
- **Private Kontaktdaten (`email_privat`, `telefon_privat`):** Aus Datenschutzgründen serverseitig gefiltert — **ausschließlich** für `admin` und `sachbearbeiter_lohn` sichtbar; Disponenten, Projektleiter, Kolonnenführer und Prüfer erhalten `null`.
- **Ausscheiden & Wiedereintritt (GoBD-sicher):** Mitarbeitende werden bei Austritt **nicht gelöscht**. Das Deaktivieren mit Austrittsdatum setzt `is_active = false`, beendet offene `MitarbeiterZeitmodell`-Zuweisungen automatisch zum Austrittsdatum, erhöht `token_version` (sofortiger Session-Entzug) und schreibt einen Eintrag in die **Mitarbeiter-Historie** (`GET /api/v1/mitarbeiter/{id}/historie`). Bei Wiedereintritt bleibt die komplette Historie erhalten.

### 2.2 Granulare Berechtigungen & Abteilungs-Abschottung (Pro / Contra)
Unter `/mitarbeiter → Details → Berechtigungen` stehen 12 Einzelrechte je Mitarbeiter zur Verfügung (`PUT /api/v1/mitarbeiter/{id}/berechtigungen`):
- **Sichtbarkeits-Scopes:** `mitarbeiter_lesen` (`alle | abteilung | kolonne | keine`), `auftraege_sichtbarkeit` (`alle | abteilung | kolonne | eigene`), `auswertung_sichtbarkeit` (`mandant | abteilung | kolonne | eigene | keine`).
- **Aktions-Schalter:** `mitarbeiter_bearbeiten`, `zeitmodelle_bearbeiten`, `auftraege_bearbeiten`, `auswertung_export`, `lohn_auszahlung_buchen`, `konten_historie_sehen`, `merkmale_verwalten`, `api_schluessel_verwalten`, `audit_lesen`.
- **System-Invarianten:** `admin` behält immer Mandanten-Vollzugriff; `pruefer_readonly` bleibt unveränderlich schreibgeschützt.
- **Architektur-Bewertung (Abteilungs-Abschottung):**
  - *Pro:* Strikte Mandats-/Abteilungstrennung schützt in Mehrsparten-Betrieben Personaldaten, Lohn-/Stundensätze sowie fremde Baustellen gemäß DSGVO-Datenminimierung.
  - *Contra:* Spontane abteilungsübergreifende Aushilfe oder Urlaubsvertretung setzt bewusste Freigabe durch einen Admin voraus.

### 2.3 Flexible Merkmale (Custom Attributes)
Unter `/merkmale` legen Mandanten eigene Erweiterungsfelder an:
- **Zieltypen:** `mitarbeiter` oder `auftrag`
- **Datentypen:** `text` (Freitext/Zahlwert), `boolean` (Ja/Nein), `select` (Dropdown mit definierten Optionen)
- **Steuerung:** `ist_filterrelevant` (erscheint als Filter und optionale Spalte in Tabellen), `vorne_anzeigen`, `sichtbarkeit` (`team | backoffice | admin_lohn`), `dsgvo_relevant` (wird bei DSGVO-Pseudonymisierung aktiv bereinigt).

### 2.4 Überstunden- & Urlaubskonto (`+/-` Ledger & GoBD-Storno)
- Sowohl Überstundenkonto (`GET /api/v1/arbeitszeitkonto/uebersicht`, `/bewegungen`) als auch Urlaubskonto (`GET /api/v1/urlaubskonten/bewegungen`; der Stand des Kontos steht über `GET /api/v1/urlaubskonten/stand` bereit) führen ein unveränderliches Bewegungs-Ledger (`KontoBewegung`).
- Berechtigte Rollen (`admin`, `sachbearbeiter_lohn` oder Override `lohn_auszahlung_buchen`) buchen signierte Werte (`-` für Auszahlung/Verfall, `+` für Übertrag, Korrektur in beide Richtungen) mit Pflichtbegründung (`>= 3` Zeichen). Was auf `0,00` rundet (z. B. `0,004`), lehnt die API mit `422` ab.
- Auszahlung und Verfall dürfen höchstens den verfügbaren Rest betragen (`422` sonst, die Meldung nennt den verfügbaren Betrag). Beim Urlaubskonto zählt ein Übertrag nur, wenn er am Gültigkeitsdatum und heute noch nicht verfallen ist (für ein abgeschlossenes Jahr gilt der 31. Dezember als Stichtag). Beim Überstundenkonto muss eine Auszahlung in den Saldo jedes Jahres ab dem Buchungsjahr passen: Eine rückdatierte Auszahlung wird auch abgelehnt, wenn ein späteres Jahresende unter null rutschen würde; die Meldung nennt das begrenzende Jahresende.
- Festgeschriebene Lohnmonate (`CLOSED_GOBD`) blockieren nachträgliche Buchungen mit HTTP `409 Conflict`.
- Korrekturen erfolgen ausschließlich über GoBD-Gegenbuchung (`POST .../bewegungen/{id}/storno`).

### 2.5 Zwei-Schichten-Modell & 4-Quadranten-Leistungen
- **Schicht A (Anwesenheit & ArbZG):** Gesetzliche Pausen (`pause_start`/`pause_ende`, automatische Pausenprüfung) bleiben strikt von Auftragszeiten getrennt.
- **Schicht B (Auftrag & Leistung — 4 Quadranten):** Jede Tätigkeit kombiniert `ist_produktiv` × `ist_bezahlt`:
  1. `produktiv_bezahlt`: z. B. Montage / Hinfahrt zur Baustelle (vergütet)
  2. `produktiv_unbezahlt`: z. B. Gewährleistung / Kulanz-Nacharbeit
  3. `unproduktiv_bezahlt`: z. B. kundenseitige Wartezeit / bezahlte Einweisung
  4. `unproduktiv_unbezahlt`: z. B. unvergütete Rückfahrt / interne Rüstzeit
- Beim Buchen erbt die `Zeitbuchung` automatisch die 4-Quadranten-Eigenschaften der gewählten `AuftragLeistung`, falls nicht explizit überschrieben.

### 2.6 SOLL-Planer, Schichtplan, Außendienst (VMA) & Auswertungen
- **SOLL-Planer (`/planer`) & Zweitmonitor (`/planer/monitor`):** Tages-/Wochenserien mit Feiertagslogik und Konflikt-Wächter; maskiertes Live-Board ohne Login-Zwang (per Monitor-Token + PIN).
- **Schichtplan (`/schichtplan`):** Turnus-Zyklen (`2F-2S-2N-4FREI`), Gruppen-Offsets, ArbZG §5/§6 & TzBfG §12 Guards, §3b-Zuschlagssplit.
- **Außendienst Pro & VMA (`/regieberichte`):** Gesetzliche Pauschalen (R 9.11 LStR ab 8h/24h bzw. Auslandspauschalen-Hinweis), digitale Kunden-Signatur & PDF-Beleg.
- **Auswertungen (`/auswertung`), Bauakte (`/auftraege/{id}`) & Monatsabschluss (`/monatsabschluss`):** Zeitkarten, Auftrags-Leistungsnachweis, Fehlzeitenstatistik, Foto-Annotationen, 3-Stufen-Abschluss (`OPEN → REVIEW_LOCKED → CLOSED_GOBD`) & DATEV LODAS / LuG / Lexware Export.

---

## REST-API-Handbuch (Einweg Pull/Push & Bidirektional)

### Authentifizierung
Neben kurzlebigen Benutzer-JWTs (`Authorization: Bearer <JWT>`) unterstützt die REST-API mandantenbezogene **API-Schlüssel (`X-API-Key: zr_...`)** (erzeugt unter `/integrationen` → Tab *REST-API & API-Schlüssel*; Speicherung serverseitig ausschließlich als SHA-256-Hash):

| Scope | HTTP-Methoden | Typischer Einsatz |
| :--- | :--- | :--- |
| `read` | Nur `GET`, `HEAD`, `OPTIONS` | BI-Reporting, DATEV-/Lohnabruf, externe Dashboards (Schreibzugriffe liefern `403`) |
| `read_write` | `GET`, `POST`, `PUT`, `PATCH` | Bidirektionale ERP-Synchronisation (Aufträge & Merkmale einspielen, Zeiten zurückholen) |
| `admin` | Alle Endpunkte inkl. Verwaltung | Vollautomatisierung (ohne Schlüssel-Selbstverwaltung) |

### Integrations-Muster
1. **Outbound / Pull (Einweg Lesen):** Externe Systeme fragen Ist-Stunden, Leistungsnachweise oder Merkmale ab:
   - `GET /api/v1/auftraege`
   - `GET /api/v1/analytics/leistungsnachweis`
   - `GET /api/v1/merkmale/werte/mitarbeiter`
   - `GET /api/v1/mitarbeiter/{id}/historie`
2. **Inbound / Push (Einweg Schreiben):** ERP legt Aufträge oder aktualisiert benutzerdefinierte Attribute:
   - `POST /api/v1/auftraege`
   - `PUT /api/v1/merkmale/werte/auftrag/{auftrag_id}`
3. **Bidirektionaler ERP-Roundtrip:**
   - *Schritt 1 (ERP → TimeStamps):* ERP pusht neue Baustellen (`POST /api/v1/auftraege`) + Kranzugang-Merkmal (`PUT /api/v1/merkmale/werte/auftrag/{id}`) + Leistungen (`POST /api/v1/auftraege/{id}/leistungen`).
   - *Schritt 2 (Feld):* Mitarbeitende erfassen Zeiten und Regieberichte mobil oder am Kiosk.
   - *Schritt 3 (TimeStamps → ERP):* ERP zieht abends stundengenaue Auswertungen, VMA/Fahrt-Werte und Änderungs-Audit (`GET /api/v1/analytics/uebersicht`, `GET /api/v1/audit/history`).

---

## Video-Lehrplan (Videos `01`–`12`, Studio-Vertonung `Orus`)

| Nr. | Kategorie | Titel & Dateipfad | Schwerpunkt |
| :--- | :--- | :--- | :--- |
| **01** | Ersteinweisung & Feld | `/videos/01-mitarbeiter-stempeln.webm` | Kommen, Pause, Feierabend & Stern-Schnellwahl |
| **02** | Ersteinweisung & Feld | `/videos/02-auftrag-und-vortag.webm` | Auftragsbezogen stempeln & Vortag-Warnung korrigieren |
| **03** | Ersteinweisung & Feld | `/videos/03-kolonne-team-stempeln.webm` | Kolonnen-Sammelstempeln, Pause & Einzelkorrektur |
| **04** | Ersteinweisung & Feld | `/videos/04-admin-komplettablauf.webm` | Admin-Cockpit, Setup-Reihenfolge & Monatsüberblick |
| **05** | Ersteinweisung & Feld | `/videos/05-multikolonne-auswertung.webm` | Multikolonne, Bauakte, Leistungsnachweis & Fehlzeiten |
| **06** | Personal, Rechte & Modelle | `/videos/06-mitarbeiter-merkmale-historie.webm` | Voraussetzungen, Custom-Merkmale (Filter/Spalten) & Historie |
| **07** | Personal, Rechte & Modelle | `/videos/07-berechtigungen-und-konten.webm` | Granulare Rechte (Pro/Contra Datenschutz) & Konten (+/- + Storno) |
| **08** | Personal, Rechte & Modelle | `/videos/08-zeitmodelle-und-simulator.webm` | 5 Zeitmodell-Typen, Befristung & 10-Phasen-Regelsimulator |
| **09** | Planung, Aufträge & Lohn | `/videos/09-planer-schichtplan-regiebericht.webm` | SOLL-Planer, Zweitmonitor, Schichtplan & Regiebericht-Signatur |
| **10** | Planung, Aufträge & Lohn | `/videos/10-auswertung-monatsabschluss-datev.webm` | 4-Quadranten-Leistungen, Monatsabschluss & DATEV-Export |
| **11** | Audit, Kiosk & API | `/videos/11-kiosk-und-gobd-audit.webm` | Kiosk-Wandterminal (PIN/Badge), SGB VII & GoBD-Auditkette |
| **12** | Audit, Kiosk & API | `/videos/12-rest-api-und-erp-schnittstelle.webm` | X-API-Key verwalten, Outbound/Inbound & Bidirektionaler ERP-Sync |
