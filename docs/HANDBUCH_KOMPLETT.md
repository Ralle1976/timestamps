# TimeStamps — Vollständiges Benutzer-, Admin- & API-Handbuch

> **Gültigkeitsbereich:** TimeStamps Enterprise (FastAPI-Backend `/api/v1` + React/TypeScript-PWA)  
> **Stand:** Abgeglichen gegen die aktive Codebasis (`app/api/v1/api.py`, `app/models/rollen.py`, `frontend/src/layouts/navItems.ts`, `scripts/seed_demo.py`, `SELF_HOSTING.md`).

---

## Inhaltsverzeichnis

1. [Überblick & Systemkonzept](#1-überblick--systemkonzept)
2. [Rollen & Rechte-System](#2-rollen--rechte-system)
3. [Mitarbeiter-Leitfaden](#3-mitarbeiter-leitfaden)
4. [Auftragsbezogene Zeiterfassung, Bauakte & Außendienst](#4-auftragsbezogene-zeiterfassung-bauakte--außendienst)
5. [Ressourcenplaner, Schichtplanung & Regel-Simulator](#5-ressourcenplaner-schichtplanung--regel-simulator)
6. [Qualifikationen, Stundensätze & Stichtag-Tarife](#6-qualifikationen-stundensätze--stichtag-tarife)
7. [Admin-Leitfaden, GoBD-Compliance & Self-Hosting](#7-admin-leitfaden-gobd-compliance--self-hosting)
8. [Demo-Modus & Mockdaten](#8-demo-modus--mockdaten)
9. [REST-API & Integrationen](#9-rest-api--integrationen)

---

## 1. Überblick & Systemkonzept

TimeStamps ist eine mandantenfähige (Multi-Tenant) Zeiterfassungs-, Auftrags- und Einsatzplanungs-Software mit GoBD-konformer Protokollierung und Fokus auf Betriebe im Bau-, Handwerks-, Industrie-, Dienstleistungs- und Bürobereich.

### 1.1 Die zwei Säulen des Systems

| Säule | Fokus | Typische Module & Routen | Zielgruppe |
|---|---|---|---|
| **Säule A — Reine Zeiterfassung** | Arbeitszeit, Pausen, ArbZG-Konformität, Urlaub, Krankmeldung, Lohnabschluss | `/time-tracking`, `/dashboard`, `/stundenzettel`, `/kiosk`, `/antraege`, `/korrekturen`, `/monatsabschluss` | Alle Beschäftigten, Lohnbuchhaltung, Prüfer |
| **Säule B — Aufträge & Ressourcenplanung** | Auftrags-/Leistungsbuchung, Bauakte, Regieberichte, Einsatztafel, Schichtzyklen, Nachkalkulation | `/auftraege`, `/auftraege/:orderId`, `/regieberichte`, `/planer`, `/schichtplan`, `/saetze` | Kolonnenführung, Disposition, Projektleitung, Controlling |

Über **Branchen-Presets** (`/einstellungen/branchen`) passt ein Mandant die sichtbaren Module an seinen Betrieb an (z. B. *Bau & Handwerk* mit Kolonnen und GAEB vs. *Büro & Agentur* mit Wochen-Stundenzetteln ohne Live-Stempeluhr). Gesetzliche Pflichtregeln (Klasse **L**: ArbZG §§ 3, 4, 5 sowie § 3b EStG) bleiben in jedem Preset aktiv und können nicht abgeschaltet werden.

### 1.2 Kiosk-Terminal & Baustellen-PWA (Offline-Fähigkeit)

- **Kiosk-Terminal (`/kiosk`):** Gemeinsames Wand- oder Werkstatt-Tablet ohne persönliches Konto-Login. Mitarbeitende identifizieren sich per 4-stelliger PIN oder Badge-Code (`POST /api/v1/kiosk/session`), erhalten eine 5-Minuten-Terminal-Sitzung und stempeln *Kommen*, *Pause*, *Gehen* inkl. Auftragsauswahl.
- **Offline-PWA (`zeitralle-offline`):** Bei Funklöchern auf der Baustelle landen Stempelungen, Notiz-Updates, Stornos sowie Auftrags-Start/-Stopp-Buchungen in einer lokalen IndexedDB-Warteschlange (*Outbox*). Sobald wieder Netz besteht, überträgt die Sync-Engine alle Aktionen streng chronologisch (FIFO) an das Backend, inklusive lokalem Zeitstempel (`occurred_at_utc`) und Zeitzone (`event_timezone`).

---

## 2. Rollen & Rechte-System

Die rollenbasierte Zugriffskontrolle (RBAC) wird im Backend zentral über `MitarbeiterRolle` (`zeitralle/backend/app/models/rollen.py`) und die DB-gestützte Identitätsauflösung durchgesetzt — niemals anhand clientseitiger JWT-Claims.

### 2.1 Rollenübersicht

| Rolle (`MitarbeiterRolle`) | Bereich | Startroute | Selbst-Stempeln (`erfasst_eigene_zeit`) | Hauptaufgaben & Zugriffsrahmen |
|---|---|---|---|---|
| `mitarbeiter` | Feld | `/dashboard` | Ja (Standard `true`) | Eigenes Stempeln, eigene Zeiten, Stundenzettel, Termine, Anträge, Urlaubskonto, eigene Korrekturen, Bauakte gebuchter Aufträge |
| `kolonnenführer` | Feld | `/dashboard` | Ja (Standard `true`) | Alles von `mitarbeiter` plus eigene Kolonne (`/teams`), Einsatzplaner (`/planer`), Regieberichte, Zertifikate und Arbeitsunfall-Erfassung |
| `disponent` | Backoffice | `/cockpit` | Optional (Standard `false`) | Tages-Cockpit, Inbox, Einsatz- & Kapazitätsplanung, Aufträge, Bauakte, Regieberichte, Kolonnen, Auswertungen |
| `projektleiter` | Backoffice | `/cockpit` | Optional (Standard `false`) | Auftrags-, Leistungs- und Bauakten-Steuerung, Planung, Auswertungen, Regieberichte, Arbeitsunfälle |
| `sachbearbeiter_lohn` | Backoffice | `/cockpit` | Optional (Standard `false`) | Lohn-Auswertung & DATEV, 3-Stufen-Monatsabschluss, Retro-Deltas, Festgehalt-Schutz, Zeitmodelle, Sätze & GoBD-Audit |
| `pruefer_readonly` | Backoffice (Prüfung) | `/cockpit` | **Strikt Nein** (`false`) | Ausschließlicher Nur-Lese-Zugriff für Betriebsprüfung/Revision auf Cockpit, Audit-Log, Auswertungen, Sätze, Monatsabschluss. Schreibende HTTP-Methoden werden serverseitig mit `403` blockiert |
| `admin` | Backoffice (Mandanten-Admin) | `/cockpit` | **Strikt Nein** (`false`) | Vollständige Mandantenverwaltung: Einstellungen, Branchen-Presets, Kiosk-PINs/Badges, Integrationen, Lohn-/GoBD-Exporte, Vier-Augen, Passwort-Resets |

### 2.2 Strikte Admin- & Prüfer-Trennung (Zwei-Konten-Prinzip)

- **DB-Constraint `check_admin_readonly_kein_stempel`:** Konten mit Rolle `admin` oder `pruefer_readonly` dürfen in der Datenbank kein `erfasst_eigene_zeit = true` besitzen.
- **Stempel-Gate (`require_stempel_berechtigung`):** Stempel-Routen im UI (`/time-tracking`, `/dashboard`, `/stundenzettel`) werden ausgeblendet und Endpunkte wie `POST /api/v1/zeiterfassung/clockin` oder `/api/v1/stundenzettel/*` lehnen Admin-/Prüfer-Konten ab. Administratoren, die selbst Arbeitszeit erfassen müssen, nutzen dafür ein separates Mitarbeiterkonto.
- **Getrenntes Admin-Portal:** Wenn `ADMIN_LOGIN_SEPARATE=true` gesetzt ist (Standard), melden sich Administratoren ausschließlich über `/admin/login` (`POST /api/v1/auth/admin/login`) an; der Mitarbeiter-Login `/login` verweist Admins mit `403` (`admin_portal_required`) auf das Admin-Portal.

### 2.3 Passkeys, Pflicht-2FA (MFA) & Vier-Augen-Prinzip

- **Passkeys (WebAuthn, `/api/v1/auth/passkeys/*`):** Mitarbeitende können Smartphones/Biometrie (Face ID, Fingerabdruck) im Profil (`/passwort`) registrieren — sowohl für passwortlosen Login als auch als zweiten Faktor.
- **Pflicht-2FA / TOTP (`/api/v1/auth/mfa/*`):** Mandanten können über `/settings/mfa-policy` eine rollenbasierte 2FA-Pflicht aktivieren. Bei aktivierter Pflicht liefert `/auth/login` statt Tokens eine 5-Minuten-MFA-Challenge (`totp`, `passkey` oder `setup_required`) inkl. Einmal-Recovery-Codes.
- **Vier-Augen-Prinzip (`/api/v1/vier-augen/*`):** Kritische Vorgänge erfordern Antrag und Freigabe durch zwei verschiedene Personen (DB-CHECK `Anforderer != Freigeber`):
  - Rückwirkende Änderung von Lohn-/Kostensätzen (`gueltig_von < heute`)
  - Wiedereröffnung bereits abgeschlossener Exportzeiträume (`export_wiedereroeffnung`)
  - Admin-MFA-Reset (`mfa_reset`)

---

## 3. Mitarbeiter-Leitfaden

### 3.1 Anmeldung & Profil (`/login`, `/passwort`)

1. Öffnen Sie die Startseite Ihrer Instanz (automatische Weiterleitung auf `/login`).
2. Melden Sie sich mit E-Mail-Adresse und Passwort (oder per registriertem Passkey) an. Falls in Ihrem Betrieb Pflicht-2FA aktiv ist, bestätigen Sie zusätzlich Ihren 6-stelligen TOTP-Code aus der Authenticator-App oder Ihren Passkey.
3. Unter **Konto, Sprache & Push** (`/passwort`) ändern Sie Ihr Passwort, verwalten Passkeys, richten Push-Benachrichtigungen ein und wählen Ihre bevorzugte Sprache.

### 3.2 Stempeln: Kommen, Pause, Gehen (`/time-tracking` & `/dashboard`)

1. Öffnen Sie **Stempeln** (`/time-tracking`, mobil `/m/stempeln`).
2. Wählen Sie bei Bedarf den aktuellen **Auftrag** bzw. Ihre **Kolonne**.
3. Tippen Sie auf **Kommen** (`typ: "kommen"`).
4. Bei Pausen drücken Sie **Pause Start** (`pause_start`) und anschließend **Pause Ende** (`pause_ende`).
5. Zum Feierabend stempeln Sie **Gehen** (`gehen`).
6. **GPS-Hinweis (DSGVO):** Wird ein Standort mitgesendet, protokolliert das System zeitgleich die ausdrückliche GPS-Einwilligung (`gps_consent`) in derselben Transaktion. Ohne gültige Einwilligung lehnt das Backend GPS-Stempel mit `422` ab.
7. Unter **Meine Zeit** (`/dashboard`) sehen Sie Ihre Tages-, Wochen- und Monatsstunden sowie aktuelle Hinweise.

### 3.3 Offline-Stempeln & Synchronisation

- Fehlt auf der Baustelle die Internetverbindung, speichert die App Ihren Stempelvorgang automatisch in der lokalen **Offline-Outbox** (IndexedDB) und zeigt die Anzahl ausstehender Buchungen an.
- **Wichtig:** Schließen Sie den Browser-Speicher/App-Cache nicht manuell, solange noch ungesendete Einträge vorliegen.
- Sobald wieder Netz besteht, überträgt die Sync-Engine alle Einträge automatisch in der exakten Erfassungsreihenfolge (`occurred_at_utc` bleibt als tatsächlicher Ereigniszeitpunkt erhalten; `server_received_at_utc` dokumentiert den Eingangszeitpunkt für die GoBD-Nachvollziehbarkeit).
- Lehnt der Server einen nachträglichen Eintrag fachlich ab (`409` z. B. festgeschriebener Monat oder `422` Regelverstoß), bleibt die Buchung als **Konflikt** sichtbar, bis Sie sie prüfen oder verwerfen — Daten gehen nie stillschweigend verloren.

### 3.4 Storno mit Grund & Nachkorrektur-Anträge

- **Storno (`DELETE /api/v1/zeiterfassung/entries/{entry_id}`):** Rohstempelungen werden nach GoBD niemals physisch gelöscht. Ein Storno markiert den Eintrag mit `is_storniert = true` und verlangt zwingend einen **Stornogrund**.
- **Korrekturanträge (`/korrekturen`):** Haben Sie einen Stempel vergessen oder eine falsche Zeit erfasst, stellen Sie einen Korrekturantrag (`POST /api/v1/korrekturen`). Vorgesetzte sehen offene Fälle in der Korrektur-Inbox (`/korrekturen/inbox`), können Rückfragen stellen, genehmigen oder ablehnen.
- **Nachbearbeitungen & Auto-Pause-Konflikte (`/inbox`):** Vergessene Ausstempelungen oder automatisch abgezogene Pausen werden im Bereich *Anträge & Nachbearbeitung* (`/antraege`) sichtbar und lassen sich gezielt nachreichen bzw. auflösen.

### 3.5 Urlaubsantrag, Krankmeldung & Urlaubskonto

- **Urlaub & Freistellung (`/antraege`):** Urlaub (`urlaub`), Überstundenabbau (`fza`), Sonderurlaub (`sonderurlaub`) und unbezahlte Freistellung (`unbezahlt`) werden als Antrag eingereicht (`status: "offen"`) und durch Vorgesetzte genehmigt oder abgelehnt.
- **Krankmeldung als Anzeige (`krank`, `krank_ohne_lfz`):** Eine Arbeitsunfähigkeit ist keine Genehmigungssache — sie wird mit dem Status **`angezeigt`** erfasst (Lohnfortzahlung nach § 5 EFZG bzw. Langzeit-AU > 6 Wochen ohne AG-LFZ nach § 44 SGB V).
- **Urlaubskonto (`/urlaubskonto`):** Zeigt Jahresanspruch, Resturlaub, Übertrag, Verfall sowie im Backoffice Team-Kollisionen (`GET /api/v1/urlaubskonten/kollisionen`) und Abwesenheits-Matrix.

### 3.6 Wochen-Stundenzettel (`/stundenzettel`)

Für Büro-, Agentur- oder Vertrauensarbeitszeit (wenn das Modul `stundenzettel` aktiv ist):
1. Neuen Wochenbogen anlegen (`POST /api/v1/stundenzettel/`).
2. Stunden in der Matrix **Auftrag × Montag–Sonntag** eintragen (`PUT .../positionen`).
3. Bogen zur Prüfung einreichen (`POST .../abgeben`).
4. Nach Freigabe durch das Backoffice kann ein geprüfter Kundennachweis als PDF erstellt werden.

---

## 4. Auftragsbezogene Zeiterfassung, Bauakte & Außendienst

### 4.1 Aufträge, Leistungen & Zwei-Ebenen-Notizen

- **Aufträge (`/auftraege`):** Verwalten Sie Bauvorhaben/Projekte mit Auftragsnummer, Kunde, Adresse, Kolonnenzuordnung und Status (`aktiv`, etc.).
- **Leistungsverzeichnis & GAEB (`/auftraege/{auftrag_id}/lv`):** Leistungspositionen lassen sich je Auftrag anlegen oder importieren; bei aktivem `gaeb`-Flag mit GAEB-Kennzeichnung.
- **Auftrags-Zeitbuchungen (`/api/v1/zeitbuchungen`):** Produktive Stunden werden parallel oder separat zur Anwesenheitszeit direkt auf Aufträge und Leistungen gebucht.
- **Zwei-Ebenen-Notizen (Wave 3A):** Buchungen unterscheiden sauber zwischen **`intern_notiz`** (nur intern sichtbar, z. B. Kran-Standzeit oder Lieferantenbeleg) und **`kunden_leistungsbeschreibung`** (für Kunden-Nachweise/Regieberichte).

### 4.2 Auftrags-Bauakte & Foto-Schwärzung (`/auftraege/:orderId`)

Die Bauakte (`/api/v1/auftraege/{auftrag_id}/bauakte`) bündelt alle Baustellenvorgänge chronologisch:
- **Strikte Zugriffs-Isolation:** Feld-Mitarbeitende und Kolonnenführer sehen ausschließlich Bauakten der Aufträge, denen ihre Kolonne zugewiesen ist oder auf die sie gebucht haben; reine Lohn-/Prüfer-Rollen erhalten `403`.
- **Nachrichten:** Interne (`intern`) oder kundenrelevante (`kundenrelevant`) Baustellen-Einträge.
- **Dokument- & Foto-Upload:** Akzeptiert JPEG, PNG, WebP und PDF mit strenger Magic-Byte-Prüfung und automatischem EXIF-Metadaten-Stripping beim Upload.
- **Foto-Annotation & DSGVO-Schwärzung:** Über `POST .../dokumente/{dok_id}/annotation` lassen sich Markierungen (z. B. Prüfpfeile) und schwarze DSGVO-Balken (Kennzeichen, Gesichter) in eine bearbeitete PNG-Vorschau einbrennen. Das unveränderte Rohbild bleibt revisionssicher getrennt unter `.../raw` mit `raw_sha256`-Prüfsumme abrufbar.
- **Lesebestätigung & Soft-Storno:** Wichtige Bauakten-Dokumente unterstützen Lesebestätigungen (`.../lesebestaetigung`); Einträge werden nach GoBD nie gelöscht, sondern storniert (`DELETE .../eintraege/{eintrag_id}?grund=...`).

### 4.3 Außendienst Pro & Digitale Regieberichte (`/regieberichte`)

- **Verpflegungsmehraufwand (VMA):** Über `/api/v1/aussendienst/buchungen/{zeitbuchung_id}/vorschlag` berechnet das System serverseitig den VMA-Satz (R 9.11 LStR: 8h- bzw. 24h-Pauschale) sowie Fahrtzeit und Kilometer — Client-Manipulierung des Eurobetrags ist ausgeschlossen.
- **Digitaler Regiebericht (`/api/v1/aussendienst/regieberichte`):**
  1. Bericht anlegen (Status `offen`, eindeutige serverseitige Berichtsnummer).
  2. Positionen/Texte ergänzen (`PUT`).
  3. Kunde unterzeichnet vor Ort per Touch oder Maus (`POST .../signatur` speichert PNG-Signatur, Unterzeichner, serverseitigen Zeitstempel und SHA-256-Nachweis; Status wird `signiert`).
  4. Gebrandetes Kunden-PDF herunterladen (`GET .../pdf`).
  5. Fehlerhafte Berichte werden ausschließlich per GoBD-Storno mit Pflichtgrund annulliert (`DELETE`).

---

## 5. Ressourcenplaner, Schichtplanung & Regel-Simulator

### 5.1 Einsatzplanung, Kapazität & Qualifikations-Check

- **Einsatzplaner (`/planer`):** Visuelle Planungstafel (`/api/v1/planungstafel/*`) für Mitarbeitende, Kolonnen und Maschinen; unterstützt gespeicherte Ansichten, Serieneinsätze (`/api/v1/planung/serien`) und mobile Terminbestätigung unter **Meine Termine** (`/meine-termine`).
- **Kapazitäts- & Konfliktprüfung (`/planer/kapazitaet`, `/planer/ressourcen`):** Erkennt Doppelbelegungen, Urlaubs-/Krankheits-Sperrzeiten und ArbZG-Überschneidungen (`/api/v1/planung/konflikte`) und schlägt freien Ersatz vor (`/eintraege/{id}/ersatz`).
- **Qualifikations-Check & Zertifikate (`/zertifikate`):** Ressourcen tragen hinterlegte Qualifikationen und Ablaufdaten (z. B. Ersthelfer, Kranführer, Schweißerschein). Fehlende oder abgelaufene Nachweise werden vor der Einplanung sichtbar.

### 5.2 Abkoppelbarer DSGVO-Zweitmonitor (`/planer/monitor`)

Für das Leitstands-Display an der Werkstatt- oder Bürowand stellt `GET /api/v1/planungstafel/monitor/board` eine streng gefilterte **Whitelist-Ansicht** bereit:
- **Datenschutz:** Keine Krankheitsgründe, keine AU-Details, keine Lohn- oder Stundensätze — Abwesenheiten erscheinen einheitlich neutral als *„Abwesend“*.
- **Authentifizierung:** Entweder über ein revokierbares Geräte-Token (`X-Monitor-Token`, verwaltet unter `/planungstafel/monitor/geraete`, optional mit PIN) oder über ein reguläres Backoffice-JWT.

### 5.3 Schichtplanung (`/schichtplan`)

Das Schichtmodul (`/api/v1/schichtplan/*`) verwaltet:
- **Schichtdefinitionen** (Früh `F`, Spät `S`, Nacht `N`, Wochenende `WE`, Frei `FREI`)
- **Schichtzyklen** mit Run-Length-Validierung (`POST /schichtplan/zyklen/validieren`) gegen Ruhezeiten (mind. 11 h nach ArbZG § 5)
- **Schichtgruppen, Zuordnungen, Tausch-Workflow** (`/tausche`) und integrierte Schichtzuschlags-Vorschau (`/zuschlaege`).

### 5.4 Arbeitszeitmodelle & 45-Paar-Regel-Simulator (`/zeitmodelle`)

Über `/zeitmodelle` und `/api/v1/regeln/*` (Wave 2A `calc_engine`) konfigurieren Admins und Lohn-Verantwortliche komplexe Betriebsvereinbarungen fehlerfrei:
- **7 Onboarding-Vorlagen (`GET /api/v1/regeln/templates`):**
  1. `FULLTIME_40H` (Vollzeit 40 h)
  2. `CRAFT_MON_THU_85_FRI_60` (Handwerk Mo–Do 8,5 h, Fr 6,0 h + 15 Min. Karenz)
  3. `PARTTIME_20H` (Teilzeit 20 h)
  4. `FLEXTIME_AMPEL` (Gleitzeit mit Ampelkonto)
  5. `SHIFT_CYCLE_3` (3-Schichtbetrieb)
  6. `MINIJOB_2026_603` (Minijob-Grenze)
  7. `APPRENTICE_U18_JARBSCHG` (Azubi unter 18 nach JArbSchG)
- **45-Paar-Ausschlussmatrix (`PAIRWISE_EXCLUSION_MATRIX`):** Prüft alle 45 Paarkombinationen aus 10 Regelmerkmalen (z. B. Einzelstempel- vs. Tagesnetto-Rundung, Pausenrundung Beginn/Ende vs. Dauer, arbeitgeberfreundliche Rundung, Karenz, Auftragsstempelung, Vertrauensarbeitszeit, pauschale Überstundenabgeltung). Unzulässige Kombinationen liefern sofort `422 RULE_CONFLICT` (`HARD_BLOCK`); risikobehaftete Kombinationen (`WARN_ACK`) erfordern eine explizite, auditierte `PolicyRiskAcknowledgement` mit BV-/Rechtsreferenz.
- **Live-Simulator (`POST /api/v1/regeln/simulate`):** Berechnet gegen eine Testschicht (Soll, Stempelung, Pause, Auftrag) sofort Nettozeit, Karenzabzug, Rundung, § 3b-Zuschläge und Compliance-Blocker — ohne Produktivdaten zu berühren.
- **Bi-temporale Versionierung (`POST /api/v1/regeln/zeitmodelle/{modell_id}/versionen`):** Neue Regelstände gelten ab `effective_from` und verändern keine abgeschlossenen Vergangenheitszeiträume.

---

## 6. Qualifikationen, Stundensätze & Stichtag-Tarife

### 6.1 Versionierte Sätze (`/saetze`)

Unter **Sätze & Qualifikationen** (`/saetze`, Router `/api/v1/saetze/*`) pflegen Mandanten-Admins vier temporale Preislisten mit `gueltig_von` / `gueltig_bis`:
- **Qualifikationen & Qualifikationssätze** (`/saetze/qualifikationen`, `/saetze/qualifikation-saetze`)
- **Mitarbeiter-Stundensätze** (Lohnsatz & interner Kostensatz, `/saetze/mitarbeiter-stundensaetze`)
- **Verrechnungssätze** je Auftrag/Leistung (`/saetze/verrechnungssaetze`)
- **Zuschlagssätze** (`/saetze/zuschlagssaetze`)

**Schutzregeln:**
- Überlappende Zeiträume werden mit `409 satz_ueberschneidung` abgewiesen.
- **Rückwirkende Änderungen (`gueltig_von < heute`):** Antworten mit `409 vier_augen_erforderlich` und laufen zwingend über den Vier-Augen-Freigabe-Workflow.

### 6.2 Stichtag-Tarife (`valid_from` Tarif-Slices)

Über `/api/v1/tarif-slices` lassen sich Tarif-, Leistungs- und Qualifikationssätze bereits im Voraus auf einen künftigen Stichtag (`valid_from`) planen. Die API partitioniert automatisch anhand eines Stichtags (`reference_date`) in:
- `current` (aktuell gültig)
- `scheduled` (zukünftig geplant)
- `historical` (historisch abgelaufen)

Jede Anlage schreibt atomar einen unveränderlichen Datensatz in die Append-Only-Änderungshistorie (`/api/v1/audit-history`).

### 6.3 § 3b EStG, MiLoG & Soll-Ist-Nachkalkulation

- **§ 3b EStG & Nachtfenster-Trennung:** Die Berechnungs-Engine trennt strikt zwischen arbeitsrechtlicher Nachtarbeit (ArbZG § 2 Abs. 3: 23:00–06:00 Uhr) und steuerfreien Zuschlägen nach § 3b EStG (20:00–06:00 Uhr mit 25 % bzw. 40 % Kernnacht 00:00–04:00 Uhr bei Schichtbeginn vor 00:00 Uhr; Sonn- und Feiertagszuschläge inkl. gesetzlicher 50 €/h- bzw. 25 €/h-Deckelung).
- **MiLoG-Prüfung (`GET /api/v1/milog/status`):** Prüft Lohnsätze gegen den konfigurierten Mindestlohn (`tenant_settings.mindestlohn_eur`, Standard-Fallback 13,90 €/h) sowie die Aufzeichnungsvollständigkeit nach § 17 MiLoG.
- **Soll-Ist-Nachkalkulation (`POST /api/v1/nachkalkulation/berechnen` & `/export`):** Berechnet Deckungsbeiträge je Auftrag/Kolonne stets mit den zum jeweiligen Buchungsdatum gültigen historischen Sätzen und exportiert Ergebnisse als CSV oder PDF.

---

## 7. Admin-Leitfaden, GoBD-Compliance & Self-Hosting

### 7.1 Mandanten-Einstellungen & Branchen-Presets (`/einstellungen`)

Als `admin` konfigurieren Sie unter `/einstellungen` und `/einstellungen/branchen`:
- **Branchen-Preset & Modul-Flags:** Auswahl eines der 5 Presets (`bau_handwerk`, `buero_agentur`, `einzelbetrieb`, `industrie_schicht`, `gastro_pflege`) oder gezieltes Schalten einzelner Flags (`PUT /api/v1/branchen/flags`).
- **SMTP / E-Mail (`/api/v1/settings/mail`):** Serverdaten inkl. Fernet-verschlüsseltem SMTP-Passwort (`SETTINGS_ENCRYPTION_KEY`), Testmail-Versand und Schutz vor internen Netz-Hosts (`SMTP_ALLOW_PRIVATE_HOSTS=false`).
- **Mindestlohn, MFA-Policy & Außendienst-Pauschalen:** `/api/v1/settings/{mindestlohn,mfa-policy,aussendienst}`.
- **Arbeitszeitkalender & Feiertage (`/api/v1/arbeitszeitkalender`):** Bundesland-spezifische Feiertags-Importe und Betriebsferien.
- **Kiosk-Verwaltung (`/kiosk/verwaltung`):** 4-stellige PINs setzen/entfernen, Badges erzeugen, kompromittierte Kiosk-Zugänge sperren/entsperren.

### 7.2 Der 3-Stufen-Monatsabschluss (`/monatsabschluss`)

Jeder Abrechnungsmonat durchläuft drei verbindliche Stufen (`/api/v1/monatsabschluesse/*`):
1. **Stufe 1 — Mitarbeiter-Freigabe (`POST /{jahr}/{monat}/freigabe`):** Beschäftigte bestätigen ihre Monatsstunden inkl. optionalem Kommentar.
2. **Stufe 2 — Vorgesetzten-Prüfung (`POST /{user_id}/{jahr}/{monat}/pruefung`):** Zuvor prüft `GET .../checkliste` automatisch auf offene Blocker (offene Schichten, fehlende Stempel, offene Anträge/Korrekturen, unbestätigte ArbZG-Verstöße). Liegen Blocker vor, antwortet der Server mit `409`; ArbZG-Hinweise verlangen eine explizite Kenntnisnahme (`arbzg_bestaetigt: true`).
3. **Stufe 3 — Lohn-Festschreibung (`POST /{user_id}/{jahr}/{monat}/festschreibung`):** Friert den Monat als **`CLOSED_GOBD`** ein. Nachträgliche Korrekturen ändern niemals den eingefrorenen Monat, sondern werden als signierte **Retro-Deltas** (`POST /api/v1/monatsabschluesse/retro-deltas`) in einen offenen Folgemonat gebucht.
- **Festgehalt-Doppelzahlungsschutz (`PATCH /monatsabschluesse/mitarbeiter/{user_id}/festgehalt`):** Markiert Festgehalt-Empfänger gegen versehentliche Doppelvergütung von Sollstunden im Lohnexport.

### 7.3 Audit-Hash-Chain v2, DATEV & GoBD Z1–Z3 Export

- **Unveränderliches Audit-Log (`/audit`, `/api/v1/audit/*`):** Jeder Zustandswechsel (Stempel, Korrektur, Satz, Export, Passwort-Reset) wird in derselben Datenbank-Transaktion mit fortlaufender `sequence_number`, `previous_hash` und `current_hash` verkettet. Über `GET /api/v1/audit/verify-integrity` prüfen Admins und `pruefer_readonly` jederzeit lückenlos auf Manipulationen.
- **DATEV & Lohn-Exporte (`/auswertung`, `/api/v1/lohn-export/*`, `/api/v1/datev/*`):**
  - Vorschau (Dry-Run) und festschreibende Export-Läufe mit SHA-256-Prüfsumme und Lohnarten-Mapping.
  - DATEV Lohnimportdatenservice (`PUT /api/v1/datev/einstellungen`, `POST /api/v1/datev/upload`): Zugangsdaten werden Fernet-verschlüsselt abgelegt; vor jedem Upload prüft `pruefe_format()` das Paket lokal fail-closed gegen DATEV-Kriterien.
- **GoBD Z1/Z2/Z3 Betriebsprüfungspaket (`GET /api/v1/export/gobd-z1z2z3`):** Erzeugt ein deterministisches Prüf-ZIP inkl. GDPdU-`index.xml`, `mitarbeiter.csv`, `zeiteintraege_roh.csv`, `monatsabschluesse.csv`, `retro_deltas.csv`, `aenderungshistorie.csv` und SHA-256-`pruefprotokoll.txt` (mit Formel-Injektionsschutz und `Cache-Control: no-store, private`).

### 7.4 Arbeitsunfälle (SGB VII § 193), JArbSchG & DSGVO

- **Arbeitsunfälle (`/arbeitsunfaelle`, `/api/v1/arbeitsunfaelle/*`):** Erfassung (`erfasst`), Überwachung der 3-Tage-BG-Meldefrist, BG-Meldung (`meldung`), Abschluss (`abschluss`) und Erzeugung des Melde-PDFs. Gesundheitsdaten (Unfallhergang, Verletzungsart) gelangen niemals in Audit-Logs oder Anwendungs-Logs; Stornierungen nutzen GoBD-Soft-Storno statt Löschung.
- **DSGVO-Rechte & Vorfälle (`/api/v1/gdpr/*`, `/api/v1/data-breach/*`):** Selbstauskunft (`export-my-data`), Löschantrags-Workflow unter Beachtung gesetzlicher GoBD-Aufbewahrungsfristen sowie Meldekette für Datenschutzvorfälle (Art. 33/34 DSGVO).

### 7.5 Self-Hosting & Backups (`zeitralle/SELF_HOSTING.md`)

Für den Eigenbetrieb auf einem Linux-Server (mind. 2 vCPU, 4 GB RAM, 20 GB SSD, Docker Compose v2):
1. `cd zeitralle` und `./scripts/init-env.sh` ausführen (erzeugt zufällige DB-/JWT-/VAPID-/Backup-Schlüssel in `.env` mit `chmod 600` und richtet Domain + Let's Encrypt E-Mail ein).
2. Stack starten: `docker compose -f docker-compose.selfhost.yml up -d --build` (führt `alembic upgrade head` automatisch aus).
3. **Automatische Backups:** Der Backup-Dienst sichert jede Nacht um **02:30 UTC** AES-256-CBC-verschlüsselte PostgreSQL-Dumps nach `./data/backups/` (14 Tage Aufbewahrung).
4. **Restore-Generalprobe:** `./scripts/test-backup-restore.sh` entschlüsselt das neueste Backup in eine temporäre Verifikationsdatenbank, spielt es per `pg_restore` ein und prüft Mandanten- und Audit-Zeilen.
5. **Offsite-3-2-1-1-0 (`scripts/offsite_backup.sh`):** Optionaler Push des Dumps samt Hash-Chain-Anker in ein clientseitig verschlüsseltes `restic`-Repository (append-only SFTP oder S3 Object Lock).

---

## 8. Demo-Modus & Mockdaten

Bei aktivem Demo-Modus (`DEMO_MODE=true`, niemals in `ENVIRONMENT=production`) stellt TimeStamps den vollständig fiktiven Mandanten **„Mustermann Bau GmbH“** (`slug: mustermann-bau`) bereit.

### 8.1 Per-Session-Sandbox & Stündlicher Reset

- **Isolierte Besucher-Sandbox:** Über `POST /api/v1/auth/demo-sandbox` klont das Backend in `< 300 ms` eine eigene Mandanten-Kopie aus dem Mustermann-Template, gebunden an das HMAC-signierte `HttpOnly`-Cookie `zeitralle_demo_sandbox` (Lebensdauer **60 Minuten**, maximal 50 gleichzeitige Sandboxes, Rate-Limit `5/hour` je IP) und abgesichert über PostgreSQL-Row-Level-Security (`app.current_tenant_id`). Besucher überschreiben sich dadurch nie gegenseitig ihre Testdaten.
- **Reset:** Jederzeit über `POST /api/v1/auth/demo-sandbox/reset` im UI oder automatisiert per Cron via CLI:
  ```sh
  python zeitralle/scripts/seed_demo.py --reset [--branche bau_handwerk|buero_agentur|...]
  ```
- **Passwort-Hygiene:** Im Handbuch und Quellcode sind **keine** Klartext-Passwörter hinterlegt. `seed_demo.py` liest das Seed-Passwort aus der Umgebungsvariable `DEMO_SEED_PASSWORD` (oder generiert bei Fehlen ein kryptografisches Zufallspasswort). Auf der Demo-Login-Oberfläche melden sich Tester einfach per **1-Klick-Rollen-Button** (`POST /api/v1/auth/demo-login`) an.

### 8.2 Die 9 fiktiven Demo-Konten (`mustermann-bau`)

| Name | Demo-E-Mail | Rolle | PNr | Kolonne | Besonderheit im Demo-Seed |
|---|---|---|---|---|---|
| Sabine Mustermann | `admin@demo.zeitralle.local` | `admin` | 1001 | — | Mandanten-Admin (`erfasst_eigene_zeit = false`, kein Stempeln) |
| Markus Weber | `kolonnenfuehrer@demo.zeitralle.local` | `kolonnenführer` | 1002 | Hochbau Team Nord | Kolonnenführer Nord, Qualifikation *Polier/in*, ÜA-Antrag |
| Lukas Becker | `mitarbeiter@demo.zeitralle.local` | `mitarbeiter` | 1003 | Hochbau Team Nord | Qualifikation *Maurer/in*, 2-Ebenen-Notizen, Urlaubs-Kollision |
| Anna Schmidt | `anna.schmidt@demo.zeitralle.local` | `mitarbeiter` | 1004 | Hochbau Team Nord | Urlaubs-Kollision mit Lukas, Monatsabschluss Stufe 2 (`vorgesetzt`) |
| Jan Hoffmann | `jan.hoffmann@demo.zeitralle.local` | `kolonnenführer` | 1005 | Tiefbau Team Süd | Kolonnenführer Süd, Langzeit-AU (`krank_ohne_lfz`) |
| Tim Klein | `tim.klein@demo.zeitralle.local` | `mitarbeiter` | 1006 | Tiefbau Team Süd | Krank mit LFZ (`krank`), Monatsabschluss Vormonat `lohn` + Retro-Delta |
| Petra Schulz | `projektleiter@demo.zeitralle.local` | `projektleiter` | 1007 | — | Qualifikation *Bauleiter/in*, unbezahlte Freistellung |
| Silke Bauer | `sachbearbeiter@demo.zeitralle.local` | `sachbearbeiter_lohn` | 1008 | — | Festgehalt-Doppelzahlungsschutz aktiv (`ist_festgehalt = true`) |
| Nico Redlich | `pruefer@demo.zeitralle.local` | `pruefer_readonly` | 1009 | — | Betriebsprüfer/Revision (`erfasst_eigene_zeit = false`, Read-Only) |

Enthaltene Fachdaten im Demo-Seed: **2 Kolonnen** (*Hochbau Team Nord*, *Tiefbau Team Süd*), **3 Aufträge** (`AUF-2026-01` *Neubau Kita Sonnenblume*, `AUF-2026-02` *Sanierung Hauptstraße 12*, `AUF-2026-03` *Brückenbau Südabschnitt*), 10 Werktage Stempelungen, alle 5 Fehlzeit-Typen, 4 Qualifikationen mit Vorjahres-/Aktuell-Sätzen, 2 Zeitmodelle inkl. 45-Paar-Regelwerk, Stichtag-Tarife, Auto-Pause-Konflikte, Nachbearbeitungen und Bauakten-Dokumente inkl. geschwärztem Baustellenfoto.

---

## 9. REST-API & Integrationen

### 9.1 Authentifizierung, Health & OpenAPI

- **Basis-URL:** `/api/v1` (Health-Checks ohne Auth: `GET /health`, `GET /ready`, `GET /api/health`, `GET /api/v1/ping`).
- **OpenAPI / Swagger / ReDoc:** `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json` (in `ENVIRONMENT=production` deaktiviert; in `development`/`staging`/`test` aktiv).
- **JWT-Endpunkte:**
  - `POST /api/v1/auth/login` — Mitarbeiter-/Backoffice-Login (`email`, `password`, optional `tenant_slug`)
  - `POST /api/v1/auth/admin/login` — Separates Admin-Portal
  - `POST /api/v1/auth/refresh` — Refresh-Token-Rotation (`token_version`-geprüft)
  - `POST /api/v1/auth/logout` — Erhöht `token_version` und widerruft Refresh-Tokens
  - `GET /api/v1/auth/me` — Aktuelle DB-aufgelöste Identität & Rolleninfos

### 9.2 ERP-Auftrags-Sync & CSV/Excel-Import (`/api/v1/integrations`)

Alle Integrations-Endpunkte verlangen ein gültiges `admin`-JWT (`require_admin`, Mandantenbindung über `tenant_id`):

| Methode | Endpunkt | Zweck |
|---|---|---|
| `POST` | `/api/v1/integrations/orders/sync` | Idempotenter Auftrags-Upsert über `(extern_quelle, extern_id)`; liefert je Position `angelegt`, `aktualisiert`, `unveraendert` oder `fehler` + atomarer Audit-Eintrag |
| `POST` | `/api/v1/integrations/orders/import/vorschau` | CSV/Excel-Dry-Run (zeigt `anlegen`/`aktualisieren`/`fehler` je Zeile ohne DB-Schreibzugriff) |
| `POST` | `/api/v1/integrations/orders/import` | Festschreibender CSV/Excel-Import (ungültige Zeilen werden protokolliert und gezählt) |
| `GET` | `/api/v1/integrations/orders/import/vorlage` | Download der leeren CSV-Importvorlage (`UTF-8`) |

### 9.3 Wichtige Export- & Integrations-Endpunkte

- **Auswertungen:** `GET /api/v1/analytics/uebersicht`, `GET /api/v1/analytics/zeitkarte`, `GET /api/v1/analytics/export/{csv|datev|pdf}`
- **Lohn-Export-Läufe:** `GET /api/v1/lohn-export/profile`, `POST /api/v1/lohn-export/vorschau`, `POST /api/v1/lohn-export/laeufe`, `GET /api/v1/lohn-export/laeufe/{batch_id}/{datei|standard-ini}`, `GET/PUT /api/v1/lohn-export/mappings`
- **DATEV HR-Files:** `GET /api/v1/datev/status`, `PUT /api/v1/datev/einstellungen`, `POST /api/v1/datev/upload`
- **GoBD Betriebsprüfung:** `GET /api/v1/export/gobd-z1z2z3`, `POST/GET /api/v1/export/jobs`
- **Tarif-Slices & Historie:** `GET/POST /api/v1/tarif-slices`, `GET /api/v1/audit-history`
- **Regeln & Simulator:** `GET /api/v1/regeln/templates`, `POST /api/v1/regeln/simulate`, `POST /api/v1/regeln/zeitmodelle/{modell_id}/versionen`

### 9.4 Rate-Limits & HTTP-Fehlercodes

TimeStamps schützt alle Endpunkte über `slowapi` (Redis bei gesetzter `REDIS_URL`, sonst In-Memory-Store):

| Kategorie | Limit (`RATE_LIMITS`) | Betroffene Endpunkte (Auswahl) |
|---|---|---|
| `login` | `5/minute` | `/auth/login`, `/auth/admin/login`, `/auth/demo-login` |
| `password_reset` | `3/minute` | `/auth/change-password`, `/auth/admin/reset-password`, Reset-Flow |
| `demo_sandbox` | `5/hour` | `/auth/demo-sandbox`, `/auth/demo-sandbox/reset` |
| `token_refresh` | `20/minute` | `/auth/refresh` |
| `clockin` | `10/minute` | `/zeiterfassung/clockin` |
| `kiosk_login` / `kiosk_stempeln` | `30/minute` / `60/minute` | `/kiosk/session` / `/kiosk/{status,auftraege,stempeln}` |
| `create` / `update` / `delete` | `30/min` / `60/min` / `10/min` | Anträge, Aufträge, Zeitbuchungen, Bauakte, Sync, Stornos |
| `export` / `download` | `5/minute` / `30/minute` | DATEV-, Lohn-, Analytics-, Nachkalkulations- & GoBD-Exporte |
| `history` / `admin` | `300/minute` | SPA-Leseabfragen, Cockpit, Backoffice-Verwaltung |
| `audit` / `audit_heavy` | `200/minute` / `10/minute` | `/audit/chain` / `/audit/verify-integrity` |

**Standard-Fehlersemantik:**
- `400` — Ungültige Anfrage / fehlende Pflichtdatei
- `401` — Fehlender, abgelaufener oder widerrufener Token (`token_version`)
- `403` — Fehlende Rollenberechtigung, Admin-/Prüfer-Stempelsperre, deaktiviertes Modul oder Read-Only-Schreibblockade
- `404` — Ressource nicht gefunden (inkl. Cross-Tenant-Schutz sowie Demo-Endpunkte in Produktion)
- `409` — Zustandskonflikt (z. B. `vier_augen_erforderlich`, `satz_ueberschneidung`, bereits festgeschriebener Monat, offene Abschluss-Blocker)
- `422` — Fachlicher/Validierungsfehler (z. B. `RULE_CONFLICT` aus der 45-Paar-Matrix, fehlender GPS-Consent, `VALID_TO_BEFORE_VALID_FROM`)
- `429` — Rate-Limit überschritten (mit `X-RateLimit-*`-Headern)
- `502`/`503` — Externes Zielsystem (z. B. DATEV) oder Datenbank nicht bereit
