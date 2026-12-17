# Planer 2.0 — Dispositions-Arbeitsplatz (`/planer`): Spec und Abnahme

> Stand 2026-12-16, Slice 2 („All-In Overhaul"). Basis: `main` + Wave 11 + Slice 1
> (Ressource-Typen im Planer). Erst Spec, dann Code (`reverse-grill-egm`).

## 1. Warum

Tango, 2026-12-16: Der Planer reicht als Aushängeschild nicht. Statt unklarer
Dialog-Feld-Settings braucht `/planer` eine durchdachte Dispositions-Workbench:
Zeithorizont Woche / 2 Wochen / Monat in derselben Tafel, Auftrags-Dock,
einheitliche Ressourcen-Spuren, immer sichtbare Aktionsleiste.

## 2. Rollen-Befragung (Reverse Grill)

| Rolle | Befund | Beschluss |
|---|---|---|
| Produkt + Benchmark | 123erfasst Plantafel und Plancraft Wochenplanung sind der Maßstab. 80 % Wert: Woche überblicken, Auftrag per Drag&Drop auf Ressource, Konflikt sofort sehen, Monat für Vorschau. | Horizont-Schalter immer sichtbar; Zuweisen immer Bestätigen-vor-Speichern. |
| Fach-Analyst | Wochenbeginn ist bisher „heute", Monat „31 Tage ab heute" — keine Kalenderwoche, Samstag nicht als Wochenende markiert. | Woche/2 Wochen starten montags, Monat am Ersten. ISO-KW je Woche. Sa+So und Feiertage gekennzeichnet. |
| Architekt | Create-Limit 30/min: Kolonne × Tage sprengt Einzel-POSTs. Kein Schemaumbruch nötig. | Ein atomarer Batch-Endpunkt; Board nur additive Felder. |
| UI/UX | Farben im alten Board sind hardcodete Hex-Werte, Weiß auf Amber (3,0:1), kein Dunkelmodus. | Nur Tokens. Chips mit Schichtkante (3px) und Text in `ink`. |
| Onboarding | „Was mache ich gerade?" war nicht beantwortbar; Drag-Move speicherte sofort. | Aktionsleiste: Modus → Auswahl → Konfliktstatus → Bestätigen/Abbrechen. |
| Security | RBAC unverändert `require_planer`; neu: Ist-Stunden je Auftrag. | Tenant-Filter auch im Ist-Aggregat; Batch validiert jedes Ziel auf Mandant. |
| QA + Käufer | Auf diesem Node kein Docker/Postgres. | Backend per pytest, UI per Playwright gegen formgleiche Fixtures; ehrlich ausgewiesen. |

## 3. Reflexion vor dem Plan

- **Experte:** Kein Drag&Drop-Framework, kein neues npm-Paket. HTML5-DnD für
  Karten/Chips, Pointer-Pinsel für Zeiträume. Tabelle mit klebender Spalte
  wie bisher. *Übernommen.*
- **Blind-Spot:** Feiertage im Vortag (Ruhezeit am ersten Sichttag) → neue Zeile
  `vortag_einsaetze`. Leere Zustände für Dock und Spuren. Batch teilbar.
  *Übernommen.*
- **Fern:** Keine Migration, kein neues Paket, Hilfe/README im selben Zug.
  *Übernommen.*
- **Advocatus Diaboli:** „Zwei Boards, halbes Ende" — das alte Grid wird ersetzt,
  nicht parallel betrieben. Zoom Stunde/Tag/4 Wochen/Quartal entfällt; Slots
  stehen als Chips in der Tageszelle, Feinzeiten im Einsatz-Dialog.
  *Bewusst akzeptiert.*

### 3a. EGM-Kritik (kontextblinde Zweitmeinung, anderes Modell) — Entscheidungen

| Nr. | Einwand | Entscheidung |
|---|---|---|
| B1 | Kein Vorschau-Endpunkt für die Live-Prüfung. | **Abgelehnt.** Die Prüfung muss beim Überfahren sofort kommen; der Client rechnet mit dem geladenen Board live, der Server prüft dieselben Regeln beim Speichern. Kein `dry_run`. |
| B2 | Payload kann keine Dauer ausdrücken. | **Bewusst akzeptiert.** Zuweisung plant ganze Slots; Feinzeiten bleiben im Einsatz-Dialog. Weicher Hinweis, wenn mehr geplant wird als Reststunden. |
| B3 | Semantik mehrerer Ziele undefiniert. | **Übernommen:** jedes gewählte Ziel bekommt genau einen Einsatz je Tag/Slot; Maschine als Ziel = Einsatz auf der Maschinenspur; keine automatische `maschine_id`-Bindung (zwei Arbeiter an derselber Maschine würden sonst einen falschen Maschinenkonflikt auslösen). |
| B4 | Serververhalten bei hartem Konflikt fehlt. | **Übernommen, dokumentiert** (§4 Konflikt-Katalog): UI blockiert Hartes, der Server berichtet wie der bestehende Einzel-Endpunkt. |
| B5 | `wochentage`-Basis und Nacht-Ende unbestimmt. | **Übernommen:** 0 = Montag; Nacht 22–06 endet am Folgetag. |
| M1/M2 | Dock rechts, Monat als KW-Aggregat. | **Abgelehnt** (Auftrag sagt Links/Oben, Monat in derselben Tafel). Breite statt dessen gerechnet: Woche 83 px/Tag mit Text-Chips, 2 Wochen 58 px mit Kurznamen, Monat 22 px mit Schicht-Bändern. |
| M3 | Kein Mobil-Konzept. | **Übernommen, schlanker:** dieselbe Tafel, klebende Spalte 116 px, Tage als Bänder, Antippen öffnet den Tag in der Leiste; Zuweisen per 1-Klick statt Drag. |
| M4 | Auslastung zählt doppelt (Kolonne ⊂ Mitarbeiter). | **Übernommen:** Kolonne-Spur ist ein Aggregat, Summen im Kopf nur über Blätter. |
| M5 | „Qualifikationen" wirkt als Soll. | **Übernommen:** Bleibt (Auftrag verlangt es), heißt „bisher eingeplant", Abweichung ist ein weicher Hinweis. |
| M6 | `vortag_einsaetze` ohne Konsument. | **Übernommen:** Ruhezeit-Regel benannt, Vorschau prüft auch den ersten Sichttag. |
| M7/M8 | Idempotenz, Undo, Locks. | **Abgelehnt** für diesen Slice (bräuchte Migration). Doppelklick-Sperre beim Speichern; Retry läuft über frisches Board und scheitert dann an der Doppelbelegung. |
| M9 | Tastaturpfad fehlt. | **Übernommen:** Spur-Kopf hat einen Auswählen-Schalter, Leiste ist `aria-live`, Escape bricht ab. |
| M10 | Dock ohne Suche. | **Übernommen.** |
| M11 | Bestätigung ohne Vorschau. | **Übernommen:** Leiste zeigt Einsätze, Stunden und übersprungene Tage vor dem Speichern. |
| m1/m6 | Toleranz, Heute-Marke. | **Übernommen:** 15 min je Tag, Woche 15 min je Soll-Tag; Heute-Spalte markiert. |

## 4. API-Vertrag (additiv, keine Migration)

`GET /planungstafel/board` — zusätzlich:

- `ZeileOut.soll_pro_tag: { "YYYY-MM-DD": Stunden }` je Mitarbeiter
  (R4-Sollzeit-Kaskade je Kalendertag; Ressourcen: `{}`).
- `ZeileOut.vortag_einsaetze: EinsatzOut[]` — Einsätze am Tag vor `von`,
  nur für Ruhezeit-Wegezeit-Prüfungen, nicht zur Anzeige.
- `KonfliktOut.hart: bool` — neu `typ: "wegezeit"` mit `hart: false`.
- `auftrags_dock: AuftragDockOut[]` — offene und laufende Aufträge
  (`status in (aktiv, pausiert)` und `is_active`): `id, nummer, name, ort,
  kunde, status, intern, start_datum, ende_datum, soll_stunden, ist_stunden,
  plan_stunden, rest_stunden, qualifikationen[], geraete[], mitarbeiter_zaehler`.
  `ist_stunden` aus nicht stornierten Zeiteinträgen (ein gruppiertes Query).
  `qualifikationen`/`geraete` sind **abgeleitet** aus den Einsätzen des Auftrags
  (Maschinen-Pflichtqualifikation + Qualifikation der eingeplanten Mitarbeiter)
  und heißen in der Oberfläche „bisher eingeplant" — keine behauptete Soll-Vorgabe.

`POST /planungstafel/zuweisung` (RBAC `require_planer`, Limit `create`):

```json
{ "von": "2026-12-14", "bis": "2026-12-18", "slot": "tag",
  "auftrag_id": "…", "maschine_id": null, "wochentage": [0,1,2,3,4],
  "ziele": [ { "mitarbeiter_id": "…" }, { "ressource_id": "…" }, { "kolonne_id": "…" } ] }
```

- Jedes Ziel genau eine ID; alle IDs im Mandant und aktiv — sonst 422, nichts gespeichert.
- 1 bis 50 Ziele, Zeitraum höchstens 62 Tage, nach Kolonne-Erweiterung höchstens
  500 Einsätze — sonst 422. `wochentage` ist 0 = Montag … 6 = Sonntag.
- Jedes Ziel bekommt genau einen Einsatz je Tag/Slot (Fahrzeug und Maschine als
  eigene Haupt-Ressource). Ein Klick speichert, das ist ein Rate-Limit-Zähler.
- `kolonne_id` als **Ziel**: ein Einsatz je aktivem Mitglied, `kolonne_id` gesetzt.
- Genehmigte Abwesenheit: dieser Tag wird **übersprungen**, der Rest gespeichert.
- Antwort 201: `{ "erstellt": 12, "uebersprungen": [{ "name", "grund", "datum" }],
  "konflikte": [{ "typ", "text", "hart", "datum", "slot" }] }`.
- Ein AuditLog-Eintrag `zuweisung_einsaetze` in derselben Transaktion.

**Konflikt-Katalog** (`KonfliktOut.hart`): hart = `doppelbelegung`,
`abwesenheit`, `maschinenkonflikt`, `auftrag_inaktiv`, `ruhezeit`; weich =
`wegezeit`. Die Oberfläche blockiert Harte und lässt Weiche mit Warnung zu.
Der Server blockiert nur ungültige Ziele; genehmigte Abwesenheit wird
übersprungen, alles andere wird mit `hart` berichtet — so verhält sich schon
der Einzel-Endpunkt `POST /planungstafel/einsaetze`.

**Ruhezeit-Regel:** weniger als 11 h zwischen dem Ende des letzten Einsatzes
eines Tages und dem Beginn des ersten am Folgetag (echte Zeiten, sonst
Slot-Heuristik früh→nacht, spät→früh, tag→nacht, nacht→früh/spät/tag). Dafür
steht der Vortag in `vortag_einsaetze`, damit auch der erste Sichttag geprüft wird.

**Wegezeit-Regel** (Server-Board und Live-Vorschau identisch): gleiche
Ressource, gleicher Tag, zwei nicht stornierte Einsätze mit *verschiedenem*
Auftrag, Lücke zwischen Ende des früheren und Beginn des späteren unter
30 Minuten (Zeiten oder Slot-Standard früh 06–14, tag 08–17, spät 14–22,
nacht 22–06) → `wegezeit`, `hart: false`. Puffer konstant 30 min.

## 5. Lastenheft Oberfläche

1. **Horizont** `Woche | 2 Wochen | Monat` im Kopf, `‹ KW 51 · 14.–20.12. ›`,
   heute-Button. Zwei Kopfzeilen: KW-Gruppen, darunter `Mo 14.` mit Feiertagsname.
   Sa/So und Feiertage getönt und beschriftet, Heute-Spalte markiert.
   **Zellen je Horizont** (1120 px nutzbar bei 1440): Woche 83 px je Tag mit
   Chips `Slot · Auftrag`; 2 Wochen 58 px mit kurzem Auftragsnamen; Monat 22 px
   mit bis zu vier Schicht-Bändern (früh/tag/spät/nacht an fester Höhe) und
   Auslastungszahl, Name im Tooltip und `aria-label`.
2. **Auslastung** je Tag (Mini-Balken + Zahl) und je Woche (KW-Spalte am Ende
   jeder Wochengruppe). Regel: `soll > 0` und `plan = 0` → unterbucht;
   `plan < soll − 0,25` → unterbucht; `plan > soll + 0,25` → überbucht;
   sonst passt. Ohne Soll: Kapazität 8 h, Feiertag/Wochenende/Abwesenheit 0 h.
   Woche: Summen je Soll-Tag, Toleranz 0,25 h je Soll-Tag. Kopf-Summen nur
   über Blatt-Spuren (Kolonne ist Aggregat). Nie Farbe allein: Symbol + Zahl.
   Kontrast der Zahlen ≥ 4,5:1 auf Fläche und getöntem Wochenende, Hell und
   Dunkel (Test gegen die echten Tokens).
3. **Auftrags-Dock** links, einklappbar (in 2 Wochen und Monat standardmäßig
   eingeklappt): Suche nach Nummer/Name/Ort, Nummer, Name, Ort, Soll/Ist/Rest
   als Balken, „bisher eingeplant": Qualifikationen und Geräte,
   `Zuweisen`-Knopf, Karte ziehbar.
4. **Ressourcen-Spuren** in einer Tafel, gruppiert nach Mitarbeiter, Kolonne,
   Fahrzeug, Maschine. Kolonne-Spur ist ein Aggregat: sie zeigt die Einsätze
   ihrer Mitglieder (Auftrag × Mitgliederzahl) und zählt in keiner Summe mit;
   Zuweisen an eine Kolonne plant alle Mitglieder. Fehlzeiten als Badge in der
   Zelle. Filter `Alle | Mitarbeiter | Kolonnen | Fahrzeuge | Maschinen`.
   Spur-Kopf mit Auswählen-Schalter (Tastatur statt Drag).
5. **Aktionsleiste** oben, klebend, immer sichtbar, `aria-live="polite"`. Modi:
   `leer`, `zuweisen` (Auftrag + Ziele + Zeitraum + Slot), `verschieben`, `zelle`.
   Vorschau vor dem Speichern: Einsätze, Stunden, übersprungene Fehlzeiten,
   „3 von 5 Mitgliedern". Konfliktstatus aus Live-Prüfung; Harte deaktivieren
   Bestätigen, Weiche warnen nur. Abbrechen und Escape setzen zurück.
   Nichts wird vor Bestätigen gespeichert.
6. **Fehlzeiten-Schublade**: Knopf in der Spur öffnet eine Schublade im Planer
   (`/urlaubskonto` bleibt als Seite unangetastet). Kein Sprung aus dem Planer.
7. Einsatz-Chip anklicken öffnet den bestehenden Einsatz-Dialog (Slice 1).

## 6. Abnahme

- A1 Kalenderwoche: Woche/2 Wochen beginnen montags, Monat am Ersten; ISO-KW
  über Jahreswechsel (29.12.2026 → KW 53, 04.01.2027 → KW 1).
- A2 Wochenende/Feiertag: Sa+So und Feiertage getönt und mit Text markiert.
- A3 Auslastung: unterbucht/überbucht/passt mit Symbol + Zahl; Kontrast ≥ 4,5:1.
- A4 Dock: Aufträge mit Nummer, Ort, Soll/Ist/Rest, Qualifikation, Gerät.
- A5 Drag&Drop und 1-Klick: Auftrag auf Mitarbeiter, Fahrzeug, Maschine,
  Kolonne — vor Bestätigen ist nichts gespeichert, danach Einsatz-Chips da.
- A6 Aktionsleiste: Modus, Auswahl, Konfliktstatus, Bestätigen, Abbrechen.
- A7 Wegezeit: zwei Aufträge mit unter 30 min Lücke → Hinweis vor dem Speichern.
- A8 Backend: pytest, `contract_check`, ruff grün. Frontend: tsc, eslint,
  vitest, vite build grün.
- A9 Playwright: Woche → Monat → Auftrag an Mitarbeiter + Fahrzeug + Maschine.
  Screenshots 1440×900 und 390×844, Hell und Dunkel, einzeln gesichtet.
- A10 Arbeitsführung (Nachtrag 2026-12-16): Schnellaktions-Leiste über der
  Tafel mit „+ Einsatz / Serientermin“, „+ Projektphase planen“ und
  „Entwürfe bestätigen (N)“ (Zähler der Einsätze mit Status `geplant`,
  `POST /planungstafel/einsaetze/bestaetigen`). Darunter der einklappbare
  Leitfaden mit vier Bedien-Schritten, sieben Funktionen und Sprüngen.
- A11 Serien-Dialog: Von/Bis, Wochentage, Ausnahmetage, Feiertagsregel
  (auslassen / nächster Werktag / trotzdem). Liefert ein Muster an die
  Aktionsleiste — gespeichert wird erst mit „Bestätigen“. Ein Meilenstein
  wird eine eigene Anfrage mit Zell-Notiz; länger als 63 Tage wird am
  Monatsanfang geteilt.
- A12 Leitfaden und Dialoge: Kontrast ≥ 4,5:1, Screenshots hell/dunkel.

## 7. Nicht-Ziele

Kein Prod-Deploy. Keine Routen-/Entfernungsberechnung (Puffer ist Zeit, nicht
Kilometer). Keine Soll-Qualifikation am Auftrag im Datenmodell (abgeleitet).
