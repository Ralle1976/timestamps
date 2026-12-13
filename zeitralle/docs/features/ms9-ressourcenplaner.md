# MS 9 — Kapazitäts- & Ressourcenplaner

> TimeStamps v2, Welle 2. Branch `fleet/job-mxes7fln-90d8f3`.
> Dieses Dokument ist Vertrag, Reflexion und Program Design in einem:
> Das Frontend wird gegen Abschnitt 5 gebaut, das Backend gegen 3 und 4.
> Bei Abweichung gelten die Pydantic-Schemas unter
> `backend/app/schemas/planung_*.py` und die Router.

## 1. Ziel (Definition of Done)

Mitarbeiter und Maschinen sind Ressourcen in derselben PostgreSQL-DB und
werden über drei Ebenen geplant:

1. **Ressourcen-Stammdaten** — Qualifikationen (mit Ablaufdatum),
   Stundensätze (zeitlich gültig), Sperrzeiten, Maschinen-Ist-Stunden.
   Eine Maschine kann eine Pflicht-Qualifikation verlangen: fehlt am Termin
   ein qualifizierter Bediener, warnt oder blockiert der Planer.
2. **Drei Planungsebenen** — Grobplanung (Netto-Kapazität, Auslastungs-Ampel),
   Feinplanung (Tafel mit Drag & Drop und Konflikt-Wächter), Serien (RRULE,
   Einzeltages-Ausnahmen, Feiertags-Regel). Urlaub und Krankheit aus dem
   Antragsmodul wirken live auf den Plan; der Planer schlägt freie
   qualifizierte Ersatzressourcen vor.
3. **Freigabe-Horizont** — Statuskette
   `entwurf → vorgemerkt → freigegeben → bestaetigt → abgeschlossen`
   plus `entfallen`; Mitarbeiter sehen nur freigegebene Termine bis zum
   konfigurierbaren Horizont und starten daraus die Zeiterfassung.

Nicht Teil von MS 9: Benachrichtigungen, iCal-Export, automatische
Einsatzoptimierung, ein eigener Lohn- oder Rechnungspreis-Kalkulator.

## 2. Plan-Reflexion (4 Linsen)

### Plan-Zusammenfassung

Zehn neue Tabellen in einer additiven Alembic-Migration, reine (DB-lose)
Services für Regel, Kapazität und Konflikt, dünne Repositories, sechs Router
unter `/api/v1/planung`, dazu Planungs-Tafel, Stammdaten und
Mitarbeiter-Terminansicht im Frontend.

### 🔍 Experten-Linse

- RRULE nicht selbst bauen: `python-dateutil` ist bereits direkte
  Abhängigkeit (`requirements.txt`), `dateutil.rrule.rrulestr` deckt
  FREQ/INTERVAL/BYDAY/BYMONTHDAY/COUNT ab (`UNTIL` wird abgelehnt, das
  Serienende steckt `bis`).
- Serien werden **materialisiert** (eine Zeile pro Termin in
  `plan_eintraege`). Nur so lassen sich Einzeltages-Ausnahmen, Statuskette
  und Konflikt-Prüfung pro Termin abbilden. Idempotent über
  `UNIQUE (serie_id, serie_start)`.
- Horizont-Einstellungen in eigener Tabelle statt Spalte an
  `tenant_settings`: die Anforderung verlangt „je Mandant/Abteilung", und
  `app/models/tenant.py` bleibt unberührt (Konfliktfläche zu MS 2/7/8).
- `plan_eintrag_ressourcen` braucht keine eigene `tenant_id`: die
  Mandanten-Zugehörigkeit ergibt sich immer über den Termin.
- Kein Drag-and-Drop-Paket: Pointer-Events-basiertes Ziehen ohne neue
  Abhängigkeit (funktioniert auch auf Touch), dazu Tasten-Alternative im
  Termin-Dialog.
- Die Serienerzeugung und der Stammdaten-Teil sind die am besten
  abgrenzbaren Brocken und laufen deshalb in eigenen Agenten (B1/B2)
  gegen denselben Vertrag; der Kern (Termine, Konflikt, Horizont) bleibt
  beim Lead, damit die sicherheitsrelevanten Pfade aus einer Hand sind.

### 🕳️ Blind-Spot-Scan

| Kategorie | Status | Hinweis |
|---|---|---|
| Error paths | ✅ | Ungültige RRULE → 422 mit deutscher Meldung; Termin-Deckel pro Lauf; Ende > Start als CHECK und im Schema; unbekannte oder fremde Referenz → 422 |
| Testing | ✅ | Reine Services ohne DB testbar; Integrationstests gegen echtes PostgreSQL; Migrations-Wache gegen verkettete Statements |
| Security | ✅ | Jede Referenz (Auftrag, Kolonne, Qualifikation, Ressource) wird auf Mandantenzugehörigkeit geprüft; Mitarbeiter-Endpunkt gibt nur eigene Termine out (Default-Deny, eigener Pfad statt Rollen-Weiche); `PUT /einstellungen` nur Mandanten-Admin |
| Datenschutz | ✅ | `ressourcen` kopiert keine Personendaten; Abwesenheits-Sperrzeiten tragen strukturell keinen Grund (CHECK) und die API liest `antrag.typ`/`antrag.grund` nie |
| Performance | ✅ | Konflikt- und Kapazitätsprüfung laden je ein Fenster in festen Abfragen (keine N+1); Zeitfenster max. 93 Tage; Serien-Deckel 366 Termine pro Lauf |
| Dependencies | ✅ | Keine neue Abhängigkeit; `python-dateutil` ist bereits deklariert |
| State | ✅ | Nur additiv; Downgrade löscht ausschließlich die neuen Tabellen |
| Concurrency | ⚠️ | Zwei Planer können im selben Moment freigeben; der Wächter läuft in der Transaktion, ein Restfenster von Millisekunden bleibt (dokumentiert) |
| Operations | ✅ | Keine neuen Umgebungsvariablen, kein neuer Dienst |

### 🌐 3D-Blick

- [near] Jede Datei unter 300 Zeilen; Router, Repos und Services sind nach
  Aggregat getrennt. Services werfen Domänen-Fehler
  (`Ungueltig`, `KonfliktBlockiert`), nur Router übersetzen sie in HTTP —
  dieselbe Trennung wie `MailSettingsInvalid` & Co.
- [middle] Reine Services kennen keine Session; Repos laden, Services
  entscheiden, Audit läuft in der Router-Transaktion. Keine zirkulären
  Importe: Router → Service/Repo → Modelle.
- [far] Nach dem Merge der Welle 2 gibt es mehrere Alembic-Heads
  (MS 2/5/6/7/8) — der Merge-Schritt muss `alembic merge heads` ausführen.
  MS 4 kann `ressource_stundensaetze` und `maschinen_zeiteintraege` direkt
  für die Nachkalkulation lesen.

### 😈 Advocatus Diaboli

- **Serien veralten**: Der Planer ändert eine Serie, bereits erzeugte
  Termine ziehen nicht nach. → `generieren` ersetzt ab einem Datum nur
  Termine im Status `entwurf`; alles Freigegebene bleibt stehen und wird
  gezählt (`uebersprungen`).
- **Horizont leckt**: Mitarbeitende könnten über Listenreihenfolge oder
  Direktzugriff Termine jenseits des Horizonts ersehen. → Der
  Mitarbeiter-Pfad filtert `start <= jetzt + Horizont`; `/planung/eintraege/*`
  ist Planern vorbehalten.
- **Kein PostgreSQL auf dem Arbeits-Rechner** → Integrationstests würden
  still skippen. → Embedded-PostgreSQL (pip `pgserver`) für diesen Lauf;
  ohne PG wird das ehrlich berichtet.
- **Frontend-Annahmen driften vom Backend** → gemeinsamer Vertrag in
  Abschnitt 5, Vertrags-Verfeinerungen per Nachricht an den Frontend-Agenten,
  Review durch fremden Agenten, visueller Proof gegen laufendes Backend.
- **„Grün" ohne Daten**: Kapazität ohne Tages-Soll-Stunden rechnet still 0 %
  → `datenbasis: unvollstaendig` und ein Hinweis statt einer grünen Ampel.
- **Migration ist grün und scheitert trotzdem**: asyncpg nimmt kein
  Statement mit zwei Befehlen → Wache `test_migration_statements.py`
  (gefunden auf der echten DB, siehe Abschnitt 7).

### 📋 Ergebnis der Reflexion

- **Übernommen**: eigener Mitarbeiter-Endpunkt statt Rollen-Weiche
  (Default-Deny); `generieren` ersetzt nur Entwürfe; DST-sichere
  Serienerzeugung (lokale Zeit je Termin, kein „+24 h"); Adressen im
  Termin-Payload, damit Mitarbeitende den Einsatzort sehen; kolonne_id an
  Maschinen-/Extern-Ressourcen (war im ersten Entwurf vergessen);
  Wertebereich-Prüfung der RRULE (dateutil liefert sonst still nichts).
- **Bewusst akzeptiert**: Rest-Race beim gleichzeitigen Freigeben; kein
  RLS auf den neuen Tabellen (App-Rolle filtert mandantenweit, `BYPASSRLS`
  macht RLS für die App ohnehin wirkungslos); `verschieben` bei täglichen
  Serien wird über belegte Startzeiten entschlackt.
- **Plan-Status**: überarbeitet.

## 3. Program Design

### Dateien

| Datei | Zweck |
|---|---|
| `backend/app/models/qualifikation.py`, `ressource.py`, `ressource_details.py`, `maschinen_zeit.py`, `planung_serie.py`, `planung_eintrag.py`, `planung_einstellung.py` | 10 Tabellen (Abschnitt 4); Registrierung in `app/models/__init__.py` |
| `backend/migrations/versions/9a7c3e1f5b2d_ms9_ressourcen_planung.py` | additive Migration (DDL aus den ORM-Modellen) |
| `backend/app/schemas/planung_ressource.py`, `planung_eintrag.py`, `planung_serie.py`, `planung_maschinenzeit.py` | Pydantic-Modelle (Vertrag 1:1) |
| `backend/app/services/planung_regeln.py`, `planung_serie.py`, `planung_konflikt.py`, `planung_kapazitaet.py`, `planung_saetze.py` | reine Regeln ohne DB |
| `backend/app/services/planung_fehler.py` | `Ungueltig` (→ 422), `KonfliktBlockiert` (→ 409) |
| `backend/app/services/planung_referenzen.py` | `lade_referenz()`: Mandanten-Prüfung jeder Referenz (→ 422) |
| `backend/app/services/planung_mapping.py` | Modell → API-Form (`ressource_out`, `termin_out`, `konflikt_out`, `serie_out`, `maschinenzeit_out`) |
| `backend/app/repositories/planung_ressource_repo.py`, `planung_eintrag_repo.py` | Lesezugriffe Ressourcen; Termin-Zugriffe (von allen Teilen benutzt) |
| `backend/app/repositories/planung_stammdaten_repo.py`, `planung_maschinenzeit_repo.py`, `planung_serie_repo.py`, `planung_einstellung_repo.py` | Lese-/Schreibzugriffe je Aggregat |
| `backend/app/services/planung_konflikt_service.py`, `planung_kapazitaet_service.py`, `planung_eintrag_service.py`, `planung_abfrage_service.py`, `planung_einstellung_service.py` | Kern: Konflikt, Kapazität, Termin, Mitarbeiter-Sicht, Horizont |
| `backend/app/services/planung_stammdaten_service.py`, `planung_maschinenzeit_service.py`, `planung_serie_service.py` | Laden + reine Regel + Audit je Aggregat |
| `backend/app/routers/planung_ressourcen.py`, `planung_maschinenzeiten.py`, `planung_serien.py`, `planung_eintraege.py`, `planung_meine_termine.py`, `planung_einstellungen.py` | HTTP, Auth, Rate-Limit, Audit |
| `backend/tests/unit/test_planung_*.py`, `test_migration_statements.py` | reine Regeln; Migrations-Wache (ein Statement pro Eintrag) |
| `backend/tests/integration/test_planung_*.py` | gegen echtes PostgreSQL |
| `frontend/src/types/planung.ts`, `planungRessourcen.ts`, `planungMaschinenzeit.ts` | Vertrag 1:1 |
| `frontend/src/services/planungService.ts`, `planungRessourcenService.ts`, `planungMaschinenzeitService.ts` | Aufrufe unter `/planung` |
| `frontend/src/pages/…` (Ressourcen-Stammdaten, Planungstafel, Meine Termine) | drei Ansichten |
| `frontend/src/components/planung/*` | Tafel, Konfliktleiste, Kapazitätsstreifen, Serien-Dialog |

### Signaturen (ohne Rumpf)

```python
# planung_regeln.py
UEBERGAENGE: dict[str, frozenset[str]]
SICHTBAR_STATUS: frozenset[str]          # freigegeben, bestaetigt, abgeschlossen
VEROEFFENTLICHEND: frozenset[str]        # vorgemerkt, freigegeben
def uebergang_erlaubt(von: str, nach: str) -> bool
def zaehlt_als_geplant(status: str) -> bool
def sichtbar_bis(horizont_tage: int, jetzt: datetime) -> datetime
def ist_sichtbar(status: str, start: datetime, grenze: datetime) -> bool

# planung_serie.py
class SerienRegelUngueltig(ValueError)
@dataclass(frozen=True)
class Serientermin: serie_start, start, ende, feiertag, verschoben, ausgelassen
    property wird_angelegt          # False nur für einen wegen Feiertag ausgelassenen Termin
def parse_regel(regel: str) -> rrule
def regel_text(regel: str) -> str
def termine_der_serie(regel, start, dauer_minuten, *, bis, feiertags_regel, feiertage,
                      arbeitstage=STANDARD_ARBEITSTAGE, ab=None) -> list[Serientermin]

# planung_konflikt.py
@dataclass(frozen=True) class Belegung: eintrag_id, titel, start, ende
@dataclass(frozen=True) class Sperrung: typ, von, bis, bezeichnung
@dataclass(frozen=True) class Nachweis: qualifikation_id, code, gueltig_bis
@dataclass(frozen=True) class RessourcePruefung: ressource_id, name, typ, arbeitstage,
    benoetigte_qualifikation, belegungen, sperrungen, abwesenheiten, qualifikationen
@dataclass(frozen=True) class Konflikt: typ, grad, meldung, ressource_id, ressource_name,
    eintrag_id, titel, von, bis, datum
def pruefe_eintrag(start, ende, ressourcen: Iterable[RessourcePruefung], freie_tage=None) -> list[Konflikt]
def blockiert(konflikte) -> bool
def konflikt_meldung(konflikte) -> str

# planung_kapazitaet.py
KapazitaetsRessource(typ, tages_soll, arbeitstage, gesperrt)
KapazitaetTag / KapazitaetSumme   # brutto_, abwesenheit_, netto_, geplant_stunden, auslastung_prozent, ampel
Kapazitaet(von, bis, summe, tage, datenbasis, hinweise)
def ampel(auslastung_prozent, geplant) -> str      # gruen | gelb | rot | grau
def verteilte_stunden(start, ende) -> tuple[(date, Decimal)]
def rechne_kapazitaet(von, bis, ressourcen, geplant, feiertage, faktoren=None, hinweise=()) -> Kapazitaet

# planung_saetze.py
def satz_zum_zeitpunkt(saetze, stichtag: date) -> Decimal | None
def ueberlappt_satz(vorhandene, von: date, bis: date | None) -> bool
```

### Aufrufstapel (Freigeben eines Termins)

```
POST /planung/eintraege/{id}/status
  → router: hole Termin (mandantenfilternd, sonst 404)
  → PlanungEintragService.status_aendern()
      → uebergang_erlaubt()                      [rein]  sonst 422
      → KonfliktService.pruefen()                lädt Fenster, ruft pruefe_eintrag()
      → blockiert() und nicht force              [rein]  → KonfliktBlockiert → 409
      → AuditRepo.log(...)                       dieselbe Transaktion
  → commit
```

### Test-Plan

```
test_planung_regeln:     Statuskette inkl. entfallen, SICHTBAR_STATUS, sichtbar_bis
test_planung_serie:      woechentlich / taeglich / monatlich, Feiertag auslassen/verschieben/ignorieren,
                         DST-Woche bleibt um 07:00, ungueltige Regeln, Deckel 366, regel_text
test_planung_konflikt:   doppelbuchung / sperrzeit / abwesenheit ohne Art / bediener_fehlt /
                         abgelaufener Schein / freier_tag nur Warnung / Randberuehrung
test_planung_kapazitaet: brutto minus Abwesenheit minus Feiertag, Ampelgrenzen 85/100,
                         grau ohne Datenbasis, What-if-Faktor, mehrtägiger Termin
test_planung_saetze:     satz_gueltig_zum_zeitpunkt / ueberlappung_erkannt / luecke_erlaubt
test_migration_statements: jedes Listen-Statement ist wirklich eines (Mutationstest gegen den Originalfehler)
Integration:              tenant_isolation / horizon_filter_fuer_mitarbeiter / freigabe_blockiert_ohne_bediener
                         force_mit_audit / abwesenheit_ohne_grund / serie_generieren_idempotent
                         bestaetigen_nur_eigene / maschinenzeit_storno / nachkalkulation_mit_gueltigem_satz
```

### Am wenigsten gesicherte Entscheidungen

1. „Abteilung" = Kolonne — die einzige Organisationsebene unter dem Mandanten.
2. Mitarbeiter sehen auch zurückliegende freigegebene Termine (sonst
   verschwänden laufende Einsätze aus der Ansicht).
3. Maschinenzeiten dürfen vorerst nur Planer buchen.
4. Die Termin-Notiz ist für die zugeordneten Mitarbeitenden sichtbar
   (Einsatzhinweis); Internes gehört nicht hinein.

## 4. Datenmodell

| Tabelle | Zweck | Besonderheiten |
|---|---|---|
| `qualifikationen` | Katalog je Mandant | `code` eindeutig je Mandant |
| `ressourcen` | Mitarbeiter, Maschine, Extern | `typ IN (mitarbeiter, maschine, extern)`; CHECK: Mitarbeiter braucht `mitarbeiter_id`, sonst `name`; `benoetigte_qualifikation_id` nur bei Maschine |
| `ressource_qualifikationen` | Scheine einer Ressource | `gueltig_bis` leer = unbefristet; eindeutig je Ressource + Qualifikation |
| `ressource_stundensaetze` | Maschinen-/Gerätesätze | `satz_eur`, `gueltig_von`, `gueltig_bis`; Überlappung wird im Service geprüft |
| `ressource_sperrzeiten` | Wartung, TÜV/UVV, Abwesenheit | ganze Tage; CHECK: `abwesenheit` ⇒ `bezeichnung IS NULL` |
| `maschinen_zeiteintraege` | Ist-Stunden der Maschine auf Aufträge | `ende` leer = läuft; partieller Unique-Index je laufender Buchung; Storno statt Löschen |
| `plan_serien` | Serienvorlage | `rrule`, `feiertags_regel`, `ressourcen_ids` (JSONB) |
| `plan_eintraege` | ein Termin | `serie_start` = ursprünglicher Slot; eindeutig (`serie_id`, `serie_start`) |
| `plan_eintrag_ressourcen` | Zuordnung Termin ↔ Ressource | composite key, `ON DELETE CASCADE` |
| `plan_einstellungen` | Horizont je Mandant/Kolonne | zwei partielle Unique-Indizes statt `NULLS NOT DISTINCT` |

## 5. API-Vertrag

Präfix `/api/v1/planung`. Rollen: **Planer** = `admin` oder `kolonnenführer`
(`require_admin`), **Mandanten-Admin** = `admin` (`require_tenant_admin`).
Alle Plan-, Stammdaten- und Serien-Endpunkte sind Planern vorbehalten; die
Ausnahmen stehen dabei. Dezimalwerte kommen als String (`"12.50"`), Datums-
und Zeitwerte ISO 8601. Zeitangaben im Request sind zeitzonengenau
(`AwareDatetime`, z. B. `2026-03-02T07:00:00+01:00` oder `…Z`); naive Werte
sind 422.

Fehlerkonvention:

| Status | Wann | Körper |
|---|---|---|
| 404 | ID im Pfad gehört nicht zum Mandant (oder fehlt) | `{"detail": "... not found"}` |
| 422 | Body inhaltlich unbrauchbar: unbekannte/fremde Referenz, Regel nicht lesbar, Übergang nicht erlaubt, `grund` fehlt bei `entfallen`, Fenster > 93 Tage | `{"detail": "<deutscher Satz>"}`, Referenzen: `"<feld> verweist auf kein Objekt dieses Mandanten"` |
| 409 | Blockierender Konflikt ohne `force` — **nichts wurde gespeichert** | `{"detail": {"message": "...", "konflikte": [Konflikt]}}` |
| 409 | Andere Regelverletzung (überlappender Satz, doppelter Qualifikations-Code, zweite laufende Maschinenbuchung, inaktive Serie erzeugen) | `{"detail": "<deutscher Satz>"}` |

Eine fremde ID im Body wird wie eine unbekannte beantwortet (422): die API
bestätigt so nie, dass ein anderer Mandant ein solches Objekt besitzt.

### Stammdaten (Planer)

| Methode | Pfad | Body → Antwort |
|---|---|---|
| GET | `/qualifikationen` | `[QualifikationOut]` |
| POST | `/qualifikationen` | `QualifikationIn` → `201 QualifikationOut`; Code doppelt → 409 |
| PATCH | `/qualifikationen/{id}` | `QualifikationPatch` → `QualifikationOut` |
| GET | `/ressourcen?typ=&ist_aktiv=&kolonne_id=` | `[RessourceOut]`; `kolonne_id` wählt die Kolonne (Mitarbeiter folgen ihrer Stamms-Kolonne) |
| POST | `/ressourcen` | `RessourceIn` → `201 RessourceOut` |
| POST | `/ressourcen/mitarbeiter/sync` | `{"bestaetigt": true}` → `{"erstellt": n}` — für jeden Mitarbeiter ohne Ressource-Satz wird einer angelegt; ohne `bestaetigt: true` → 422 (ein blinder Aufruf legt nichts an) |
| GET/PATCH | `/ressourcen/{id}` | `RessourceDetailOut` / `RessourcePatch` → `RessourceDetailOut` |
| POST/DELETE | `/ressourcen/{id}/qualifikationen[/{kid}]` | `RessourceQualifikationIn` → `201 RessourceQualifikationOut`; `kid` = ID der Qualifikation; nochmals zuweisen → 409; DELETE → 204 |
| POST/DELETE | `/ressourcen/{id}/stundensaetze[/{sid}]` | `RessourceStundensatzIn` → `201 RessourceStundensatzOut`; Überlappung → 409; DELETE → 204 |
| POST/DELETE | `/ressourcen/{id}/sperrzeiten[/{sid}]` | `RessourceSperrzeitIn` → `201 RessourceSperrzeitOut`; `bezeichnung` bei `abwesenheit` → 422; DELETE → 204 |

```json
QualifikationIn   {"code","bezeichnung","beschreibung","ist_aktiv":true}
RessourceIn       {"typ","name","mitarbeiter_id","kennzeichen","kolonne_id",
                   "benoetigte_qualifikation_id","arbeitstage":["mo"],"tages_soll_stunden":"8.00",
                   "ist_aktiv":true}
RessourcePatch    alle optional; typ und mitarbeiter_id sind unveränderlich; null = leeren
RessourceOut      {"id","typ","name","mitarbeiter_id","kennzeichen","kolonne_id",
                   "benoetigte_qualifikation":{"id","code","bezeichnung"}|null,
                   "arbeitstage":["mo"]|null,"tages_soll_stunden":"8.00"|null,"ist_aktiv":true,
                   "qualifikationen":[{"qualifikation_id","code","bezeichnung",
                                       "ausgestellt_am","gueltig_bis"}]}
RessourceDetailOut  RessourceOut + {"stundensaetze":[{"id","satz_eur","gueltig_von","gueltig_bis"}],
                       "sperrzeiten":[{"id","typ","von","bis","bezeichnung"}]}
```

Mitarbeiter-Ressourcen heißen wie der Mitarbeiterstamm und folgen live dessen
Kolonne: `kolonne_id` ist bei `typ=mitarbeiter` nicht setzbar (422). Bei
Maschinen und Externen ist es deren Kolonne. Ressourcen werden nie gelöscht
(Termine, Sätze und Maschinenzeiten hängen an ihnen), sondern deaktiviert
(`ist_aktiv=false`); Details (Zuweisung, Satz, Sperrzeit) werden gelöscht.

### Termine (Planer)

| Methode | Pfad | Body → Antwort |
|---|---|---|
| GET | `/eintraege?von=&bis=&kolonne_id=&auftrag_id=&ressource_id=` | `[TerminOut]` — überschneidet das Fenster, ohne `entfallen` |
| POST | `/eintraege` | `TerminIn` → `201 {eintrag, konflikte}` — wird immer gespeichert (als `entwurf`) |
| GET | `/eintraege/{id}` | `TerminOut` |
| PATCH | `/eintraege/{id}[?force=true]` | `TerminPatch` → `{eintrag, konflikte}` |
| POST | `/eintraege/{id}/status` | `{status, force?, grund?}` → `{eintrag, konflikte}`; `grund` Pflicht bei `entfallen` (422) |
| POST | `/eintraege/{id}/ersetzen` | `{ressource_id, ersatz_ressource_id, force?}` → `{eintrag, konflikte}` |
| GET | `/eintraege/{id}/konflikte` | `[KonfliktOut]` |
| GET | `/eintraege/{id}/ersatz?ressource_id=` | `[RessourceOut]` — aktiv, gleicher Typ, nach dem Tausch ohne blockierenden Konflikt |
| GET | `/konflikte?von=&bis=` | `[KonfliktOut]` aller nicht-entfallenen Termine im Fenster (`doppelt_gebucht` je Paar einmal) |
| GET | `/kapazitaet?von=&bis=&kolonne_id=&ressourcen_ids=&mitarbeiter_anzahl=&maschinen_anzahl=` | `KapazitaetOut` |

```json
TerminIn   {"titel","start","ende","auftrag_id","kolonne_id","notiz","ausnahme_grund","ressourcen_ids":[]}
Termin     {"id","titel","start","ende","status","auftrag_id","auftrag_name","auftrag_adresse",
            "kolonne_id","kolonne_name","serie_id","serie_start","ausnahme_grund","notiz",
            "ressourcen":[RessourceOut]}
Konflikt   {"typ":"doppelt_gebucht|sperrzeit|abwesenheit|bediener_fehlt|freier_tag",
            "grad":"blockiert|warnung","meldung","ressource_id","ressource_name","eintrag_id",
            "titel","von","bis","datum"}
Kapazitaet {"von","bis","datenbasis":"vollstaendig|unvollstaendig","hinweise":[],
            "summe":{"brutto_stunden","abwesenheit_stunden","netto_stunden","geplant_stunden",
                     "auslastung_prozent","ampel"},
            "tage":[{"datum","ist_arbeitstag","ist_feiertag","feiertag","brutto_stunden",
                     "abwesenheit_stunden","netto_stunden","geplant_stunden",
                     "auslastung_prozent","ampel"}]}
```

Regeln:

- `ende > start`; Zeitfenster bei `/eintraege`, `/konflikte`, `/kapazitaet`
  und `/maschinenzeiten` höchstens 93 Tage (422).
- Konflikttypen: `doppelt_gebucht`, `sperrzeit`, `abwesenheit`,
  `bediener_fehlt` sind **blockiert**; `freier_tag` (Feiertag oder kein
  Arbeitstag) ist immer **warnung**.
- Die Konfliktprüfung läuft bei Zeit- oder Ressourcenänderung (PATCH,
  `ersetzen`) und bei jedem Übergang nach `vorgemerkt` oder `freigegeben`.
  Ein Termin im Status `entwurf` wird immer gespeichert. Jenseits davon
  liefert ein blockierender Konflikt 409 — außer mit `force`, was auditiert
  wird. Notiz, Titel und Auftrag ändern die Belegung nicht und prüfen nicht.
- Abwesenheiten stammen aus den genehmigten oder angezeigten Anträgen; der
  Wächter kennt nur das Datumsfenster, nie Art oder Grund. Zusätzlich
  zählen Sperrzeiten vom Typ `abwesenheit`.
- Bedienpflicht: eine Maschine mit Pflicht-Qualifikation braucht im selben
  Termin eine Mitarbeiter-/Extern-Ressource, deren Nachweis am ersten Tag
  des Termins noch gültig ist.
- `entfallen` zählt nie als geplant und blockiert niemanden. Planer dürfen
  jede erlaubte Übergangskette gehen (jeder Wechsel wird auditiert);
  Mitarbeitende dürfen nur ihre eigenen Termine aus `freigegeben` bestätigen.
- Kapazität: `tages_soll` ist der Ressourcenwert, bei Mitarbeitern sonst
  das Tages-Soll des Mandanten-Kalenders; fehlt beides, wird für die
  Ressource nichts gerechnet (`unvollstaendig` + Hinweis). `arbeitstage`
  kommen von der Ressource, sonst vom Kalender, sonst Mo–Fr. Gesperrt sind
  Tage mit Sperrzeit und (nur Mitarbeiter) mit Abwesenheit. Geplant sind die
  Stunden der nicht-entfallenen Termine, die mindestens eine der gewählten
  Ressourcen nutzen — Termine ohne Ressource zählen nicht. Auswahl:
  `ressourcen_ids`, sonst Ressourcen der `kolonne_id`, sonst alle aktiven.
  `mitarbeiter_anzahl`/`maschinen_anzahl` sind eine What-if-Skalierung der
  Kapazität mit Hinweis „What-if: X statt Y Mitarbeiter".
- Ampel: grün < 85 %, gelb 85–100 %, rot > 100 % oder geplant ohne
  Tages-Soll, grau ohne Datenbasis.

### Mitarbeiter

| Methode | Pfad | Antwort |
|---|---|---|
| GET | `/meine-termine?von=&bis=` | `[TerminOut]` — eigener Ressource-Satz zugeordnet, Status in `SICHTBAR_STATUS`, `start <= jetzt + Horizont` |
| POST | `/meine-termine/{id}/bestaetigen` | `TerminOut` (nur eigener Termin aus `freigegeben`; fremder Termin → 404, anderer Status → 422) |
| GET | `/horizont` | `{"sichtbarkeits_horizont_tage":28,"sichtbar_bis":"2026-04-05T09:12:00+02:00"}` |

Standardfenster von `/meine-termine`: `von` = heute, `bis` = heute +
wirksamer Horizont; höchstens 93 Tage. Ein `von` in der Vergangenheit ist
erlaubt, damit laufende Einsätze sichtbar bleiben.

### Einstellungen

| Methode | Pfad | Rolle | Body → Antwort |
|---|---|---|---|
| GET | `/einstellungen?kolonne_id=` | Planer | `{"horizont_tage":28,"kolonne_id":null,"geerbt":false}` |
| PUT | `/einstellungen` | Mandanten-Admin | `{"sichtbarkeits_horizont_tage":14,"kolonne_id":null}` → wie GET, `geerbt:false` |

Ohne Kolonne-Zeile gilt der Mandantenwert (`geerbt: true`). Der wirksame
Horizont eines Mitarbeiters ist die Zeile seiner Kolonne, sonst die des
Mandanten; fehlt beides, gelten 28 Tage.

### Serien (Planer)

| Methode | Pfad | Body → Antwort |
|---|---|---|
| GET | `/serien?ist_aktiv=` | `[SerieOut]` |
| POST | `/serien` | `SerieIn` → `201 SerieOut` |
| GET/PATCH | `/serien/{id}` | `SerieOut` / `SeriePatch` → `SerieOut` |
| POST | `/serien/{id}/vorschau` | `{"bis","ab?"}` → `{"anzahl","termine":[{"serie_start","start","ende","feiertag","verschoben","wird_angelegt","existiert"}]}` |
| POST | `/serien/{id}/generieren` | `{"bis","ab?","entwuerfe_ersetzen?":true}` → `{"erstellt","ersetzt","uebersprungen"}` |

```json
SerieIn {"titel","rrule":"FREQ=WEEKLY;BYDAY=MO,TU","start","dauer_minuten":480,
         "feiertags_regel":"auslassen|verschieben|ignorieren","auftrag_id","kolonne_id",
         "beschreibung","ressourcen_ids":[]}
Serie   SerieIn + {"id","ist_aktiv","regel_text":"Jede Woche am Mo, Di","generiert_bis"}
```

- RRULE ohne `DTSTART`, muss mit `FREQ=` beginnen, nur `DAILY`, `WEEKLY`,
  `MONTHLY`; `UNTIL` → 422 (das Ende steckt `bis`), `COUNT` ist erlaubt.
  Werte werden geprüft (`INTERVAL >= 1`, `BYMONTH` 1–12, `BYMONTHDAY` ±1–31):
  dateutil würde sonst still nichts liefern. Höchstens 366 Termine pro Lauf.
- Feiertags-Regel: `auslassen` überspringt den Termin, `verschieben` legt
  ihn auf den nächsten Arbeitstag (kein Feiertag, nicht von der Serie selbst
  belegt, 31 Tage Vorschau), `ignorieren` plant ihn trotzdem.
- `anzahl` zählt die Termine mit `wird_angelegt: true`; `wird_angelegt` ist
  `false` nur für einen wegen Feiertag ausgelassenen Termin. `existiert`
  zeigt, dass für den Slot schon ein Termin existiert.
- `generieren` erzeugt Termine als `entwurf` (Titel, Notiz, Auftrag, Kolonne,
  Ressourcen aus der Serie) und ist idempotent (`serie_id` + `serie_start`).
  Mit `entwuerfe_ersetzen` werden bestehende `entwurf`-Termine im Platz
  aktualisiert (`ersetzt`); Termine in jedem anderen Status, auch
  `entfallen`, bleiben unangetastet und zählen als `uebersprungen`. Eine
  inaktive Serie → 409. `generiert_bis` wird fortgeschrieben.
- Deaktivieren (`ist_aktiv=false`) statt Löschen: erzeugte Termine bleiben.

### Maschinenzeiten (Planer)

| Methode | Pfad | Body → Antwort |
|---|---|---|
| GET | `/maschinenzeiten?von=&bis=&ressource_id=` | `[MaschinenzeitOut]` |
| POST | `/maschinenzeiten` | `MaschinenzeitIn` → `201 MaschinenzeitOut` |
| POST | `/maschinenzeiten/{id}/storno` | `MaschinenzeitStornoIn` → `MaschinenzeitOut`; schon storniert → 409 |
| GET | `/maschinenzeiten/auftrag/{auftrag_id}` | `NachkalkulationOut` (MS-4-Anschluss); fremder Auftrag → 404 |

```json
MaschinenzeitIn {"ressource_id","auftrag_id","start","ende","plan_eintrag_id","mitarbeiter_id",
                 "pause_minuten":0,"notiz"}
Maschinenzeit   MaschinenzeitIn + {"id","dauer_stunden","storniert","storno_grund","storno_am"}
Nachkalkulation {"auftrag_id","gesamt_stunden","gesamt_betrag_eur","ohne_satz":0,
                 "posten":[{"ressource_id","name","stunden","satz_eur","betrag_eur"}]}
```

Pflicht sind `ressource_id`, `auftrag_id`, `start`; die Ressource muss
`typ=maschine` sein (sonst 422). `ende` leer = die Buchung läuft; eine
Maschine hat höchstens eine laufende Buchung → zweite → 409. Storno statt
Löschen, `grund` Pflicht. Der Satz der Nachkalkulation ist der zum Start
gültige; Einträge ohne gültigen Satz werden gezählt (`ohne_satz`), nicht
preisbewertet. Stornierte zählen nicht.

### Audit-Aktionen

`planung_qualifikation_anlegen|aendern`, `planung_ressource_anlegen|aendern|sync`,
`planung_qualifikation_zuweisen|entfernen`, `planung_stundensatz_anlegen|entfernen`,
`planung_sperrzeit_anlegen|entfernen`, `planung_maschinenzeit_anlegen|stornieren`,
`planung_serie_anlegen|aendern|generieren`, `planung_eintrag_anlegen|aendern|status|ersetzen|bestaetigt`,
`planung_einstellung_aendern`. Werte im Audit müssen JSON-serialisierbar sein
(UUID/Decimal als String, Datumzeit als ISO); `force: true` steht im
`neuer_wert`.

## 6. Frontend

| Route | Rolle | Inhalt |
|---|---|---|
| `/planung` | Planer | Tafel: Spalten = Tage, Zeilen = Ressourcen; Ziehen verschiebt (15-Min-Raster), rechte Kante ändert die Dauer; Konfliktleiste, Kapazitätsstreifen mit Ampel, Serien-Dialog mit Vorschau |
| `/planung/ressourcen` | Planer | Stammdaten-Tabelle mit Detailbereich: Qualifikationen, Sätze, Sperrzeiten, Pflicht-Qualifikation |
| `/meine-termine` | alle | Tag/Woche/Monat eigener Termine, „Bestätigen", „Zeiterfassung starten" |
| `/einstellungen` | admin | zusätzliche Karte „Sichtbarkeits-Horizont" |

- „Zeiterfassung starten" ruft die bestehende `clockIn({typ:"kommen",
  auftrag_id, kolonne_id, notiz})` auf; ist bereits eingestempelt, zeigt
  die Schaltfläche einen Hinweis statt eines Fehlers.
- Konflikt-UX: Blocker rot, Warnung bernstein, nie nur über Farbe (Icon
  + Text). „Trotzdem" schickt `force=true` und wird auditiert.
- `DESIGN.md` gilt unverändert: Cobalt nur für Primäraktion und aktiven
  Zustand, Signalfarben nur für Status, 1-px-Linien, `rounded-md`/`-lg`,
  `transition-colors duration-150`, `tabular-nums` auf allen Zahlen.
- Jede Datei unter 300 Zeilen; Hilfe (`/hilfe`) bekommt Einträge für
  „Planung" und „Meine Termine".

## 7. Hinweise für den Merge

- `down_revision` der Migration ist `e1f2a3b4c5d6`; nach dem Merge der
  Welle 2 sind die Heads zusammenzuführen (`alembic merge heads`).
- Geteilte Dateien mit je einer Zeile: `app/api/v1/api.py`,
  `app/models/__init__.py`, `zeitralle/scripts/e2e_smoke.py` (`ALEMBIC_HEAD`).
- **Gefundener Fehler in der eigenen Migration**: Die erste Fassung von
  `9a7c3e1f5b2d` hatte zwei benachbarte String-Literale ohne Komma — die
  Kette-Wache blieb grün, asyncpg scheiterte auf der echten DB. Neu:
  `tests/unit/test_migration_statements.py` prüft jede Migrations-Liste
  (ein Statement pro Eintrag) und ist gegen den Originalfehler rot.
- Die neuen Tabellen haben kein RLS; die App-Filterung über `tenant_id`
  ist der Schutz (die App-Rolle hat `BYPASSRLS`, RLS wäre wirkungslos).
- Gefundene Abweichung im Repo (nicht geändert): `requirements.lock` ist
  nicht 1:1 installierbar — `realtime==2.0.9`, `storage3==0.9.1` und
  `coverage==8.0.0` gibt es im Index nicht, `cffi==1.17.1` kollidiert mit
  `cryptography==46.0.3`; `bcrypt==5.0.0` ist gelockt, `requirements.txt`
  nennt `4.2.1`. Die PostgreSQL 16-Pakete importiert die App nicht mehr.
- Umgebung dieses Laufs: kein PostgreSQL auf dem Rechner → Embedded-
  PostgreSQL 16.2 (pip `pgserver`) auf einem lokalen Port; `uuid-ossp`
  wird dort über lokale Stubs ersetzt, Zeitzonendaten liegen außerhalb des
  Repos. Nichts davon liegt im Branch.
- Die spezialisierten Subagenten (`python-backend`, `react-spa`,
  `minimax-critic`, `qwen-auditor`, …) waren nicht verfügbar (Provider nicht
  konfiguriert); Implementierung und Review liefen über `general-purpose`.

## 8. Nachschärfung: SOLL-Planer, Skip-Defaults und Ausnahmen

> Orchestrator-Vorgabe (Tango v3, 2026-12-08). Der Planer ist strikt vom
> IST-Kalender getrennt und liegt auf der eigenen Route `/planer`
> (`/planung` bleibt als Redirect). Ein mehrträgiger Termin wird je
> erlaubtem Tag als Block angelegt; der Block über zusammenliegende
> Arbeitstage bleibt ein durchgehender Zeitraum.

### Standard-Skip

- `skip_holidays=True`, `skip_sundays=True`: gesetzliche Feiertage des
  Mandanten, Sonntage und Tage außerhalb des Arbeitszeitmodells
  (`arbeitszeitkalender.arbeitstage`, sonst Mo–Fr) werden nicht geplant.
- Samstag ist ohne eigenes `sa` im Modell ebenfalls frei und wird
  übersprungen, solange `include_saturdays` nicht gesetzt ist.

### Ausnahmen je Termin und Serie

| Feld | Wirkung |
|---|---|
| `include_saturdays` | plant samstags, auch wenn das Modell es nicht vorsieht |
| `include_sundays` | plant sonntags (nur mit ArbZG-Hinweis) |
| `include_holidays` | plant am Feiertag (nur mit ArbZG-Hinweis) |
| `skip_sundays` / `skip_holidays` | Alias-Schreibweise; `false` setzt das passende include-Flag (`true/false`-Widerspruch → 422) |
| `feiertags_strategie` | `skip` \| `shift_next_workday` \| `include`; wird auf die DB-Regel `auslassen` \| `verschieben` \| `ignorieren` abgebildet |

- `shift_next_workday` verschiebt nur Feiertage auf den nächsten erlaubten
  Arbeitstag (kein Feiertag, keine Sonntag/Samstag-Sperre, nicht bereits
  von der Serie belegt). Eine tägliche Serie hat keinen freien Tag → der
  Feiertag wird dann ausgelassen (dokumentiertes Verhalten).
- Antwortfelder: `SerieOut.feiertags_strategie`, `TerminOut.include_*`,
  `SerienterminOut.hindernis` (`sonntag|samstag|feiertag|arbeitstag`),
  `TerminAntwort.weitere` (weitere Tagesblöcke) und
  `TerminAntwort.hinweise` / `SerieGenerierenOut.hinweise`.
- Hinweise: ArbZG §9/§11 (Ersatzruhetag) und §3b EStG (Zuschläge nur auf
  Grundlohn, MS 8) erscheinen, sobald Sonn-/Feiertage geplant werden; ein
  verschobener Feiertagstermin liefert den §11-Hinweis.

### PATCH-Regel

Ein verschobener Zeitraum, der Sonn-/Feiertage oder freie Tage enthält,
wird mit 422 abgelehnt; der Planer setzt die Ausnahme-Flags oder kürzt den
Zeitraum. Ein automatisches Aufteilen passiert nur beim Anlegen.

### Tests und Proof

- `tests/unit/test_planung_arbeitstage.py`: Skip-Defaults, Flags,
  Mehrträgigkeit über Wochenende/Feiertag, Segment-Merge, ArbZG-Hinweise.
- `tests/unit/test_planung_serie_ausnahmen.py`: Sonntagsserie, tägliche
  Serie über das Wochenende, Feiertags-Strategien, Alias-/Widerspruchs-
  Validierung.
- Visual-Proof: `frontend/scripts/visual-proof.mjs` (gemockte API) erzeugt
  `docs/features/screenshots/ms9-{feinplanung,grobplanung,ressourcen,meine-termine}.png`.

