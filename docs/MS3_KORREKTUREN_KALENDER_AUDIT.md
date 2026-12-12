# MS 3 — Kalender/Matrix, Nachkorrektur-Workflow, Klonen & GoBD-Audit-Viewer

Stand: 2026-12-08 · Branch `fleet/job-mxenfoyw-29b742` (ab `main`)

Dieses Dokument beschreibt die mit MS 3 hinzugekommenen Funktionen, ihre
Semantik und die Grenzen, die für die Abnahme relevant sind. Es ist die
fachliche Referenz für Betrieb, QA und die nachfolgenden Meilensteine
(MS 4/5 bauen auf denselben Objekten auf).

## 1. Umschaltbare Ansichten (`/kalender`)

Vier Ansichten für einen **frei wählbaren Zeitraum** (z. B. 01.11.–28.12.):

| Ansicht | Inhalt |
|---|---|
| Liste | Einträge je Tag (neueste zuerst) mit Tagessumme Arbeit/Pause |
| Woche | Mo–So von links nach rechts, Zeit 00–24 Uhr von oben nach unten, Arbeits-/Pausenblöcke, offene Schicht gestrichelt |
| Monat | Kalenderraster je berührtem Monat mit Netto-Stunden, Stempelanzahl, Typ-Punkten |
| Team-Matrix | Mitarbeiter × Tage mit Status (Farbe + Icon + Text), Fehlbuchungen, Export-Sperre |

Die Team-Matrix ist **Sachbearbeitern vorbehalten** (`require_admin`: admin und
kolonnenführer). Sie kommt aus `GET /kalender/matrix` (max. 92 Tage) und wird
serverseitig berechnet — die Statuslogik ist zu wichtig, um sie im Browser zu
duplizieren.

### Status-Priorität (eine Zelle = ein Status)

```
zukunft > frei > abwesend > fehlt > offen > unvollstaendig > arbzg > vollstaendig
```

| Status | Bedeutung |
|---|---|
| `vollstaendig` | Schicht(en) gepaart, Pausenpflicht erfüllt |
| `offen` | Kommen ohne Gehen |
| `unvollstaendig` | Gehen ohne Kommen, laufende Pause o. ä. |
| `arbzg` | Netto > 10 h oder Pausenpflicht (§4) verletzt |
| `fehlt` | Arbeitstag ohne Stempel und ohne Abwesenheit |
| `abwesend` | genehmigter Urlaub / Krankmeldung (Anzeige) deckt den Tag |
| `frei` | Wochenende oder Feiertag (tenant-spezifisch) |
| `zukunft` | Tag liegt nach heute — **nie** eine Fehlbuchung |

Zusätzlich je Zelle: `fehlbuchungen[]`, `hinweise[]`, `netto_stunden`,
`pausen_minuten`, `export_gesperrt`, `export_sperre_grund`,
`korrektur_offen`.

## 2. Nachkorrektur-Workflow (`/korrekturen`)

Der Original-Stempel bleibt **unveränderlich**. Der Ablauf:

1. **Mitarbeiter** stellt einen Antrag zu einem eigenen, nicht stornierten
   Eintrag: `POST /korrekturen` mit `feld` (`timestamp` | `typ` | `notiz`),
   `neuer_wert` und Pflichtgrund (min. 5 Zeichen).
2. **Sachbearbeiter-Inbox** (`GET /korrekturen/inbox`) zeigt je Antrag:
   Diff „Alt vs. Neu", ArbZG-Auswirkung (§3/§4/§5) und die Begründung.
3. Entscheidung:
   - `POST /korrekturen/{id}/freigeben` → **atomar**: neuer Eintrag
     (`herkunft='korrektur'`, `korrektur_von_id=Original`,
     `erstellt_von_user_id=Sachbearbeiter`, `herkunft_grund`) + Storno des
     Originals + drei Audit-Einträge.
   - `POST /korrekturen/{id}/rueckfrage` → Status `rueckfrage`; der Mitarbeiter
     antwortet mit `POST /korrekturen/{id}/antwort` → zurück auf `offen`.
   - `POST /korrekturen/{id}/ablehnen` → Begründung ist Pflicht.
4. Der Mitarbeiter kann offene Anträge/Rückfragen mit
   `POST /korrekturen/{id}/zurueckziehen` schließen.

**Konfliktschutz:** Hat sich der Eintrag seit dem Antrag geändert, lehnt die
Freigabe mit `409` ab (der gespeicherte Alt-Wert ist nicht mehr der Ist-Stand).
Doppelte offene Anträge zum selben Eintrag sind ebenfalls `409`.

### ArbZG-Auswirkung

`app/services/arbzg_auswirkung.py` bewertet den lokalen Tag, an dem der Stempel
**nach** der Korrektur liegt (Europe/Berlin), gegen §3 (8/10 h), §4 (30/45 Min
Pause) und §5 (11 h Ruhezeit, wenn der neue Stempel eine Arbeitsaufnahme ist).
Die Antwort enthält Vorher/Nachher, `regeln` (z. B. `ArbZG_4_Pausenpflicht`)
und `hinweise` in Klartext. `schweregrad` bewertet den Zustand **nach** der
Korrektur; `vorher_schweregrad` macht sichtbar, ob der Antrag einen Verstoß
behebt oder erzeugt.

## 3. GoBD-Klonen auf Kollegen

`POST /zeiterfassung/entries/{id}/klonen/vorschau` (Pflichtschritt) und
`POST /zeiterfassung/entries/{id}/klonen`.

- Ein Klon ist ein **neuer** Eintrag: `herkunft='geklont'`,
  `geklont_von_zeiteintrag_id`, `erstellt_von_user_id`, `herkunft_grund`
  (min. 10 Zeichen). Das Original bleibt unverändert.
- Fremde Ziel-Mitarbeiter nur für Sachbearbeiter (`403` sonst); Klonen auf sich
  selbst ist erlaubt, Klonen in die Zukunft ist `422`.
- Konflikt-Vorschau: `bereits_geklont`, `doppelter_stempel` (blockierend;
  bei `dienstgang` nur Hinweis), `gehen_ohne_kommen` (Hinweis). Blockierende
  Konflikte verhindern das Schreiben (`409`).
- Audit: `aktion='klonen'` mit Quelle, Ziel, Grund und den angezeigten
  Konflikten.

## 4. GoBD-Audit- & Integritäts-Viewer (`/audit`)

Mandanten-Admin (`require_tenant_admin`):

- **Integrität**: `GET /audit/health`, `GET /audit/verify-integrity`,
  `POST /audit/manual-check` — Zähler, Prüfzeitpunkt, erste ungültige Sequenz.
- **Kette**: `GET /audit/chain` (paginiert).
- **Objekt-Historie**: `GET /audit/objekt/{entitaet_typ}/{entitaet_id}` liefert
  je Änderung Aktion, Bearbeiter, Zeitpunkt, **Alt- und Neuwert**, Hash-Verweis.
  Deep-Link: `/audit?objekt=zeiteintrag&id=<uuid>`; verlinkt aus Einträgen
  (TimeEntryRow) und Mitarbeitern (Team-Matrix).

## 5. Datenmodell (Migration `a1b2c3d4e5f6`)

Neue Spalten auf `zeiteintrag`:

| Spalte | Zweck |
|---|---|
| `herkunft` | `stempel` (Default), `manuell`, `geklont`, `korrektur` |
| `geklont_von_zeiteintrag_id` | Quelle eines Klons |
| `erstellt_von_user_id` | wer den Eintrag erzeugt hat (nicht der Gestempelte) |
| `korrektur_von_id` | storniertes Original, das dieser Eintrag ersetzt |
| `herkunft_grund` | Pflichtbegründung für Klon/Korrektur |

Neue Tabelle `korrektur_antrag` (Status `offen`, `rueckfrage`, `freigegeben`,
`abgelehnt`, `zurueckgezogen`; `alt_wert`/`neu_wert` als JSONB-Snapshot;
`korrigierter_eintrag_id` verlinkt den Ersatz-Eintrag).

### Trigger-Fix (wichtig für GoBD)

`enforce_server_timestamp_and_round` setzte bisher bei **jedem UPDATE**
`timestamp = NOW()` — damit hätte schon ein Storno (nur Flags) den
Original-Stempel verschoben. Die Migration ersetzt die Funktion:

- `UPDATE` behält `OLD.timestamp` / `OLD.timestamp_gerundet` (unveränderlich).
- `INSERT` setzt weiter `NOW()` (Client-Manipulation aus), **außer** die
  Transaktion hat `app.erlaube_historischen_stempel = 'on'` gesetzt
  (`SET LOCAL`). Nur die Serverpfade Korrektur-Freigabe und Klonen setzen das
  Flag; es ist kein HTTP-Feld.

## 6. Export-Sperre (MS3-Definition)

Ein Tag ist export-gesperrt, solange zu einem seiner Einträge ein offener oder
in Rückfrage befindlicher Korrekturantrag läuft. So exportiert niemand einen
Stand, der sich durch die Freigabe noch ändert. MS 5 erweitert dieselbe Zelle
um weitere Sperrgründe, ohne die Semantik zu ändern.

## 7. Verifikation

| Prüfung | Ergebnis (2026-12-08) |
|---|---|
| Backend Unit (`tests/unit`) | 799 passed (inkl. 16 neue MS3-Tests) |
| Backend Integration (`-m integration`) | 70 passed, 0 failed, 76 skipped (vorbestehende Skips) |
| Ruff | nur vorbestehendes `E401` in `app/main.py` |
| Frontend `tsc --noEmit` | clean |
| Frontend ESLint (`--max-warnings 0`) | clean |
| Frontend Build (`tsc && vite build && check-css`) | erfolgreich |
| Vitest | 73 passed (inkl. neue Kalender-/Status-Tests) |
| Playwright Visual-Proof | 9 passed, 9 projektbedingt übersprungen; PNGs in `frontend/visual-proof/` |

Die Integrationstests liefen gegen eine echte PostgreSQL-16-Instanz
(`scripts/bootstrap_test_db.py`), nicht gegen Mocks. Der Visual-Proof rendert
die gebaute App (`vite preview`) mit API-Fixtures; die Screenshots zeigen die
echten Komponenten, kein Mockup.

## 8. Offene Punkte / bewusste Grenzen

- Die Matrix bewertet den lokalen Tag anhand von Stempeln und Schichtpaarung;
  eine tagesübergreifende §5-Historie über mehrere Tage ist nicht Teil der
  Vorschau.
- `KorrekturAntrag.zeiteintrag_id` ist `ON DELETE SET NULL` (DSGVO-Löschung);
  ein Antrag ohne Original kann nicht freigegeben werden (`409`).
- Die App-Rolle darf `audit_log` nur lesen/inserten (Test
  `test_app_rolle_darf_audit_nicht_aendern`).
- `app/models/schemas.py` liegt mit ~507 Zeilen über der Größen-Grenze; neue
  Schemas wurden deshalb in `app/schemas/*` angelegt. Ein Split der
  Sammeldatei bleibt technische Schuld (nicht MS3).
