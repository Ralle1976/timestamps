# Datenmodell — Zielbild

> **Zugehörig zu:** `docs/ENTERPRISE_BLUEPRINT.md`, Bausteine A, B, C, E, F
> **Ist-Basis:** `main @ 9fc9a15` · **Stand:** 2026-12-09
> **Pfade sind relativ zum Repository-Root.**
> **Status:** Zielbild. Die mit „IST" markierten Entitäten existieren bereits
> und werden nicht umgebaut — nur ergänzt.

---

## 0. Grundregeln

| Regel | Begründung |
|---|---|
| **Jede Tabelle trägt `tenant_id`** | Mandantentrennung. Ohne `tenant_id` kein RLS. |
| **Kein `DELETE` auf Fachdaten** | GoBD. Storno-Flags statt Löschen. |
| **Zeitliche Gültigkeit über `gueltig_von`/`gueltig_bis`** | Ein Zeitmodell, ein Satz, ein Lohnart-Mapping gilt ab einem Datum. |
| **Provenienz an jeder Änderung** | `erstellt_von`, `geaendert_von`, `geaendert_am`, `grund`. |
| **Additive Migrationen** | Kein Spaltenumbau im Bestand. Neue Spalten sind nullable oder haben einen Default. |
| **Fremdschlüssel auf Kern-Tabellen: `ON DELETE RESTRICT`** | Ein Modul darf keine Kern-Daten löschen. |
| **`external_id` + `external_system` an jedem synchronisierbaren Stammdatum** | Voraussetzung für den ERP-Sync. |
| **Geld und Zeit als `numeric` bzw. Integer-Sekunden** | Keine Gleitkomma-Arithmetik bei Lohn und Arbeitszeit. |

---

## 1. Entitätenübersicht

```
                        ┌──────────────┐
                        │   Tenant     │
                        │  (Mandant)   │
                        └──────┬───────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
┌───────▼────────┐   ┌─────────▼────────┐   ┌────────▼────────┐
│ Lizenz         │   │ Standort         │   │ TenantSettings  │
│ (NEU)          │   │ (NEU)            │   │ (IST)           │
└────────────────┘   └─────────┬────────┘   └─────────────────┘
                               │
                    ┌──────────▼──────────┐
                    │ Feiertag            │
                    │ (IST, erweitert)    │
                    └─────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  STAMMDATEN                                                    │
│                                                                 │
│  Person (NEU)                                                  │
│    ├── Mitarbeiter (IST, erweitert)  ← Konto                   │
│    │     ├── Abteilung (NEU)                                   │
│    │     ├── Kolonne (IST)                                    │
│    │     └── Qualifikation (IST)                              │
│    ├── Mitarbeiter (zweites Konto, verknüpft)                  │
│    └── …                                                       │
│                                                                 │
│  Auftrag (IST, erweitert)                                      │
│    ├── Projektphase (NEU)                                      │
│    ├── Leistung (IST)                                          │
│    └── Artikel (NEU)                                           │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  ZEITWIRTSCHAFT (Säule A — Kern-V1)                            │
│                                                                 │
│  Zeiteintrag (IST) ──► Arbeitstag (IST) ──► Arbeitszeitkonto   │
│       │                                              (IST)     │
│       ├── Zeitbuchung (IST)                                   │
│       ├── KorrekturAntrag (IST)                               │
│       ├── GPSConsent (IST, API fehlt)                         │
│       └── AuditLog (IST)                                      │
│                                                                 │
│  Zeitmodell (IST) ──► MitarbeiterZeitmodell (IST)              │
│  SchichtDefinition (IST) ──► SchichtZyklus ──► SchichtGruppe   │
│       └──► SchichtZuordnung (IST)                             │
│  Jahresarbeitszeitkonto (NEU)                                  │
│  Urlaubskonto (IST) · Abwesenheit (IST) · Antrag (IST)         │
│  Monatsabschluss (IST)                                         │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  PLANUNG (Säule B — Erweiterungshaken)                         │
│                                                                 │
│  Einsatz (IST) ──► EinsatzSerie (IST)                          │
│  Maschineneinsatz (IST: planung_maschinenzeiten)               │
│  Regiebericht (IST, erweitert um Artikel)                      │
│  Aussendienst (IST, erweitert um GPS-Protokoll)                │
│  Kundenabnahme (IST, in Regiebericht)                          │
│  FahrzeitProtokoll (NEU)                                       │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  LOHN UND EXPORT                                               │
│                                                                 │
│  ExportBatch (IST) ──► ExportBatchItem (IST)                   │
│  LohnartMapping (IST)                                          │
│  LohnPullToken (NEU) · Webhook (NEU) · WebhookDelivery (NEU)   │
│  ApiKey (NEU) · IdempotencyKey (NEU)                           │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  DSGVO UND BETRIEB                                             │
│                                                                 │
│  ArchivEintrag (NEU, Code vorhanden)                            │
│  LoeschAnfrage (IST) · DataBreach (IST)                        │
│  VierAugen (IST) · KontoSperre (NEU)                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Neue Entitäten (Kern)

### 2.1 `Person` — Klammer um mehrere Konten

**Warum:** Die Lizenz- und Kontentrennung (Baustein C) verlangt, dass eine
Person mehrere Konten haben kann, die als zusammengehörig erkennbar sind.
Heute ist `Mitarbeiter` gleichzeitig Person und Konto — das reicht nicht.

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `anrede`, `vorname`, `nachname` | text | Stammdaten der Person |
| `geburtsdatum` | date | nullable — für JArbSchG relevant |
| `notfallkontakt` | JSONB | nur vom Kontoinhaber änderbar |
| `erstellt_am`, `geaendert_am` | timestamptz | |
| `geloescht_am` | timestamptz | nullable — DSGVO-Löschung |

**Beziehung:** `Mitarbeiter.person_id → Person.id` (nullable für
Bestandsdaten, per Backfill auflösbar).

### 2.2 `Mitarbeiter` — Erweiterungen

**IST:** `app/models/mitarbeiter.py:21`

| Neues Feld | Typ | Zweck | Adressiert |
|---|---|---|---|
| `person_id` | UUID, FK → Person | Konto-zu-Person-Verknüpfung | Baustein C |
| `abteilung_id` | UUID, FK → Abteilung, nullable | Abteilung statt Freitext | P1-3 |
| `standort_id` | UUID, FK → Standort, nullable | Bundesland-Zuordnung | P1-9 |
| `konto_typ` | enum (`verwaltung`, `stempel`) | Lizenztyp des Kontos | Baustein C |
| `lizenz_id` | UUID, FK → Lizenz, nullable | Lizenzzuordnung | P1-8 |
| `external_id` | text, nullable | ERP-Sync | P1-7 |
| `external_system` | text, nullable | ERP-Sync | P1-7 |
| `gesperrt_am` | timestamptz, nullable | Konto-Sperre | Baustein B.6 |
| `gesperrt_von` | UUID, nullable | Konto-Sperre | Baustein B.6 |
| `sperr_grund` | text, nullable | Konto-Sperre | Baustein B.6 |

**Unique-Index:** `(tenant_id, external_system, external_id)` — partial,
nur wo `external_id IS NOT NULL`.

**Zu `abteilung`:** Das bestehende Freitextfeld
(`app/models/mitarbeiter.py:102`) bleibt für Bestandsdaten erhalten und wird
per Migration in `abteilung_id` überführt, wo der Text eindeutig einer
Abteilung zuordenbar ist. Wo nicht, bleibt er als Freitext sichtbar, bis der
Admin ihn zuordnet — **kein stiller Datenverlust**.

### 2.3 `Abteilung` — von Freitext zur Entität

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `name` | text | unique je Tenant |
| `kuerzel` | text, nullable | für Auswertungen |
| `leiter_id` | UUID, FK → Mitarbeiter, nullable | **Freigabekette hängt hier** |
| `kostenstelle` | text, nullable | Lohn/Controlling |
| `uebergeordnet_id` | UUID, FK → Abteilung, nullable | Hierarchie |
| `gueltig_von`, `gueltig_bis` | date, nullable | zeitliche Gültigkeit |
| `external_id`, `external_system` | text, nullable | ERP-Sync |

**Zur Beziehung Abteilung ↔ Kolonne:** Vorschlag ist „Kolonne = Einsatzteam
innerhalb einer Abteilung". Dann gilt: `Kolonne.abteilung_id → Abteilung.id`
(nullable), `Mitarbeiter.abteilung_id` ist die Stammabteilung,
`Mitarbeiter.kolonne_id` die aktuelle Hauptkolonne. Ein Mitarbeiter kann in
mehreren Kolonnen sein (`KolonneMitglied`).

**Das ist eine offene Entscheidung** — siehe `ENTERPRISE_BLUEPRINT.md` §10.1,
Frage 3. Die Tabellenstruktur trägt beide Varianten; die Kaskadenregeln
hängen an der Entscheidung.

### 2.4 `Standort` — Bundesland als Daten

**Warum:** Heute ist das Bundesland nicht am Modell, sondern in einem
JSONB-Konfigurationsfeld am Zeitmodell
(`app/services/zeitmodell_service.py:122`) und im Frontend ein lokaler State
mit Default `'DE'` (`docs/GAP_AUDIT.md` P1-9). Ein Mandant mit Standorten in
mehreren Bundesländern kann das nicht abbilden.

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `name` | text | z. B. „Baustelle Köln" |
| `bundesland` | text | 16 DE-Bundesländer + AT/CH |
| `land` | text | ISO-3166 — für Auslandsbaustellen |
| `zeitzone` | text | IANA — z. B. `Europe/Berlin` |
| `adresse` | JSONB, nullable | |
| `gps_lat`, `gps_lng` | numeric, nullable | für GPS-Projektvorschlag |
| `radius_m` | integer, nullable | für GPS-Projektvorschlag |
| `arbeitszeitrecht` | text, nullable | **siehe Einschränkung unten** |

**Zur Spalte `arbeitszeitrecht`:** Sie ist als **Dokumentationsfeld** gedacht,
nicht als Steuerung. Abweichendes Arbeitszeitrecht im Ausland ist eine
Rechtsfrage, keine Konfigurationsfrage — siehe `ENTERPRISE_BLUEPRINT.md`
§10.1, Frage 7. Das Feld wird nur für Zeitzone und Zuschlag ausgewertet.

**Zugehörig:** `Feiertag` bekommt `standort_id` (nullable für
mandantenweite Feiertage). Der Feiertagskalender wird pro Standort aufgelöst.

### 2.5 `Lizenz` — Durchsetzung des Modells

**Warum:** `tenant.max_users` und `tenant.subscription_tier` existieren, werden
aber von nichts geprüft (`docs/GAP_AUDIT.md` P1-8).

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `typ` | enum (`verwaltung`, `stempel`, `api`, `modul`) | Lizenztyp |
| `modul` | text, nullable | bei `typ = modul` |
| `anzahl` | integer | Kontingent |
| `gueltig_von`, `gueltig_bis` | timestamptz | Laufzeit |
| `status` | enum (`aktiv`, `gesperrt`, `abgelaufen`) | |
| `belegt` | integer | **berechnet**, nicht gespeichert |

**Die Regel:** `belegt` wird **berechnet**, nicht gespeichert. Ein gespeicherter
Zähler driftet. Die Prüfung ist `SELECT COUNT(*) FROM mitarbeiter WHERE
tenant_id = ? AND konto_typ = ? AND aktiv = true` — mit Index, also schnell
genug.

**Wo geprüft wird:** Beim Anlegen eines Kontos, beim Login, beim Stempeln,
beim Verwaltungszugriff, beim API-Zugriff. **Nicht** beim Lesen vorhandener
Daten — ein Kunde mit abgelaufener Lizenz muss seine Daten noch exportieren
können (P6, DSGVO).

---

## 3. Neue Entitäten (Zeitwirtschaft)

### 3.1 `Jahresarbeitszeitkonto`

**Warum:** Heute gibt es nur ein Monats-`Arbeitszeitkonto`
(`app/models/arbeitszeitkonto.py:20`) und ein `Urlaubskonto`
(`app/models/urlaubskonto.py:30`). Das Jahreskonto ist nur indirekt über den
Zeitmodell-Typ `jahr` vorhanden (`docs/GAP_AUDIT.md` P1-10).

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `mitarbeiter_id` | UUID, FK | |
| `jahr` | integer | |
| `soll_stunden` | numeric(10,2) | aus Zeitmodell + Feiertagen |
| `ist_stunden` | numeric(10,2) | aus Monatskonten |
| `differenz_stunden` | numeric(10,2) | ist − soll |
| `uebertrag_vorjahr` | numeric(10,2) | |
| `ausgezahlt_stunden` | numeric(10,2) | |
| `verfallen_stunden` | numeric(10,2) | |
| `saldo_stunden` | numeric(10,2) | **die Zahl, die der Mitarbeiter sehen will** |
| `abgeschlossen_am` | timestamptz, nullable | |
| `abgeschlossen_von` | UUID, nullable | |

**Unique:** `(tenant_id, mitarbeiter_id, jahr)`.

**Wichtig:** Das Jahreskonto ist ein **Aggregat**, keine eigene Buchung. Es
wird aus den Monatskonten berechnet und ist damit immer konsistent. Ein
eigenständiger Schreibzugriff auf `saldo_stunden` ist nicht vorgesehen — das
wäre eine zweite Wahrheit.

**Zur Auszahlung:** `ausgezahlt_stunden` ist ein buchender Wert mit
Protokoll, kein berechneter. Er braucht eine eigene Herkunft (Lohn-Export-Lauf
oder manuelle Buchung mit Grund).

### 3.2 `SchichtZyklus` — 2-/3-/4-Schicht

**IST:** `SchichtDefinition`, `SchichtZyklus`, `SchichtGruppe`,
`SchichtZuordnung` (`app/models/schichtplan.py:38,126,189,253`).

> **Stage-2-Korrektur (2026-12-09):** Die frühere Fassung dieses Abschnitts
> führte die Frage, ob die vorhandenen Modelle 2-/3-/4-Schichtmodelle
> abbilden, als offen. **Sie ist entschieden — der Code deckt es ab.**
> Vollständige Verifikation mit Zeilenbelegen: `docs/BLUEPRINT_EGM_VETO.md`
> §1.1.

| Anforderung | Stand | Beleg |
|---|---|---|
| 2-/3-/4-Schicht | ✅ | `schichtplan.py:126` — Docstring „Schichtzyklus (2/3/4-Schicht, Vollkonti) als Run-Length-Muster" |
| Feste Schichtfolge | ✅ | `muster="2F-2S-2N-4FREI"` + `gruppen_offset` je Kolonne (`schichtplan.py:210-219`) |
| Rollierende Wochen | ✅ | über `zyklus_startdatum` + frei wählbare `zyklus_laenge` (`schichtplan.py:149-159`) |
| Dauernachtschicht | ✅ | `muster="5N-2FREI"`, `ist_wechselschicht=false` (`schichtplan.py:91`) |
| Rotation | ✅ | `schichtzyklus_engine.py:53-60` — `(delta + offset) % laenge` |
| Tages-Override | ✅ | `SchichtZuordnung` mit `typ` manuell/tausch/ausnahme (`schichtplan.py:253-300`) |
| **Wochen-Token** | ❌ | Der Regex (`schichtplan.py:179-182`) kennt nur Tage. Ein Wochenwechsel ist über einen 14-Tage-Zyklus abbildbar — funktioniert, ist aber nicht selbsterklärend. **Wird nicht ergänzt** (YAGNI) |
| **Mitarbeiter-Direktzuordnung** | ❌ | Nur über `SchichtGruppe.kolonne_id` → `KolonneMitglied` (`schicht_zuschlaege.py:63-72`). **Wird nicht ergänzt** — Kolonnen sind der Handwerksfall |
| **Kopplung an das Zeitmodell** | ❌ | nicht belegt — zu spezifizieren |
| **Kopplung an das Jahresarbeitszeitkonto** | ❌ | nicht belegt — zu spezifizieren |

**Bug, der in S0 gehört:** `schichtzyklus_engine.py:55-58` wirft
`SchichtZyklusFehler(ValueError)` für `datum < zyklus_startdatum`. Diese
Klasse ist **keine** `SchichtplanFehler` (`schichtplan_service.py:42`),
`plan()` hat kein try/except (`schichtplan_service.py:103-106`), und
`routers/schichtplan.py:256-259` fängt nur `SchichtplanFehler` → **500 statt
422** für jede Abfrage vor dem Zyklusstart.

**Die Verzahnung, die fehlt:** Ein Mitarbeiter mit einem 3-Schicht-Modell hat
ein **Zeitmodell**, das die Sollstunden liefert, einen **Schichtplan**, der
die tatsächlichen Schichten liefert, und ein **Jahresarbeitszeitkonto**, das
die Differenz führt. Heute sind das drei getrennte Modelle ohne dokumentierte
Kopplung. Die Kopplung ist die eigentliche Arbeit — nicht neue Tabellen.

### 3.2a `ZuschlagSatz` und `ZuschlagBerechnung` — §3b EStG

**Warum:** Eine §3b-Engine **existiert** (`app/services/sfn_3b.py`), ist aber
(1) plan- statt ist-basiert, (2) ohne Geldbeträge, (3) ohne Persistenz und
(4) über die API mit Default-Konfiguration statt Mandantenkonfiguration
aufgerufen (`routers/schichtplan.py:409`). Der DATEV-Export emittiert keine
§3b-Lohnarten (`docs/GAP_AUDIT.md` P0-7). Siehe `docs/BLUEPRINT_EGM_VETO.md`
§1.2.

**`ZuschlagSatz`** — die Mandantenkonfiguration, die heute fehlt:

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `zuschlag_art` | enum | `nacht`, `sonntag`, `feiertag`, `samstag`, `vorfeiertag`, `wechselschicht` |
| `lohnart` | text | Ziel-Lohnart des Lohnsystems (→ `LohnartMapping`) |
| `prozentsatz` | numeric(5,2) | 25 / 50 / 125 — mandantenkonfigurierbar |
| `steuerfrei` | boolean | §3b Abs. 1 / Abs. 4 |
| `gueltig_von` / `gueltig_bis` | date | Tarifliche Änderungen |
| `aktiv` | boolean | Samstag/Vorfeiertag sind Mandantenentscheidungen (§3b Abs. 4) |

**`ZuschlagBerechnung`** — die Persistenz, die heute fehlt:

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `zeiteintrag_id` | UUID, FK | **Ist-Basis** — nicht `schicht_zuordnung_id` |
| `periode` | text | `2026-11` |
| `zuschlag_art` | enum | |
| `anteil_sekunden` | integer | minutenexakt |
| `grundlohn_stunde` | numeric(10,2) | Quelle: `saetze.py` oder Tarif |
| `grundlohn_gedeckelt` | numeric(10,2) | **max. 50 €/h** (§3b Abs. 2 S. 3 EStG) |
| `betrag_eur` | numeric(10,2) | `anteil × grundlohn_gedeckelt × prozentsatz` |
| `version` | integer | für die Festschreibung |
| `berechnet_am` | timestamptz | |

**Zwei Nachtfenster, getrennt geführt:**

| Feld | Fenster | Rechtsgrundlage | Quelle |
|---|---|---|---|
| `nachtstunden_arbzg` | **23:00–06:00** | § 2 Abs. 3 ArbZG | `zeit_auswertung.py:19-21` |
| `zuschlagsbasis_3b` | **20:00–04:00** | § 3b Abs. 1 EStG | `sfn_3b.py:33-34` |

Diese Trennung ist nicht optional. Wer die §3b-Lohnarten später aus
`analytics_auswertung` statt aus `sfn_3b` speist, baut das falsche Fenster in
die Zuschlagslogik ein.

**Zu den Wechselschicht-Kriterien:** `schichtplan.py:87-93` setzt
`ist_wechselschicht` als reine Mandanten-Behauptung. Die BMF-Kriterien
(24.2.1998) sind als prüfbare Bedingung zu modellieren — ein zu Unrecht
gesetztes Flag erzeugt steuerfreie Zuschläge ohne Rechtsgrund.

### 3.2b `LohnartMapping` — Zielsystem-Abbildung

**Warum:** Lexware, Addison, Agenda, Sage und SAP haben **unterschiedliche**
Lohnartennummernkreise. Ohne mandantenkonfigurierbares Mapping braucht jeder
Kunde einen Sonder-Connector — der Differenzierer „provider-unabhängige
Lohn-Pull-API" ist dann nicht erreicht (`docs/BLUEPRINT_EGM_VETO.md` §2.1).

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `zielsystem` | text | `datev`, `lexware`, `addison`, `agenda`, `sage`, `sap`, `generic` |
| `zeitart` | enum | `normal`, `ueberstunden`, `nacht_arbzg`, `sonntag`, `feiertag`, `urlaub`, `krank`, `zuschlag_3b_*` |
| `lohnart_nummer` | text | die Nummer **im Zielsystem** |
| `lohnart_bezeichnung` | text | |
| `einheit` | enum | `STD`, `EUR`, `TAG` |
| `gueltig_von` / `gueltig_bis` | date | |

**Unique:** `(tenant_id, zielsystem, zeitart, gueltig_von)`.

**Regel:** Eine `zeitart` ohne Mapping wird **nicht** exportiert, sondern als
Fehler gemeldet — stillschweigendes Weglassen erzeugt eine Lohnlücke.

### 3.2c `PayrollDelta` — Storno-Delta nach Monatsfreigabe

**Warum:** `ENTERPRISE_BLUEPRINT.md` E.3 sperrt festgeschriebene Monate, aber
die Vier-Augen-Wiedereröffnung hat keinen Konsumenten
(`docs/GAP_AUDIT.md` P1-6). Ohne Delta-Semantik versagt die Lohn-Pull-API
beim ersten Korrekturfall nach dem Lohnlauf.

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `bezug_periode` | text | `2026-11` — der Monat, der bereits abgerechnet ist |
| `ziel_periode` | text | `2026-12` — der Monat, in dem das Delta landet |
| `bezug_zeiteintrag_id` | UUID, FK | |
| `delta_stunden` | numeric(10,2) | **vorzeichenbehaftet** |
| `zeitart` | enum | → `LohnartMapping` |
| `lohnart_nummer` | text | aufgelöst zum Zeitpunkt der Erzeugung |
| `grund` | text | Pflicht, ≥ 5 Zeichen |
| `korrektur_von` | UUID | |
| `korrektur_am` | timestamptz | |
| `quittiert_am` | timestamptz, nullable | Idempotency-Key des Lohnsystems |

**Regeln, die nicht verhandelbar sind:**

1. Eine Korrektur an einer festgeschriebenen Periode **ändert die Periode
   nicht** — sie erzeugt ein Delta für den Folgemonat.
2. Jede Periode bekommt eine `version` und einen `freigegeben_am`-Zeitstempel.
3. Das Delta trägt `ist_delta: true` und `bezug_periode` — das Lohnsystem muss
   erkennen können, dass es eine Nachbuchung ist.
4. Die Pull-API liefert pro Periode **und** pro Delta-Periode.
5. Ein Webhook `payroll.period.delta_created` kündigt Deltas an.
6. Das Lohnsystem quittiert mit Idempotency-Key **pro Delta**, nicht pro
   Periode.

### 3.3 `FahrzeitProtokoll`

**Warum:** Heute ist die Fahrtzeit ein manuelles Minutenfeld
(`app/models/aussendienst.py`), keine GPS-Spur
(`docs/GAP_AUDIT.md` §5).

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `mitarbeiter_id` | UUID, FK | |
| `auftrag_id` | UUID, FK, nullable | |
| `zeitbuchung_id` | UUID, FK, nullable | |
| `start_am`, `ende_am` | timestamptz | |
| `start_standort_id`, `ende_standort_id` | UUID, nullable | |
| `gps_track` | JSONB, nullable | **nur mit Einwilligung** |
| `distanz_km` | numeric(8,2) | |
| `fahrtzeit_min` | integer | |
| `bezahlt_min` | integer | |
| `vma_typ` | text, nullable | |
| `vma_betrag` | numeric(10,2), nullable | |
| `gps_consent_id` | UUID, FK, nullable | **Pflicht bei GPS-Track** |

**Die Regeln:**
- `gps_track` ist **nullable** und wird nur gefüllt, wenn eine wirksame
  Einwilligung vorliegt. Ohne Einwilligung gibt es nur Start, Ende und
  Distanz aus manueller Eingabe.
- Ein Widerruf der Einwilligung löscht den Track, lässt aber die
  Fahrtzeit-Buchung bestehen — die ist lohnrelevant.
- Die Distanz wird nicht aus dem GPS-Track berechnet, wenn der Track fehlt.
  Sie ist dann eine manuelle Angabe und wird als solche gekennzeichnet.

---

## 4. Neue Entitäten (Planung — Säule B)

### 4.1 `Projektphase`

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `auftrag_id` | UUID, FK | |
| `name` | text | |
| `reihenfolge` | integer | |
| `geplant_von`, `geplant_bis` | date, nullable | |
| `budget_stunden` | numeric(10,2), nullable | |
| `status` | enum (`geplant`, `aktiv`, `abgeschlossen`, `storniert`) | |
| `abnahme_erforderlich` | boolean | |
| `external_id`, `external_system` | text, nullable | |

**Zur Beziehung zu `Leistung`:** `Leistung` ist ein Katalog
(`app/models/leistung`?), `Projektphase` ist eine Struktur. Eine Leistung kann
in mehreren Phasen vorkommen. Die Zuordnung ist eine Zwischentabelle mit
Menge und Preis — das ist der Punkt, an dem **Artikel** ins Spiel kommen.

### 4.2 `Artikel`

**Warum:** Heute gibt es nur ein Freitextfeld `material_notiz`
(`app/models/regiebericht.py:76`, `app/models/aussendienst.py:111`). Der
Wettbewerb hat durchgehend Material-Positionen
(`docs/COMPETITOR_BENCHMARK.md` §1, Punkt 5).

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `artikelnummer` | text | unique je Tenant |
| `bezeichnung` | text | |
| `einheit` | text | Stück, m, m², kg, Liter |
| `einzelpreis` | numeric(10,4) | |
| `mwst_satz` | numeric(5,2) | |
| `kategorie` | text, nullable | |
| `lagerbestand` | numeric(12,2), nullable | **nur wenn Lager geführt wird** |
| `external_id`, `external_system` | text, nullable | DATANORM/IDS-Connect/ERP |
| `gueltig_von`, `gueltig_bis` | date, nullable | |

**Zum Lagerbestand:** Das Feld ist **nullable und optional**. Ein
Handwerksbetrieb, der kein Lager führt, soll nicht gezwungen werden, eines
zu pflegen. Der Wettbewerb zeigt beide Modelle — Hero hat Lagerverwaltung,
123erfasst nicht.

### 4.3 `RegieberichtPosition` — Artikel im Regiebericht

**IST:** `Regiebericht.positionen` ist ein JSONB-Snapshot
(`app/models/regiebericht.py:70-75`).

**Die Entscheidung:** Bleibt es bei JSONB oder wird es eine Tabelle?

| | JSONB beibehalten | Tabelle |
|---|---|---|
| GoBD | ✅ Snapshot ist richtig — der Beleg ist unveränderlich | ❌ Änderungen nach Erstellung möglich |
| Reporting | ❌ keine Aggregation über Positionen | ✅ Auswertung möglich |
| Artikel-Bezug | ◐ nur als Snapshot-Text | ✅ referenziell |
| Migration | ✅ nichts zu tun | ❌ Bestandsdaten umbauen |

**Empfehlung: beides.** Die **Beleg-Positionen** bleiben JSONB — das ist der
unveränderliche Nachweis. Eine **Artikel-Buchung** wird zusätzlich als Tabelle
geführt, sobald ein Artikel beteiligt ist. Der Regiebericht trägt dann eine
Referenz auf die Artikel-Buchungen **und** den Snapshot.

**Begründung:** Der Snapshot ist GoBD-korrekt und bleibt. Die Tabelle liefert
die Auswertbarkeit. Beides zu haben ist keine Redundanz, sondern die
Unterscheidung zwischen Beleg und Buchung.

---

## 5. Neue Entitäten (API und Integration)

### 5.1 `ApiKey`

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `name` | text | |
| `key_hash` | text | **nur der Hash wird gespeichert** |
| `key_prefix` | text | zur Identifikation in der UI |
| `scopes` | JSONB | `orders:write`, `employees:sync`, `payroll:read_approved`, … |
| `erstellt_von` | UUID | |
| `erstellt_am` | timestamptz | |
| `laeuft_ab_am` | timestamptz, nullable | |
| `widerrufen_am` | timestamptz, nullable | |
| `letzte_verwendung_am` | timestamptz, nullable | |

**Die Regeln:**
- Der Klartext-Key wird **genau einmal** zurückgegeben und nie gespeichert.
- Ein widerrufener Key wird nicht gelöscht — die Historie bleibt.
- Ein Key ist immer an einen Mandanten gebunden. Es gibt keine
  mandantenübergreifenden Keys.

### 5.2 `IdempotencyKey`

| Feld | Typ | Anmerkung |
|---|---|---|
| `key` | text | PK (zusammen mit tenant_id) |
| `tenant_id` | UUID | RLS |
| `endpoint` | text | |
| `request_hash` | text | erkennt, ob derselbe Key mit anderem Body kommt |
| `response_status` | integer | |
| `response_body` | JSONB | |
| `erstellt_am` | timestamptz | |
| `laeuft_ab_am` | timestamptz | 24 h |

**Semantik:**
- Gleicher Key + gleicher Body → gespeicherte Antwort wird wiederholt.
- Gleicher Key + anderer Body → `422` mit Code `idempotency_key_conflict`.
- Abgelaufener Key → wird behandelt wie ein neuer Key.
- **Kein** Key angegeben → die Anfrage ist nicht idempotent. Der Aufrufer
  entscheidet das.

### 5.3 `Webhook` und `WebhookDelivery`

**Webhook:**

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `url` | text | |
| `events` | JSONB | z. B. `["payroll.period.approved"]` |
| `signing_secret_hash` | text | aktives Secret |
| `signing_secret_previous_hash` | text, nullable | 7-Tage-Grace-Window |
| `secret_rotiert_am` | timestamptz, nullable | |
| `aktiv` | boolean | |
| `erstellt_von` | UUID | |

**WebhookDelivery:**

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `webhook_id` | UUID, FK | |
| `event_typ` | text | |
| `payload` | JSONB | |
| `versuch` | integer | |
| `status` | enum (`pending`, `delivered`, `failed`, `exhausted`) | |
| `http_status` | integer, nullable | |
| `fehler` | text, nullable | |
| `naechster_versuch_am` | timestamptz, nullable | |
| `zugestellt_am` | timestamptz, nullable | |

**Aufbewahrung:** 30 Tage, danach werden Zustellungen gelöscht. Der
Event-Typ und der Zeitpunkt bleiben für die Historie erhalten.

**Regeln:**
- Mindestens 3 Versuche mit exponentiellem Backoff.
- `exhausted` nach dem letzten Fehlversuch — kein endloses Wiederholen.
- Redelivery ist bis 30 Tage rückwirkend möglich.
- Das Secret wird **genau einmal** zurückgegeben, bei Erstellung und bei
  Rotation.

**Referenz:** Das Muster stammt aus der Personio-API-Dokumentation
(`docs/COMPETITOR_BENCHMARK.md` §2.6) — Secret-Rotation mit 7-Tage-Gra-
ce-Window, Redelivery, Ping-Event, Delivery-Activity.

---

## 6. Neue Entitäten (DSGVO und Betrieb)

### 6.1 `KontoSperre`

**Warum:** Die Admin-Zugriffssperre (Baustein B.6) braucht einen eigenen
Datensatz mit Historie — ein Flag am Mitarbeiter reicht nicht.

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `mitarbeiter_id` | UUID, FK | gesperrtes Konto |
| `grund` | enum (`verdacht`, `kompromittiert`, `verlust`, `missbrauch`, `administrativ`) | |
| `beschreibung` | text | |
| `gesperrt_von` | UUID | |
| `gesperrt_am` | timestamptz | |
| `tokens_invalidiert` | boolean | |
| `passkeys_widerrufen` | boolean | |
| `api_keys_widerrufen` | boolean | |
| `entsperrt_von` | UUID, nullable | |
| `entsperrt_am` | timestamptz, nullable | |
| `entsperrung_vier_augen_id` | UUID, nullable | |

**Die Regeln:**
- Eine Sperre wird **nicht gelöscht**, nur entsperrt. Die Historie bleibt.
- Eine Entsperrung braucht Vier-Augen (`entsperrt_von ≠ gesperrt_von`).
- Die Prüfung, ob ein Konto gesperrt ist, muss in **jedem**
  Authentifizierungspfad stattfinden: Login, Token-Refresh, Kiosk,
  API-Key, Passkey. Ein vergessener Pfad ist eine Lücke.

### 6.2 `ArchivEintrag`

**IST:** `app/routers/archive.py` (673 Zeilen) existiert, ist aber nicht
gemountet (`docs/GAP_AUDIT.md` P2-2).

| Feld | Typ | Anmerkung |
|---|---|---|
| `id` | UUID | PK |
| `tenant_id` | UUID | RLS |
| `entitaet_typ` | text | `zeiteintrag`, `korrektur_antrag`, … |
| `entitaet_id` | UUID | |
| `aktion` | enum (`bereinigt`, `archiviert`, `verschoben`, `geloescht`) | |
| `original_daten` | JSONB, nullable | **nur bei Archivierung** |
| `aufbewahrung_bis` | date, nullable | GoBD-Frist |
| `durchgefuehrt_von` | UUID | |
| `durchgefuehrt_am` | timestamptz | |
| `grund` | text | Pflicht |
| `vier_augen_id` | UUID, nullable | bei Massenaktionen Pflicht |

**Die Regeln:**
- `original_daten` wird nur bei `archiviert` gefüllt. Bei `geloescht` bleibt
  es leer — sonst wäre die Löschung keine.
- `audit_log.user_id` wird bei Anonymisierung auf `NULL` gesetzt, nicht
  gelöscht. Die Hash-Chain bleibt verifizierbar
  (`app/models/audit_log.py:45-50`).
- Eine Massenaktion braucht Vier-Augen.

---

## 7. Erweiterungen an bestehenden Entitäten

### 7.1 `Auftrag`

**IST:** `app/models/auftrag.py:21` — hat bereits `extern_quelle` + `extern_id`
mit Unique-Index (`:101-113`).

| Neues Feld | Typ | Zweck |
|---|---|---|
| `standort_id` | UUID, nullable | Auslandsbaustelle, Bundesland |
| `abteilung_id` | UUID, nullable | Zuständigkeit |
| `external_system` | text, nullable | **Umbenennung** von `extern_quelle` für Konsistenz |

**Zur Umbenennung:** `extern_quelle` → `external_system` ist eine
Namensangleichung, kein Semantikwechsel. Sie muss als **additive Migration**
laufen (neue Spalte, Backfill, alte Spalte deprecated) — kein
`ALTER … RENAME`, das den Bestand brechen würde.

### 7.2 `Zeiteintrag` — unverändert

**IST:** `app/models/zeiteintrag.py:20`

**Keine Änderung.** Der Stempel ist der heiligste Datensatz im System. Jede
Änderung an dieser Tabelle ist ein Risiko für die GoBD-Nachvollziehbarkeit.
Die vorhandenen Felder (`herkunft`, `korrektur_von_id`,
`geklont_von_zeiteintrag_id`, `erstellt_von_user_id`, `herkunft_grund`,
Storno-Flags) tragen alles, was der Roh↔Bearbeitet-Schalter braucht.

**Der Schalter ist eine UI-Funktion, kein Schema-Problem.**

### 7.3 `Feiertag`

**IST:** `app/models/arbeitszeitkalender.py:154`

| Neues Feld | Typ | Zweck |
|---|---|---|
| `standort_id` | UUID, nullable | nullable = mandantenweit |
| `bundesland` | text, nullable | für Auflösung ohne Standort-Bezug |

**Die Auflösungsregel:** Für einen Mitarbeiter gilt der Feiertag seines
Standorts. Hat der Mitarbeiter keinen Standort, gilt der mandantenweite
Feiertag. Gibt es keinen mandantenweiten, gilt das Bundesland des Mandanten.

### 7.4 `GPSConsent`

**IST:** `app/models/gps_consent.py:23-100` — das Modell kann den Widerruf
abbilden (`widerrufen_am`, `is_active`), aber es gibt keinen Endpunkt dafür
(`docs/GAP_AUDIT.md` P1-4).

**Keine Schema-Änderung.** Es fehlt die API, nicht das Modell.

---

## 8. Mandantentrennung

### 8.1 Row-Level-Security

**Heute:** RLS-Policies sind im Schema **teilweise** angelegt — gemessen am
2026-12-21 (#282): 17 von 94 Mandantentabellen tragen eine Policy, 40 an der
Zahl, alle permissiv, keine Tabelle mit `FORCE ROW LEVEL SECURITY`
(`backend/migrations/base_sql/20250116_002_rls_policies.sql`,
`backend/migrations/2025_11_23_jugendschutz_tables.sql`). Die
Anwendungs- und Testrollen laufen mit `BYPASSRLS`
(`scripts/harden_db_role.sh`, `backend/scripts/testdb/roles.py`).
Die Mandantentrennung liegt daher **aktuell ausschließlich in der
Applikationsebene** (`tenant_id`-Filter in Services/Repositories; vgl. #282).

Die installierten Policies lesen den Mandanten **nicht** aus
`app.current_tenant_id`: `auth.tenant_id()` nimmt ihn nur aus
`request.jwt.claims`; `auth.uid()` nimmt den Benutzer zuerst aus
`app.current_user_id`, sonst aus dem Claim `sub`. Direkt (ohne Helfer) lesen
nur `audit_log` und `deletion_requests` `app.current_tenant_id` und
`app.current_user_id`. `demo_sandbox_service.py` setzt allein
`app.current_tenant_id` — das ist unter `BYPASSRLS` wirkungslos und würde auch
einer Rolle ohne `BYPASSRLS` nichts isolieren. Das Ziel-Prädikat unten ist in
keiner installierten Policy zu finden (Messung und offene Entscheidungen:
`docs/adr/ADR-001-isolation-architecture.md`, Nachtrag 2026-12-21).

**Ziel (vgl. ADR-001 PoC `backend/app/core/rls_poc.py`):**

```sql
-- Je Mandantentabelle
ALTER TABLE zeiteintrag ENABLE ROW LEVEL SECURITY;
ALTER TABLE zeiteintrag FORCE ROW LEVEL SECURITY;

CREATE POLICY rls_tenant_zeiteintrag ON zeiteintrag
  FOR ALL
  USING (NULLIF(current_setting('app.current_tenant_id', true), '')::uuid = tenant_id)
  WITH CHECK (NULLIF(current_setting('app.current_tenant_id', true), '')::uuid = tenant_id);
```

```python
# Je Transaktion, in der Session-Dependency (asyncpg-kompatibel mit Bind-Parameter)
# Implementiert in app/core/rls_poc.py:apply_tenant_rls_context()
await session.execute(
    text("SELECT set_config('app.current_tenant_id', :tid, true)"),
    {"tid": str(validated_tid)},
)
```

> **Warum nicht `current_setting('app.tenant_id')::uuid`?** Auf PostgreSQL 16
> wirft `current_setting(...)` ohne `missing_ok = true` den Fehler **42704**
> (`unrecognized configuration parameter`), sobald der Parameter in der Sitzung
> noch nie gesetzt wurde. Nach Ende einer `SET LOCAL`-Transaktion oder `RESET`
> liefert PostgreSQL einen leeren String `""`, den `::uuid` ohne `NULLIF(..., '')`
> mit **22P02** (`invalid input syntax for type uuid: ""`) ablehnt. Beide Fälle
> liefern daher **keine** leere Treffermenge, sondern einen Abfragefehler.
> `rls_poc.py` verwendet deshalb den GUC-Namen `app.current_tenant_id` samt
> `NULLIF(current_setting('app.current_tenant_id', true), '')::uuid`. Die
> installierten Policies tun das nicht: die meisten lesen `request.jwt.claims`,
> `audit_log` und `deletion_requests` wandeln `app.current_tenant_id` ohne
> `NULLIF` — auf einer Verbindung, die schon eine Bindung hatte (`''`), werfen
> sie 22P02.

**Die Regeln:**
1. `FORCE ROW LEVEL SECURITY` — sonst umgeht der Tabellenbesitzer die Policy.
2. `WITH CHECK` — verhindert auch das **Schreiben** in einen fremden Mandanten.
3. `set_config(..., true)` (semantisch äquivalent zu `SET LOCAL`) — gilt nur
   für die laufende Transaktion, funktioniert mit `asyncpg`-Bind-Parametern
   und fällt am Transaktionsende auf `''` zurück.
4. Eine Transaktion **ohne** `app.current_tenant_id` (nie gesetzt oder `''`)
   wertet das `NULLIF(..., '')`-Prädikat zu `NULL` aus und sieht **nichts**
   bzw. lehnt Schreibzugriffe ab (**fail-closed**, ohne 42704/22P02). Ein
   gesetzter, aber ungültiger Nicht-UUID-Wert wirft `22P02` (wird in Python
   vorab durch `apply_tenant_rls_context` abgewiesen).
5. Der Applikationsbenutzer darf **weder** Superuser sein **noch** `BYPASSRLS`
   besitzen, sobald RLS scharfgeschaltet wird (derzeit setzt
   `scripts/harden_db_role.sh` bewusst `BYPASSRLS`, bis alle
   Transaktionen den Kontext setzen).

**Das Risiko:** RLS betrifft jede Query. Die Einführung braucht eine
Generalprobe auf einer Datenbankkopie und einen Test, der jede Tabelle
abdeckt — nicht nur eine Stichprobe.

**Die Testpflicht:** Die Legacy-Suite `tests/security/test_rls_isolation.py`
(12 Skips, 4 `pass`-Körper, nie gelaufen) ist am 2026-12-21 (#282) durch
Integrationstests gegen eine echte PostgreSQL-16-Datenbank ersetzt:
`backend/tests/integration/test_rls_isolation.py` und
`test_tenant_binding.py` laufen unter der Rolle `timestamps_test_rls` (ohne
`BYPASSRLS`) durch das echte `get_db` — Isolation der **installierten** Policies,
jede Isolationsprüfung mit Positivkontrolle, dazu ein Katalog-Test, der die 17
Tabellen, die 40 Policies und das fehlende `FORCE` festnagelt. Der API-Test der
beiden Dateien beweist keine Isolation: die Engine der API behält `BYPASSRLS`,
er zeigt nur, dass die Routen unter der Bindung weiterlaufen. Das Ziel-Prädikat oben
prüfen sie nicht; es ist PoC (`rls_poc.py`, Vertrags- und Unit-Tests). Vor dem
Produktivschalten ohne `BYPASSRLS` muss das Ziel-Prädikat in einer Migration
liegen und die vollständige API-Suite mit aktiver Rollenbeschränkung grün laufen.

### 8.2 Was RLS nicht löst

- **Kein Schutz gegen Logikfehler innerhalb eines Mandanten.** Wenn ein Admin
  eines Mandanten Daten eines anderen Mandanten über eine falsch gebaute
  Aggregation sieht, hilft RLS nicht — die Daten sind im selben Mandanten.
- **Kein Schutz vor dem Plattform-Betreiber.** Wer Zugriff auf die
  Datenbank hat, umgeht RLS. Das ist eine Betriebs- und
  Vertragsfrage, keine Technikfrage.

---

## 9. Indexierung und Partitionierung

**Anforderung:** „Schnell über Jahre hinweg durchforstbar"
(`ENTERPRISE_BLUEPRINT.md` E.4).

| Tabelle | Partitionierung | Indizes |
|---|---|---|
| `zeiteintrag` | nach Jahr (`timestamp`) | `(tenant_id, mitarbeiter_id, timestamp)`, `(tenant_id, timestamp)`, `(tenant_id, herkunft)` |
| `arbeitstag` | nach Jahr (`tag`) | `(tenant_id, mitarbeiter_id, tag)`, `(tenant_id, tag)` |
| `audit_log` | nach Jahr (`erstellt_am`) | `(tenant_id, erstellt_am)`, `(tenant_id, entitaet_typ, entitaet_id)` |
| `zeitbuchung` | nach Jahr | `(tenant_id, auftrag_id)`, `(tenant_id, mitarbeiter_id)` |
| `webhook_delivery` | nach Monat, 30 Tage Aufbewahrung | `(webhook_id, status)`, `(naechster_versuch_am)` |

**Zur Partitionierung:** Sie ist ab einer bestimmten Datenmenge sinnvoll,
nicht von Anfang an. Die Entscheidung hängt vom Mandantenvolumen ab — bei
einem Kunden mit 500 MA und 10 Jahren Historie sind das etwa 500 × 250 Tage ×
2 Stempelungen ≈ 2,5 Mio. Zeilen. Das ist ohne Partitionierung machbar, mit
Index sogar schnell. **Die Partitionierung ist eine Optimierung für später,
keine Voraussetzung.**

**Was sofort nötig ist:** Die Indizes. Sie kosten wenig und bringen viel.

**Zur Volltextsuche:** Notizen, Korrekturgründe und Storno-Gründe müssen
durchsuchbar sein — die typische Prüfungsfrage. Ein `tsvector`-Index mit
deutscher Konfiguration reicht. Eine externe Suchmaschine ist bei dieser
Datenmenge überdimensioniert.

---

## 10. Migrationsreihenfolge

Jede Migration ist **additiv** und einzeln reversibel.

| # | Migration | Adressiert | Risiko |
|---|---|---|---|
| 1 | `require_admin` verengen (Code, keine Migration) | P0-2 | gering |
| 2 | Rollenprüfung DATEV-Export (Code) | P0-1 | gering |
| 3 | `ist_festgeschrieben` in Schreibpfade (Code) | P0-4 | mittel — betrifft Stempel-, Korrektur-, Klon-Pfad |
| 4 | Neue Rollen im Enum (additiv) | Rollenkette | gering |
| 5 | `person` + `mitarbeiter.person_id` | Baustein C | mittel — Backfill |
| 6 | `abteilung` + `mitarbeiter.abteilung_id` + Backfill aus Freitext | P1-3 | mittel — Freitext-Auflösung |
| 7 | `standort` + `feiertag.standort_id` | P1-9 | mittel |
| 8 | `lizenz` + Durchsetzung | P1-8 | gering |
| 9 | RLS auf allen Tabellen + `SET LOCAL` | P0-5 | **hoch** — Generalprobe Pflicht |
| 10 | `external_id`/`external_system` an Mitarbeiter, Artikel, Abteilung, Kolonne, Leistung | P1-7 | gering |
| 11 | `artikel`, `projektphase`, `regiebericht_position` | P1-3, Säule B | mittel |
| 12 | `jahresarbeitszeitkonto` | P1-10 | gering — Aggregat |
| 13 | `fahrzeit_protokoll` | GPS-Protokoll | gering |
| 14 | `api_key`, `idempotency_key`, `webhook`, `webhook_delivery` | Baustein D | gering |
| 15 | `konto_sperre` | Baustein B.6 | gering |
| 16 | `archiv_eintrag` + Archiv-API mounten | P2-2, Baustein B.3 | mittel |
| 17 | Indizes + Volltextsuche | E.4 | gering |
| 18 | Partitionierung (optional, bei Bedarf) | E.4 | mittel |

**Zur Reihenfolge:** Schritte 1–4 sind **Code-Änderungen ohne Migration** und
schließen die kritischsten Lücken. Sie kommen zuerst, weil sie das größte
Risiko bei den geringsten Kosten adressieren.

**Schritt 9 (RLS) steht bewusst vor den neuen Entitäten.** Alles, was danach
kommt, ist dann von Anfang an RLS-geschützt — sonst muss RLS zweimal
eingeführt werden.

**Schritt 6 (Abteilungs-Backfill) braucht eine Entscheidung:** Was passiert
mit Freitext-Werten, die nicht eindeutig einer Abteilung zuordenbar sind? Sie
bleiben als Freitext sichtbar und der Admin ordnet sie zu. **Kein stiller
Datenverlust, keine automatische Zuordnung nach Gutdünken.**

---

## 11. Offene Fragen

> **Stage-2-Nachtrag (2026-12-09):** Alle acht Fragen sind entschieden. Die
> Defaults gelten, solange der Auftraggeber nicht widerspricht. Vollständige
> Begründungen mit Wettbewerbsabgleich: `docs/BLUEPRINT_EGM_VETO.md` §5.

| # | Frage | Default-Empfehlung |
|---|---|---|
| 1 | Kolonne vs. Abteilung | **Kolonne = Teilmenge einer Abteilung.** Kaskade `Abteilung → Kolonne → Mitarbeiter`. Die Abteilung ist die Kostenstellen-Dimension, die Kolonne die Einsatz-Dimension |
| 2 | 2-/3-/4-Schichtmodelle | **Im Code entschieden** — `SchichtZyklus` deckt alle Varianten ab. Kein Wochen-Token, keine Direktzuordnung. Siehe §3.2 |
| 3 | Artikel-Quelle | **Import als Standard, Pflege als Ergänzung.** `external_id` je Artikel; ein Artikel mit `external_id` ist in TimeStamps nicht änderbar |
| 4 | Lizenzmodell | **Benannte Nutzer, personengebunden.** Keine automatische Freigabe bei Deaktivierung. Zählung beim Anlegen und beim Login, nie beim Lesen. Überschreitung ist ein weicher Zustand (402) |
| 5 | `sachbearbeiter_lohn` → `lohn_uebertraeger` | **Migrieren**, mit Bestandsschutz: bestehende Konten behalten ihre Rechte, bis der Admin sie zuweist. Die Migration entzieht niemandem etwas — sie fügt die Rolle hinzu |
| 6 | Lager | **Kein Lager in V1.** `artikel.lagerbestand` bleibt ein Feld ohne Logik. Lager ist ein eigenes Modul hinter der Wand (`SPEC_WALL.md` §1.2) |
| 7 | Partitionierung | **Nicht vor 10 Mio. Zeilen.** Bei 2,5 Mio. Zeilen (dem aktuellen Mengenmodell) ist der Index auf `(tenant_id, mitarbeiter_id, tag)` ausreichend. Die Schwelle wird gemessen, nicht angenommen |
| 8 | Eigene Stammdaten | **Nur `notiz`, `telefon_privat`, `notfallkontakt`.** Alles andere ist Lohn- oder Vertragsdatum und bleibt bei der Verwaltung. Jede Änderung ist protokolliert und im Roh↔Bearbeitet-Schalter sichtbar |

**Zu Frage 7:** Die Partitionierung ist bei 2,5 Mio. Zeilen nicht nötig. Sie
wird erst relevant, wenn mehrere große Mandanten auf einer Instanz liegen
oder die Historie über 10 Jahre hinausgeht. Die Entscheidung braucht ein
realistisches Mengenmodell — keine Annahme.
