# Fach- & Technikspezifikation: Digitale Handwerker-Checklisten & Prüfprotokolle

**Stand:** 2026-12-17  
**Branch:** `feat/checklisten-pruefprotokolle`  
**Modul-Scope:** Eigenständige Erweiterung unter `auftraege` / `/api/v1/pruefprotokolle/*` (isoliert von Analytics, Planer und Auth).

---

## 1. Zielsetzung & Praxiskontext (Deutsches Handwerk & Bau)

Neben Zeiterfassung und Auftrags-Bauakte benötigen ausführende Handwerksbetriebe (Gerüstbau, Rohbau/Ausbau, Dach/Fassade, SHK, Elektro, Stahlbau) **rechtssichere, vorlagenbasierte digitale Prüfprotokolle** direkt am Auftrag.  
Das Modul stellt typisierte Branchen-Vorlagen mit **Pflichtfeld-Validierung**, **automatischer Sperrvermerk-Auslösung bei sicherheitskritischen Mängeln** sowie **einheitlicher Export-Struktur (JSON, Markdown, PDF-Struktur / A4-PDF)** bereit.

---

## 2. Abgedeckte Vorlagen (Marktstandard Deutschland)

### 2.1 `geruest_trbs_2121` — Gerüstbau-Prüfung & Freigabe (BetrSichV § 14 / TRBS 2121 Teil 1 / DIN EN 12811)

Gemäß **TRBS 2121 Teil 1** (*Gefährdung von Beschäftigten durch Absturz bei der Verwendung von Gerüsten*) und **BetrSichV § 14** sind zwei Prüfungsarten strikt zu unterscheiden:

| Prüf-Modus (`pruef_modus`) | Rechtsgrundlage | Verantwortliche Rolle | Ziel & Nachweis |
|---|---|---|---|
| **Ersteller-Freigabe (`ersteller_freigabe`)** | BetrSichV § 14 Abs. 1, TRBS 2121 Teil 1 Nr. 4.1.1 | **Befähigte Person** des Gerüsterstellers | Prüfung nach Fertigstellung, vor erstmaliger Verwendung, nach Änderungen oder außergewöhnlichen Ereignissen (Sturm, Anfahrschaden); inkl. Lastklasse (1–6), Ankerprotokoll, Befähigungsnachweis und Freigabekennzeichnung am Zugang. |
| **Tägliche Nutzer-Sichtprüfung (`taegliche_sichtpruefung`)** | TRBS 2121 Teil 1 Nr. 4.1.2 | **Fachlich geeigneter Beschäftigter / Kolonnenführer** des Nutzers | Arbeitstägliche Sichtkontrolle vor Arbeitsbeginn auf augenscheinliche Mängel (keine eigenmächtigen Umbauten, geschlossene Beläge, vollständiger Seitenschutz, eisfreie/sichere Zugänge). |

#### Verbindliche 12-Punkte-Gerüstprüfung nach TRBS 2121 Teil 1

| Nr. | ID | Prüfpunkt | Norm / Regel | Sperrvermerk bei Mangel |
|---|---|---|---|---|
| 1 | `trbs_01_untergrund` | Standsicherheit, Untergrund & Fußplatten/Spindeln | TRBS 2121-1 Nr. 4.2 / DIN EN 12811 | **Ja (Kritisch)** |
| 2 | `trbs_02_konstruktion` | Gerüstkonstruktion, Ständer, Riegel & Kupplungen | DIN EN 12811-1 / Aufbauanleitung | **Ja (Kritisch)** |
| 3 | `trbs_03_verankerung` | Verankerung am Bauwerk & Zugversuchs-/Ankerprotokoll | TRBS 2121-1 / Herstellervorgabe | **Ja (Kritisch)** |
| 4 | `trbs_04_aussteifung` | Aussteifung, Diagonalen & Horizontalverbände | DIN EN 12811-1 | **Ja (Kritisch)** |
| 5 | `trbs_05_belaege` | Gerüstbeläge lückenlos, eben & gegen Abheben gesichert | TRBS 2121-1 Nr. 4.2 | **Ja (Kritisch)** |
| 6 | `trbs_06_seitenschutz` | Seitenschutz dreiteilig (Geländer-, Zwischenholm, Bordbrett) | ASR A2.1 / TRBS 2121-1 | **Ja (Kritisch)** |
| 7 | `trbs_07_zugaenge` | Zugänge, Treppentürme / Leitergänge & Durchstiegsluken | TRBS 2121-1 / TRBS 2121-2 | **Ja (Kritisch)** |
| 8 | `trbs_08_wandabstand` | Wandabstand (≤ 0,30 m) bzw. Innenseitenschutz | TRBS 2121-1 / DGUV V 38 | **Ja (Kritisch)** |
| 9 | `trbs_09_tragfaehigkeit` | Tragfähigkeit, Lastklasse-Beschilderung & keine Überlastung | BetrSichV § 14 / DIN EN 12811 | **Ja (Kritisch)** |
| 10 | `trbs_10_elektro_erdung` | Schutzabstand zu Freileitungen & Gerüsterdung / Blitzschutz | DGUV V 3 / DIN VDE 0105-100 | **Ja (Kritisch)** |
| 11 | `trbs_11_witterung_verkehr` | Witterungseinflüsse (Eis, Schnee, Sturm) & Verkehrssicherung | TRBS 2121-1 / RSA 21 | Nein (Hinweis/Maßnahme; bei Vereisung/Sturm Mangelnotiz) |
| 12 | `trbs_12_freigabe_kennzeichnung` | Gerüstfreigabeschein am Zugang & keine unbefugte Änderung | TRBS 2121-1 Nr. 4.1 | **Ja (Kritisch)** |

> **Sperr-Regel:** Sobald mindestens ein kritischer Punkt mit `mangel` bewertet wird, setzt die Validierung automatisch `sperrvermerk_aktiv = true`, `freigabe_status = "gesperrt"` und fordert das Anbringen des Verbotsschildes **„Gerüst gesperrt — Betreten verboten!“** am Zugang.

---

### 2.2 `brandschutz_baustelle` — Baustellen-Brandschutz & Heißarbeiten (ArbStättV / ASR A2.2 / DGUV Inf. 205-001)

Abdeckung des laufenden Baustellen-Brandschutzes sowie feuergefährlicher Arbeiten (Schweißen, Schneiden, Trennschleifen, Löten, Flämmen nach **VdS 2008 / DGUV Information 205-001**):

1. **Flucht- & Rettungswege** frei, unverstellt und gekennzeichnet (ASR A2.3 / ArbStättV) — *Sperrvermerk bei Mangel*.
2. **Feuerlöscher & Löschmittel** gemäß ASR A2.2 in ausreichender Anzahl, geprüft (≤ 2 Jahre) und griffbereit — *Sperrvermerk bei Mangel*.
3. **Lagerung brennbarer Baustoffe & Druckgasflaschen** sicher, getrennt und gegen Umfallen/Erwärmung gesichert — *Sperrvermerk bei Mangel*.
4. **Erlaubnisschein für Heißarbeiten** schriftlich erteilt (bei `heissarbeiten_durchgefuehrt = true` Pflichtfeld `heissarbeit_erlaubnisschein_nr`) — *Sperrvermerk bei Mangel*.
5. **Umgebungsschutz (≥ 10 m Radius)** von brennbaren Stoffen geräumt oder nicht brennbar abgedeckt; Wand-/Deckendurchbrüche abgedichtet — *Sperrvermerk bei Mangel*.
6. **Brandwache während der Heißarbeiten** mit geeignetem Löschmittel ständig anwesend — *Sperrvermerk bei Mangel*.
7. **Nachkontrolle / Brandwache nach Abschluss** (Pflichtfeld `brandwache_nachkontrolle_min`, empfohlen ≥ 60–120 Min.) dokumentiert — *Sperrvermerk bei Mangel*.
8. **Alarmierung, Notruf 112 & Sammelplatz** bekannt und ausgehängt (Hinweis/Organisationspunkt).

**Bedingte Pflichtfelder bei `heissarbeiten_durchgefuehrt = true`:**
- `heissarbeit_erlaubnisschein_nr` (z. B. `HAS-2026-014`)
- `brandwache_name`
- `brandwache_nachkontrolle_min` (Ganzzahl ≥ 60 Minuten)

---

### 2.3 `abnahme_bgb_vob` — Bau-/Werkabnahmeprotokoll (BGB §§ 640, 650g / VOB/B § 12)

Rechtssichere Dokumentation der Werkabnahme zwischen Auftraggeber (AG) und Auftragnehmer (AN):

- **Abnahmearten (`abnahme_art`):**
  - `foermlich` (Förmliche Abnahme nach VOB/B § 12 Abs. 4 / BGB § 650g)
  - `teilabnahme` (Teilabnahme in sich abgeschlossener Leistungsteile, VOB/B § 12 Abs. 2)
  - `nach_maengelbeseitigung` (Nachabnahme nach Beseitigung vorbehaltener Mängel)
- **Abnahmeergebnis (`abnahme_ergebnis`):**
  - `ohne_maengel` → `freigegeben`
  - `mit_vorbehalt` → `freigabe_unter_vorbehalt` (Vorbehalt bekannter Mängel nach § 640 Abs. 3 BGB und/oder Vertragsstrafe nach § 11 VOB/B + Fristsetzung zur Mängelbeseitigung)
  - `verweigert` → `gesperrt` (`sperrvermerk_aktiv = true`, wesentliche Mängel verhindern Abnahmewirkung / Gefahrübergang)
- **8 Prüfpunkte:** Vertraglicher Leistungsumfang, Ausführungsqualität (Sichtprüfung), Funktions-/Inbetriebnahmeprüfung, Bestands-/Revisionsunterlagen & Einweisung, Aufmaß-/Nachtragsabgleich, Mängelerfassung mit Nacherfüllungsfrist, Rechtsvorbehalte (Mängel/Vertragsstrafe), Schlüssel-/Objektübergabe.
- **E-Signatur-Struktur:**
  - Auftragnehmer (`signatur_auftragnehmer`) und Auftraggeber (`signatur_auftraggeber`) jeweils mit `name`, `rolle`, optional `signatur_data_url` (`data:image/png;base64,...`) und `signiert_am_utc`.
  - Für rechtssichere Gesamtfreigabe (`abnahme_ergebnis` ≠ `verweigert`) prüft die Validierung, ob beide Signaturen (`name` gesetzt) vorliegen; fehlt eine Unterschrift, wird eine klare Warnung bzw. Status `unvollstaendig` zurückgegeben.

---

### 2.4 `dguv_v3_pruefung` — Elektrische Betriebsmittel & Baustrom (DGUV V3 / DIN VDE 0701-0702)

Prüfprotokoll für ortsveränderliche elektrische Betriebsmittel und Baustromverteiler:

- **Pflichtfelder:** `betriebsmittel_bezeichnung`, `inventar_nummer`, `schutzklasse` (`SK_I | SK_II | SK_III`), `messgeraet_typ`, `pruefer_elektrofachkraft`, `naechste_pruefung_datum`.
- **7 Prüfpunkte:**
  1. Sichtprüfung (Gehäuse, Leitung, Stecker, Knickschutz, Zugentlastung) — *Sperrvermerk*
  2. Schutzleiterwiderstand $R_{PE} \le 0{,}3\,\Omega$ (SK I; bei SK II/III `nicht_zutreffend`) — *Sperrvermerk*
  3. Isolationswiderstand $R_{ISO}$ ($\ge 1{,}0\,\text{M}\Omega$ SK I / $\ge 2{,}0\,\text{M}\Omega$ SK II) — *Sperrvermerk*
  4. Schutzleiter-/Berührungsstrom innerhalb Grenzwert — *Sperrvermerk*
  5. Funktions- & ggf. RCD/FI-Auslöseprüfung ($I_{\Delta n} \le 30\,\text{mA}$, Auslösezeit eingehalten) — *Sperrvermerk*
  6. Prüfplakette angebracht & nächste Prüffrist dokumentiert
  7. Gefährdungsbeurteilung / Einsatzbedingungen Baustelle (IP-Schutzart mind. IP44/IP54) — *Sperrvermerk*

---

## 3. Validierungs- & Sperrvermerk-Regeln (Backend-Engine)

1. **Vorlagen-Existenz:** Unbekannter `vorlage_schluessel` → HTTP `404` (`Vorlage nicht gefunden`).
2. **Pflichtfeld-Prüfung:** Alle Felder mit `pflicht=True` sowie bedingte Pflichtfelder (z. B. `ersteller_freigabe` bei TRBS 2121, `heissarbeiten_durchgefuehrt` bei Brandschutz, `mangelbeseitigung_frist` bei `abnahme_ergebnis == "mit_vorbehalt"`) müssen befüllt sein.
3. **Prüfpunkt-Vollständigkeit:** Jeder Punkt der Vorlage muss einen gültigen Status aus `erlaubte_status` (`ok | mangel | nicht_zutreffend`) erhalten; fehlt ein Punkt → `unvollstaendig`.
4. **Mangel-Begründungspflicht:** Steht ein Punkt auf `mangel` (mit `pflicht_notiz_bei_mangel=True`), muss eine aussagekräftige Mangelbeschreibung (mind. 5 Zeichen) übergeben werden; sonst Validierungsfehler.
5. **Sperrvermerk-Automatik (`sperrvermerk_aktiv`):**
   - `True`, sobald mindestens ein Punkt mit `kritisch_sperrvermerk=True` auf `mangel` steht **oder** bei `abnahme_bgb_vob` `metadaten.abnahme_ergebnis == "verweigert"`.
   - Ergebnis-Status:
     - `gesperrt`, wenn `sperrvermerk_aktiv == True` (Vorrang vor allen anderen Zuständen — Sicherheit zuerst!)
     - `unvollstaendig`, wenn `fehler` vorliegen (fehlende Pflichtfelder/Prüfpunkte/Mangelnotizen oder fehlende Pflichtsignaturen)
     - `freigabe_unter_vorbehalt`, wenn keine Fehler und kein Sperrvermerk, aber nicht-kritische Mängel oder `abnahme_ergebnis == "mit_vorbehalt"` vorliegen
     - `freigegeben`, wenn vollständig, mängelfrei und alle geforderten Signaturen vorhanden.

---

## 4. API-Vertrag (`/api/v1/pruefprotokolle`)

- `GET /api/v1/pruefprotokolle/vorlagen`
  - Auth: `get_current_user` + `get_current_tenant_id` (alle aktiven Mandanten-Benutzer)
  - Optional Query: `kategorie` (`arbeitssicherheit | brandschutz | abnahme | elektro`)
  - Liefert Liste aller typisierten Vorlagen inkl. `pflichtfelder`, `pruefpunkte` und `signatur_anforderungen`.
- `GET /api/v1/pruefprotokolle/vorlagen/{schluessel}`
  - Liefert Detaildefinition einer Vorlage oder `404`.
- `POST /api/v1/pruefprotokolle/pruefen`
  - Auth: `get_current_user` + `get_current_tenant_id` (`pruefer_readonly` erhält wie systemweit `403`)
  - Request: `vorlage_schluessel`, optional `auftrag_id`/`auftrag_bezeichnung`, `metadaten`, `antworten`, `signaturen`, `include_export` (default `true`).
  - Response: Validierungsresultat (`gueltig`, `freigabe_status`, `sperrvermerk_aktiv`, `sperrvermerk_text`, `sperrvermerk_gruende`, `fehler`, `warnungen`, `offene_maengel`, `pruefsumme_sha256`) sowie `exporte` (`json`, `markdown`, `pdf_struktur`).
- `POST /api/v1/pruefprotokolle/export/pdf`
  - Erzeugt offline & deterministisch via ReportLab ein A4-Prüfprotokoll-PDF (`application/pdf`, `Content-Disposition: attachment`).

---

## 5. Frontend-Integration (`PruefprotokollAssistent.tsx`)

- **Ort:** `frontend/src/components/auftraege/PruefprotokollAssistent.tsx` + Service `frontend/src/services/pruefprotokollService.ts` + Tab **„Prüfprotokolle“** in `AuftraegePage.tsx`.
- **Funktionen:**
  - Vorlagenwahl (4 Karten mit Rechtsgrundlage & Kategorie)
  - Dynamische Pflicht- & Bedingungsfelder (inkl. Modus-Umschalter *Ersteller-Freigabe* vs. *Tägliche Sichtprüfung* bei TRBS 2121)
  - Checklisten-Matrix mit 3-Wege-Buttons (`OK` / `Mangel` / `N/A`), **Form+Icon+Text-Redundanz** (barrierefrei nach WCAG, niemals nur Farbe) und Pflicht-Mangelnotiz
  - Echtzeit- & Server-Validierung mit deutlichem **Sperrvermerk-Banner** (`data-testid="sperrvermerk-banner"`) bei sicherheitskritischen Mängeln
  - Strukturierte E-Signatur-Eingabe (Prüfer / Ersteller / Auftraggeber / Auftragnehmer)
  - Umschaltbare **Export- & Druckvorschau** (Formatierte A4-Druckansicht mit `window.print()`, Markdown-Vorschau, JSON-Struktur & PDF-Download).
