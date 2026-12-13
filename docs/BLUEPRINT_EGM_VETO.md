# Blueprint-EGM-Veto — Stage 2: Cross-Family-Gegenprüfung & Lücken-Veto

> **Basis:** `main @ fde333e` (Stage-1-Dokumente: `ENTERPRISE_BLUEPRINT.md`,
> `GAP_AUDIT.md`, `SPEC_WALL.md`, `DATA_MODEL.md`, `OPENAPI_CONTRACT.md`,
> `RBAC_MATRIX.md`, `COMPETITOR_BENCHMARK.md`)
> **Datum:** 2026-12-09
> **Modus:** ZERO-CODE. Dieses Dokument und alle Nachträge betreffen
> ausschließlich `docs/`. `git diff --name-only main..HEAD` enthält nur `docs/`.
> **Methode:** (a) Code-Verifikation durch drei unabhängige Explore-Läufe gegen
> `zeitralle/backend/app/` und `zeitralle/frontend/src/`, (b) Cross-Family-
> Gegen-Audit über `subq-snap-latest` (kalibrierte `noul`/`score`-Gates,
> 7 + 3 Fragen, 0 Output-Kosten), (c) eigene Nachprüfung der Lohn- und
> DR-Kernpfade.
> **Kein** `subq_analyze_paths`-Ergebnis: der Lauf hat sein gesamtes
> `max_tokens`-Budget im Reasoning verbraucht und leer zurückgegeben
> (`empty_content_reasoning_exhausted`, 16.384 Reasoning-Tokens). Dokumentiert
> als Beleg, nicht als Tool-Fehler.

---

## 0. Urteil in einem Satz

**`NEEDS_BLUEPRINT_PATCH`.**

Stage 1 hat den Kern richtig beschrieben und die fünf P0-Löcher korrekt
gefunden — aber sie hat **drei der acht offenen Entscheidungen als offen
markiert, die im Code bereits entschieden sind** (Schichtmodelle, §3b EStG,
Jahresarbeitszeitkonto), und sie hat **sechs weitere P0-Befunde nicht
gesehen**: vier im Lohn- und Offline-Pfad, zwei im Security-Pfad. Der Bauplan
ist zu ~70 % tragfähig; die fehlenden 30 % liegen konzentriert in
**Lohnarten-Mapping, Storno-Delta-Buchung, §3b EStG,
Betriebsrat-Mitbestimmung und GoBD-Betriebsprüfungszugriff**.

---

## 1. Verifizierte Fakten aus dem Code — Korrekturen zu Stage 1

Alle Aussagen in diesem Kapitel sind gegen den Code geprüft. Stage 1 hat sie
offen gelassen oder falsch eingeschätzt.

### 1.1 Schichtmodelle: EXISTIEREN — Stage 1 lag falsch

**Stage 1:** `GAP_AUDIT.md` §5 führt „2-/3-/4-Schichtmodelle | unklar";
`ENTERPRISE_BLUEPRINT.md` §10.1 Frage 1 stellt sie als blockierende offene
Entscheidung dar.

**Befund:** Ein generischer Run-Length-Zyklus ist vollständig implementiert.

| Was | Beleg |
|---|---|
| Entität `SchichtZyklus` | `app/models/schichtplan.py:126` — Docstring: „Schichtzyklus (2/3/4-Schicht, Vollkonti) als Run-Length-Muster" |
| Felder | `schichtplan.py:149-159` — `muster: str`, `zyklus_laenge: int`, `zyklus_startdatum: date` |
| Schichtarten | `schichtplan.py:34` — `SCHICHTARTEN = ("frueh", "spaet", "nacht", "wochenende")` |
| DB-Regex | `schichtplan.py:179-182` — `muster ~ '^[1-9][0-9]*(F\|S\|N\|WE\|FREI)(-…)*$'` |
| Rotation | `app/services/schichtzyklus_engine.py:53-60` — `(delta + offset) % laenge` |
| Gruppen-Offset | `schichtplan.py:210-219` — `SchichtGruppe.zyklus_id` + `gruppen_offset` |
| Wechselschicht-Flag | `schichtplan.py:91` — `ist_wechselschicht: bool` |
| Tages-Override | `schichtplan.py:253-300` — `SchichtZuordnung` mit `typ` manuell/tausch/ausnahme |
| API | `app/routers/schichtplan.py:142-164` — `POST /schichtplan/zyklen` |
| UI | `frontend/src/components/schichtplan/StammdatenSektion.tsx:39` — Default `2F-2S-2N-4FREI` |

**Damit sind alle drei angefragten Varianten ausdrückbar:**
- **Feste Schichtfolge:** `muster="2F-2S-2N-4FREI"` + `gruppen_offset` je Kolonne
- **Rollierende Wochen:** über `zyklus_startdatum` + frei wählbare `zyklus_laenge`
- **Dauernachtschicht:** `muster="5N-2FREI"`, `ist_wechselschicht=false`

**Was trotzdem fehlt (echte Lücken):**
1. **Kein Wochen-Token.** Der Regex kennt nur Tage. Ein reiner
   Wochenwechsel („KW 1 früh, KW 2 spät") ist nur über einen 14-Tage-Zyklus
   ausdrückbar — funktioniert, ist aber für den Admin nicht selbsterklärend.
2. **Keine direkte Mitarbeiter→Zyklus-Zuordnung.** Mitgliedschaft nur über
   `SchichtGruppe.kolonne_id` → `KolonneMitglied`
   (`app/services/schicht_zuschlaege.py:63-72`). Ein Mitarbeiter ohne Kolonne
   hat keinen Schichtplan.
3. **Keine Schichtanzahl-Beschränkung.** „4-Schicht" ist nicht erzwungen — die
   vier `SCHICHTARTEN` sind hart kodiert, jede Kombination ist erlaubt.
4. **BUG — unhandled 500:** `schichtzyklus_engine.py:55-58` wirft
   `SchichtZyklusFehler(ValueError)` für `datum < zyklus_startdatum`. Diese
   Klasse ist **keine** `SchichtplanFehler` (`schichtplan_service.py:42`),
   `plan()` hat kein try/except (`schichtplan_service.py:103-106`), und
   `routers/schichtplan.py:256-259` fängt nur `SchichtplanFehler`.
   → Jede Plan-/Zuschlagsabfrage, die vor dem Zyklusstart liegt, endet in
   einem 500 statt in einem 422.

**Empfehlung:** Frage 1 aus §10.1 ist **entschieden** und kann aus dem
Blocker-Register gestrichen werden. Zu tun bleibt: Wochen-Token im Regex
ergänzen (oder dokumentieren, dass Wochen über Tage abgebildet werden),
Mitarbeiter-Direktzuordnung als Option, und der 500-Bug.

---

### 1.2 §3b EStG: Engine existiert — aber mit vier harten Defekten

**Stage 1:** Kein Dokument erwähnt §3b EStG. `GAP_AUDIT.md` nennt nur den
Feiertagskalender.

**Befund:** Es gibt eine echte, minutenexakte §3b-Split-Engine.

| Was | Beleg |
|---|---|
| §3b-Nachtfenster | `app/services/sfn_3b.py:33-34` — `STEUERLICHE_NACHT_BEGINN = time(20, 0)`, `_ENDE = time(4, 0)` |
| Prozentsätze | `sfn_3b.py:42-46` — Nacht 25, Sonntag 50, Feiertag 50, Samstag 25, Wechselschicht 25 |
| Anteilsfunktionen | `sfn_3b.py:105-149` — `nacht_anteil_sek`, `sonntag_anteil_sek`, `feiertag_anteil_sek`, `samstag_anteil_sek`, `vorfeiertag_anteil_sek` |
| Kaskade §3b Abs. 5 | `sfn_3b.py:224-241` — `_kaskade_pruefung`, `> 3 h` oder 00:00–05:00 |
| Split | `sfn_3b.py:244-327` — `splitte_schicht(...) -> SfnSplit` |
| Service | `app/services/schicht_zuschlaege.py:34-118` — `ZuschlagService.zeilen()` |
| API | `app/routers/schichtplan.py:396-415` — `GET /schichtplan/zuschlaege` (admin, max. 62 Tage) |
| UI | `frontend/src/components/schichtplan/ZuschlaegeTabelle.tsx` |

**Die vier Defekte:**

**Defekt 1 — Plan statt Ist.** `schicht_zuschlaege.py:54-85` rechnet auf
`schicht_zuordnungen` + Zyklus, **niemals** auf `zeiteintrag`/Stempelungen.
Ein Zuschlag, der auf dem Dienstplan beruht, ist kein Zuschlag — er ist eine
Prognose. Für die Lohnabrechnung ist das wertlos.

**Defekt 2 — Kein Geld.** Die `_PCT`-Konstanten werden **nirgends** verwendet
(`grep NACHT_ZUSCHLAG_PCT|nacht_pct|…` außerhalb `sfn_3b.py` → 0 Treffer).
Es gibt keinen Stundenlohn, keinen Betrag, keine Prüfung der
**Grundlohnbegrenzung 50 €/h** (§3b Abs. 2 S. 3 EStG). Ohne die ist jeder
Zuschlagsbetrag falsch.

**Defekt 3 — Keine Persistenz.** Es gibt keine `zuschlag`-Tabelle. Das
Ergebnis wird bei jedem Aufruf neu berechnet, ist nicht versioniert, nicht
auditierbar und nicht mit der Festschreibung gekoppelt. Bei einer
Betriebsprüfung ist nicht belegbar, welcher Zuschlag mit welchem Stand
abgerechnet wurde.

**Defekt 4 — Router ignoriert die Mandanten-Konfiguration.**
`routers/schichtplan.py:409` ruft `zeilen()` **ohne** `config` auf. Damit
greifen die `SfnConfig()`-Defaults: `samstag_pct=None`,
`vorfeiertag_pct=None` → Samstag und Vorfeiertag sind über die API **immer
0**. `app/models/tenant.py` hat keine Zuschlagsspalten. Die Mandanten-
Entscheidung, die §3b Abs. 4 dem Arbeitgeber überlässt (Samstag als
Zuschlagstag), existiert im Datenmodell nicht.

**Zusatz — Wechselschicht-Kriterien ungeprüft.** `schichtplan.py:87-93`
setzt `ist_wechselschicht` als reine Mandanten-Behauptung. Die
BMF-Kriterien (Schichtwechsel, 24.2.1998) werden nicht geprüft. Das ist
steuerlich relevant: ein zu Unrecht gesetztes Flag erzeugt steuerfreie
Zuschläge ohne Rechtsgrund.

**Zusatz — toter Code.** `_kaskade_pruefung` ist **zweimal** definiert
(`sfn_3b.py:224` und `:227`), `feiertag_fenster` **zweimal** zugewiesen
(`:276-277`).

---

### 1.3 Jahresarbeitszeitkonto: NUR MONATLICH — Stage 1 hat das richtig gesehen, aber die Folgen nicht

**Stage 1:** `GAP_AUDIT.md` P1-10 „Kein Jahresarbeitszeitkonto, kein
Stundenkonto in der UI".

**Befund (präzisiert):**

| Was | Beleg |
|---|---|
| Modell ist monatlich | `app/models/arbeitszeitkonto.py:20-26` — Docstring „Monthly work time account" |
| Einziges Periodenfeld | `arbeitszeitkonto.py:51-55` — `monat: date`, Kommentar „First day of the month" |
| Kein `jahr`, kein `zeitraum_von/bis` | — |
| Kein Übertrag | `arbeitszeitkonto.py:58-96` — nur `soll/ist/ueberstunden/urlaub/krank`; `ueberstunden` ist `Computed(…)`, persisted |
| Übertrag nur ad hoc | `app/services/analytics_service.py:219-241` — `lade_vortraege` = `SUM(ist − soll)` über `monat < monats_beginn` |
| Keine UI | `grep -rni "arbeitszeitkonto\|stundenkonto\|jahreskonto" frontend/src` → **0 Treffer** |
| DSGVO-Export hart auf 0 | `app/services/gdpr_export.py:295` — `ueberstunden_kumuliert=0.0` (nie berechnet) |

**Der Kontrast, der die Lücke beweist:** `app/models/urlaubskonto.py:70-80`
hat **genau das**, was dem Arbeitszeitkonto fehlt: `jahr`,
`jahresanspruch_tage`, `uebertrag_tage`, `verfallen_am` — und eine UI
(`UrlaubskontoPage.tsx`). Das Muster existiert also im selben Repository.

**Was ein Jahresarbeitszeitkonto in der Praxis braucht (fehlt alles):**
Jahresabschluss mit Stichtag, Übertrag ins Folgejahr, **Kappung** (tariflich
oder freiwillig), **Verfall** (Manteltarif-Fristen), Auszahlung/Abgeltung bei
Austritt, und die Kopplung an das Schichtmodell (Vollkonti).

---

### 1.4 DATEV-Lohnexport: ZWEI NEUE P0-BEFUNDE

Dies ist der schwerste Teil der Prüfung. Stage 1 hat den Export als
„Lohn-Export-Lauf mit Prüfsumme und Delta-Idempotenz" als Kernstärke
geführt (`ENTERPRISE_BLUEPRINT.md` §1.1). Der Export selbst ist fehlerhaft.

#### P0-6 · Doppelzählung von Nacht-/Sonntags-/Feiertagsstunden im Lohnlauf

```
app/services/datev_export.py:77-85
  def _lohnarten_zeilen(k, zeitraum_label):
      arbeits_stunden = k.ist_stunden - k.urlaub_stunden - k.krank_stunden
      return [
          (LOHNART_NORMALSTUNDEN,   arbeits_stunden),   # 1000
          (LOHNART_UEBERSTUNDEN,    k.saldo_stunden),   # 1001
          (LOHNART_NACHTSTUNDEN,    k.nacht_stunden),   # 1010
          (LOHNART_SONNTAGSSTUNDEN, k.sonntag_stunden), # 1020
          (LOHNART_FEIERTAGSSTUNDEN,k.feiertag_stunden),# 1030
      ]
```

`nacht_stunden`, `sonntag_stunden` und `feiertag_stunden` sind **Teilmengen
derselben Schichten**, aus denen `ist_stunden` gebildet wird:

```
app/services/analytics_auswertung.py:211-222
  nacht    = nacht_netto_sek(schichten, pausen)
  sonntag  = sonntag_netto_sek(schichten, pausen)
  feiertag = feiertag_netto_sek(schichten, pausen, feiertage)
  …
  ist = _zwei(Decimal(netto_sek) / Decimal(3600) + urlaub + krank)
```

**Wirkung:** Lohnart 1000 enthält bereits die volle Nettoarbeitszeit. 1010,
1020 und 1030 kommen **obendrauf**. Bei 160 h Ist mit 20 h Nachtanteil bucht
der Export 160 h (1000) + 20 h (1010) = **180 h**. Eine Sonntagsnachtschicht
landet in 1000, 1010 **und** 1020 — dreifach.

**Schweregrad:** kritisch · **GoBD-relevant:** ja · **Lohn-relevant:** ja
Ein Lohnbüro, das diese Datei ungeprüft einspielt, zahlt zu viel. Das ist
kein Darstellungsfehler, sondern ein Abrechnungsfehler.

**Zielzustand:** Entweder 1000 als *Rest* definieren
(`ist − urlaub − krank − nacht − sonntag − feiertag`, mit Überlappungs-
bereinigung Nacht∩Sonntag∩Feiertag), oder 1010/1020/1030 als reine
**Zuschlagsbasis** kennzeichnen und nicht als Stunden buchen. Die
Überlappungsarithmetik muss in `analytics_auswertung.py` einmal zentral
gelöst werden, nicht im Export.

#### P0-7 · §3b-Lohnarten sind definiert, werden aber nie emittiert

```
app/services/datev_export.py:37-40
  LOHNART_SFN_NACHT        = "1040"   # §3b Abs. 1: 20:00-04:00, max. 25 %
  LOHNART_SFN_SAMSTAG      = "1050"   # §3b Abs. 4 (Mandanten-Entscheid)
  LOHNART_SFN_VORFEIERTAG  = "1060"   # Vor Feiertagen
  LOHNART_WECHSELSCHICHT   = "1070"   # §3b Abs. 1 S. 1 Nr. 2, BMF 24.2.1998
```

`grep -rn "LOHNART_SFN" app/` findet **nur** die Konstantendefinitionen und
das Bezeichnungs-Dict (`datev_export.py:37-40`, `:48-51`) — **keine
Verwendung in `_lohnarten_zeilen` oder anderswo**. Die vier §3b-Lohnarten
sind toter Code.

**Wirkung:** Der Export enthält **keine steuerfreien Zuschläge**. Ein Lohnbüro
kann aus dieser Datei keine §3b-Zuschläge zahlen. Zusammen mit P0-6 heißt das:
der Export liefert Stunden, die teils doppelt, teils gar nicht vorhanden sind.

**Zweiter Defekt im selben Export — kein Geldbetrag:**

```
app/services/datev_export.py:108-116
  zeilen.append((…, lohnart, LOHNART_BEZEICHNUNGEN[lohnart],
                 dezimal_de(wert), "STD", …))
```

Die Mengeneinheit ist immer `"STD"`. Es gibt keinen Stundensatz, keinen
Grundlohn, keinen Betrag. Für §3b-Zuschläge ist der **Grundlohn** zwingend
(Prozentsatz × Grundlohn, gedeckelt auf 50 €/h) — er ist im Export nicht
enthalten und im Modell nicht vorhanden.

**Dritter Defekt — falsches Nachtfenster für §3b:**

| Quelle | Nachtfenster | Rechtsgrundlage |
|---|---|---|
| `app/services/zeit_auswertung.py:19-21` | **23:00–06:00** | §2 Abs. 3 ArbZG |
| `app/services/sfn_3b.py:33-34` | **20:00–04:00** | §3b Abs. 1 EStG |

Der Export (`datev_export.py:82-84`) speist 1010/1020/1030 aus
`analytics_auswertung`, also aus dem **ArbZG-Fenster 23–06**. Für
Lohnart 1010 „Nachtstunden" ist das arbeitszeitrechtlich korrekt — für einen
§3b-Zuschlag wäre es falsch. Wer die §3b-Lohnarten 1040–1070 später aus
`analytics_auswertung` statt aus `sfn_3b` speist, baut den Fehler in die
Zuschlagslogik ein. **Die beiden Fenster müssen im Datenmodell getrennt
geführt werden** (`nachtstunden_arbzg` vs. `zuschlagsbasis_3b`).

---

### 1.5 Backup & Disaster Recovery: RPO ist 24 h, nicht 15 min

**Stage 1:** `ENTERPRISE_BLUEPRINT.md` §8 F.3 nennt RPO ≤ 15 min / RTO ≤ 30 min
als Zielwerte und schreibt, es fehle „ein produktives `restore.sh`" sowie
„Checksummenprüfung beim Restore".

**Befund — was wirklich da ist (mehr als Stage 1 beschreibt):**

| Was | Beleg |
|---|---|
| Täglicher `pg_dump -Fc` | `zeitralle/scripts/server_backup.sh:64` |
| Audit-Chain-Anker vor dem Dump | `server_backup.sh:53-61` |
| Retention 14/8/12 | `server_backup.sh:25-27` |
| GoBD-Monatsspiegel | `server_backup.sh:167-178` |
| Cron täglich 03:15 | `zeitralle/scripts/zeiterfassung-backup.cron:10` |
| Restore-Test mit Zeilenzahl-Diff | `server_restore_test.sh:72-99` |
| Restore-Test mit Audit-Hash-Neuberechnung | `server_restore_test.sh:121-132` |
| Manipulationsvergleich am Chain-Anker | `server_restore_test.sh:171-172` |
| Offsite-Restore-Test je Mandant | `offsite_restore_test.sh:130-137` (`verify_audit_log_integrity`) |
| Offsite: restic + Client-Encryption + SSH append-only + S3 Object-Lock | `offsite_backup.sh:1-40` |

**Befund — was fehlt (härter als Stage 1 beschreibt):**

| Fehlt | Beleg | Wirkung |
|---|---|---|
| **Kein `restore.sh`** | `find . -name "restore*.sh"` → leer | Produktiver Restore ist Copy-Paste aus `zeitralle/docs/deployment/BACKUP_RUNBOOK.md:123-160` |
| **Kein WAL-Archiv, kein PITR** | `docker-compose.server.yml` enthält kein `archive_command` | **RPO = 24 h**, nicht 15 min |
| **Dokumentierter Ist-Wert widerspricht dem Blueprint** | `BACKUP_RUNBOOK.md:125` „RPO: 24 h"; `zeitralle/docs/compliance/BACKUP_ARCHIVING_POLICY.md:157-158` „RTO 4 h / RPO 24 h" | Der Blueprint nennt 15 min / 30 min als Ziel — die Betriebsdoku sagt 24 h / 4 h |
| **Keine Dump-Prüfsumme** | `grep sha256\|md5\|checksum\|pruefsumme` in `server_backup.sh` + `offsite_backup.sh` → kein Treffer | Nur Größenplausibilität (`server_backup.sh:78-91`) |
| **Kein Alembic-Stand-Check** | `grep alembic` in allen drei Restore-Skripten → kein Treffer | Ein Restore auf einen älteren Migrationsstand bleibt unentdeckt |
| **Wöchentliches Restore-Gate ist standardmäßig AUS** | `zeiterfassung-backup.cron:12-14` — „Enable with `BACKUP_RESTORE_TEST=1`" | Der automatische Nachweis läuft bei keinem Kunden |
| **Offsite-Set ist zu klein** | `offsite_backup.sh:138-141` sichert nur `$DUMP` + `$ANCHOR_FILE` | `data/exports/` (GoBD-CSV) und `data/backups/monthly/` sind **nicht** offsite |
| **3-2-1-Regel verletzt** | `BACKUP_RUNBOOK.md:117-121` — „Alle Kopien liegen auf derselben Platte desselben Servers" | Das Runbook gibt das selbst zu |

**Wichtige Entlastung — Unterschriften und PDFs sind IN der Datenbank:**

```
app/models/regiebericht.py:87   unterschrift_png
app/models/regiebericht.py:98   unterschrift_hash
app/models/regiebericht.py:105  pdf_bytes
```

Es gibt **keine** Datei-Anhänge außerhalb der DB, die gesondert gesichert
werden müssten. GAEB-Uploads werden geparst und das Rohfile verworfen
(`app/routers/auftrag_leistungen.py:87-106`). Einziges Datei-Artefakt ist
`EXPORT_DIR=/app/data/exports` (`docker-compose.server.yml:70`).

**Konsequenz für die Spezifikation:** Die Stage-1-Sorge „hochgeladene
Unterschriften/PDFs" ist gegenstandslos — `pg_dump` deckt sie ab. Zu sichern
ist stattdessen `data/exports/`. Und: **RPO ≤ 15 min ist ohne WAL-Archiv
nicht zusagbar.** Wer es vertraglich zusagt, haftet für eine Lücke, die
technisch nicht existiert.

**Alembic-Pfad:** Migrationen liegen unter
`zeitralle/backend/migrations/versions/` (33 Revisionen) mit
`zeitralle/backend/alembic.ini` — **nicht** unter `backend/alembic/`. Der
Blueprint verweist an mehreren Stellen auf `migrations/versions/…`, das
stimmt. Für Stage 3 ist der Pfad zu merken.

---

### 1.6 Offline: der CRDT-Stack ist toter Code — und Offline-Stempel sind falsch

**Stage 1:** `GAP_AUDIT.md` P2-9 „Offline-Fähigkeit ist eng begrenzt und hat
eine Sackgasse". Kein Wort zum CRDT.

**Befund 1 — der CRDT-Stack ist nie angeschlossen:**

| Was | Beleg |
|---|---|
| Modell mit Lamport + Vector Clock | `app/models/crdt.py:74-75` — `lamport_timestamp`, `vector_clock: JSON` |
| Konfliktstrategien | `crdt.py:50-51` — `ConflictType.LWW / MANUAL_REQUIRED` |
| Router mit 7 Endpunkten | `app/routers/sync.py:25`, `:36, :83, :106, :151, :174, :190, :214` |
| **Nicht registriert** | `app/api/v1/api.py` enthält kein `sync`-Include (nur `ping` bei `:346`) |
| **Nicht importiert** | `app/models/__init__.py` importiert `crdt` nicht |
| **Tabellen existieren nicht** | `grep -rl "sync_queue" migrations/` → kein Treffer |
| **Eigene `Base`-Klasse** | `crdt.py:31` deklariert `class Base(DeclarativeBase)`, getrennt von `app/db/database.py:24` |
| Service ist eine Simulation | `app/services/sync_service.py:223-255` — „Simuliert das Abrufen des aktuellen Server-Zustands" |
| `resolve_conflict_lww` ohne Aufrufer | `sync_service.py:198-212` |

Der Stack wird nur von Tests referenziert (`test_sync_ownership.py:17`,
`test_sync_api.py`, `test_sync_status.py`). Ein Frontend, das `/sync` aufruft,
bekommt 404.

**Befund 2 — das Frontend hat eine eigene, funktionierende Outbox:**

| Was | Beleg |
|---|---|
| IndexedDB-Queue | `frontend/src/offline/outbox.ts:24-45` — DB `zeitralle-offline`, Store `outbox` |
| Nur 3 Operationen | `outbox.ts:10` — `OutboxTyp = 'clockin' \| 'update_notiz' \| 'delete'` |
| Replay über normales REST | `offline/syncEngine.ts:22-30` — `clockIn / updateTimeEntry / deleteTimeEntry` |
| Konflikt = Nutzer muss verwerfen | `syncEngine.ts:43-52` — 409/422 → `markiereKonflikt`, kein Merge |
| Offline-Stempeln funktioniert | `store/timeEntryStore.ts:111-116` → `enqueueOp('clockin', …)` |
| PWA ohne API-Cache | `vite.config.ts:68-73` — bewusst kein Runtime-Caching der API |

#### P0-8 · Offline-Stempelungen bekommen den Zeitstempel des Nachspielens

```
app/routers/zeiterfassung_secure.py:93-95
  Server-seitiger Timestamp (Client kann nicht manipulieren).
```

Die Outbox speichert zwar `createdAt` (`outbox.ts:19`), aber dieses Feld
geht **nicht** als Stempelzeit in den Request. Der Server setzt `now()`.

**Wirkung:** Ein Handwerker, der um 06:30 im Funkloch stempelt und um 12:00
Netz hat, bekommt eine Stempelung um **12:00**. Bei einem ganzen Team im
Kellergeschoss oder auf einer abgelegenen Baustelle sind das Stunden, die
falsch sind — und sie sind **fälschungssicher falsch**: der Server-Timestamp
ist bewusst nicht manipulierbar.

Das ist genau der Fall, für den Offline-Fähigkeit gebaut wird. Die
Offline-Queue ist damit nicht nur unvollständig (3 Operationen, kein Merge),
sondern in ihrer Kernfunktion **falsch**.

**Zielzustand:** Die Outbox muss `erfasst_am` (Gerätezeit, mit
Zeitzonen-Offset und Geräte-ID) mitführen. Der Server muss
`erfasst_am` als Stempelzeit übernehmen, `empfangen_am` als Serverzeit
parallel speichern, und die Differenz als **Nachbuchung** im Audit-Log
ausweisen — mit Plausibilitätsgrenzen (z. B. max. 24 h Rückdatierung, sonst
Korrekturantrag statt Direktbuchung). GoBD verlangt beides: die tatsächliche
Erfassungszeit und die Nachvollziehbarkeit der Nacherfassung.

---

### 1.7 Lizenzmodell: EXISTIERT NICHT — die Trennung von Konten schon

**Stage 1:** `GAP_AUDIT.md` P1-8 „Lizenzmodell ist definiert, aber nicht
durchgesetzt".

**Befund — es gibt kein Lizenzmodell, auch nicht unfertig:**

```
app/models/tenant.py:59-63
  subscription_tier: Mapped[str] = mapped_column(Text, default="basic", server_default="'basic'")
```

`grep -rniE "lizenz|license|feature_flag|subscription"` über `backend/app` und
`frontend/src` findet **nur** diese Spalte und den Frontend-Typ
(`frontend/src/types/database.ts:22,32` — `'basic' | 'pro' | 'enterprise'`).
`subscription_tier` wird **nirgends** gelesen — kein Dependency, kein Gate,
keine UI. `tenant.max_users` (`tenant.py:58`) hat keinen Aufrufer.

**Modul-Flags sind ausdrücklich keine Grenze:**

```
app/models/tenant.py:342-344
  "Steuern nur die sichtbare Komplexitaet der Oberflaeche (Navigation, Felder)
   - keine Sicherheitsgrenze: die Backend-Routen der ausgeblendeten Module
   bleiben erreichbar."
```

Die Flags werden nur im Frontend gelesen
(`frontend/src/hooks/useModuleFlags.ts:27`). **Keine** Route und **kein**
Dependency verweigert anhand eines Flags den Zugriff. Die einzige
serverseitig durchgesetzte Modulgrenze ist `aussendienst_pro_aktiv`
(`app/services/aussendienst_service.py:48-55` → 403).

**Zusatzrisiko — fail-open im Frontend:**
`useModuleFlags.ts:27` — `istAktiv: (flag) => flags[flag] !== false`. Wenn
`/branchen/einstellungen` fehlschlägt, sind **alle** Module sichtbar. Ein
Netzwerkfehler zeigt dem Kunden die volle Oberfläche.

**Was die Kontentrennung angeht — das ist real und gut:**

| Was | Beleg |
|---|---|
| Rollen-Enum (6 Rollen) | `app/models/rollen.py:11-20` |
| `BACKOFFICE_ROLES` (4) | `rollen.py:24-31` |
| `STANDARD_STEMPEL_ROLES` (2) | `rollen.py:35-37` — `mitarbeiter`, `kolonnenführer` |
| DB-CHECK | `app/models/mitarbeiter.py:291-295` — `NOT (erfasst_eigene_zeit AND rolle IN ('admin','projektleiter','sachbearbeiter_lohn','pruefer_readonly'))` |
| Laufzeit-Gate | `app/core/stempel_gate.py:40-50` → 403 „Verwaltungsrollen haben keinen Stempel-Zugang" |
| Gate am Live-Endpunkt | `app/routers/zeiterfassung_secure.py:86` — `Depends(require_stempel_berechtigung)` |
| Ungated-Router nicht registriert | `app/api/v1/api.py:96` registriert `zeiterfassung_secure`, nicht `zeiterfassung` |

**Drei Lücken in der Kontentrennung:**

1. **`rolle IS NULL` umgeht die Trennung.** `mitarbeiter.py:288-290` lässt
   Alt-Konten mit `rolle = NULL` zu. `ist_backoffice_rolle(None)` ist `False`
   (`rollen.py:45-47`), also stempeln sie. Der DB-CHECK greift bei `NULL`
   nicht (SQL-Dreiwertigkeit). Jedes Bestandskonto ohne Rolle ist ein
   Trennungs-Bypass.
2. **Der Kiosk-Pfad prüft die Rolle nicht.**
   `app/services/kiosk_service.py:111-114` prüft nur `erfasst_eigene_zeit`
   und verlässt sich auf den DB-CHECK. Bei `rolle IS NULL` ist der CHECK
   wirkungslos.
3. **`darf_stempeln()` ist tot.** `rollen.py:50-58` wird nur von
   `tests/unit/test_ms11_admin_trennung.py:17` aufgerufen; das Gate
   dupliziert die Logik inline. Zwei Wahrheiten über dieselbe Regel.

**Konsequenz:** Ein „stempelnder Admin" ist heute **nicht modellierbar** —
nicht weil es fehlt, sondern weil es erzwungen wird. Das ist die richtige
Grundlage für `ENTERPRISE_BLUEPRINT.md` C.2. Die Lizenzzählung ist dagegen
komplett neu zu bauen.

---

### 1.8 Branchen-Modularität: Maschinensätze und Baustellen-Fotos fehlen

**Stage 1:** `GAP_AUDIT.md` P2-5 „Modul-Flags sind reine UI-Kosmetik".

**Befund — was real ist:**

| Feature | Beleg |
|---|---|
| 5 Branchen-Presets, 9 Modul-Flags | `app/services/branchen_presets.py:32-42`, `:59-91` — `bau_handwerk`, `buero_agentur`, `einzelbetrieb`, `industrie_schicht`, `gastro_pflege` |
| Kolonnen (echte Entität + CRUD) | `app/models/kolonne.py:26`, `app/routers/kolonnen.py:52,71,152,180,264,312,336,418` |
| Mitarbeiter-/Verrechnungssätze | `app/models/saetze.py:49` (`lohnsatz_eur`, `kostensatz_eur`), `:107` (`Verrechnungssatz`), `:161` (`Zuschlagssatz`) |
| Regiebericht mit PDF + Unterschrift in der DB | `app/models/regiebericht.py:34, :71, :87, :98, :105` |
| GAEB-Import | `app/routers/auftrag_leistungen.py:71-106` |
| Maschinen-Entität + Zeitbuchung | `app/models/maschine.py:25-58`, `app/models/maschinen_zeit.py:26` |

**Die zwei harten Lücken:**

**Lücke 1 — Maschinen haben keinen Stundensatz.**

```
app/models/maschine.py:25-58
  Felder: name, nummer, standort, is_active
```

Keine Kosten-, Satz- oder Kalkulationsspalte. Maschinenzeiten werden gebucht
(`maschinen_zeiteintraege`: `start, ende, pause_minuten, notiz, storniert`),
aber **nie bewertet**. Die Nachkalkulation
(`app/routers/planung_maschinenzeiten.py:104`) hat keinen Satz zum
Multiplizieren. Das Preset gibt das selbst zu:
`branchen_presets.py:47` — „Maschineneinsatz (vorbereitet, noch ohne eigenen
Bereich)".

Für einen Tiefbauer ist die Maschinenstunde der größte Kostenblock. Ohne
Maschinensatz ist die Nachkalkulation wertlos.

**Lücke 2 — kein Foto, kein Aufmaß.**

`grep -niE "aufmass|foto|photo|bild"` über Backend und Frontend findet genau
zwei Stellen — ein Freitextfeld und ein PDF-Label:

```
app/models/aussendienst.py:110-114
  comment="Material-/Foto-Notiz, z.B. 'Fliesen 5 Kartons, Fotos #12-#15'"
app/services/regiebericht_pdf.py:188
```

Es gibt **keinen** `UploadFile` für Bilder (die einzigen Uploads sind DATEV
`routers/datev.py:180`, Integrationen `routers/integrations.py:111,139` und
GAEB `auftrag_leistungen.py:74`), **keinen** Object-Storage, **keine**
Anhang-Tabelle.

**Weitere Befunde:**
- **„Bau" und „Handwerk" sind ein einziges Preset** (`bau_handwerk`). Es gibt
  kein eigenes Produktions-Profil — `industrie_schicht` deckt Schichtarbeit
  ab, nicht Produktionslogik (BAV, Maschinenkosten, Serienfertigung).
- **Keine Maschinen-Seite im Frontend.** `frontend/src/pages/` enthält keine
  Maschinenansicht; Maschinen sind nur über Planungstafel/Ressourcen
  erreichbar.

---

## 2. P0/P1-Lücken im Blueprint selbst

Diese Punkte sind **Spezifikations**-Lücken, nicht Code-Lücken. Sie blockieren
Stage-3-Coding, weil sie nicht entschieden sind.

### 2.1 P0 — Lohnarten-Mapping und Storno-Delta-Buchung fehlen vollständig

**Cross-Family-Gate (`subq-snap-latest`):** „Reichen `payroll:read_approved`,
JSON/CSV/XML/DATEV-Adapter und HMAC-Webhooks aus, damit ein echtes
Fremd-Lohnprogramm ohne Sonder-Connector angebunden werden kann — inklusive
Lohnarten-Mapping und rückwirkender Storno-Delta-Buchung?" → **noul = 0,008**
(also: nein, mit 99,2 % Konfidenz).

**Was fehlt:**

**a) Lohnarten-Mapping.** `OPENAPI_CONTRACT.md` §4.2 definiert vier Formate
als Adapter hinter derselben internen Datenstruktur. Aber es gibt **keine
Lohnarten-Tabelle**. Kein Mapping Zeitart → Lohnart, keine Zuschläge, keine
Abzüge, keine SV-Tage, keine Beitragsschlüssel, keine Kostenträger. Ein
Lohnsystem, das die Datei abholt, bekommt Stunden und muss selbst raten, was
Lohnart 1010 bedeutet. Lexware, Addison, Agenda, Sage und SAP haben
**unterschiedliche** Lohnartennummernkreise — ohne mandantenkonfigurierbares
Mapping braucht jeder Kunde einen Sonder-Connector. Der Differenzierer
„provider-unabhängige Lohn-Pull-API" ist damit genau nicht erreicht.

**b) Storno-Delta-Buchung nach Monatsfreigabe.** `ENTERPRISE_BLUEPRINT.md`
E.3 sagt: festgeschriebene Monate sind gesperrt, „nur über
Vier-Augen-Wiedereröffnung". `GAP_AUDIT.md` P1-6 hält fest, dass die
Vier-Augen-Wiedereröffnung **keinen Konsumenten** hat
(`app/services/vier_augen_service.py:178-181`).

Was der Blueprint nicht beantwortet: **Was passiert mit einer Korrektur, die
nach dem Lohnlauf aufkommt?** In der Praxis gibt es drei Wege, und jeder
braucht eine Spezifikation:

| Weg | Was es bedeutet | Was fehlt |
|---|---|---|
| **Wiedereröffnung** | Monat wird aufgemacht, alles wird neu gerechnet | Lohnlauf ist bereits gelaufen — die Korrektur muss im Folgemonat als Delta ankommen |
| **Delta-Buchung** | Korrektur wird als Storno + Neubuchung im Folgemonat übertragen | Storno-Lohnart, Delta-Berechnung, Zuordnung zum Ursprungsmonat, Kennzeichnung „nach Freigabe" |
| **Rückrechnung** | Lohnsystem rechnet rückwirkend | TimeStamps muss die Perioden-Version liefern können |

Der Blueprint beschreibt **keinen** davon. Ohne die Entscheidung kann die
Lohn-Pull-API nicht gebaut werden, denn sie muss wissen, in welcher Periode
ein Delta landet.

**Konkret zu spezifizieren:**
- Jede Periode bekommt eine **Versionsnummer** und einen `freigegeben_am`-
  Zeitstempel.
- Nach Freigabe erzeugt eine Korrektur **keine Änderung** an der Periode,
  sondern eine **Delta-Periode** für den Folgemonat.
- Das Delta enthält: `bezug_periode`, `bezug_zeiteintrag_id`, `delta_stunden`
  (vorzeichenbehaftet), `lohnart`, `grund`, `korrektur_von`, `korrektur_am`.
- Die Pull-API liefert pro Periode **und** pro Delta-Periode, mit
  `ist_delta: true` und `bezug_periode`.
- Ein Webhook `payroll.period.delta_created` kündigt Deltas an.
- Das Lohnsystem quittiert mit Idempotency-Key **pro Delta**, nicht pro
  Periode.

**Das ist der größte einzelne Blocker.** Ohne diese Semantik ist die
Lohn-Pull-API eine Dateiauslieferung, kein Lohn-Interface.

---

### 2.2 P0 — §3b EStG ist im Blueprint nicht vorhanden

**Cross-Family-Gate:** „Fehlt jede Spezifikation von §3b EStG in einer Weise,
die den Lohn-Export für einen DACH-Kunden unbrauchbar macht?" → **noul =
0,761** (ja, mit 76 % Konfidenz).

Kein einziges der sechs Stage-1-Dokumente nennt §3b EStG. Der Code hat eine
Engine (§1.2), der Blueprint weiß nichts von ihr. Das ist die gefährlichste
Kombination: **die Spezifikation wird einen Zuschlagsweg beschreiben, der
bereits existiert und vier Defekte hat** — und niemand wird es merken, weil
niemand die Engine kennt.

**Zu spezifizieren (in `DATA_MODEL.md` und `OPENAPI_CONTRACT.md`):**

| Punkt | Anforderung |
|---|---|
| **Entität `ZuschlagSatz`** | je Mandant: Lohnart, Zeitfenster, Prozentsatz, steuerfrei ja/nein, Gültigkeitszeitraum |
| **Grundlohn** | Quelle des Grundlohns (Stundensatz aus `saetze.py`? tariflich? mandantenkonfiguriert?), **Gültigkeitsdatum** |
| **Grundlohnbegrenzung** | §3b Abs. 2 S. 3 EStG: max. 50 €/h — als berechnete Obergrenze, nicht als Konfiguration |
| **Zwei Nachtfenster** | `nachtstunden_arbzg` (23–06) und `zuschlagsbasis_3b` (20–04) getrennt führen |
| **Samstag/Vorfeiertag** | §3b Abs. 4 — Mandantenentscheidung, heute nicht modellierbar |
| **Wechselschicht** | BMF-Kriterien (24.2.1998) als prüfbare Bedingung, nicht als Flag |
| **Kaskade** | §3b Abs. 5 — bei > 3 h oder 00:00–05:00 der höhere Zuschlag |
| **Ist-Basis** | Zuschläge aus `zeiteintrag` (Stempelungen), nicht aus `schicht_zuordnungen` |
| **Persistenz** | `zuschlag`-Tabelle mit Periode, Version, `berechnet_am` — sonst nicht prüffähig |
| **Lohnarten-Mapping** | Zuschlagsart → Lohnart des Zielsystems |

---

### 2.3 P0 — Betriebsrat-Mitbestimmung und §26 BDSG fehlen vollständig

**Cross-Family-Gate:** „Fehlt jede Behandlung von Betriebsrat-Mitbestimmung
(§87 BetrVG) bei technischer Überwachung sowie §26 BDSG — ein Punkt, der bei
einem 500-MA-Betrieb den Rollout blockiert?" → **noul = 0,976** (ja, mit
97,6 % Konfidenz).

**Kein Stage-1-Dokument erwähnt den Betriebsrat.** Das ist ein blinder Fleck,
der bei größeren Kunden nicht zu überbrücken ist:

| Thema | Rechtsgrundlage | Betroffen in TimeStamps |
|---|---|---|
| Technische Einrichtung zur Überwachung von Verhalten oder Leistung | § 87 Abs. 1 Nr. 6 BetrVG | Stempeluhr, GPS, Auswertungen, Leistungsdaten |
| Mitbestimmung bei KI-Einsatz | § 87 Abs. 1 Nr. 6 BetrVG (seit 2021 ausdrücklich) | Offline-Nano-Moderator, Chat-DLP |
| Mitbestimmung bei Arbeitszeitregeln | § 87 Abs. 1 Nr. 2, 3 BetrVG | Schichtmodelle, Pausenautomatik, Gleitzeit |
| Verarbeitung von Beschäftigtendaten | § 26 BDSG | **Einwilligung im Arbeitsverhältnis ist regelmäßig nicht freiwillig** |
| GPS-Einwilligung | Art. 6, 7 DSGVO i. V. m. § 26 BDSG | `app/models/gps_consent.py` — Einwilligungsmodell greift zu kurz |

**Was das praktisch heißt:** Bei einem Kunden mit Betriebsrat braucht es eine
**Betriebsvereinbarung**, bevor die erste Stempelung live geht. Der Kunde
braucht vom Hersteller eine **Mitbestimmungs-Dokumentation**: welche
Datenfelder, welche Auswertungen, welche Zugriffsrechte, welche
Löschfristen, welcher Zweck. Das ist ein Liefergegenstand, kein Feature.

**Konkret zu spezifizieren:**
- Ein **Zugriffs- und Auswertungsverzeichnis** je Modul: welche Felder, wer
  sieht sie, wie lange, zu welchem Zweck — als maschinenlesbares Artefakt, das
  eine Betriebsvereinbarung referenzieren kann.
- Eine **Rolle `betriebsrat_readonly`**: lesender Zugriff auf aggregierte
  Daten ohne Einzelleistungsbezug, ohne Notizen, ohne Korrekturgründe. Das
  ist eine echte Anforderung aus der Praxis und fehlt in `RBAC_MATRIX.md`.
- Ein **Abschaltbarkeits-Nachweis**: jedes Modul, das Leistungs- oder
  Verhaltensdaten erzeugt (GPS, Chat-DLP, Moderator, Leistungsarten), muss
  pro Mandant abschaltbar sein — und die Abschaltung muss im Audit-Log
  nachweisbar sein.
- **`gps_consent` überarbeiten**: Einwilligung ist im Arbeitsverhältnis
  fragwürdig. Die tragfähige Rechtsgrundlage ist § 26 BDSG i. V. m. einer
  Betriebsvereinbarung oder einem Tarifvertrag. Das Modell sollte eine
  `rechtsgrundlage`-Spalte führen (`einwilligung` | `betriebsvereinbarung` |
  `tarifvertrag` | `gesetz`).

---

### 2.4 P1 — GoBD-Verfahrensdokumentation und Datenzugriff für die Betriebsprüfung

`ENTERPRISE_BLUEPRINT.md` §4 B.3 nennt „GoBD 10 Jahre". Das reicht nicht.
Für eine Betriebsprüfung fehlt:

| Fehlt | Rechtsgrundlage |
|---|---|
| **Verfahrensdokumentation** | GoBD Tz. 151 ff. — Beschreibung des Verfahrens, der Kontrollen, der Änderungen |
| **Datenzugriff Z1 (Lesezugriff), Z2 (Datenträger), Z3 (maschinelle Auswertung)** | § 147 Abs. 6 AO, GoBD Tz. 175 ff. |
| **Maschinelle Auswertbarkeit** | Der Prüfer muss die Daten mit eigenen Werkzeugen auswerten können |
| **Prüfer-Export** | Ein definierter, vollständiger Export mit Feldverzeichnis |
| **Aufbewahrungsfristen-Matrix** | § 257 HGB / § 147 AO (6/10 Jahre), Lohnkonten (§ 41a EStG), ArbZG § 16 Abs. 2 (2 Jahre) — die Fristen sind **unterschiedlich** und heute nicht abgebildet |
| **Unveränderbarkeitsnachweis** | GoBD Tz. 58 ff. — die Hash-Chain ist da, die Dokumentation fehlt |

`ENTERPRISE_BLUEPRINT.md` E.4 verspricht eine „Mehrjahres-Suche" mit < 1 s.
Das ist die halbe Anforderung. Die andere Hälfte ist der **strukturierte
Prüfer-Export**: ein vollständiger, selbsterklärender Datenbestand mit
Feldverzeichnis, den ein Außenprüfer ohne Herstellerunterstützung auswerten
kann.

---

### 2.5 P1 — Rollenanzahl: 6 vs. 8, und `kolonnenführer` in beiden Lizenzspalten

**Cross-Family-Gate:** „Ist der Widerspruch 8 Rollen (SPEC_WALL) vs. 6 Rollen
(GAP_AUDIT, ENTERPRISE_BLUEPRINT) ein echter Widerspruch, der die
RBAC-Spezifikation blockiert?" → **noul = 0,989** (ja, mit 98,9 %).

**Befund — drei Dokumente, drei Rollenmengen:**

| Dokument | Aussage | Beleg |
|---|---|---|
| `SPEC_WALL.md` §1.1 | „**8 Rollen**, Matrix, serverseitig durchgesetzt" | Zeile 58 |
| `RBAC_MATRIX.md` §1.1 | 8 Rollen: `admin`, `projektleiter`, `freigeber`, `lohn_uebertraeger`, `pruefer_readonly`, `stempel_pruefer`, `kolonnenfuehrer`, `mitarbeiter` | Zeilen 55-66 |
| `ENTERPRISE_BLUEPRINT.md` C.1 | 6 Rollen, **ohne** `freigeber` und `stempel_pruefer`, **mit** `sachbearbeiter_lohn` | Zeile 477 |
| Code | 6 Rollen: `admin`, `kolonnenführer`, `mitarbeiter`, `projektleiter`, `sachbearbeiter_lohn`, `pruefer_readonly` | `app/models/rollen.py:11-20` |

`RBAC_MATRIX.md` §1.1 ist die Zielmenge (6 Bestand + 3 neu − 1 Migration = 8).
`ENTERPRISE_BLUEPRINT.md` C.1 ist **veraltet** und muss nachgezogen werden.

**Zweiter Widerspruch — `kolonnenführer` in beiden Lizenzspalten:**

```
ENTERPRISE_BLUEPRINT.md:477
  | Rollen | admin, projektleiter, sachbearbeiter_lohn,
             pruefer_readonly, kolonnenführer
           | mitarbeiter, kolonnenführer |
```

Der Code sagt eindeutig: `kolonnenführer` ist eine **Feld-Rolle** mit
Stempel-Zugang (`rollen.py:35-37`, `STANDARD_STEMPEL_ROLES`) und **nicht** in
`BACKOFFICE_ROLES` (`rollen.py:24-31`). `RBAC_MATRIX.md` §1.1 führt ihn
korrekt als „Feld, stempelt ja".

Ein `kolonnenführer` mit Verwaltungs-Lizenz würde zwei Lizenztypen
gleichzeitig brauchen — was das gesamte Lizenzmodell untergräbt. Und genau
diese Doppelrolle ist die Ursache von P0-2 (`require_admin` schließt
`kolonnenführer` ein, `app/core/auth.py:250`).

**Korrektur:** C.1 ist zu korrigieren auf:
`kolonnenführer` = Stempel-Lizenz, Feld-Rolle, stempelt ja — **keine**
Verwaltungs-Lizenz. Seine Kolonnen-Übersicht ist ein eigenes Recht
(`kolonne:sehen`), kein Verwaltungsrecht.

---

### 2.6 P1 — Die Admin-Zugriffssperre ist so nicht spezifizierbar

**Cross-Family-Gate:** „Ist die 'technisch nicht umgehbare'
Admin-Zugriffssperre (auch nicht durch Datenbankzugriff) präzise genug
spezifiziert?" → **noul = 0,406** — bewusst uneindeutig. Das Modell ist
unsicher, und das ist das richtige Ergebnis: die Anforderung ist in sich
widersprüchlich.

`ENTERPRISE_BLUEPRINT.md` B.6 fordert eine Sperre, die „**auch nicht durch
den Betreiber, nicht durch einen Datenbankzugriff, nicht durch einen zweiten
Admin**" umgehbar ist, und nennt als Mechanismus einen
„**Datenbank-Constraint**, nicht nur ein Applikationsflag".

**Der Widerspruch:** Wer `ALTER TABLE` ausführen kann, kann den Constraint
entfernen. Ein DB-Superuser ist per Definition mächtiger als jeder Constraint
in seiner eigenen Datenbank. Eine Sperre, die gegen Datenbankzugriff immun
ist, braucht eine **externe** Vertrauensbasis — ein Hardware-Security-Modul,
ein getrenntes Signiersystem, oder eine revisionssichere Protokollierung in
einem System, auf das der Betreiber keinen Schreibzugriff hat.

**Was stattdessen spezifiziert werden kann (und ausreicht):**

| Stufe | Garantie | Mechanismus |
|---|---|---|
| **Applikationsebene** | Kein Umweg über einen vergessenen Codepfad | Sperrprüfung in **jedem** Auth-Pfad: Login, Token-Refresh, Kiosk, API-Key, Passkey |
| **Datenbankebene** | Kein Umweg über ein einzelnes `UPDATE` | Constraint + Trigger, der die Entsperrung nur mit einem signierten Vier-Augen-Token zulässt |
| **Nachweisbarkeit** | Kein unbemerkter Umweg | Unveränderliches, extern gespiegeltes Audit-Log mit Hash-Chain-Anker |
| **Erkennbarkeit** | Ein Umweg wird bemerkt | Tägliche Integritätsprüfung gegen den externen Anker, Alarm bei Abweichung |

Das ist ehrlich formuliert: **Die Sperre ist gegen Applikationsfehler und
gegen einen einzelnen Administrator wirksam, nicht gegen einen
kompromittierten Betreiber mit Root-Rechten.** Wer Letzteres verspricht,
verspricht etwas, das er nicht halten kann.

**Der Ausweg für den letzten Admin (§10.1 Frage 8)** ist damit leichter zu
beantworten: Der Plattform-Betreiber ist die externe Vertrauensbasis. Er hält
den Notfallzugang, nicht der Kunde. Vier-Augen, Protokollierung, und ein
Audit-Eintrag, den der Kunde sieht.

---

### 2.7 P1 — Der Offline-Nano-Moderator ist unterbestimmt

**Cross-Family-Score (`subq-snap-latest`):** „Technische Präzision der
Spezifikation des lokalen Offline-Nano-Moderators" → **Score 1,17** auf der
Skala 0–4, entspricht Band **„3–4: implementierbar, aber mehrere kritische
Angaben fehlen"** (84,2 % Konfidenz).

`ENTERPRISE_BLUEPRINT.md` B.5 fordert: lokal, kein Netz, CPU-only, 4 vCPU,
abschaltbar, protokolliert. Das ist eine Anforderungsliste, kein
Betriebskonzept. Es fehlt:

| Fehlt | Warum es fehlt |
|---|---|
| **Modellgröße und -typ** | Ohne Parameterzahl keine Aussage über Speicher und Latenz. 4 vCPU neben App, Postgres und Redis ist eng. |
| **Latenzbudget** | Eine Chat-Nachricht darf nicht 3 s auf die Klassifikation warten. Was ist das Ziel — 50 ms? 200 ms? |
| **Durchsatz** | Wie viele Nachrichten pro Sekunde bei 500 MA? Ohne Zahl kein Sizing. |
| **CPU-Konkurrenz** | Was passiert, wenn der Moderator die CPU sättigt? Drosselung, Warteschlange oder Abbruch? |
| **Fehlerverhalten** | B.4 sagt „fail-closed" für DLP. Heißt das: Nachricht wird nicht zugestellt, wenn der Moderator ausfällt? Bei einem Chat, der dann unbenutzbar wird? |
| **Modell-Update-Prozess** | Wie kommen neue Gewichte ins Image? Signiertes Volume — aber wer signiert, und wie wird ein Update zurückgenommen? |
| **Evaluationsverfahren** | „Die Trefferquote wird gemessen" — aber gegen welchen Datensatz? Ohne ein Eval-Set ist die Trefferquote eine Behauptung. |
| **EU AI Act** | Ein KI-System, das Nachrichten von Beschäftigten klassifiziert und ausblendet, fällt in einen regulierten Bereich. Die Einordnung fehlt vollständig. |
| **Bias und Beschwerdeweg** | Ein Moderator, der Nachrichten bestimmter Personen häufiger markiert, ist ein arbeitsrechtliches Problem. Es braucht eine Einspruchsfunktion. |

**Empfehlung:** Der Nano-Moderator bleibt ein **Add-on hinter der Wand**,
nicht V1. Er wird erst gebaut, wenn der Chat läuft und ein Eval-Datensatz
existiert. Die Betriebsparameter werden in einem eigenen Dokument
spezifiziert, nicht in B.5.

---

### 2.8 P1 — RPO/RTO sind nicht zusagbar

**Cross-Family-Gate:** „Sind RPO ≤ 15 min / RTO ≤ 30 min ohne WAL-Archiv/PITR
und ohne `restore.sh` als vertraglich zusagbar einzustufen?" → **noul =
0,0016** (nein, mit 99,8 % Konfidenz).

Siehe §1.5. Der Ist-Wert ist **RPO 24 h / RTO 4 h**, dokumentiert in
`BACKUP_RUNBOOK.md:125` und
`BACKUP_ARCHIVING_POLICY.md:157-158`. Der Blueprint nennt 15 min / 30 min.
Diese Lücke ist nicht kosmetisch — sie ist eine Haftungsfrage.

**Zu entscheiden:**
1. Wird WAL-Archivierung gebaut? Wenn ja: `archive_command` in
   `docker-compose.server.yml`, `wal-g` oder `pgBackRest`, Aufbewahrung,
   Restore-Test auf einen Zeitpunkt 14 Minuten vor dem Ausfall.
2. Wird RPO/RTO vertraglich zugesagt? Wenn ja: der Restore-Test muss
   **standardmäßig an** sein (heute: `BACKUP_RESTORE_TEST=1` nötig,
   `zeiterfassung-backup.cron:12-14`), und er muss die Einhaltung messen und
   nachweisen.
3. `restore.sh` bauen — mit Prüfsumme, `alembic_version`-Abgleich,
   Audit-Chain-Verifikation und Zeitmessung. Die vorhandenen
   Restore-Test-Skripte sind die Vorlage; `restore.sh` ist die
   Produktionsvariante davon.
4. `data/exports/` und `data/backups/monthly/` in das Offsite-Set aufnehmen
   (`offsite_backup.sh:138-141` sichert heute nur Dump + Anker).

---

### 2.9 P1 — Die Freigabekette ist als V1 deklariert und gleichzeitig offen

**Cross-Family-Gate:** „Ist der Widerspruch, dass `SPEC_WALL.md` §1.1
Schichtmodelle, Freigabekette, Lizenzmodell, Artikel-Quelle und
Jahresarbeitszeitkonto als Kern-V1 deklariert, während
`ENTERPRISE_BLUEPRINT.md` §10.1 dieselben Punkte als blockierende offene
Entscheidungen führt, ein echtes Spezifikationsrisiko?" → **noul = 0,999**
(ja, mit 99,9 %).

Das ist der gravierendste Dokumentfehler: **Stage 3 würde gegen die
Spec-Wall bauen und bei jeder der fünf Fähigkeiten an eine offene Frage
stoßen.**

| Fähigkeit | `SPEC_WALL.md` §1.1 | `ENTERPRISE_BLUEPRINT.md` §10.1 | Tatsächlicher Stand |
|---|---|---|---|
| 2-/3-/4-Schichtmodelle | V1 | Frage 1, blockierend | **im Code entschieden** (§1.1) |
| Freigabekette | V1 | Frage 2, blockierend | nicht implementiert (P0-3) |
| Lizenz- & Kontentrennung | V1 | Frage 5, blockierend | Trennung real, Lizenz nicht vorhanden (§1.7) |
| Artikel-Quelle | (über S2) | Frage 4, blockierend | keine Artikel-Entität (P1-3) |
| Jahresarbeitszeitkonto | V1 | (über P1-10) | nur monatlich (§1.3) |

**Auflösung:** Die Spec-Wall ist ein **Zielbild für den Bauumfang**, kein
Reifegradversprechen. Sie sollte das auch so sagen. Und die fünf Fragen aus
§10.1 brauchen **Default-Empfehlungen**, damit Stage 3 bauen kann, ohne zu
warten — mit einem Vermerk, dass die Empfehlung gilt, solange der
Auftraggeber nicht widerspricht. Genau das liefert dieses Dokument in §5.

---

### 2.10 Security-Gegenprüfung: vier neue Befunde, davon zwei live

Stage 1 hat fünf P0-Befunde gefunden. Die Gegenprüfung hat alle fünf
verifiziert und **vier weitere** gefunden. Wichtig für die Priorisierung ist
die Unterscheidung **live** (Router registriert, ausnutzbar) vs. **latent**
(Router existiert, ist aber nicht gemountet — wird beim ersten Mount zu einem
Loch).

**Verifikation der fünf Stage-1-Befunde:**

| Befund | Urteil | Präzisierung |
|---|---|---|
| P0-1 DATEV-Export offen für `mitarbeiter` | **CONFIRMED** | `analytics_export.py:83`, Deps bei `:94-95` nur `get_current_user` + `get_current_tenant_id`; der Import bei `:16` zieht kein `require_*`. Tests prüfen nur 401 (`test_analytics_rbac.py:285-292`) |
| P0-2 `require_admin` schließt `kolonnenführer` ein | **CONFIRMED** | `core/auth.py:250` — `ADMIN_ROLES = ("admin", "kolonnenführer")`, durchgesetzt bei `:275-283`. **142 Aufrufstellen** von `Depends(require_admin)`. Nur `require_tenant_admin` (`:288-306`) schließt ihn aus |
| P0-3 Rollenkette fehlt | **PARTLY** | Die **Zustandsmaschine** existiert und wird in Reihenfolge erzwungen: `models/monatsabschluss.py:73-80` (`keine\|mitarbeiter\|vorgesetzt\|lohn`), `monatsabschluss_service.py:284-286`, `:305-308`, `:336-337`. Was fehlt, ist die **Rollentrennung**: Stufe 2 und 3 hängen beide an `require_admin` (`routers/monatsabschluesse.py:219`, `:285`) — **kein Vier-Augen**. `vier_augen_service.py:130` zeigt, wie es geht; der Monatsabschluss nutzt es nicht |
| P0-4 `ist_festgeschrieben` ungenutzt | **CONFIRMED, Wortlaut korrigiert** | Es ist **kein Modellfeld**, sondern ein Service-Helper: `monatsabschluss_service.py:352-356`. Repo-weit genau 2 Vorkommen: der Docstring (`models/monatsabschluss.py:14`) und die `def`. **Null Aufrufer, null Tests.** Das Modell trägt `festgeschrieben_am`/`festgeschrieben_von`, aber nichts liest sie als Wächter |
| P0-5 keine Mandantentrennung auf DB-Ebene | **PARTLY — Prämisse falsch** | RLS-SQL **existiert**: `backend/migrations/base_sql/20250116_002_rls_policies.sql:8-16` (9 Tabellen, 24 `CREATE POLICY`), `20250119_007_archive_schema.sql:135-138`, `migrations/2025_11_23_jugendschutz_tables.sql:163-177`. Es ist aber **wirkungslos**: (a) die Policies lesen `request.jwt.claims` bzw. `app.current_tenant_id`, und **nichts in `app/` setzt das jemals**; (b) **kein `FORCE ROW LEVEL SECURITY`** im ganzen Repo — die Owner-Rolle aus `backend/.env.example:30` umgeht jede Policy; (c) 9 Alt-Tabellen gegen ~60 Modelle, und alle 34 `migrations/versions/*` legen Tabellen ohne RLS an. Jedes Modell hat `tenant_id` — die Isolation ist reine Applikationsschicht |

#### P0-10 · LIVE — Laterale Privilegieneskalation über den Admin-Passwort-Reset

```
app/routers/auth.py:381-386
  @router.post("/admin/reset-password")
  current_user: TokenPayload = Depends(require_admin)   # = admin ODER kolonnenführer
```

Der einzige Schutz ist `target.rolle == "admin"` (`auth.py:411-424`). Ein
`kolonnenführer` kann damit das Passwort von `sachbearbeiter_lohn`,
`projektleiter` und `pruefer_readonly` setzen und sich als diese anmelden. Der
`token_version`-Bump wirft den echten Nutzer dabei still aus allen Sitzungen.

**Das macht P0-2 deutlich schwerer als in Stage 1 beschrieben.** Stage 1
nennt als Wirkung „ein Kolonnenführer kann Lohn-Daten exportieren". Die
tatsächliche Wirkung ist eine **vollständige Übernahmekette**: Kolonnenführer
→ Passwort-Reset → Login als `sachbearbeiter_lohn` → Lohn-Export. Und
`kolonnenführer` ist die Rolle, die auf der Baustelle am häufigsten vergeben
wird.

**Zielzustand:** `require_tenant_admin` statt `require_admin`; zusätzlich
Vier-Augen für das Zurücksetzen von Konten mit Lohn- oder Admin-Rechten; der
Reset darf nie ein Passwort setzen, das der Aufrufer kennt — der Empfänger
muss es beim ersten Login ändern.

#### P1-12 · LIVE — DSGVO-Breach-Register für jeden Mitarbeiter lesbar

```
app/routers/data_breach.py:75-82   GET /list      → get_current_user
app/routers/data_breach.py:125-131 GET /{id}     → get_current_user
```

Der Router ist registriert (`api/v1/api.py:192`). **Alle Schreibzugriffe**
hängen an `require_admin` (`:46, :149, :181, :204, :233`) — die Lesezugriffe
an nichts. Jeder Mitarbeiter eines Mandanten liest damit Pannenbeschreibungen,
betroffene Datenkategorien und Zeitachsen.

Das ist nicht nur ein Berechtigungsfehler, sondern ein **DSGVO-Fehler**: Die
Meldepflicht nach Art. 33 DSGVO und die Dokumentationspflicht nach Art. 33
Abs. 5 sind an den Verantwortlichen gerichtet, nicht an die Belegschaft. Ein
Mitarbeiter, der eine Datenpanne seines eigenen Arbeitsgebers im System
nachlesen kann, ist ein Meldevorfall eigener Art.

#### P1-13 · LIVE — Regieberichte: BOLA innerhalb des Mandanten

```
app/routers/regieberichte.py:121-133   GET /{bericht_id}   → get_current_user + _gate
app/routers/regieberichte.py:141       PUT /{bericht_id}
app/routers/regieberichte.py:186       POST /{bericht_id}/signieren
app/routers/regieberichte.py:235       GET /{bericht_id}/pdf
```

Der Router ist registriert (`api/v1/api.py:289`). Die Endpunkte sind
mandanten-, aber **nicht eigentümerskaliert**: `models/regiebericht.py:60` hat
`erstellt_von_user_id`, das nie geprüft wird. Jeder `mitarbeiter` kann einen
fremden Regiebericht lesen, ändern, **gegenzeichnen** und das PDF samt
gespeicherter Unterschrift (`unterschrift_png`, `regiebericht.py:87`) abrufen.

Ein Regiebericht ist ein Leistungsnachweis gegenüber dem Kunden. Eine
Unterschrift, die ein Unbeteiligter setzt, ist ein Urkundenproblem.

#### P0-11 · LATENT — MuSchG-Router: Cross-Tenant-IDOR auf Art.-9-Daten

```
app/routers/muschutz.py:55-68   GET /muschutz/profile/{employee_id}
    current_user = Depends(get_current_user)      # keine Rolle, kein Tenant
    profile = await service.get_profile(employee_id)   # ohne tenant_id
```

`app/services/muschg_service.py:132-150` (`check_work_restrictions`) und
`:518` (`get_compliance_status`) filtern **nur** nach `employee_id` und
`status` — **kein `tenant_id`**. Ein authentifizierter Nutzer **eines
beliebigen Mandanten** liest damit Schwangerschaftsprofile, Schutzfristen und
Arbeitsrestriktionen einer fremden Mitarbeiterin, sobald er die UUID kennt.
Das sind besondere Kategorien personenbezogener Daten nach **Art. 9 DSGVO**.

**Der Router ist zusätzlich kaputt:** `MuSchGService` (`muschg_service.py:49-687`)
hat **keine** Methode `get_profile` und **keine** `get_nursing_times`. Die
Aufrufe bei `muschutz.py:59` und `:111` erzeugen einen `AttributeError` → 500
bei jedem Aufruf.

**Warum das latent ist:** `muschutz` ist **nicht** in `api/v1/api.py`
registriert (dort stehen `data_breach` bei `:192` und `jarbschg` bei `:197`).
Der Router ist heute nicht erreichbar. Er wird zu einem live ausnutzbaren
Art.-9-Leck in dem Moment, in dem jemand ihn mountet — und das ist eine
Einzeiler-Änderung, die niemand als Sicherheitsentscheidung erkennt.

**Der Beweis, dass es auch anders geht:** Das Schwester-Modul JArbSchG hat
genau die richtige Wächterfunktion — `app/routers/jarbschg.py:32-50`
(`_ziel_employee_id`), mit einem Kommentar, der die Rechtslage benennt:

> „Tenant-Scoping allein reicht nicht: die JArbSchG-Daten enthalten
> Geburtsdatum, Altersgruppe, Restriktionen und Verstoesse Minderjaehriger
> (DSGVO Art. 9 - besondere Kategorie). Ein normaler Mitarbeiter darf nur
> seine eigenen Daten lesen, fremde nur der Mandanten-Admin."

**Empfehlung:** `muschutz` wird **entweder mit der JArbSchG-Wächterfunktion
gemountet oder gelöscht**. Es ist nicht vertretbar, einen kaputten Router mit
Art.-9-Daten unregistriert im Repository zu halten — das ist eine
Verwechslungsfalle für jeden späteren Entwickler.

#### P1-14 · LATENT — `/metrics/*` ohne jede Dependency

```
app/routers/metrics.py:12   GET /metrics/prometheus      — keine Dependency
app/routers/metrics.py:32   GET /metrics/security/summary — keine Dependency
app/routers/metrics.py:46   GET /metrics/security/events  — keine Dependency
```

Die Endpunkte liefern prozessglobale Security-Ereignisse inklusive
`tenant_id`, `user_id` und IP-Adressen **fremder Mandanten**
(`core/security_metrics.py:363-415`, `:448-458`). Sie stehen nicht in
`core/public_paths.py:17-58`, die Middleware (`core/middleware.py:145-160`)
verlangt also ein beliebiges gültiges JWT — jeder `mitarbeiter` genügt. Kein
Rate-Limit.

**Latent, weil `metrics` nicht registriert ist** — konsistent mit
`GAP_AUDIT.md` P2-2. Bei einem Mount ohne Rollenprüfung wird daraus ein
Mandantenleck plus Prometheus-Endpoint ohne Auth.

**Zielzustand:** `/metrics/prometheus` bleibt unauthentifiziert, aber nur
über eine Netzwerkgrenze erreichbar (nginx `allow`/`deny` auf die
Monitoring-IP). `/metrics/security/*` gehört hinter `require_tenant_admin`.

#### Weitere Befunde (P2)

| # | Befund | Beleg |
|---|---|---|
| P2-14 | **Kein Rate-Limit und kein Fehlversuchszähler beim MFA-Login.** Alle fünf MFA-Routen ohne `@limiter.limit`; `mfa_service.py:131-145`, `:148-167` führen keinen Zähler. Unbegrenztes TOTP-/Recovery-Code-Raten gegen ein 5-Minuten-Token. | `routers/mfa.py:198`, `:217` |
| P2-15 | **`sync.py` baut pro Request einen neuen Redis-Client** (`redis.from_url`) → Verbindungs-/FD-Erschöpfung. Zusätzlich ohne Rate-Limit. | `routers/sync.py:28-33`, `:37-215` |
| P2-16 | **Tokens in `localStorage`** — Access- und Refresh-Token, dokumentierter XSS-Trade-off. Der langlebige Monitor-Geräte-Token ebenfalls. | `frontend/src/services/tokenStorage.ts:16-25`, `pages/MonitorPage.tsx:25,106` |
| P2-17 | **Kein Vier-Augen im Monatsabschluss.** Stufe 2 und 3 beide `require_admin`; `monatsabschluss_service.py:293-322`, `:325-350` akzeptieren jeden `geprueft_von`/`festgeschrieben_von`. Eine Person kann alle drei Stufen für den eigenen Monat fahren. | `routers/monatsabschluesse.py:219`, `:285` |
| P2-18 | **Irreführende Compliance-Aussage.** `routers/archive.py:164` dokumentiert „Tenant-Isolation via RLS" für einen Pfad, der keine hat. | `routers/archive.py:164` |
| P2-19 | **`X-Tenant-ID` wird auf jeder Antwort zurückgespiegelt** und ist per CORS für JS lesbar. | `core/middleware.py:206-208`, `main.py:72` |
| P2-20 | **Demo-Login ist ein vollständiger Auth-Bypass, wenn das Flag kippt.** `POST /auth/demo-login` stellt Tokens für jede Rolle inkl. `admin` ohne Zugangsdaten aus; einziger Schutz ist `settings.DEMO_MODE` (Default `False`, `core/config.py:101`), und der Pfad steht in `PUBLIC_PATHS`. | `routers/auth.py:117-155`, `core/public_paths.py:51` |

**Konsequenz für S0:** Die vier live-Befunde (P0-10, P1-12, P1-13) und die
beiden latenten (P0-11, P1-14) gehören in S0 oder S1 — vor jedem
Kundengespräch. P0-10 ist ein Einzeiler (`require_admin` →
`require_tenant_admin` an einer Stelle) mit maximaler Wirkung.

---

### 2.11 P2 — Weitere Spezifikationslücken

**a) AT/CH in V1, aber kein abweichendes Arbeitszeitrecht.**
`SPEC_WALL.md` §1.1 verspricht „Feiertage 16 Bundesländer + AT/CH, pro
Standort auflösbar". `ENTERPRISE_BLUEPRINT.md` §10.1 Frage 7 schließt
abweichendes Arbeitszeitrecht aus. Das ist vertretbar — Feiertage sind nicht
Arbeitszeitrecht —, aber es muss **explizit** stehen, sonst erwartet ein
Schweizer Kunde mehr. Und: der Feiertagskalender für AT/CH muss gepflegt
werden. Wer pflegt ihn, und wie werden Änderungen eingespielt?

**b) Audit-Kette vs. Anonymisierung.** `ENTERPRISE_BLUEPRINT.md` B.3 will
`audit_log.user_id` bei DSGVO-Löschung auf `NULL` setzen und die Hash-Chain
trotzdem verifizierbar halten. **Das ist nur möglich, wenn `user_id` nicht
Teil des Hash-Inputs ist** — oder wenn ein pseudonymisierter Ersatzwert
(`user_hash`) im Hash steht und der Klartext nur außerhalb der Kette liegt.
Das ist zu spezifizieren, bevor die Anonymisierung gebaut wird. Sonst bricht
die erste Löschung die Kette.

**c) `ON DELETE RESTRICT` vs. DSGVO-Löschung.** `SPEC_WALL.md` §2 Haken 1
schreibt `ON DELETE RESTRICT` für alle Fremdschlüssel auf Kern-Tabellen vor.
`ENTERPRISE_BLUEPRINT.md` B.3 verlangt DSGVO-Löschung. Beides zusammen
erzwingt **Anonymisierung statt Löschung** — das ist richtig, muss aber
gesagt werden. Die Lösch-Pipeline muss einen Anonymisierungsmodus haben, und
der muss im Audit-Log von einer echten Löschung unterscheidbar sein.

**d) OpenAPI-Prüfung ist tautologisch.** `ENTERPRISE_BLUEPRINT.md` D.2 will
die OpenAPI-Spezifikation „automatisch aus dem Code generiert, als Datei im
Repository abgelegt und in CI gegen die Implementierung geprüft". Wenn die
Spezifikation aus dem Code generiert wird, ist die CI-Prüfung eine Prüfung
des Codes gegen sich selbst. Sinnvoll ist nur: **eine handgepflegte
Vertragsdatei**, die in CI gegen den generierten Code geprüft wird. Sonst
erkennt die Prüfung nur veraltete Dateien, nie Vertragsbrüche.

**e) Zwei Wege zum selben Lohnformat.** `GAP_AUDIT.md` P0-1 zeigt es:
`/analytics/export/datev` und `/lohn-export/*` liefern dasselbe Format über
zwei Pfade, nur einer ist abgesichert. `SPEC_WALL.md` §4 nennt einen
„Parallele-Wege-Wächter" — er existiert nicht. Das ist die eigentliche
Ursache von P0-1, und der Wächter ist die richtige Antwort. Er muss
mindestens prüfen: kein zweiter Endpunkt mit Lohnformat, kein zweiter Weg
zu `MitarbeiterKennzahlen`, kein Export-Pfad ohne Rollenprüfung.

**f) Sizing ist ungeprüft.** `ENTERPRISE_BLUEPRINT.md` F.3: 4 vCPU / 8–16 GB
für 100–500 MA, ein Mandant pro Instanz. Kein Lasttest. Bei 500 MA mit
10 Jahren Historie, Partitionierung, Volltextsuche, Redis, Postgres und
optionalem Moderator ist das eng. **Vor einer Zusage messen.**

**g) Das Antwortzeit-Ziel „Mehrjahres-Suche < 1 s" ist ungeprüft.** Bei
2,5 Mio. Zeilen (der Wert, den `DATA_MODEL.md` §11 selbst nennt) ohne
Partitionierung ist das nicht belastbar.

---

## 3. Lücken-Veto aus Kundensicht

Der Test: Was fällt einem Kunden auf, der das System mit einer
Wettbewerbslösung vergleicht? „Fehlt" heißt hier: fehlt für den
Produktivbetrieb, nicht fehlt als Feature.

### 3.1 Handwerk, 20 Mitarbeitende

| # | Was fehlt | Warum es auffällt | Beleg |
|---|---|---|---|
| 1 | **Foto und Aufmaß auf der Baustelle** | Jede Handwerks-App hat das. Ein Regiebericht ohne Foto ist im Streitfall wertlos. | `aussendienst.py:110-114` — nur Freitext „Fotos #12-#15" |
| 2 | **Maschinen-Stundensätze** | Der Tiefbauer rechnet über Maschinenstunden ab. Ohne Satz ist die Nachkalkulation leer. | `maschine.py:25-58` — keine Kostenspalte |
| 3 | **Offline-Stempelung mit richtiger Zeit** | Im Keller, im Neubau, auf dem Land: Stempeln geht — aber die Zeit ist falsch. | §1.6, P0-8 |
| 4 | **Material im Regiebericht** | Material ist ein Kostenblock. `P1-3`: keine Artikel-Entität. | `GAP_AUDIT.md` P1-3 |
| 5 | **Mitarbeiter anlegen** | Ein 20-MA-Betrieb kann keine Mitarbeiter über die Oberfläche anlegen — nur per Skript. | `GAP_AUDIT.md` P1-2 |
| 6 | **Stundenkonto in der Oberfläche** | Der Handwerker will wissen, wie viele Überstunden er hat. Es gibt keine Seite dafür. | `grep arbeitszeitkonto frontend/src` → 0 Treffer |
| 7 | **Bundesland-Feiertag im Cockpit** | NRW vs. Bayern: der Feiertag wird im Frontend mit lokalem Default geraten. | `GAP_AUDIT.md` P1-9 |

**Was der Handwerkskunde positiv sieht:** Kolonnen, Regiebericht mit
PDF + Unterschrift in der Datenbank, GAEB-Import, digitale Kundenabnahme,
Stundenzettel. Das ist ein echtes Fundament — die Lücken liegen in der
Bewertung (Maschinen, Material, Fotos) und in der Zeitrichtigkeit.

### 3.2 Büro / Agentur, 15 Mitarbeitende

| # | Was fehlt | Warum es auffällt |
|---|---|---|
| 1 | **Gleitzeitkonto mit Übertrag und Kappung** | Jede Bürolösung hat das. `arbeitszeitkonto.py` ist monatlich, ohne Übertrag, ohne Kappung, ohne Verfall. |
| 2 | **Jahresauswertung** | „Wie viele Stunden hat die Agentur 2026 auf Projekt X gebucht?" — nicht vorhanden (`ENTERPRISE_BLUEPRINT.md` E.4). |
| 3 | **Projekt-/Kostenstellenauswertung** | Agenturen rechnen nach Projekt ab. Ohne `Projektphase` und `Abteilung` (P1-3) gibt es keine Kostenstellen. |
| 4 | **Urlaubsplanung im Team** | `urlaubskonto.py` hat das Jahresmodell, aber keine Team-Übersicht, keine Konfliktprüfung. |
| 5 | **Freigabekette** | Bei 15 MA will der Inhaber nicht jede Stempelung selbst freigeben — er braucht eine Kette. P0-3: existiert nicht. |

**Was der Bürokunde positiv sieht:** Die Freigabekette ist geplant, der
Roh↔Bearbeitet-Schalter ist ein echter Differenzierer, die Audit-Kette ist
solide.

### 3.3 Industrie / Produktion, 500 Mitarbeitende

| # | Was fehlt | Warum es auffällt |
|---|---|---|
| 1 | **Jahresarbeitszeitkonto** | Bei Vollkonti ist das Konto das zentrale Steuerungsinstrument. Nur monatlich vorhanden, ohne Übertrag, Kappung, Verfall. §1.3 |
| 2 | **§3b-Zuschläge im Lohnlauf** | Schichtarbeit ohne Zuschläge ist nicht abrechenbar. §1.2, §1.4 — Engine vorhanden, Export ohne Zuschläge. |
| 3 | **Lohnarten-Mapping für SAP** | SAP hat eigene Lohnarten. Ohne Mapping braucht der Kunde einen Connector — der Differenzierer ist dahin. §2.1 |
| 4 | **Storno-Delta nach Monatsfreigabe** | Bei 500 MA gibt es jeden Monat Korrekturen nach dem Lohnlauf. Ohne Delta-Semantik ist die Lohn-Pull-API unbenutzbar. §2.1 |
| 5 | **Betriebsrat-Rolle und Mitbestimmungsdoku** | Ohne das rollt kein 500-MA-Betrieb aus. §2.3 — fehlt vollständig. |
| 6 | **Abteilungen und Kostenstellen** | 500 MA ohne Abteilungsentität (P1-3). Jede Auswertung ist nach Kolonne statt nach Kostenstelle. |
| 7 | **Betriebsprüfungs-Export** | Der Prüfer braucht Z1/Z2/Z3-Zugriff nach § 147 AO. §2.4 — nicht spezifiziert. |
| 8 | **Mandantentrennung auf DB-Ebene** | P0-5. Bei 500 MA ist ein Mandantenleck ein Meldevorfall. |

**Was der Industriekunde positiv sieht:** Schichtzyklus mit
`gruppen_offset`, Zuschlagsengine mit §3b-Kaskade, ArbZG-Prüfung mit
Verstoßmeldungen, MuSchG/JArbSchG-Modelle, Vier-Augen-Muster, Audit-Kette mit
Verifikation. Das ist mehr, als die meisten Wettbewerber haben — es ist nur
nicht verdrahtet.

### 3.4 Kleinbetrieb, 3 Mitarbeitende

| # | Was fehlt | Warum es auffällt |
|---|---|---|
| 1 | **Einrichtung ohne Fachwissen** | `branchen.py` hat 5 Presets, aber die Modul-Flags sind kosmetisch (`tenant.py:342-344`). Ein 3-MA-Betrieb bekommt dieselbe Komplexität wie ein 500-MA-Betrieb, nur ausgeblendet. |
| 2 | **Preis für 3 MA** | Das Lizenzmodell existiert nicht (§1.7). Ohne Lizenzzählung kein Einstiegspreis. |
| 3 | **Lohn-Export ohne Lohnbüro** | Ein Kleinbetrieb hat kein Lohnbüro. Er braucht eine fertige DATEV-Datei — und die hat heute zwei Fehler (§1.4). |

**Was der Kleinbetrieb positiv sieht:** Das Preset `einzelbetrieb` existiert,
die Stempeluhr ist einfach, die Trennung Verwaltung/Stempeln ist sauber.

---

## 4. Was die Spezifikation an Wettbewerbsvorteil verschenkt

`ENTERPRISE_BLUEPRINT.md` §1.1 nennt den Kern „ungewöhnlich gut". Das ist
richtig. Vier Dinge sind vorhanden und **nicht** in den Dokumenten erwähnt —
sie sind verkaufsfähig und werden nicht verkauft:

| Vorhanden | Beleg | Warum es ein Differenzierer ist |
|---|---|---|
| **§3b-EStG-Engine mit Kaskade** | `sfn_3b.py:224-241` | Kein Wettbewerber in der Liste rechnet §3b Abs. 5 minutenexakt. |
| **MuSchG + JArbSchG-Modelle** | `app/models/muschutz.py` (16 KB), `jugendschutz.py` (16 KB) | Mutterschutz und Jugendschutz sind Rechtspflichten, die viele Zeiterfassungen nicht abbilden. |
| **Audit-Kette mit Verifikation im Restore-Test** | `server_restore_test.sh:121-132` | Ein Backup, das seine eigene Integrität prüft, ist selten. |
| **Schichtzyklus mit Gruppen-Offset** | `schichtplan.py:210-219` | Echte Wechselschicht-Rotation statt Schichtplan-Bastelei. |

**Empfehlung:** Diese vier in `ENTERPRISE_BLUEPRINT.md` §1.1 aufnehmen. Sie
kosten nichts und sind der stärkste Teil des Verkaufsgesprächs.

---

## 5. Default-Empfehlungen für die 8 offenen Entscheidungen (§10.1)

Stage 1 hat diese Fragen als blockierend markiert. Stage 3 darf nicht warten.
Hier sind praxistaugliche Defaults mit Begründung — **gültig, solange der
Auftraggeber nicht widerspricht.**

### Frage 1 · Schichtmodelle

**Empfehlung:** Die Frage ist **im Code entschieden** und wird gestrichen.
Verbleibende Festlegungen:
- `muster` bleibt ein Run-Length-String; ein Wochen-Token wird **nicht**
  ergänzt (Wochenwechsel über 14-Tage-Zyklen ist ausreichend und vermeidet
  einen zweiten Parser).
- Die vier `SCHICHTARTEN` bleiben hart kodiert; eine Erweiterung ist ein
  Modul-Haken, kein Kern-Umbau.
- Mitarbeiter→Zyklus-Zuordnung bleibt über `SchichtGruppe`; eine
  Direktzuordnung wird **nicht** gebaut (YAGNI — Kolonnen sind der
  Handwerksfall).
- Der 500-Bug (`SchichtZyklusFehler` → 500) wird in S0 gefixt.

**Begründung:** Der bestehende Mechanismus deckt Wechselschicht, rollierende
Wochen und Dauernachtschicht ab. Ein Umbau wäre Aufwand ohne Nutzen.

### Frage 2 · Rollenkette

**Empfehlung:** **Drei Stufen**, wie in `RBAC_MATRIX.md` §2.1 vorgeschlagen —
mit einer Präzisierung, die dort fehlt:

| Stufe | Rolle | Darf | Darf nicht |
|---|---|---|---|
| 1 | `stempel_pruefer` | Stempelungen prüfen, Korrekturen **vorschlagen** | nichts entscheiden, nichts freigeben |
| 2 | `freigeber` | Korrekturen und Stundenzettel **entscheiden**, Monat Stufe 2 abschließen | Monat festschreiben, Lohn-Export |
| 3 | `lohn_uebertraeger` | Monat **festschreiben**, Lohn-Export-Läufe auslösen | Festschreibung aufheben |

**Zurücknehmen:** Nur die **eigene** Stufe, nur solange die **nächste** Stufe
noch nicht erreicht ist. Eine Entscheidung der Stufe 3 (Festschreibung) kann
nur über die Vier-Augen-Wiedereröffnung aufgehoben werden — und die erzeugt
ein Delta (§2.1), keine Änderung an der Periode.

**Begründung gegen den Wettbewerb:** Clockodo und 123erfasst haben
zweistufige Freigaben (Mitarbeiter bestätigt, Chef gibt frei). Die
Dreistufigkeit mit getrenntem Lohn-Überträger ist die Antwort auf die
Betriebsprüfung — sie trennt, wer die Zeit **sieht**, von dem, wer sie
**auszahlt**. Personio hat das für den HR-Bereich, im Handwerk niemand.

**Zusatz:** Eine vierte Stufe für Konzerne (Konzern-Freigabe über
Mandantengrenzen) wird **nicht** gebaut — das ist ein Modul-Haken.

### Frage 3 · Abteilung vs. Kolonne

**Empfehlung:** **Kolonne = Teilmenge einer Abteilung.** Ein Mitarbeiter hat
genau eine Abteilung, kann in mehreren Kolonnen sein.

**Begründung:** Die Abteilung ist die Kostenstellen-Dimension (Lohn,
Auswertung, Berechtigung). Die Kolonne ist die Einsatz-Dimension
(Schichtplan, Baustelle, Chat). Eine Kolonne ohne Abteilung wäre eine
Kostenstelle ohne Zuordnung — das gibt es in keiner Buchhaltung. Und die
Kaskade ist eindeutig: `Abteilung → Kolonne → Mitarbeiter`.

**Praxisbezug:** Der Handwerksbetrieb hat eine Abteilung „Montage" mit drei
Kolonnen. Der Industriebetrieb hat 20 Abteilungen mit je 2–6 Kolonnen. Beide
Fälle funktionieren mit demselben Modell.

### Frage 4 · Artikel-Quelle

**Empfehlung:** **Import als Standard, Pflege als Ergänzung.** Jeder Artikel
hat eine `external_id`; das führende System ist der ERP-Sync.

**Begründung:** Ein Handwerksbetrieb mit 3.000 Artikeln pflegt sie nicht in
der Zeiterfassung. Aber ein Kleinbetrieb ohne ERP braucht eine
Möglichkeit, 20 Artikel anzulegen. Beides, mit klarer Vorrangregel: **Bei
Konflikt gewinnt das führende System**, und ein Artikel mit `external_id`
kann in TimeStamps nicht geändert werden (nur Anzeige). Das verhindert die
zwei Wahrheiten, die P0-1 erzeugt haben.

**Wettbewerb:** 123erfasst und Plancraft haben beide eine Artikelverwaltung
mit GAEB-Anbindung. Ohne Artikel ist der Regiebericht eine Arbeitszeitliste,
keine Leistungsabrechnung.

### Frage 5 · Lizenzmodell

**Empfehlung:** **Benannte Nutzer, personengebunden.** Kein Kontingent.

**Begründung:** 123erfasst bindet an Personen und funktioniert. Ein Kontingent
erzeugt die Frage „wer hat die Lizenz gerade?" — und die Antwort ist bei einer
Betriebsprüfung relevant. Personengebunden ist außerdem prüfbar: die
Lizenzzahl ist eine Abfrage, keine Schätzung.

**Präzisierung, die in keinem Dokument steht:**
- Eine Lizenz wird **nicht** automatisch freigegeben, wenn ein Konto
  deaktiviert wird (sonst umgeht Deaktivieren/Reaktivieren die Zählung).
  Freigabe ist eine explizite, protokollierte Verwaltungsaktion.
- Ein Konto im Langzeiturlaub oder in Elternzeit **hält** seine Lizenz.
- Die Zählung erfolgt **beim Anlegen** und **beim Login**, nicht beim Lesen
  (P6 — der Kunde kann aussteigen).
- Ein **Überschreiten** ist ein weicher Zustand: Das Anlegen schlägt mit
  402 fehl, bestehende Konten funktionieren weiter. Kein automatisches
  Abschalten — das wäre ein Produktionsausfall wegen einer Rechnung.

### Frage 6 · Team-Chat und Nano-Moderator

**Empfehlung:** **Chat = Modul hinter der Wand. Moderator = Add-on im
Chat-Modul. Beides nicht V1.**

**Begründung:** Der Chat ist marktkonform (Craftnote, Plancraft, 123erfasst
haben ihn), aber er ist kein Zeiterfassungs-Kern. Ein Kunde, der
„Zeiterfassung" bestellt, erwartet keinen Chat. Der Moderator ist zusätzlich
unterbestimmt (§2.7) und braucht ein Eval-Set, das erst entstehen kann, wenn
der Chat läuft.

**Reihenfolge:** Chat (S8) → Eval-Datensatz aus dem Betrieb → Moderator
(S9). Nicht parallel.

### Frage 7 · Auslandsbaustelle

**Empfehlung:** **Nur Zeitzone und Auslandszuschlag.** Kein abweichendes
Arbeitszeitrecht.

**Begründung:** Das ist eine Rechts- und Haftungsfrage, keine
Konfigurationsfrage. Ein Kunde, der in der Schweiz oder Österreich
arbeitet, braucht eine eigene Rechtsberatung — nicht eine
Zeiterfassungs-Konfiguration, die ihm suggeriert, sie sei ausreichend.

**Präzisierung:** Zeitzone je Standort (nicht je Mandant), Feiertagskalender
je Standort, Auslandszuschlag als Lohnart mit Mandantenkonfiguration. Die
ArbZG-Prüfung läuft weiter nach deutschem Recht — das muss in der Oberfläche
sichtbar sein, sonst wird ein Schweizer Einsatz falsch geprüft.

**Konsequenz für `SPEC_WALL.md` §1.1:** „AT/CH" ist auf **Feiertage**
beschränkt, nicht auf Arbeitszeitrecht. Das ist dort zu präzisieren.

### Frage 8 · Letzter Admin

**Empfehlung:** **Notfallzugang über den Plattform-Betreiber**, mit
Vier-Augen, Protokollierung und einem für den Kunden sichtbaren Audit-Eintrag.

**Begründung:** Jede andere Lösung ist entweder unsicher (ein
Hintertür-Zugang) oder blockierend (der Kunde sperrt sich aus). Der
Plattform-Betreiber ist die externe Vertrauensbasis, die §2.6 ohnehin
braucht. Der Ablauf:
1. Kunde stellt einen Notfallantrag über einen verifizierten Kanal
   (Geschäftsführer-Kontakt, nicht der gesperrte Account).
2. Plattform-Betreiber prüft die Identität außerhalb des Systems.
3. Zwei Berechtigte des Plattform-Betreibers geben frei (Vier-Augen).
4. Der Zugang wird zeitlich begrenzt (z. B. 4 Stunden), protokolliert und im
   Audit-Log des Kunden ausgewiesen.
5. Der Kunde wird über jeden Schritt informiert.

**Das ist die einzige Antwort, die „technisch nicht umgehbar" mit „der
Mandant darf sich nicht aussperren" vereint.**

---

## 6. Korrekturen und Ergänzungen zu den Stage-1-Dokumenten

Die folgenden Punkte werden direkt in die bestehenden Dokumente nachgezogen
(alle unter `docs/`). Die vollständige Liste steht in den Dateien selbst;
hier die Zusammenfassung.

### 6.1 `ENTERPRISE_BLUEPRINT.md`

| Stelle | Änderung |
|---|---|
| §1.1 „Was da ist" | **Ergänzt:** §3b-EStG-Engine, MuSchG/JArbSchG-Modelle, Schichtzyklus mit Gruppen-Offset, Audit-Verifikation im Restore-Test (§4) |
| §5 C.1 Rollentabelle | **Korrigiert:** `kolonnenführer` aus der Verwaltungs-Lizenz entfernt — er ist Feld-Rolle mit Stempel-Lizenz. Rollenmenge an `RBAC_MATRIX.md` §1.1 angeglichen (8 Rollen, 6 Bestand + 3 neu − 1 Migration) |
| §4 B.5 Nano-Moderator | **Ergänzt:** Verweis auf die fehlenden Betriebsparameter; Einordnung als Add-on hinter der Wand, nicht V1 |
| §4 B.6 Admin-Sperre | **Korrigiert:** „technisch nicht umgehbar" in vier Stufen aufgelöst (Applikation, Datenbank, Nachweisbarkeit, Erkennbarkeit) mit ehrlicher Grenze |
| §6 D.2 OpenAPI | **Korrigiert:** handgepflegte Vertragsdatei statt generierter — sonst ist die CI-Prüfung tautologisch |
| §6 D.4 Lohn-Pull-API | **Ergänzt:** Verweis auf Lohnarten-Mapping und Delta-Semantik (§2.1) |
| §8 F.3 DR | **Korrigiert:** Ist-Wert RPO 24 h / RTO 4 h benannt; Zielwerte als Ziele markiert; `data/exports/` ins Offsite-Set |
| §10.1 | **Ersetzt:** 8 Fragen mit Default-Empfehlungen aus §5; Frage 1 als entschieden markiert |
| **Neu** | §13 Verweis auf dieses Dokument |

### 6.2 `DATA_MODEL.md`

| Stelle | Änderung |
|---|---|
| §3.1 `Jahresarbeitszeitkonto` | **Geschärft:** `jahr`, `uebertrag_vormonat`, `uebertrag_vorjahr`, `kappung_stunden`, `verfall_am`, `ausgezahlt_stunden`, `abgegolten_am` — mit Verweis auf das `urlaubskonto`-Muster als Vorlage |
| §3.2 `Schichtmodell` | **Korrigiert:** Verweis auf den existierenden `SchichtZyklus`; die Entität heißt `SchichtZyklus`, nicht `Schichtmodell` |
| **Neu** §3.4 `ZuschlagSatz` + `ZuschlagBerechnung` | §3b-EStG-Entitäten mit Grundlohn, Grundlohnbegrenzung, zwei Nachtfenstern, Persistenz |
| **Neu** §3.5 `LohnartMapping` | Mandantenkonfigurierbares Mapping Zeitart → Lohnart des Zielsystems |
| **Neu** §3.6 `PayrollDelta` | Storno-Delta-Buchung mit `bezug_periode`, `delta_stunden`, `ist_delta` |
| §8.1 RLS | **Ergänzt:** `SET LOCAL`-Strategie, Pooling, `BYPASSRLS` für Migrationen, Testaktivierung |
| §11 Offene Fragen | **Beantwortet:** 8 Fragen mit Defaults |

### 6.3 `OPENAPI_CONTRACT.md`

| Stelle | Änderung |
|---|---|
| §4.1 Endpunkte | **Ergänzt:** `GET /payroll/periods/{id}/deltas`, `GET /payroll/periods/{id}/lohnarten` |
| §4.3 Antwortkörper | **Ergänzt:** `version`, `ist_delta`, `bezug_periode`, `lohnarten_mapping_id`, `grundlohn_stunde`, `zuschlaege` |
| **Neu** §4.5 Lohnarten-Mapping | Endpunkt, Semantik, Konfliktverhalten |
| **Neu** §4.6 Delta-Semantik | Storno-Delta nach Monatsfreigabe, Webhook `payroll.period.delta_created` |
| §4.4 Webhooks | **Ergänzt:** `payroll.period.delta_created` in die Event-Liste |

### 6.4 `SPEC_WALL.md`

| Stelle | Änderung |
|---|---|
| §1.1 Zeile 58 | **Korrigiert:** „8 Rollen (6 heute + 3 neu − 1 Migration)" statt „8 Rollen"; die Spec-Wall ist ein Bauumfang, kein Reifegradversprechen |
| §1.1 Feiertage | **Präzisiert:** AT/CH auf Feiertage beschränkt, kein abweichendes Arbeitszeitrecht |
| §1.2 | **Ergänzt:** Nano-Moderator ist Add-on im Chat-Modul, nicht Teil des Chat-Moduls |
| §8 Offene Entscheidungen | **Beantwortet:** 7 Fragen mit Defaults |

### 6.5 `RBAC_MATRIX.md`

| Stelle | Änderung |
|---|---|
| §1.1 | **Ergänzt:** `betriebsrat_readonly` als neunte Rolle (aggregiert, ohne Einzelleistungsbezug) — §2.3 |
| §3.3 Lohn und Export | **Ergänzt:** `payroll:read_approved` schließt Deltas ein; ein Lohn-Überträger darf keine Korrektur entscheiden |
| §6 Offene Fragen | **Beantwortet:** 6 Fragen mit Defaults |

### 6.6 `GAP_AUDIT.md`

| Stelle | Änderung |
|---|---|
| §1 P0 | **Ergänzt um sechs Befunde:** P0-6 DATEV-Doppelzählung, P0-7 §3b-Lohnarten nicht emittiert, P0-8 Offline-Stempel mit Server-Timestamp, P0-9 CRDT-Stack ist toter Code, P0-10 Laterale Eskalation über Admin-Passwort-Reset (live), P0-11 MuSchG Cross-Tenant-IDOR auf Art.-9-Daten (latent) |
| §1 P0-5 | **Präzisiert:** RLS-SQL existiert in `backend/migrations/base_sql/`, ist aber wirkungslos — `request.jwt.claims` wird nie gesetzt, kein `FORCE ROW LEVEL SECURITY`, 9 Alt-Tabellen gegen ~60 Modelle |
| §1 P0-4 | **Präzisiert:** `ist_festgeschrieben` ist ein Service-Helper, kein Modellfeld; `festgeschrieben_am`/`festgeschrieben_von` existieren, werden aber von keinem Wächter gelesen |
| §1 P0-3 | **Präzisiert:** Die Zustandsmaschine existiert und wird erzwungen; es fehlt die Rollentrennung und das Vier-Augen zwischen Stufe 2 und 3 |
| §2 P1 | **Ergänzt um vier Befunde:** P1-12 DSGVO-Breach-Register für alle lesbar (live), P1-13 Regiebericht-BOLA inkl. Unterschrift (live), P1-14 `/metrics/security/*` ohne Dependency (latent), P1-15 Maschinen ohne Stundensatz |
| §2 P1-8 | **Korrigiert:** Es gibt kein Lizenzmodell, auch kein unfertiges — `subscription_tier` hat keinen Leser, `max_users` keinen Aufrufer |
| §2 P1-10 | **Präzisiert:** Monatliches Konto ohne `jahr`, ohne Übertrag, ohne Kappung, ohne Verfall, ohne UI; `ueberstunden_kumuliert` im DSGVO-Export hart auf 0 |
| §3 P2 | **Ergänzt um sieben Befunde:** P2-14 MFA ohne Rate-Limit und Fehlversuchszähler, P2-15 Redis-Client pro Request, P2-16 Tokens in `localStorage`, P2-17 kein Vier-Augen im Monatsabschluss, P2-18 irreführende RLS-Dokumentation, P2-19 `X-Tenant-ID`-Echo, P2-20 Demo-Login als Auth-Bypass |
| §5 „Fehlende Module" | **Ergänzt:** Foto/Aufmaß fehlt vollständig (nur Freitextfeld); Maschinen-Stundensatz fehlt; „Bau" und „Handwerk" sind ein einziges Preset |
| §7 Maßnahmenreihenfolge | **Angepasst:** Lohn-Pfad vor ERP-Sync, weil der Lohn-Pfad der Abrechnungspfad ist; P0-10 als Einzeiler mit maximaler Wirkung in S0 |

---

## 7. Was Stage 3 zuerst bauen muss

Die Reihenfolge aus `ENTERPRISE_BLUEPRINT.md` §9 ist grundsätzlich richtig
(S0 Stopfen → S1 Fundament → …). Drei Korrekturen:

**1. Der Lohn-Pfad kommt vor dem ERP-Sync.** Der Lohn-Pfad ist der
Abrechnungspfad — ein Fehler dort ist ein Abrechnungsfehler. Der ERP-Sync
ist ein Komfortgewinn. P0-6 und P0-7 gehören in **S0**, nicht in eine spätere
Stufe.

**2. Die Delta-Semantik wird vor der Lohn-Pull-API gebaut.** Wer die
Pull-API baut, ohne die Delta-Semantik entschieden zu haben, baut eine
Dateiauslieferung, die beim ersten Korrekturfall nach Monatsfreigabe
versagt.

**3. Die Mitbestimmungs-Dokumentation ist ein Liefergegenstand, kein
Feature.** Sie wird parallel zu S1 geschrieben und ist Voraussetzung für
jeden Kunden mit Betriebsrat.

**Konkret für S0 (erweitert):**

| # | Maßnahme | Beleg |
|---|---|---|
| 1 | `require_admin` auf `MitarbeiterRolle.ADMIN` verengen | `app/core/auth.py:250` |
| 2 | `/analytics/export/datev` an die Lohn-Kette binden (403 für Feld-Rollen) | `app/routers/analytics_export.py:83` |
| 3 | `ist_festgeschrieben` in Stempel-, Korrektur-, Klon- und Buchungspfad prüfen | `app/services/monatsabschluss_service.py:352` — heute 0 Aufrufer |
| 4 | CORS verengen, `--forwarded-allow-ips` korrigieren | `GAP_AUDIT.md` P2-4 |
| 5 | **DATEV-Doppelzählung beheben** | `app/services/datev_export.py:77-85` |
| 6 | **§3b-Lohnarten emittieren oder entfernen** | `app/services/datev_export.py:37-40` |
| 7 | **Offline-Stempel mit `erfasst_am` + `empfangen_am`** | `app/routers/zeiterfassung_secure.py:93-95`, `frontend/src/offline/outbox.ts:19` |
| 8 | `SchichtZyklusFehler` → `SchichtplanFehler` | `app/services/schichtzyklus_engine.py:55-58` |
| 9 | `rolle IS NULL` migrieren oder ausschließen | `app/models/mitarbeiter.py:288-290` |
| 10 | `darf_stempeln()` als einzige Quelle nutzen | `app/models/rollen.py:50-58` |
| 11 | **`/auth/admin/reset-password` auf `require_tenant_admin` heben** | `app/routers/auth.py:381-386` — P0-10, Einzeiler |
| 12 | **Breach-Register-Lesezugriff auf `require_admin` heben** | `app/routers/data_breach.py:75`, `:125` — P1-12 |
| 13 | **Regiebericht-Eigentümerprüfung** (`erstellt_von_user_id`) | `app/routers/regieberichte.py:121`, `:141`, `:186`, `:235` — P1-13 |
| 14 | **`muschutz` mit JArbSchG-Wächter mounten oder löschen** | `app/routers/muschutz.py:55-68` — P0-11, latent |
| 15 | **`/metrics/security/*` hinter `require_tenant_admin`** | `app/routers/metrics.py:32`, `:46` — P1-14, latent |
| 16 | **Vier-Augen im Monatsabschluss Stufe 2/3** | `app/routers/monatsabschluesse.py:219`, `:285` — P2-17 |

---

## 8. Verifikation dieses Dokuments

**Was geprüft wurde:**
- Jede Code-Aussage ist mit Datei und Zeilennummer belegt und wurde durch
  drei unabhängige Explore-Läufe gegen `zeitralle/backend/app/` und
  `zeitralle/frontend/src/` verifiziert.
- Die Lohn-Pfad-Aussagen (P0-6, P0-7) wurden zusätzlich manuell
  nachgeprüft: `datev_export.py:77-85` gegen `analytics_auswertung.py:211-222`.
- Der Cross-Family-Gegen-Audit lief über `subq-snap-latest` mit 10
  kalibrierten Fragen (7 `noul`, 3 `score`), 41.853 Input-Tokens, 0
  Output-Tokens.
- Die Widersprüche zwischen den Dokumenten wurden durch Zitatvergleich
  geprüft, nicht durch Zusammenfassung.

**Was nicht geprüft wurde:**
- Laufzeitverhalten — kein Code wurde ausgeführt.
- Performance-Aussagen — keine Messung.
- Rechtliche Würdigung — dieses Dokument benennt Rechtsfragen, beantwortet
  sie nicht. §3b EStG, § 87 BetrVG, § 26 BDSG und GoBD brauchen eine
  anwaltliche oder steuerberaterliche Prüfung.
- Die Marktaussagen stammen aus `COMPETITOR_BENCHMARK.md` und wurden nicht
  erneut abgerufen.

**Bekannte Grenze des Cross-Family-Audits:** `subq_analyze_paths`
(`subq-savant-1.4`) hat sein gesamtes `max_tokens`-Budget von 16.384 Tokens
im Reasoning verbraucht und **leer** zurückgegeben
(`empty_content_reasoning_exhausted`, 155 s Latenz). Der Lauf ist als
Beleg dokumentiert, nicht als Ergebnis. Die kalibrierten `subq_snap`-Gates
sind deshalb die belastbare Cross-Family-Quelle — sie liefern
Wahrscheinlichkeiten, keine Prosa.

**Status:** Dieses Dokument ist ein **Veto mit Bauauftrag**, kein
Implementierungsplan. Es ersetzt `ENTERPRISE_BLUEPRINT.md` §10.1 durch
entscheidbare Defaults und ergänzt `GAP_AUDIT.md` um vier P0-Befunde. Die
Reihenfolge steht in §7.

---

## 9. Final-Veto-Urteil

### `NEEDS_BLUEPRINT_PATCH`

**Begründung:**

Stage 1 hat 70 % des Bauplans richtig gelegt. Die Architektur-Prinzipien
(Zwei Säulen, fail-closed für Sicherheit, Rohdaten heilig, ein Vertrag) sind
tragfähig und besser als bei den meisten Wettbewerbern. Der Kern im Code ist
tatsächlich ungewöhnlich gut — die Audit-Kette, die Stempel-Trennung per
DB-CHECK, der Schichtzyklus und die §3b-Engine sind echte Substanz.

Aber: **sechs P0-Befunde sind unentdeckt geblieben** — vier im Lohn- und
Offline-Pfad, zwei im Security-Pfad. Zwei davon (P0-6 Doppelzählung, P0-7
fehlende §3b-Lohnarten) liegen im Abrechnungspfad: Ein System, das Lohndaten
falsch exportiert, ist kein Zeiterfassungssystem, sondern ein Haftungsfall.
Einer (P0-10) ist eine **vollständige Übernahmekette** über den
Admin-Passwort-Reset. Stage 3 darf nicht beginnen, bevor P0-6, P0-7 und
P0-10 behoben sind.

Dazu kommen drei Spezifikationslücken, die Stage 3 blockieren würden:
Lohnarten-Mapping und Storno-Delta-Buchung (größter Blocker), §3b EStG im
Blueprint (der Code hat eine Engine, die der Blueprint nicht kennt), und
Betriebsrat-Mitbestimmung (ohne die rollt kein 500-MA-Betrieb aus).

**Was `NEEDS_BLUEPRINT_PATCH` konkret heißt:**

| # | Bedingung für `GO_FOR_TANGO_REVIEW` | Betroffen |
|---|---|---|
| 1 | P0-6 und P0-7 behoben oder als S0-Pflicht mit Test benannt | `datev_export.py` |
| 2 | P0-10 behoben — `/auth/admin/reset-password` auf `require_tenant_admin` | `auth.py:381-386` |
| 3 | Lohnarten-Mapping und Delta-Semantik in `DATA_MODEL.md` und `OPENAPI_CONTRACT.md` spezifiziert | §2.1 |
| 4 | §3b EStG im Blueprint verankert, mit Grundlohn und Grundlohnbegrenzung | §2.2 |
| 5 | Mitbestimmungs-Dokumentation und `betriebsrat_readonly` spezifiziert | §2.3 |
| 6 | Die 8 offenen Entscheidungen aus §10.1 durch Defaults ersetzt | §5 |
| 7 | P0-8 (Offline-Stempel) als S0-Pflicht benannt | §1.6 |
| 8 | P0-11 und P1-14 (latente Router) gemountet-mit-Wächter oder gelöscht | §2.10 |
| 9 | RPO/RTO entweder technisch erreicht oder vertraglich zurückgenommen | §2.8 |

**Nach diesen neun Punkten: `GO_FOR_TANGO_REVIEW`.** Die Architektur trägt.
Die Lücken sind scharf umrissen und in S0/S1 zu schließen.

**Was dieses Dokument nicht tut:** Es ändert keinen Code. Alle Nachträge
liegen unter `docs/`.
