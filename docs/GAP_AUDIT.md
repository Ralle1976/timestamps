# Gap-Audit — Ist-Stand `main @ 9fc9a15` gegen Enterprise-Zielbild

> **Basis:** `main @ 9fc9a15` · **Erhebung:** 2026-12-09 · **Methode:** statische
> Code-Analyse (Backend 74 Router / 60 Models / 129 Services / 34 Migrationen /
> ~1.967 Tests; Frontend 323 Quelldateien / 43 Pages / 181 Tests), ergänzt um
> Wettbewerbsabgleich (`docs/COMPETITOR_BENCHMARK.md`).
>
> **Alle Pfade sind relativ zum Repository-Root.** Zeilenangaben beziehen sich
> auf den erhobenen Stand und können nach späteren Änderungen abweichen.
>
> **Lesehilfe:** Dieses Dokument ist eine ehrliche Bestandsaufnahme, keine
> Abwertung. Das Fundament ist ungewöhnlich gut. Die Lücken liegen fast
> ausschließlich in Autorisierung, Stammdaten-Management und Betriebsreife.

---

## 0. Bewertung in einem Satz

Der **Rohdaten-Kern trägt**: unveränderliche Stempelungen, GoBD-Storno, Audit-
Hash-Chain, Korrektur-Workflow, Rollen-/Stempel-Trennung und Lohn-Export-Lauf
sind belastbar und besser als bei den meisten Wettbewerbern. **Enterprise-
reif ist das System nicht**, weil drei Säulen fehlen: eine durchgesetzte
Rollenkette, ein Stammdaten-Management für Mitarbeiter/Artikel/Abteilungen und
eine Betriebsreife (Mandantentrennung auf DB-Ebene, CI-Gates, toter Code).

> **Stage-2-Ergänzung (2026-12-09):** Die Cross-Family-Gegenprüfung hat alle
> fünf P0-Befunde verifiziert und **sechs weitere P0-Befunde** gefunden
> (P0-6 bis P0-11). Zwei liegen im **Abrechnungspfad** — der DATEV-Export
> zählt Stunden doppelt (P0-6) und emittiert die definierten §3b-Lohnarten
> nicht (P0-7). Einer ist eine **vollständige Übernahmekette** über den
> Admin-Passwort-Reset (P0-10). Einer ist ein **Cross-Tenant-IDOR auf
> Art.-9-Daten**, das beim nächsten Mount live wird (P0-11).
>
> Vollständige Analyse mit Kunden- und Wettbewerbssicht:
> `docs/BLUEPRINT_EGM_VETO.md`.

---

## 1. Kritische Befunde (P0 — vor jedem Enterprise-Einsatz zu beheben)

### P0-1 · DATEV-Lohnartenexport ist für `mitarbeiter` offen (kein 403)

**Schweregrad:** kritisch · **Kategorie:** Autorisierung · **GoBD-/DSGVO-relevant:** ja

Der Endpunkt `GET /analytics/export/datev` ist nur an `get_current_user`
gebunden — es gibt **keine** Rollenprüfung im Router und keine im Service, die
den Export als Lohn-Format für Feld-Rollen sperrt.

```
app/routers/analytics_export.py:83-98
  @router.get("/datev")
  current_user = Depends(get_current_user)      # nur: gültiges Token + aktiver Mitarbeiter
  tenant_id    = Depends(get_current_tenant_id)
```

Der Service scopt **die Datenmenge** korrekt nach Rolle, aber er prüft nicht
die **Berechtigung für das Format**:

```
app/services/analytics_service.py:104-115   _darf_mitarbeiter_sehen()
app/services/analytics_service.py:177-178  else-Zweig → nur eigene Zeile
```

**Konkrete Wirkung:** Ein Benutzer mit Rolle `mitarbeiter` erhält **HTTP 200**
und einen DATEV-Lohnarten-CSV **seiner eigenen** Arbeitszeit. Das ist kein
Fremddaten-Leak — die Mandanten- und Eigenscope-Grenze hält —, aber es ist
eine **Format-Autorisierungslücke**: Lohnarten-Nummern, Zuschlagslogik und
Lohnstruktur sind Lohnbüro-Wissen und sollen für Stempel-Konten nicht
erreichbar sein.

**Gegenprobe im Testbestand:** `tests/unit/test_analytics_rbac.py:285-304`
prüft nur „401 ohne Token" und „Security-Header gesetzt" — **nicht** die Rolle.
Die Lücke ist also nicht durch Tests abgedeckt.

**Geforderter Zielzustand:** `mitarbeiter` und `pruefer_readonly` erhalten
**403**; der DATEV-Button wird im UI ausgeblendet. Eigene CSV-/PDF-Exporte
bleiben für Mitarbeiter erlaubt.

**Betroffene Endpunkte (alle drei nur `get_current_user`):**

| Endpunkt | Datei:Zeile | Rolle heute | Rolle Ziel |
|---|---|---|---|
| `/analytics/export/csv` | `app/routers/analytics_export.py:52` | jeder | jeder (eigener Scope) |
| `/analytics/export/datev` | `app/routers/analytics_export.py:83` | jeder | **nur Lohn-Kette** |
| `/analytics/export/pdf` | `app/routers/analytics_export.py:124` | jeder | jeder (eigener Scope) |

**Wichtig:** Die korrekte Absicherung der **Lohn-Export-Läufe** ist bereits
vorhanden — `/lohn-export/*` hängt an `require_admin`
(`app/routers/lohn_export.py:106-355`), `/datev/upload` an
`require_tenant_admin` (`app/routers/datev.py:176`). Die Lücke besteht
ausschließlich im **Analytics-Export-Pfad**, der ein zweiter, paralleler
DATEV-Weg ist. Das ist die eigentliche Ursache: **zwei Wege zum selben
Lohnformat, nur einer ist abgesichert.**

---

### P0-2 · `require_admin` schließt die Feldrolle `kolonnenführer` ein

**Schweregrad:** kritisch · **Kategorie:** Autorisierung

```
app/core/auth.py:250
  ADMIN_ROLES = ("admin", "kolonnenführer")
app/core/auth.py:253  require_admin()
```

`kolonnenführer` ist laut Rollenmodell eine **Feld-Rolle** mit Stempel-Zugang
(`app/models/rollen.py:33-36`, `STANDARD_STEMPEL_ROLES`). Über `require_admin`
erbt sie trotzdem Zugriff auf:

- Lohn-Export-Läufe (`app/routers/lohn_export.py:106-355`)
- Monatsabschluss Stufe 2 und 3 (`app/routers/monatsabschluesse.py:219,285`)
- Korrektur-Entscheidung (`app/routers/korrekturen_entscheidung.py:102`)
- Stundenzettel-Freigabe (`app/routers/stundenzettel_entscheidung.py:38`)
- Audit-Log (`app/routers/audit.py:80-330`)
- GoBD-Export-Jobs (`app/api/v1/endpoints/export.py:58-262`)

**Wirkung:** Ein Kolonnenführer auf der Baustelle kann Lohn-Daten des gesamten
Mandanten exportieren und Monatsabschlüsse festschreiben. Das ist genau die
Rollenvermischung, die der Markt bei allen Wettbewerbern als „Büro vs.
Baustelle" preislich trennt (siehe `COMPETITOR_BENCHMARK.md` §1, Punkt 2) —
hier ist sie technisch nicht gezogen.

**Zielzustand:** `require_admin` wird auf `MitarbeiterRolle.ADMIN` verengt;
Kolonnenführer-Rechte werden als eigenes, explizites Rechtemodell geführt.

---

### P0-3 · Die Rollenkette Prüfer → Freigeber → Lohn existiert nicht und ist invertiert

**Schweregrad:** kritisch · **Kategorie:** Autorisierung · **Prozess-relevant:** ja

Es gibt **keine** Rolle `freigeber`, keine `lohn`-Rolle und kein
Stufen-Modell, das eine Kette *Stempel-Prüfer → Freigeber → Lohn-Überträger*
abbildet. `verwaltung` ist kein Rollenwert, sondern ein Sammelbegriff
(`app/models/rollen.py:24-31`).

**Die Inversion im Detail:**

| Rolle | Soll laut Rollenmodell | Darf heute Lohn-Export? | Beleg |
|---|---|---|---|
| `admin` | Verwaltung | ja | `require_admin` |
| `kolonnenführer` | **Feld-Rolle** | **ja** (falsch) | `require_admin` enthält sie |
| `sachbearbeiter_lohn` | **Lohn-Verantwortlicher** | **nein** (falsch) | fällt nicht unter `require_admin` |
| `projektleiter` | Verwaltung | nein | fällt nicht unter `require_admin` |
| `pruefer_readonly` | Prüfer | nein (Schreibblock) | `app/core/auth.py:203-217` |

`app/models/rollen.py:11-21` definiert die sechs Rollen;
`BACKOFFICE_ROLES` (`:24-31`) gruppiert die vier Verwaltungsrollen korrekt —
aber `require_admin` in `app/core/auth.py:250` benutzt eine **eigene,
abweichende** Rollenliste. Zwei Wahrheiten über dieselbe Rollenmenge.

**Einziger echter Vier-Augen-Mechanismus heute:**
`app/models/vier_augen.py:30-40` mit DB-Constraint „Anforderer ≠ Freigeber"
(`:126-133`) für die Aktionen `sammel_storno`, `export_wiedereroeffnung`,
`satz_aenderung`, `dsgvo_anonymisierung`, `mfa_reset`. Das ist ein guter
Ansatz — aber er deckt nur fünf Einzelaktionen ab, nicht den Freigabeprozess.

---

### P0-4 · Monats-Festschreibung wird nicht durchgesetzt

**Schweregrad:** kritisch · **Kategorie:** GoBD · **Betriebsprüfungs-relevant:** ja

```
app/services/monatsabschluss_service.py:352   ist_festgeschrieben
```

Die Funktion existiert, hat aber **keinen Aufrufer in `app/`**. Der
3-Stufen-Monatsabschluss (`keine` → `mitarbeiter` → `vorgesetzt` → `lohn`,
`app/models/monatsabschluss.py:33-107`) kann also durchlaufen werden, ohne
dass danach eine Schreibsperre greift.

**Wirkung:** Nach Stufe `lohn` kann weiter gestempelt, korrigiert und geklont
werden. Ein festgeschriebener Monat ist damit **nicht** festgeschrieben. Bei
einer Betriebsprüfung ist genau das die Frage, die gestellt wird — und die
Antwort wäre heute „nein".

**Zielzustand:** `ist_festgeschrieben` wird im Stempel-, Korrektur-, Klon- und
Buchungspfad als harte Vorbedingung geprüft (403 mit Grund), nicht als
nachträgliche Prüfung.

---

### P0-5 · Keine Mandantentrennung auf Datenbankebene

**Schweregrad:** kritisch · **Kategorie:** Isolation · **DSGVO-relevant:** ja

```
app/db/database.py                 kein RLS, kein SET LOCAL
tests/security/test_rls_isolation.py:27   komplett geskippt
```

Mandantentrennung existiert ausschließlich auf **Applikationsebene** (jede
Query filtert `tenant_id`). Ein Fehler in einem Router — ein vergessener
Filter in einer neuen Query — bedeutet Mandantenleck, und es gibt keine
zweite Verteidigungslinie, die es verhindert.

**Zielzustand:** PostgreSQL Row-Level-Security mit `SET LOCAL app.tenant_id`
pro Transaktion, plus aktivierte RLS-Tests in CI.

---

### P0-6 · DATEV-Lohnartenexport zählt Nacht-/Sonntags-/Feiertagsstunden doppelt

**Schweregrad:** kritisch · **Kategorie:** Lohnabrechnung · **GoBD-relevant:** ja

```
app/services/datev_export.py:77-85
  def _lohnarten_zeilen(k, zeitraum_label):
      arbeits_stunden = k.ist_stunden - k.urlaub_stunden - k.krank_stunden
      return [
          (LOHNART_NORMALSTUNDEN,    arbeits_stunden),     # 1000
          (LOHNART_UEBERSTUNDEN,     k.saldo_stunden),     # 1001
          (LOHNART_NACHTSTUNDEN,     k.nacht_stunden),     # 1010
          (LOHNART_SONNTAGSSTUNDEN,  k.sonntag_stunden),   # 1020
          (LOHNART_FEIERTAGSSTUNDEN, k.feiertag_stunden),  # 1030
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
1020 und 1030 kommen obendrauf. Bei 160 h Ist mit 20 h Nachtanteil bucht der
Export 160 h (1000) + 20 h (1010) = **180 h**. Eine Sonntagsnachtschicht
landet in 1000, 1010 **und** 1020 — dreifach.

**Zielzustand:** Entweder 1000 als Rest definieren
(`ist − urlaub − krank − nacht − sonntag − feiertag`, mit
Überlappungsbereinigung Nacht∩Sonntag∩Feiertag), oder 1010/1020/1030 als
reine Zuschlagsbasis kennzeichnen und nicht als Stunden buchen. Die
Überlappungsarithmetik gehört einmal zentral nach
`analytics_auswertung.py`, nicht in den Export.

---

### P0-7 · §3b-Lohnarten sind definiert, werden aber nie emittiert

**Schweregrad:** kritisch · **Kategorie:** Lohnabrechnung · **Steuer-relevant:** ja

```
app/services/datev_export.py:37-40
  LOHNART_SFN_NACHT       = "1040"   # §3b Abs. 1: 20:00-04:00, max. 25 %
  LOHNART_SFN_SAMSTAG     = "1050"   # §3b Abs. 4 (Mandanten-Entscheid)
  LOHNART_SFN_VORFEIERTAG = "1060"   # Vor Feiertagen
  LOHNART_WECHSELSCHICHT  = "1070"   # §3b Abs. 1 S. 1 Nr. 2, BMF 24.2.1998
```

`grep -rn "LOHNART_SFN" app/` findet nur die Konstantendefinitionen und das
Bezeichnungs-Dict (`datev_export.py:37-40`, `:48-51`) — **keine Verwendung
in `_lohnarten_zeilen` oder anderswo**. Die vier §3b-Lohnarten sind toter
Code.

**Zwei weitere Defekte im selben Export:**

1. **Kein Geldbetrag.** Die Mengeneinheit ist immer `"STD"`
   (`datev_export.py:108-116`). Es gibt keinen Stundensatz, keinen Grundlohn,
   keinen Betrag. Für §3b-Zuschläge ist der Grundlohn zwingend (Prozentsatz ×
   Grundlohn, gedeckelt auf 50 €/h nach §3b Abs. 2 S. 3 EStG) — er ist im
   Export nicht enthalten und im Modell nicht vorhanden.
2. **Falsches Nachtfenster für §3b.** Der Export speist 1010/1020/1030 aus
   `analytics_auswertung`, also aus dem **ArbZG-Fenster 23:00–06:00**
   (`app/services/zeit_auswertung.py:19-21`). Die §3b-Engine rechnet
   **20:00–04:00** (`app/services/sfn_3b.py:33-34`). Wer die §3b-Lohnarten
   später aus `analytics_auswertung` statt aus `sfn_3b` speist, baut den
   Fehler in die Zuschlagslogik ein. Beide Fenster müssen getrennt geführt
   werden.

**Kontext:** Eine §3b-Engine **existiert** (`app/services/sfn_3b.py`) und
rechnet minutenexakt inklusive §3b-Abs.-5-Kaskade — sie ist aber
plan-basiert statt ist-basiert, rechnet keine Beträge, persistiert nichts und
ist an keinen Lohnweg angebunden. Siehe `docs/BLUEPRINT_EGM_VETO.md` §1.2.

**Zielzustand:** §3b-Lohnarten emittieren (mit Grundlohn und 50-€-Deckel)
oder die Konstanten entfernen. Beides ist besser als der jetzige Zustand.

---

### P0-8 · Offline-Stempelungen bekommen den Zeitstempel des Nachspielens

**Schweregrad:** kritisch · **Kategorie:** Korrektheit · **GoBD-relevant:** ja

```
app/routers/zeiterfassung_secure.py:93-95
  Server-seitiger Timestamp (Client kann nicht manipulieren).
```

Die Outbox speichert zwar `createdAt` (`frontend/src/offline/outbox.ts:19`),
aber dieses Feld geht **nicht** als Stempelzeit in den Request. Der Server
setzt `now()`.

**Wirkung:** Ein Handwerker, der um 06:30 im Funkloch stempelt und um 12:00
Netz hat, bekommt eine Stempelung um **12:00**. Bei einem ganzen Team im
Kellergeschoss oder auf einer abgelegenen Baustelle sind das Stunden, die
falsch sind — und sie sind **fälschungssicher falsch**, weil der
Server-Timestamp bewusst nicht manipulierbar ist.

Das ist genau der Fall, für den Offline-Fähigkeit gebaut wird. Die
Offline-Queue ist damit nicht nur unvollständig (3 Operationen: `clockin`,
`update_notiz`, `delete`, `outbox.ts:10`), sondern in ihrer Kernfunktion
falsch.

**Zielzustand:** Die Outbox führt `erfasst_am` (Gerätezeit mit
Zeitzonen-Offset und Geräte-ID) mit. Der Server übernimmt `erfasst_am` als
Stempelzeit, speichert `empfangen_am` als Serverzeit parallel und weist die
Differenz als **Nachbuchung** im Audit-Log aus — mit Plausibilitätsgrenzen
(z. B. max. 24 h Rückdatierung, sonst Korrekturantrag statt Direktbuchung).
GoBD verlangt beides: die tatsächliche Erfassungszeit und die
Nachvollziehbarkeit der Nacherfassung.

---

### P0-9 · Der CRDT-/Sync-Stack ist toter Code

**Schweregrad:** hoch · **Kategorie:** toter Code · **Bezug:** P2-2, P2-9

| Was | Beleg |
|---|---|
| Modell mit Lamport + Vector Clock | `app/models/crdt.py:74-75` |
| Konfliktstrategien LWW / MANUAL_REQUIRED | `app/models/crdt.py:50-51` |
| Router mit 7 Endpunkten | `app/routers/sync.py:25`, `:36, :83, :106, :151, :174, :190, :214` |
| **Nicht registriert** | `app/api/v1/api.py` enthält kein `sync`-Include |
| **Nicht importiert** | `app/models/__init__.py` importiert `crdt` nicht |
| **Tabellen existieren nicht** | `grep -rl "sync_queue" migrations/` → kein Treffer |
| **Eigene `Base`-Klasse** | `crdt.py:31` — getrennt von `app/db/database.py:24` |
| Service ist eine Simulation | `app/services/sync_service.py:223-255` — „Simuliert das Abrufen des aktuellen Server-Zustands" |
| `resolve_conflict_lww` ohne Aufrufer | `sync_service.py:198-212` |

Der Stack wird nur von Tests referenziert (`test_sync_ownership.py:17`,
`test_sync_api.py`, `test_sync_status.py`). Ein Frontend, das `/sync`
aufruft, bekommt 404.

**Wirkung:** Es gibt **keine** Offline-Konfliktlösung. Das Frontend hat eine
eigene IndexedDB-Outbox (`frontend/src/offline/outbox.ts`), die bei 409/422
nur `status='conflict'` setzt — der Nutzer muss die Operation **verwerfen**
(`offline/syncEngine.ts:43-52`). Kein Merge, keine feldweise Auflösung.

**Zielzustand:** Entscheiden: den CRDT-Stack anbinden (inklusive Migration
und Registrierung) oder löschen. Ein halbfertiger Sync-Stack mit eigener
`Base`-Klasse ist eine Verwechslungsfalle.

---

### P0-10 · Laterale Privilegieneskalation über den Admin-Passwort-Reset

**Schweregrad:** kritisch · **Kategorie:** Autorisierung · **Bezug:** P0-2

```
app/routers/auth.py:381-386
  @router.post("/admin/reset-password")
  current_user: TokenPayload = Depends(require_admin)   # = admin ODER kolonnenführer
```

Der einzige Schutz ist `target.rolle == "admin"` (`auth.py:411-424`). Ein
`kolonnenführer` kann damit das Passwort von `sachbearbeiter_lohn`,
`projektleiter` und `pruefer_readonly` setzen und sich als diese anmelden.
Der `token_version`-Bump wirft den echten Nutzer dabei still aus allen
Sitzungen.

**Das macht P0-2 deutlich schwerer als oben beschrieben.** P0-2 nennt als
Wirkung „ein Kolonnenführer kann Lohn-Daten exportieren". Die tatsächliche
Wirkung ist eine **vollständige Übernahmekette**: Kolonnenführer →
Passwort-Reset → Login als `sachbearbeiter_lohn` → Lohn-Export. Und
`kolonnenführer` ist die Rolle, die auf der Baustelle am häufigsten vergeben
wird.

**Zielzustand:** `require_tenant_admin` statt `require_admin`; zusätzlich
Vier-Augen für das Zurücksetzen von Konten mit Lohn- oder Admin-Rechten; der
Reset darf nie ein Passwort setzen, das der Aufrufer kennt — der Empfänger
muss es beim ersten Login ändern.

---

### P0-11 · MuSchG-Router: Cross-Tenant-IDOR auf Art.-9-Daten (latent)

**Schweregrad:** kritisch (latent) · **Kategorie:** Autorisierung · **DSGVO-relevant:** ja (Art. 9)

```
app/routers/muschutz.py:55-68   GET /muschutz/profile/{employee_id}
    current_user = Depends(get_current_user)          # keine Rolle, kein Tenant
    profile = await service.get_profile(employee_id)   # ohne tenant_id
```

`app/services/muschg_service.py:132-150` (`check_work_restrictions`) und
`:518` (`get_compliance_status`) filtern **nur** nach `employee_id` und
`status` — **kein `tenant_id`**. Ein authentifizierter Nutzer **eines
beliebigen Mandanten** liest damit Schwangerschaftsprofile, Schutzfristen und
Arbeitsrestriktionen einer fremden Mitarbeiterin, sobald er die UUID kennt.
Das sind besondere Kategorien personenbezogener Daten nach Art. 9 DSGVO.

**Der Router ist zusätzlich kaputt:** `MuSchGService`
(`muschg_service.py:49-687`) hat **keine** Methode `get_profile` und keine
`get_nursing_times`. Die Aufrufe bei `muschutz.py:59` und `:111` erzeugen
einen `AttributeError` → 500 bei jedem Aufruf.

**Warum das latent ist:** `muschutz` ist **nicht** in `app/api/v1/api.py`
registriert (dort stehen `data_breach` bei `:192` und `jarbschg` bei `:197`).
Der Router ist heute nicht erreichbar. Er wird zu einem live ausnutzbaren
Art.-9-Leck in dem Moment, in dem jemand ihn mountet — eine Einzeiler-Änderung,
die niemand als Sicherheitsentscheidung erkennt.

**Der Beweis, dass es auch anders geht:** Das Schwester-Modul JArbSchG hat
genau die richtige Wächterfunktion — `app/routers/jarbschg.py:32-50`
(`_ziel_employee_id`), mit einem Kommentar, der die Rechtslage benennt:
„Tenant-Scoping allein reicht nicht: die JArbSchG-Daten enthalten Geburtsdatum,
Altersgruppe, Restriktionen und Verstoesse Minderjaehriger (DSGVO Art. 9 -
besondere Kategorie)."

**Zielzustand:** `muschutz` wird **entweder mit der JArbSchG-Wächterfunktion
gemountet oder gelöscht**. Einen kaputten Router mit Art.-9-Daten
unregistriert im Repository zu halten, ist eine Verwechslungsfalle.

---

## 2. Hohe Befunde (P1 — vor dem ersten Großkunden zu beheben)

### P1-1 · Backoffice-Rollen sind im Analytics-Scope blind

`app/services/analytics_service.py:104-115` und `:177-178` prüfen nur auf die
String-Literale `"admin"` und `"kolonnenführer"`. Die vier Verwaltungsrollen
aus `app/models/rollen.py:24-31` (`projektleiter`, `sachbearbeiter_lohn`,
`pruefer_readonly`) fallen in den `else`-Zweig und sehen **nur sich selbst**.

**Wirkung, dreifach:**

| Rolle | Erwartung | Ist |
|---|---|---|
| `projektleiter` | Projektauswertung des Teams | nur eigene Zeile |
| `sachbearbeiter_lohn` | Lohnvorbereitung für alle | nur eigene Zeile |
| `pruefer_readonly` | Prüfung des Mandanten | nur eigene Zeile |

Die Rollen sind also **funktional wertlos**: Ein Prüfer, der nur sich selbst
prüfen kann, ist kein Prüfer. Ein Lohn-Sachbearbeiter, der nur seine eigenen
Stunden sieht, kann keine Löhne vorbereiten.

**Ursache:** Die Rollenlogik im Analytics-Service ist älter als das
6-Rollen-Modell aus MS 11 und wurde nicht nachgezogen. Sie vergleicht
String-Literale statt das Enum und statt `ist_backoffice_rolle()`
(`app/models/rollen.py:53-56`) zu benutzen.

---

### P1-2 · Keine Mitarbeiter-CRUD-API

Mitarbeiter können **nur per Skript** angelegt werden:

```
scripts/seed_admin.py:72
scripts/e2e_user.py:63
```

Es gibt keinen `MitarbeiterService`, kein `MitarbeiterRepo` und keinen
Mitarbeiter-Router. Mitarbeiter werden in Routern direkt per ORM angefasst.

**Wirkung:** Ein Kunde mit 300 Mitarbeitenden kann diese nicht selbst
anlegen, ändern oder deaktivieren. Das ist der erste Handgriff nach der
Vertragsunterschrift — und er ist nicht möglich. Zusätzlich fehlt damit die
Grundlage für den geforderten **bidirektionalen ERP-Sync** (Baustein D), der
`MitarbeiterService` als gemeinsamen internen Service voraussetzt.

---

### P1-3 · Keine Artikel-/Material-Entität, keine Abteilung, keine Projektphase

| Fehlende Entität | Heutiger Ersatz | Beleg |
|---|---|---|
| **Artikel / Material** | Freitextfeld `material_notiz` | `app/models/regiebericht.py:76`, `app/models/aussendienst.py:111` |
| **Abteilung** | Freitextfeld `mitarbeiter.abteilung` | `app/models/mitarbeiter.py:102` |
| **Projektphase** | — | nicht vorhanden |

**Wirkung für die Handwerks-Zielgruppe:** Regieberichte können Material nicht
als Positionen mit Artikelnummer, Menge und Preis abbilden. Der Wettbewerb
bietet das durchgehend (123erfasst „Material/Leistungen/Tagelohn", Craftnote
„IDS-Connect/DATANORM", Hero „Lagerverwaltung" — siehe
`COMPETITOR_BENCHMARK.md` §2). Ohne Artikel ist Säule B nicht verkäuflich.

**Wirkung für die Rollenkette:** Ohne Abteilung als Entität kann eine
Freigabekette nicht an Abteilungsleitern aufgehängt werden — sie hängt dann
weiter an Einzelpersonen.

---

### P1-4 · GPS-Consent ohne Widerrufs- und Einsichts-API

```
app/models/gps_consent.py:23-100          Modell vorhanden (Zweck, consent_given,
                                          gegeben_am, widerrufen_am, IP, User-Agent)
app/repositories/gps_consent_repo.py      Repository vorhanden
app/routers/zeiterfassung_secure.py:160-173   einzige Schreibstelle: beim Stempeln
```

Es gibt **keinen Router** und **keinen Endpunkt** für:
- Widerruf der Einwilligung
- Einsicht durch die betroffene Person (Art. 15 DSGVO)
- Übersicht für die Verwaltung

Das Modell kann den Widerruf abbilden (`widerrufen_am`, `is_active`) — aber
niemand kann ihn auslösen. **Das ist eine DSGVO-Lücke mit Frist**, nicht nur
ein fehlendes Feature: Eine Einwilligung, die nicht widerrufen werden kann,
ist keine wirksame Einwilligung.

---

### P1-5 · Keine Rollenprüfung in Außendienst und Regieberichten

```
app/routers/aussendienst.py:44-148     alle Endpunkte nur get_current_user
```

Der Docstring `app/routers/aussendienst.py:6-8` beschreibt LISTE-Regeln
(„L = Lesen, I = Insert, S = Status, T = Teilen, E = Export"), aber der Router
setzt sie **nicht** durch. Gleiches Muster wie P0-1: Die Absicht ist
dokumentiert, die Durchsetzung fehlt.

**Positiv:** Storno in Regieberichten ist korrekt an `require_admin` gebunden
(`app/routers/regieberichte.py:263-271`).

---

### P1-6 · Vier-Augen-Wiedereröffnung ist ein Gutschein ohne Konsument

```
app/services/vier_augen_service.py:178-181   aktion "export_wiedereroeffnung"
```

Die Aktion existiert im Modell und kann angefordert und freigegeben werden —
aber es gibt keinen Code, der die Freigabe auswertet und einen Monat wieder
öffnet. Zusammen mit P0-4 (Festschreibung wird nicht durchgesetzt) ist die
Wiedereröffnung damit gegenstandslos: Es gibt nichts zu öffnen.

---

### P1-7 · ERP-Sync: Idempotenz nur halb, keine Maschinen-Authentifizierung

**Vorhanden (Aufträge):**

```
app/models/auftrag.py:101-113     extern_quelle + extern_id mit Unique-Index
app/services/auftrag_inbound.py:96 idempotenter Upsert je (extern_quelle, extern_id)
app/routers/integrations.py:35-90 POST /integrations/orders/sync, retry-sicher
```

Das ist ein gutes Muster — für Aufträge.

**Fehlt:**

| Fähigkeit | Status | Beleg |
|---|---|---|
| `external_id`/`external_system` für **Mitarbeiter** | fehlt | Suche über `app/` nach `external_id`, `external_system`, `fremdsystem`, `erp_`, `sap_`, `sync_id` → nur `extern_id`/`extern_quelle` in `auftrag.py` |
| `external_id` für **Artikel** | fehlt | Artikel existiert nicht |
| **Idempotency-Key-Header** | fehlt | keine Header-Behandlung |
| **ETag / If-Match** | fehlt | keine optimistische Concurrency |
| **OAuth-Scopes** (`orders:write`, `employees:sync`) | fehlt | Inbound läuft über ein **Admin-JWT**; `app/routers/integrations.py:9-11` sagt explizit „kein eigenes API-Key-System" |
| **HMAC-signierte Webhooks** | fehlt | HMAC existiert nur für Kiosk-Tokens (`app/models/kiosk_zugang.py:8`) |
| **Bulk-/Batch-Import** | teilweise | nur Feiertage (`app/routers/arbeitszeitkalender.py:330`) und Aufträge |

**Wirkung:** Ein ERP-System, das Mitarbeiter synchronisieren will, hat heute
keinen Weg. Und die Auftragsschnittstelle ist an ein **menschliches
Admin-Login** gebunden — für Maschine-zu-Maschine-Kommunikation das falsche
Authentifizierungsmodell.

---

### P1-8 · Lizenzmodell ist definiert, aber nicht durchgesetzt

```
app/models/tenant.py:58   max_users        → kein Aufrufer, der es prüft
app/models/tenant.py:59   subscription_tier → kein Konsument
```

Beide Felder existieren und werden von nichts benutzt. Es gibt keine
Seat-Zählung, keine Lizenzprüfung, keine Kopplung an Module.

**Wirkung:** Die geforderte **strikte Lizenz- und Konten-Trennung**
(Baustein C) ist heute zu 0 % vorhanden. Ein Kunde kann beliebig viele
Konten anlegen, ohne dass das System es merkt.

---

### P1-9 · Feiertage/Bundesland nicht am Modell, nicht mandantenkonfiguriert

```
app/models/arbeitszeitkalender.py:154   Feiertag (datum, bezeichnung, halber_tag)
app/models/arbeitszeitkalender.py:46    Arbeitszeitkalender
```

Das **Bundesland ist nicht Teil des Kalender-Modells**. Es kommt aus
`app/services/feiertage.py:52-90` bzw. aus
`zeitmodell.konfiguration.bundesland` (`app/services/zeitmodell_service.py:122`)
— also aus einem JSONB-Konfigurationsfeld am Zeitmodell.

Im Frontend ist das Bundesland ein **lokaler State mit Default `'DE'`**, nicht
persistiert und nicht mandantenkonfiguriert:

```
zeitralle/frontend/src/pages/PlanerPage.tsx:59,235-241
zeitralle/frontend/src/components/planungstafel/feiertage.ts:7-19
```

**Wirkung:** Der geforderte **smarte Startbildschirm mit Bundesland-Feiertagen**
(Baustein A) hat keine belastbare Datenquelle. Und ein Mandant mit Standorten
in mehreren Bundesländern kann das nicht abbilden.

---

### P1-10 · Kein Jahresarbeitszeitkonto, kein Stundenkonto in der UI

| Vorhanden | Beleg |
|---|---|
| `Arbeitszeitkonto` (Monatsaggregat: soll/ist/überstunden/urlaub/krank) | `app/models/arbeitszeitkonto.py:20` |
| `Urlaubskonto` (Jahr: Anspruch/Übertrag/Verfall) | `app/models/urlaubskonto.py:30` |
| Zeitmodell-Typ `jahr` | `app/services/zeitmodell_service.py:13,200` |

| Fehlt | Beleg |
|---|---|
| **Jahresarbeitszeitkonto als Entität** | nicht vorhanden — nur indirekt über Zeitmodell-Typ `jahr` |
| **Stundenkonto-Seite im Frontend** | nicht vorhanden — nur `UrlaubskontoPage.tsx` (Tage) und `kumulativ_saldo_stunden` in der Auswertung |

**Wirkung:** Der Wettbewerb bewirbt das Stundenkonto als Verkaufsargument
(Craftnote: „Überstunden automatisch erfasst, auch bei Teilzeit", „Resturlaub
und Stundenkonto für jeden einsehbar"). TimeStamps hat die Daten, aber keine
Oberfläche und kein Jahreskonto.

---

### P1-11 · Kein „Roh ↔ Nach Bearbeitung"-Schalter

**Vorhanden und gut:**
- `zeiteintrag.herkunft` (`stempel`/`manuell`/`geklont`/`korrektur`),
  `korrektur_von_id`, `geklont_von_zeiteintrag_id`, `herkunft_grund`
  — `app/models/zeiteintrag.py:184-219`, CHECK `:261-264`
- Storno statt Delete mit Pflichtgrund — `app/models/zeiteintrag.py:157-182`
- Korrekturantrag mit `alt_wert`/`neu_wert`-Snapshot — `app/models/korrektur_antrag.py:31-140`
- Audit-Hash-Chain v2 mit Verifikationsfunktion — `migrations/versions/b2c1d0e5f4a3_audit_log_hash_v2.py:119-169`
- DB-Trigger verhindert Überschreiben von `timestamp` — `migrations/versions/a1b2c3d4e5f6_ms3_korrektur_klonen_audit.py:115-153`
- `BereichsHistorieButton` mit `nur_eigene`-Kennzeichnung für Mitarbeiter — `zeitralle/frontend/src/components/audit/BereichsHistorieButton.tsx:4-5,78-80`

**Fehlt:**
- Kein UI-Schalter „Original-Stempelungen (Roh) ↔ Nach Bearbeitung"
- Kein mandantenweiter Korrektur-Überblick
- Kein unveränderliches Ereignis-Log (kein Event-Sourcing, keine Revisionstabellen,
  keine `original_*`-Felder) — die Integrität kommt aus Trigger + Storno-Flags +
  Audit-Kette

**Bewertung:** Für GoBD ist der vorhandene Mechanismus **ausreichend und
korrekt**. Die Lücke ist eine **Produkt-Lücke**, keine Compliance-Lücke: Der
Kunde kann die Nachvollziehbarkeit nicht *sehen*, obwohl sie technisch
existiert. Genau hier liegt Differenzierer #1 aus `COMPETITOR_BENCHMARK.md` §4.

**Zusätzlich:** `BereichsHistorieButton` ist nur auf **3 von 39** geschützten
Seiten eingebunden (Dashboard, Auswertung, Einstellungen). Auf Zeiterfassung,
Anträgen, Korrekturen, Kalender, Monatsabschluss, Teams, Aufträgen, Planer,
Schichtplan, Regieberichten, Stundenzettel, Urlaubskonto und Abwesenheiten
fehlt er.

---

## 3. Mittlere Befunde (P2 — vor dem Skalieren zu beheben)

### P2-1 · API-Versionierung ist nur ein URL-Präfix

```
app/core/config.py:22     /api/v1 als Präfix
app/main.py:46-54         docs_url/redoc_url nur bei ENVIRONMENT != production
```

Es gibt **keinen** `X-API-Version`-Header, keine Deprecation-Policy, keine
Version im Response. `api_version` taucht nur als Body-Feld auf
(`app/routers/lohn_export.py:113`, `app/schemas/integrations.py:73`).

**Vergleich:** Personio pflegt zwei parallele Hauptversionen mit eigenem
Changelog und eigener Doku (siehe `COMPETITOR_BENCHMARK.md` §2.6). Das ist
teuer — TimeStamps sollte von Anfang an **eine** versionierte API mit Header
und klarer Deprecation-Policy bauen.

**Zusatzproblem:** Die API-Doku ist in Produktion **abgeschaltet**. Ein
Integrationspartner hat damit keinen Vertrag, den er lesen kann.

---

### P2-2 · Toter und halbfertiger Code im Pfad

| Datei | Zeilen | Status |
|---|---|---|
| `app/routers/archive.py` | 673 | **nicht gemountet** — bestätigt durch `tests/unit/test_sql_objects_gate.py:56` |
| `app/routers/muschutz.py` | 149 | nicht gemountet; MuSchG-Modell (577 Z.) + Service (708 Z.) existieren ohne API |
| `app/routers/sync.py` | 229 | nicht gemountet |
| `app/routers/metrics.py` | 59 | nicht gemountet — kein Prometheus-Scrape |
| `app/routers/zeiterfassung.py` | 204 | 501-Mocks (`:59-73`, `:163`, `:203`) |
| `app/api/v1/endpoints/export.py:236-253` | — | 4× `501` |

**Wirkung, dreifach:**
1. **Archiv-API fehlt** — die DSGVO-Archiv-/Lösch-Pipeline (Baustein B) hat
   673 Zeilen Code, die niemand erreicht.
2. **MuSchG ohne API** — ein Rechtspflicht-Modul ohne Schnittstelle.
3. **Metriken fehlen** — kein Monitoring, keine Alarmierung.

---

### P2-3 · CI-Security-Suite ist rot und läuft mit `continue-on-error`

```
.github/workflows/security-tests.yml   "14 failed / 11 passed / 40 skipped",
                                       Step mit continue-on-error
.github/workflows/deploy.yml           eingefroren (nur workflow_dispatch)
```

Die ehrliche Dokumentation ist vorbildlich — aber ein Gate, das nicht
blockiert, ist kein Gate. Zusammen mit P0-5 (RLS-Tests geskippt) ist die
Sicherheitsprüfung faktisch ausgeschaltet.

---

### P2-4 · CORS zu weit, veraltete FastAPI-Lifecycle-Hooks

```
app/main.py:66-73    allow_methods=["*"], allow_headers=["*"], allow_credentials=True
app/main.py:170,201  @app.on_event (deprecated)
app/main.py:42       Modul-Level-app statt App-Factory
```

`allow_credentials=True` kombiniert mit Wildcard-Methoden und -Headern ist die
Kombination, die CORS-Schutz praktisch aufhebt. Zusätzlich: `--forwarded-allow-ips *`
im Dockerfile erlaubt beliebigen Clients, ihre IP zu fälschen — relevant, weil
die IP ins Audit-Log geschrieben wird.

**Folgefehler:** Die IP im Audit-Log ist unter diesen Bedingungen nicht
belastbar — und damit auch die Audit-Kette als Beweismittel nicht.

---

### P2-5 · Modul-Flags sind reine UI-Kosmetik

```
zeitralle/frontend/src/components/branchen/ModulFlagListe.tsx:4-5
  "Presets steuern nur die Oberflaeche; die Backend-Routen eines
   abgeschalteten Moduls bleiben erreichbar."
```

Neun Modul-Flags existieren (`kolonnen`, `maschinen`, `gaeb`, `schichtplan`,
`stempeluhr`, `stundenzettel`, `kiosk`, `zertifikate`, `auftragsbuchung`) mit
fünf Branchen-Presets — aber sie steuern ausschließlich die Oberfläche. Ein
abgeschaltetes Modul ist über die API voll nutzbar.

**Wichtig für die Bewertung:** Das Fail-open-Verhalten ist **bewusst und gut
begründet** (`zeitralle/frontend/src/store/moduleFlagsStore.ts:7-10`: „Ein
abgeschaltetes Modul ist keine Sicherheitsgrenze, also darf ein Netzwerkfehler
niemanden seine Navigation nehmen"). Die Entscheidung ist richtig — die
Konsequenz ist, dass **Modul-Schalter und Sicherheitsgrenzen getrennte
Konzepte sein müssen** (Baustein B). Der Fehler wäre, Modul-Flags jemals als
Sicherheitsgrenze zu benutzen.

**Zusatz:** `SubscriptionTier` (`basic`/`pro`/`enterprise`) ist im Frontend
definiert (`zeitralle/frontend/src/types/database.ts:22`), wird aber nirgends
ausgewertet.

---

### P2-6 · Frontend: keine Server-Durchsetzung im Konzept verankert

```
zeitralle/frontend/src/components/auth/ProtectedRoute.tsx:68-84
  admin immer durchgelassen (user?.rolle !== 'admin')
  kolonnenführer nur für requiredRole === 'kolonnenführer'
zeitralle/frontend/src/pages/AnalyticsPage.tsx:4-5
  "Die Sichtbarkeit erzwingt das Backend."
```

`ProtectedRoute` ist eine reine Komfortschicht. Konkret:

- `/auswertung` hat **kein** `requiredRole` (`zeitralle/frontend/src/App.tsx:136-142`),
  `navItems.ts:128-134` keinen Filter → ein `mitarbeiter` sieht alle
  Export-Buttons inkl. DATEV.
- `pruefer_readonly` hat im Frontend **keine** Read-only-Durchsetzung — er kann
  `/auswertung` öffnen und Export-Buttons klicken.
- `/cockpit` hat kein `requiredRole` (`zeitralle/frontend/src/App.tsx:112-118`) —
  ein `mitarbeiter` kann die Route per Direkt-URL öffnen und bekommt dann
  einen API-Fehler.
- Der Storno-Button ist im UI für jeden sichtbar
  (`zeitralle/frontend/src/components/time/TimeEntryRow.tsx:57-65`) — nur Klonen
  (`:31`) und Historie (`:42`) sind rollengeprüft.

**Bewertung:** Das Backend ist die Durchsetzungsgrenze — das ist richtig und
im Code dokumentiert. Das Problem ist, dass die UI dem Nutzer **Dinge anbietet,
die das Backend verweigert**. Das erzeugt Support-Tickets und ist bei
`pruefer_readonly` ein Glaubwürdigkeitsproblem.

---

### P2-7 · Frontend: Analytics-UI ist an mehreren Stellen falsch

| Befund | Beleg | Wirkung |
|---|---|---|
| Tooltips sagen „Monatsbericht" auch bei `zeitraum === 'woche'` | `ExportButtons.tsx:28,34` | Der Dateiname ist korrekt (`analyticsService.ts:44-48`), die Beschriftung nicht |
| „Export enthält alle" bei `limit: 100` | `AnalyticsPage.tsx:61,96-97,302` | **Falsche Aussage im UI** — bei >100 Mitarbeitern fehlen Daten im Export |
| `cp1252`-DATEV-Encoding im UI unerreichbar | `analyticsService.ts:58`, `AnalyticsPage.tsx:94` | Der Parameter existiert, die UI setzt ihn nie |
| Keine Mitarbeiter-/Kolonnen-Filterung in der UI | `AnalyticsQuery` kennt `user_id`/`kolonne_id` (`analytics.ts:84-85`), die UI setzt sie nie | Auswertung nur mandantenweit |
| Keine Paginierung | `offset` existiert im Typ (`analytics.ts:88`), wird nie gesetzt | Bei >100 Mitarbeitern sind die restlichen nur im (begrenzten) Export sichtbar |
| „Stichtag"-Semantik vor dem Laden nicht erklärt | `AnalyticsToolbar.tsx:51-63`, Hilfe `helpContent.ts:144` | Ein Nutzer, der „Stichtag" als Bilanzstichtag liest, bekommt eine andere Bedeutung als gemeint |
| Chart-Achsenbeschriftung heuristisch | `AnalyticsPage.tsx:206-209` entscheidet anhand `serie[0].von === serie[0].bis` | Bei `woche` mit leeren Tagen nicht verlässlich |

Der letzte Punkt ist genau die geforderte Klärung „Woche vs. Monat + Stichtag
unmissverständlich" — sie ist **nicht** erfüllt.

---

### P2-8 · Frontend: kein Versions-Footer

```
zeitralle/frontend/src/components/layout/Footer.tsx:1-22
  existiert, wird aber NIRGENDS importiert
  enthält hartkodiert "[DEMO VERSION] Zeiterfassung SaaS" (:8)
  Links auf nicht existierende /datenschutz.html, /impressum.html (:12,15)
zeitralle/frontend/vite.config.ts
  kein define, kein __APP_VERSION__
zeitralle/frontend/package.json:3
  version "1.0.0", wird nicht ins Bundle injiziert
```

**Wirkung:** Support-Tickets ohne Version-Referenz. Im Enterprise-Betrieb ist
das ein echtes Problem bei Fehleranalyse und Rollout-Kontrolle. Der geforderte
**konsistente Versions-Footer (App/API/Build) für alle Rollen** (Baustein D)
ist nicht vorhanden.

---

### P2-9 · Frontend: Offline-Fähigkeit ist eng begrenzt und hat eine Sackgasse

```
zeitralle/frontend/src/offline/outbox.ts:10
  nur 3 Operationstypen: clockin, update_notiz, delete
zeitralle/frontend/src/offline/syncEngine.ts:34
  filtert status === 'pending' → Konflikt-Ops werden nie erneut versucht
zeitralle/frontend/src/offline/outbox.ts:100-102
  verwerfeOp existiert, wird aber von KEINER Komponente aufgerufen
zeitralle/frontend/src/components/sync/SyncStatusIndicator.tsx
  nur in TimeTrackingPage.tsx:29 gerendert
```

**Drei Probleme:**

1. **Konflikte sind ein stillstehender Zustand ohne Ausweg.** Ein Konflikt wird
   gezählt und angezeigt, aber es gibt keine Komponente, die ihn auflistet und
   den Nutzer entscheiden lässt. `verwerfeOp` ist toter Code.
2. **Sync-Status fehlt auf dem Dashboard** — der primären Stempel-Seite. Wer
   offline stempelt, sieht nicht, dass die Buchung nur in der Queue liegt.
3. **Nur 3 von vielen Operationen** sind offline-fähig. Anträge, Korrekturen,
   Auftragsbuchungen, Regieberichte und Stundenzettel sind offline nicht
   bedienbar.

**Positiv:** Die Konfliktsemantik ist korrekt — 409/422 werden sichtbar
markiert, nie still verworfen (`outbox.ts:87-102`, `syncEngine.ts:43-45`). Und
der Verzicht auf einen Workbox-Runtime-Cache für API-Antworten ist aus
PII-Gründen bewusst und richtig (`vite.config.ts:67-76`).

---

### P2-10 · Frontend: Test-Setup trägt keine Enterprise-Qualität

```
zeitralle/frontend/vitest.config.ts:26
  environment: 'node' — kein jsdom, kein @testing-library
zeitralle/frontend/src/components/analytics/__tests__/analyticsComponents.test.tsx:1-6
  renderToStaticMarkup (react-dom/server) → nur statisches Markup
```

181 Tests bei 323 Quelldateien. **Keine** Interaktions-, Hook- oder State-Tests
möglich. Bei den oben genannten UI-Fehlern (falsche Tooltips, falsche
Export-Aussage, fehlende Rollenprüfung) hätte kein Test angeschlagen — und
konnte es auch nicht.

---

### P2-11 · Frontend: fehlende Fehlergrenze und weiterer Ausbau

| Befund | Beleg |
|---|---|
| **Keine Error Boundary** — ein Render-Fehler in einer Page = weißer Bildschirm | `zeitralle/frontend/src/App.tsx:75-352` |
| `DataBreachAlert` ist toter Code (109 Zeilen DSGVO-72h-Frist-Warnung, nie importiert) | `zeitralle/frontend/src/components/admin/DataBreachAlert.tsx` |
| 8× `console.error` im API-Interceptor statt strukturiertem Logging, keine Correlation-ID | `zeitralle/frontend/src/services/api.ts:126-159` |
| Kein Retry/Backoff für Netzfehler und 5xx — ein transienter 502 ist ein harter Nutzerfehler | `zeitralle/frontend/src/services/api.ts:95-164` |
| Tokens im localStorage mit dokumentiertem XSS-Tradeoff | `zeitralle/frontend/src/services/tokenStorage.ts:5-9` |
| UUID-Freitextfelder in Admin-Formularen statt Auswahl | `StundensaetzeSection.tsx:110`, `AntragApprovalPanel.tsx:84`, `ObjektHistorieAnsicht.tsx:99` |
| `DemoRolle` ohne Umlaut (`kolonnenfuehrer`) und ohne Mapping zu `UserRole` | `zeitralle/frontend/src/services/authService.ts:17` |
| Keine i18n — alles hartkodiert deutsch | `zeitralle/frontend/src/utils/dateFormat.ts` |
| Rollen-UI inkonsistent: Nav-Gruppe heißt „Verwaltung & Controlling", Rolle heißt `admin`, URL heißt `/admin/login` | `navItems.ts:71`, `types/api.ts:88`, `App.tsx:106` |
| 8 Routen ohne Nav-Eintrag (nur per Direkt-URL): `/hinweise`, `/pausen-automatik`, `/einstellungen/branchen`, `/kiosk`, `/planer/kapazitaet`, `/planer/ressourcen`, `/planer/druck`, `/planer/monitor` | `ms13Routes.tsx:33,43,51,59`, `App.tsx:217-239` |

**Zur Rollen-Benennung:** Die geforderte Umstellung „Verwaltung" statt „Admin"
nach außen ist **halb umgesetzt** — die sichtbare Navigation sagt bereits
„Verwaltung & Controlling" (`navItems.ts:71`), „Verwaltungs-Cockpit"
(`CockpitPage.tsx:88`) und „Geschützter Verwaltungszugang"
(`LoginForm.tsx:134`). Nur Rolle, Label und URL heißen noch `admin` /
`Administrator` / `/admin/login`. Für Endnutzer ist nicht erkennbar, dass
„Verwaltung & Controlling" die Admin-Gruppe ist.

**Zu den Rollen ohne Rechte:** `projektleiter`, `sachbearbeiter_lohn` und
`pruefer_readonly` sind Backoffice-Rollen, landen auf `/cockpit` — haben aber
**keinerlei** `requiredRole`-Berechtigung. Sie sehen `/cockpit` plus die fünf
offenen Nav-Einträge, können aber weder `/planer`, `/teams`, `/auftraege` noch
`/audit`, `/saetze`, `/integrationen` öffnen
(`zeitralle/frontend/src/types/api.ts:77-81`,
`zeitralle/frontend/src/pages/CockpitPage.tsx:38-74`).

---

### P2-12 · Cockpit ist eine Kennzahlenwand ohne rollenspezifische Aufgaben

```
zeitralle/frontend/src/pages/CockpitPage.tsx:38-74
  5 Sprungziel-Kacheln mit show: (isAdmin, isKolonnenführer)
zeitralle/frontend/src/components/cockpit/CockpitKpiBlock.tsx:48-157
  14 KPI-Kacheln, 1-Minuten-Polling
```

**Positiv und bemerkenswert:** Nicht berechenbare Kennzahlen werden als „—"
statt als 0 gezeigt (`CockpitKpiBlock.tsx:5-7,78,84`), und ein veralteter Stand
wird explizit markiert (`:63-68`). Diese Ehrlichkeit ist selten.

**Fehlt:**
- **Keine Bundesland-Feiertage** — `feiertage.ts` wird ausschließlich in der
  Planungstafel verwendet (`BoardGrid.tsx:14`, `konfliktPreview.ts:10`,
  `serie.ts:7`, `EinsatzDialog.tsx:18`), nicht in Cockpit, Kalender oder
  Analytics.
- **Keine eigenen geplanten Einsätze/Termine** — Termine gibt es nur auf
  `/meine-termine` und im Kalender.
- **Keine rollenspezifischen Aufgaben/Freigaben.** `projektleiter`,
  `sachbearbeiter_lohn` und `pruefer_readonly` sehen exakt dieselben 3 Kacheln
  (Auswertung, Anträge, Hilfe), weil `isAdmin`/`isKolonnenführer` für sie
  beide `false` sind. Es gibt kein „Sie haben 3 Freigaben offen".

Das ist genau der geforderte **smarte Startbildschirm** (Baustein A) — er ist
heute nicht vorhanden.

---

### P2-13 · Betrieb: ungenutzte Sicherheitsinfrastruktur

| Befund | Beleg |
|---|---|
| `rate_limit_middleware`, `ip_whitelist_middleware`, `AnomalyDetectionMiddleware` existieren, sind aber **nicht registriert** und Platzhalter | `app/core/middleware.py:220-229, 232-256, 264-300` |
| Alarmierung nur TODO | `app/routers/audit.py:365`, `app/services/audit_monitoring.py:216-222` |
| Redis-Init und Cache-Warmup TODO | `app/main.py:198-199, 213` |
| PDF-Generierung im Archiv TODO | `app/routers/archive.py:559, 380` |
| Mindestlohn als Recherche-Wert, nicht Gesetz | `app/core/config.py:118-121` |
| `/auftraege/{id}/stats` ist ehrlich leer | `app/routers/auftraege.py:444-450` |
| Feiertage aus dem Kalender fließen nicht in JArbSchG | `app/services/jarbschg_regeln.py:91` |
| `backend/AGENTS.md` ist Boilerplate mit Windows-Pfaden | — |

**Positiv:** Die Backup-Infrastruktur ist vorhanden und statisch getestet —
`zeitralle/scripts/offsite_backup.sh` und `offsite_restore_test.sh` (restic,
SFTP append-only + S3, Encrypt-first-Gate, Dry-Run, Restore-Test ruft
`verify_audit_log_integrity`), abgesichert durch
`tests/unit/test_offsite_backup_scripts.py:16-60`. Ebenso vorhanden:
`archive_old_data.py`, `audit_integrity_check.py`, `harden_db_role.sh`,
`ms13_cron.py`, `check_schema_drift.py`, `check_sql_objects.py`.

**Damit ist Baustein F (Self-Hosting & DR) zu einem guten Teil bereits
fundiert** — es fehlen die Verdrahtung (PITR/WAL), der 1-Befehl-Restore und die
verbindlichen RPO/RTO-Zusagen.

---

## 4. Was der Kern trägt — nicht anfassen

Diese Bausteine sind belastbar, gut begründet und besser als bei den meisten
Wettbewerbern. Sie sind das Fundament, auf dem der Blueprint aufsetzt.

| # | Baustein | Beleg |
|---|---|---|
| 1 | Stempel-Persistenz mit GoBD-Storno + Audit in **einer** Transaktion | `app/routers/zeiterfassung_secure.py:80-472` |
| 2 | Unveränderlicher Stempel per DB-Trigger (kein UPDATE auf `timestamp`) | `migrations/versions/a1b2c3d4e5f6_ms3_korrektur_klonen_audit.py:115-153` |
| 3 | Audit-Hash-Chain v2 in der DB inkl. Verifikations- und Health-Funktion | `migrations/versions/b2c1d0e5f4a3_audit_log_hash_v2.py:119-169, 278` |
| 4 | Korrektur-Workflow mit Alt-/Neu-Snapshot, Freigabe erzeugt Neuanlage + Storno atomar | `app/models/korrektur_antrag.py:31-140` |
| 5 | Rollenmodell + Stempel-Gate + DB-CHECK gegen Backoffice-Stempeln | `app/models/rollen.py:11-58`, `app/core/stempel_gate.py:23-51` |
| 6 | 3-Stufen-Monatsabschluss mit Blocker-Snapshot und ArbZG-Bestätigung | `app/models/monatsabschluss.py:33-107` |
| 7 | Lohn-Export-Lauf mit Prüfsumme, Delta und `quell_hash`-Idempotenz | `app/models/export_batches.py:33-180` |
| 8 | Digitale Kundenabnahme mit Unterschrift, Zeitstempel und PDF-Hash | `app/models/regiebericht.py:86-112`, `app/services/regiebericht_pdf.py` |
| 9 | Idempotenter Auftrags-Inbound über `extern_quelle`/`extern_id` | `app/models/auftrag.py:101-113`, `app/routers/integrations.py:35-90` |
| 10 | Zentrales, Redis-fähiges Rate-Limiting mit `X-RateLimit-*`-Headern | `app/core/limiter.py:29-36`, `:39-60` |
| 11 | API-Client mit Single-Flight-Refresh und PII-Cache-Löschung beim Logout | `zeitralle/frontend/src/services/api.ts:36-74` |
| 12 | Nutzerfreundliche Fehlertexte mit `retry-after`-Auswertung | `zeitralle/frontend/src/services/api.ts:166-236` |
| 13 | Offline-Queue mit korrekter Konfliktsemantik (409/422 sichtbar, nie still verworfen) | `zeitralle/frontend/src/offline/outbox.ts:87-102` |
| 14 | Modul-Flags mit durchdachtem Fail-open + Epoch-Schutz gegen Mandantenwechsel | `zeitralle/frontend/src/store/moduleFlagsStore.ts:26-67` |
| 15 | KPI-Ehrlichkeit: nicht berechenbare Werte als „—", veralteter Stand markiert | `zeitralle/frontend/src/components/cockpit/CockpitKpiBlock.tsx:5-7,63-68` |
| 16 | Planungstafel mit Bundesland-Feiertagen, Konfliktvorschau, Serien, DSGVO-Zweitmonitor | `zeitralle/frontend/src/components/planungstafel/` (11 Dateien) |
| 17 | Offsite-Backup mit restic, Encrypt-first-Gate und Restore-Test | `zeitralle/scripts/offsite_backup.sh`, `tests/unit/test_offsite_backup_scripts.py:16-60` |
| 18 | Drift-Gates: Schema-Drift und SQL-Objekt-Prüfung | `scripts/check_schema_drift.py`, `scripts/check_sql_objects.py` |
| 19 | Formel-Injektionsschutz und `Cache-Control: no-store, private` bei Exporten | `app/routers/analytics_export.py:39-49` |
| 20 | GoBD-Belege als bytea + SHA-256 (Arbeitsunfall, Regiebericht) | `app/models/regiebericht.py:103-112` |

---

## 5. Fehlende Module

| Modul | Status | Beleg |
|---|---|---|
| **Abteilungen** | keine Entität, kein CRUD | nur Freitext `app/models/mitarbeiter.py:102`, Filter `app/routers/planungstafel.py:52` |
| **Artikel / Material** | nicht vorhanden | nur Freitext `app/models/regiebericht.py:76`, `app/models/aussendienst.py:111` |
| **Projektphasen** | nicht vorhanden | — |
| **Jahresarbeitszeitkonto** | nicht vorhanden | nur Monats-`Arbeitszeitkonto` + Zeitmodell-Typ `jahr` |
| **Stundenkonto-UI** | nicht vorhanden | nur `UrlaubskontoPage.tsx` (Tage) |
| **Team-Chat** | nicht vorhanden | Suche über `app/` und `src/` leer |
| **Compliance-/DSGVO-Seite** | nicht vorhanden | Fragmente: `ComplianceBadge`, `DataBreachAlert.tsx` (tot), `dsgvo_anonymisierung`-Option, Labels in `auditLabels.ts:43-45` |
| **GPS-Consent-API** | kein Router | nur Schreiben beim Stempeln `app/routers/zeiterfassung_secure.py:160-173` |
| **Archiv-API** | nicht erreichbar | `app/routers/archive.py:29` nicht in `app/api/v1/api.py` |
| **MuSchG-API** | nicht erreichbar | `app/routers/muschutz.py:27` nicht gemountet |
| **Metriken/Monitoring** | nicht erreichbar | `app/routers/metrics.py:9` nicht gemountet |
| **2-/3-/4-Schichtmodelle** | unklar | `SchichtDefinition`/`SchichtZyklus`/`SchichtGruppe`/`SchichtZuordnung` existieren (`app/models/schichtplan.py:38,126,189,253`) — ob die Modelle 2-/3-/4-Schicht abbilden, ist nicht belegt |
| **Zeitmodell ↔ Schichtplan ↔ Jahreskonto verzahnt** | nicht belegt | drei getrennte Modelle, keine dokumentierte Kopplung |

**Zur Schichtmodell-Frage:** Der Schichtplan-Router hat Definitionen, Zyklen,
Gruppen, Plan und Zuordnungen (`app/routers/schichtplan.py:81-273`) — das ist
strukturell das Richtige. Ob damit **2-, 3- und 4-Schichtmodelle** (also
Wechselschicht mit Schichtfolge, Nachtschicht, rollierende Wochen) konkret
abbildbar sind und wie sie mit `Zeitmodell` und dem Jahresarbeitszeitkonto
zusammenspielen, ist aus dem Code **nicht belegbar** und muss vor der
Spezifikation geklärt werden. Das ist eine offene Frage, keine Lücke.

---

## 6. Abgleich mit den explizit genannten Prüfpunkten

Zusammenfassung der sechs Punkte, die im Auftrag als bekannte Lücken benannt
waren — mit dem tatsächlichen Befund:

| # | Prüfpunkt | Befund | Details |
|---|---|---|---|
| 1 | `ExportButtons.tsx` & `/analytics/export/datev`: `mitarbeiter` muss hart blockiert sein (403 + UI ausblenden; eigene CSV/PDF ok) | **Lücke bestätigt, in beiden Schichten** | P0-1, P2-6 |
| 2 | `AnalyticsToolbar.tsx`: Woche vs. Monat + Stichtag im UI unmissverständlich | **Lücke bestätigt** | P2-7 |
| 3 | `navItems.ts` + Rollen: „Verwaltung" statt „Admin" nach außen | **halb umgesetzt** — Nav/Seiten/Login sagen „Verwaltung", Rolle/Label/URL sagen „admin" | P2-11 |
| 4 | `/zeitmodelle` + `/schichtplan` + 2-/3-/4-Schichtmodelle + Jahresarbeitszeitkonto verzahnen | **Routen existieren, Verzahnung nicht belegt, Jahreskonto fehlt** | §5, P1-10 |
| 5 | Abteilungen neben `kolonne_id` | **Abteilung fehlt als Entität** | P1-3 |
| 6 | Rollenkette Stempel-Prüfer → Freigeber → DATEV/Lohn-Überträger | **fehlt und ist invertiert** | P0-3 |
| 7 | Teilmodule (`aussendienst.py`, `regieberichte.py`, `gps_consent`) mit Artikeln/Material, GPS-/Fahrzeit-Protokoll, digitalem Kunden-Abnahmeprotokoll mit Vor-Ort-Unterschrift verknüpfen | **Abnahme mit Unterschrift ist gut gelöst; Artikel, GPS-Protokoll und GPS-Widerruf fehlen** | P1-3, P1-4, P1-5 |

**Zur digitalen Abnahme (Punkt 7, positiv):** `app/models/regiebericht.py:86-99`
speichert die Unterschrift als PNG-Data-URL mit Unterzeichner, serverseitigem
Zeitstempel und SHA-256-Hash; `:103-112` hält das gebrandete PDF als bytea mit
`pdf_hash`. Das ist besser als bei den meisten Wettbewerbern. Was fehlt, ist
die Verknüpfung mit Artikeln/Material und dem GPS-/Fahrzeit-Protokoll.

---

## 7. Priorisierte Maßnahmenreihenfolge

Die Reihenfolge folgt dem Prinzip „erst die Löcher, durch die Daten und
Berechtigungen fließen, dann die Breite":

| Rang | Maßnahme | Adressiert | Warum zuerst |
|---|---|---|---|
| 1 | `require_admin` auf `MitarbeiterRolle.ADMIN` verengen | P0-2, P0-10 | Einzeilige Änderung, schließt die größte Rechteausweitung **und** die Übernahmekette über den Passwort-Reset |
| 2 | `/auth/admin/reset-password` auf `require_tenant_admin` heben | P0-10 | Einzeiler mit maximaler Wirkung — verhindert die laterale Eskalation |
| 3 | **DATEV-Doppelzählung beheben** | P0-6 | Der Export ist der Abrechnungspfad. Ein Fehler dort ist ein Abrechnungsfehler, kein Darstellungsfehler |
| 4 | **§3b-Lohnarten emittieren oder entfernen** | P0-7 | Toter Code, der steuerfreie Zuschläge suggeriert, die nicht geliefert werden |
| 5 | Rollenprüfung in `/analytics/export/datev` + UI ausblenden | P0-1 | Eine Zeile Dependency + ein UI-Check, beseitigt eine Autorisierungslücke |
| 6 | `ist_festgeschrieben` in alle Schreibpfade einziehen | P0-4 | GoBD-Kern, ohne den die Festschreibung wertlos ist |
| 7 | **`muschutz` mit JArbSchG-Wächter mounten oder löschen** | P0-11 | Ein kaputter Router mit Art.-9-Daten ist eine Verwechslungsfalle |
| 8 | **Offline-Stempel mit `erfasst_am` + `empfangen_am`** | P0-8 | Die Offline-Queue ist in ihrer Kernfunktion falsch, nicht nur unvollständig |
| 9 | Breach-Register-Lesezugriff und Regiebericht-Eigentümerprüfung | P1-12, P1-13 | Beide live, beide mit geringem Aufwand behebbar |
| 10 | Rollenkette als Rechtekonzept definieren und durchsetzen | P0-3, P1-1 | Grundlage für alles Weitere — ohne sie bleiben alle Rollen Kosmetik |
| 11 | RLS mit `SET LOCAL` + `FORCE ROW LEVEL SECURITY` + RLS-Tests in CI | P0-5 | Zweite Verteidigungslinie gegen Mandantenleck. Die vorhandenen Policies sind wirkungslos, weil `request.jwt.claims` nie gesetzt wird und kein `FORCE` existiert |
| 12 | CRDT-Stack anbinden oder löschen | P0-9 | Ein halbfertiger Sync-Stack mit eigener `Base`-Klasse ist eine Verwechslungsfalle |
| 13 | GPS-Consent-Widerrufs- und Einsichts-API | P1-4 | DSGVO-Frist, unabhängig von allen anderen Themen |
| 14 | `MitarbeiterService` + `MitarbeiterRepo` + CRUD-API | P1-2 | Voraussetzung für ERP-Sync **und** für den Kundenbetrieb |
| 15 | Artikel/Material, Abteilung, Projektphase als Entitäten | P1-3 | Voraussetzung für Säule B und die Handwerks-Zielgruppe |
| 16 | Maschinen-Stundensätze, Foto/Aufmaß | P1-15 | Die Handwerks-Zielgruppe rechnet über Maschinenstunden ab |
| 17 | Maschinen-Authentifizierung (API-Keys + Scopes), Idempotency-Key, ETag, HMAC-Webhooks | P1-7 | Voraussetzung für Baustein D |
| 18 | Lizenzmodell bauen (nicht nur durchsetzen) | P1-8 | `subscription_tier` hat keinen Leser, `max_users` keinen Aufrufer — es gibt kein Lizenzmodell |
| 19 | CORS verengen, `--forwarded-allow-ips` einschränken | P2-4 | Macht die IP im Audit-Log belastbar |
| 20 | CI-Security-Suite scharf schalten, toten Code entscheiden | P2-2, P2-3 | Entweder mounten oder löschen — beides ist besser als der jetzige Zustand |
| 21 | Versions-Footer, Roh↔Bearbeitet-Schalter, Stichtag-Klarstellung | P1-11, P2-7, P2-8 | Sichtbare Differenzierer mit geringem Risiko |
| 22 | Cockpit zu rollenspezifischem Startbildschirm ausbauen | P2-12 | Baustein A, braucht Bundesland am Kalender-Modell (P1-9) |
| 23 | Fehlergrenze, Retry/Backoff, Offline-Konflikt-UI, Test-Setup | P2-9, P2-10, P2-11 | Betriebsreife |

> **Stage-2-Änderung (2026-12-09):** Die Ränge 3, 4, 7, 8, 9 und 12 sind neu.
> Der **Lohn-Pfad kommt vor dem ERP-Sync**, weil ein Fehler im Lohn-Pfad ein
> Abrechnungsfehler ist und im ERP-Sync ein Komfortgewinn. Die
> Delta-Semantik für Korrekturen nach Monatsfreigabe (`docs/BLUEPRINT_EGM_VETO.md`
> §2.1) wird **vor** der Lohn-Pull-API gebaut.

---

## 8. Offene Fragen an den Auftraggeber

Diese Fragen sind **nicht** durch Code-Analyse beantwortbar und blockieren
jeweils eine Spezifikationsentscheidung:

1. **Schichtmodelle:** Welche konkreten 2-/3-/4-Schichtmodelle sind gemeint
   (Wechselschicht mit fester Schichtfolge, rollierende Wochen, Dauernachtschicht)?
   Der vorhandene `SchichtPlan` lässt mehrere Interpretationen zu. Ohne
   Festlegung kann die Verzahnung mit Zeitmodell und Jahreskonto nicht
   spezifiziert werden.

2. **Rollenkette:** Wie viele Stufen und mit welchen Befugnissen genau?
   Vorschlag zur Bestätigung: *Stempel-Prüfer* (prüft Stempelungen der eigenen
   Kolonne/Abteilung, darf korrigieren vorschlagen, aber nicht freigeben) →
   *Freigeber* (entscheidet über Korrekturen und Stundenzettel, schließt den
   Monat auf Stufe „vorgesetzt" ab) → *Lohn-Überträger* (darf den Monat auf
   Stufe „lohn" festschreiben und Lohn-Export-Läufe auslösen). Wer darf eine
   Entscheidung zurücknehmen?

3. **Abteilung vs. Kolonne:** Ist eine Kolonne eine Teilmenge einer Abteilung
   (Kolonne = Einsatzteam innerhalb einer Abteilung) oder sind beides
   unabhängige Dimensionen? Davon hängt ab, ob `kolonne_id` und
   `abteilung_id` am Mitarbeiter kaskadierend oder unabhängig sind.

4. **Artikel-Quelle:** Werden Artikel aus einem führenden System
   (ERP/Großhändler via DATANORM/IDS-Connect) importiert oder in TimeStamps
   gepflegt? Das entscheidet über die Richtung des ERP-Syncs und darüber, ob
   Artikel überhaupt `external_id` brauchen.

5. **Lizenzmodell:** Wird nach **benannten Nutzern** oder nach **aktiven
   Stempelnden** lizenziert? Und ist die Stempel-Lizenz personengebunden
   (ein Mitarbeiter = eine Lizenz) oder ein Kontingent, das das Unternehmen
   flexibel zuweist? Der Wettbewerb ist hier uneinheitlich — 123erfasst bindet
   Lizenzen fest an Personen, Craftnote/Plancraft/Hero verkaufen Kontingente.

6. **Team-Chat:** Soll der Chat ein **optional lizenzierbares Modul** sein
   oder Teil der Grundausstattung? Und ist der Offline-Nano-Moderator eine
   Standardfunktion des Chat-Moduls oder ein eigenes Add-on? Davon hängt ab,
   ob er in V1 oder in eine spätere Ausbaustufe gehört.

7. **Personio-Tarife:** Für den Wettbewerbsabgleich fehlen die Personio-Preise
   (siehe `COMPETITOR_BENCHMARK.md` §6). Sollen sie manuell ergänzt werden?

8. **Zielgröße:** Das Sizing im Blueprint (4 vCPU / 8–16 GB RAM für 100–500 MA)
   ist eine Annahme. Welche Mandantengröße ist die Auslegungsgrundlage, und
   wie viele Mandanten pro Instanz?

---

## 9. Verifikation dieses Audits

**Geprüft wurde ausschließlich lesend.** Es wurden keine Dateien außerhalb von
`docs/` verändert.

**Belegbasis:**
- Backend: 74 Router-Dateien, 60 Models, 129 Services, 31 Repositories,
  34 Alembic-Migrationen, 181 Testdateien mit ~1.967 Testfunktionen
- Frontend: 323 Quelldateien in `src/`, 43 Pages, 31 Testdateien mit
  181 `it()`-Aufrufen
- Wettbewerb: 6 Anbieter, 5 mit ausgewerteten Preis-/Funktionsseiten
  (`docs/COMPETITOR_BENCHMARK.md`)

**Nicht geprüft:**
- Laufzeitverhalten (keine Testausführung, kein Start der Anwendung)
- Datenbankinhalt und Migrationsstand einer realen Instanz
- Produktionskonfiguration (nginx, TLS, Firewall)
- Personio-Tarife (HTTP 429, siehe `COMPETITOR_BENCHMARK.md` §5)
- Ob die vorhandenen Schichtplan-Modelle 2-/3-/4-Schichtmodelle abbilden
  (siehe §5)

**Nachprüfbarkeit:** Jeder Befund ist mit Datei und Zeilennummer belegt. Bei
Abweichungen nach späteren Änderungen ist die Zeilennummer zu aktualisieren,
die Aussage anhand des Codes zu prüfen.
