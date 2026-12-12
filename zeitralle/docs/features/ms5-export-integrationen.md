# MS 5 — Export-Schutz, Lohnart-Mapping, DATEV/DACH-Formate & Auftrags-Inbound

Stand: 2026-12-08 · Branch `fleet/job-mxenfp91-ffcf75`

## Ziel

Doppelausgaben bei Lohn-Exporten konstruktiv unmöglich machen, die Lohnarten
mandantenfähig auf die Zielsysteme abbilden und Aufträge idempotent aus
vorgelagerten Systemen übernehmen.

## 1. Export-Ledger (Festschreibung & Delta)

Tabellen: `export_batches`, `export_batch_items`, `lohnart_mappings`
(Migration `f7a1c2e9d4b6`).

Das Ledger ist **append-only**. Eine Zeile ist eindeutig über
`(Personalnummer, Lohnart, Zeitraum von, Zeitraum bis)`. `exported_in_batch_id`
markiert die Festschreibung: nur solche Zeilen gelten als beim Empfänger
angekommen.

| Fall | Korrektur-Typ | exportierter Wert |
|---|---|---|
| Schlüssel noch nie exportiert | `NEU` | Vollwert |
| Wert/Zuordnung weicht ab | `KORREKTUR` | **Differenz** (neu − alt) |
| Schlüssel verschwindet | `STORNO` | −alt |
| Quell-Hash identisch | — | wird nicht exportiert |

Beispiel: Erstlauf 170,00 h → Nachberechnung 165,00 h exportiert −5,00 h.
Beim Empfänger angekommen sind 170 + (−5) = 165. Ein dritter identischer Lauf
erzeugt **keine** Datei (`leer: true`) — das ist der Idempotenz-Nachweis.

Weitere Schutzmaßnahmen:

- **Advisory Lock** je Mandant + Zeitraum (`pg_advisory_xact_lock`) gegen zwei
  parallele Läufe auf demselben Vorgänger.
- **Prüfsumme**: Die ausgelieferte Datei wird mit ihrer SHA256 im Batch
  gespeichert und beim Download erneut geprüft (409 bei Abweichung).
- **Dry-Run** bucht nichts und liefert einen Prüfbericht (Zähler, Summe,
  Formatbefunde, Hinweise, erste 200 Positionen).
- **Modus `ERSTLAUF`** fasst festgeschriebene Schlüssel nicht an, sondern
  meldet sie als Konflikt — Abweichungen müssen bewusst als Delta laufen.

## 2. Lohnart- & Kostenstellen-Mapping

`lohnart_mappings` ordnet die internen Quellen (`normalstunden`,
`ueberstunden`, `nachtstunden`, `sonntagsstunden`, `feiertagsstunden`,
`urlaub`, `krank`) auf Ziel-Lohnart, Bezeichnung, Kostenstelle und ein
Gültigkeitsfenster ab. Ohne Mandantenzeile gilt das DATEV-Standardprofil
(1000/1001/1010/1020/1030/1200/1210).

Auflösung: aktive Regel, Stichtag im Fenster, jüngste `gueltig_ab` gewinnt;
Mandantenregel vor Standard. Fehlt eine Regel, wird die Lohnart nicht
exportiert und der Dry-Run meldet das.

`GET/PUT /api/v1/lohn-export/mappings` (Admin, PUT = vollständiger Ersatz).

## 3. Formate

| Profil | Format | Kodierung | Besonderheit |
|---|---|---|---|
| `DATEV_LODAS` | DATEV LODAS ASCII | CP1252 | Satzart 100/200, lokaler Validator |
| `DATEV_LUG` | DATEV LuG Bewegungsdaten | CP1252 | feste Satzlänge 80 + `Standard.ini` |
| `LEXWARE` | CSV | CP1252 | Semikolon, Dezimalkomma |
| `ADDISON` | CSV | CP1252 | mit Korrektur-Kennzeichen |
| `SAGE` | CSV | CP1252 | Lohnjournal |
| `AGENDA` | CSV | UTF-8 BOM | Dezimalkomma |
| `BRZ_BAULOHN` | CSV | CP1252 | Komma-getrennt, Dezimalpunkt |
| `CUSTOM_CSV` | CSV | wählbar | Template-Builder (Spalten/Kodierung/Trennzeichen/Dezimal) |

Satzarten LODAS (Semikolon, CRLF, Dezimalkomma):

```
100;Berater;Mandant;WJ-Beginn;Von;Bis;Erstellt-Am;Mandant
200;Personalnummer;Lohnart;Bezeichnung;Wert;Einheit;Kostenstelle;Von;Bis;Korrektur
```

LuG `Lohnbewegungen.dat` (je Satz 80 Zeichen):

```
10  Satzart(2) Mandant(10) Berater(10) Erstelldatum(8) Von-JJJJMM(6) Bis-JJJJMM(6)
11  Satzart(2) Personalnr(10) Lohnart(6) Betrag-Cent(11) Kennzeichen(1) KOST1(10) KOST2(10) Text(30)
12  Satzart(2) Anzahl(8) Summe-Cent(11)
```

> **Abgrenzung:** Die Layouts sind hier dokumentiert und werden lokal
> validiert (`validiere_lodas_ascii`, `validiere_bewegungsdaten`) — sie sind
> **kein von DATEV zertifizierter Import**. Vor dem ersten Produktivlauf eine
> Testdatei im DATEV-Arbeitsplatz importieren.

## 4. Auftrags-Inbound

### REST/Webhook

`POST /api/v1/integrations/orders/sync` (Admin-JWT)

```json
{
  "extern_quelle": "erp-api",
  "auftraege": [
    {"extern_id": "A-1001", "name": "Baustelle Nord", "nummer": "P-1001",
     "kunde": "Musterbau GmbH", "start_datum": "2026-11-01", "status": "aktiv"}
  ]
}
```

Antwort je Auftrag: `angelegt` / `aktualisiert` / `unveraendert` / `fehler`
plus `aenderungen` (geänderte Felder). Derselbe Payload ein zweites Mal
geliefert ändert nichts — Webhook-Retries sind gefahrlos. Schlüssel ist
`(extern_quelle, extern_id)`; existiert die Nummer bereits manuell, wird der
Auftrag übernommen statt am Unique-Constraint zu scheitern.

### CSV/Excel-Import-Assistent

- `POST /api/v1/integrations/orders/import/vorschau` (multipart `datei`):
  Dry-Run, je Zeile `anlegen`/`aktualisieren`/`fehler` mit Befunden.
- `POST /api/v1/integrations/orders/import`: schreibt, zählt angelegt/
  aktualisiert/fehlerhaft.
- `GET /api/v1/integrations/orders/import/vorlage`: leere CSV-Vorlage.

Erkannt werden Semikolon/Komma/Tab, UTF-8 (BOM) und CP1252, deutsche und
ISO-Datumsangaben sowie XLSX (openpyxl, read-only). Pflicht sind `Name` und
`Auftragsnummer` (ohne Nummer kein sicherer Upsert). Grenzen: 2.000 Zeilen,
5 MB.

## 5. Oberfläche

`/integrationen` (Admin): Tab **Lohn-Export** (Profil, Zeitraum, Modus,
Dry-Run-Bericht, Festschreiben, Lauf-Historie mit Download) und Tab
**Auftrags-Import** (Datei, Vorlage, Vorschau-Tabelle, Import). Hilfe-Eintrag
unter `/hilfe`, Navigationseintrag „Integrationen".

## 6. Betrieb & Verifikation

- Migration: `alembic upgrade head` (Revision `f7a1c2e9d4b6`); `ALEMBIC_HEAD`
  in `zeitralle/scripts/e2e_smoke.py` ist mitgezogen.
- Neue Abhängigkeit: `openpyxl==3.1.5` (nur für den XLSX-Import).
- Tests: `tests/unit/test_export_ledger.py` (inkl. Re-Export-Delta),
  `test_datev_lodas.py`, `test_datev_lug.py`, `test_dach_csv.py`,
  `test_lohnart_mapping.py`, `test_lohnauswertung.py`,
  `test_order_import.py`, `test_lohn_export_profile.py`;
  Integration: `tests/integration/test_integrations_orders.py` (überspringt
  ehrlich ohne Postgres).
- Visual-Proof: `npx playwright test -c playwright.visual.config.ts`
  (mockt die API, startet `vite preview`).

## 7. Offene Punkte

- DATEV-Zertifizierung/Abnahme durch die Buchhaltung (Testimport).
- Webhook-Authentifizierung läuft über Admin-JWT; ein eigenes API-Key-System
  mit Rotation ist nicht Teil von MS 5.
- Auftragsbezogene Ist-Stunden fehlen weiterhin (`GET /auftraege/{id}/stats`
  antwortet bewusst 501) — der Import liefert Stammdaten, keine Zeiten.
