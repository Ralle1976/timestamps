# Spec-Wall — Kern-V1-Abgrenzung und Erweiterungshaken

> **Zugehörig zu:** `docs/ENTERPRISE_BLUEPRINT.md`, Baustein F
> **Stand:** 2026-12-09 · **Basis:** `main @ 9fc9a15`
>
> **Zweck dieses Dokuments:** Die Spec-Wall ist die **Grenze zwischen dem, was
> V1 ist, und dem, was später kommt**. Sie verhindert zwei Fehler gleichzeitig:
> den Scope-Creep in V1 hinein und den Wildwuchs, der nach V1 entsteht, weil
> niemand definiert hat, wo ein Modul andockt.
>
> **Die Regel in einem Satz:** Was in V1 ist, wird **vollständig** gebaut. Was
> nicht in V1 ist, bekommt einen **definierten Haken** — aber keinen Code.

---

## 0. Was eine Spec-Wall ist

Eine Spec-Wall ist keine Prioritätenliste. Sie ist eine **vertragliche
Abgrenzung** mit vier Eigenschaften:

1. **Explizit.** Jede Fähigkeit steht auf einer Seite der Wand.
2. **Begründet.** Für jede Fähigkeit steht, warum sie auf ihrer Seite ist.
3. **Anschlussfähig.** Jede Fähigkeit jenseits der Wand hat einen benannten
   Haken, an dem sie andockt.
4. **Durchgesetzt.** Die Wand wird im Code geprüft, nicht nur dokumentiert.

**Was die Wand nicht ist:** Sie ist keine Aussage über Wert. Ein Modul
jenseits der Wand kann wirtschaftlich wichtiger sein als der Kern — es ist
nur nicht Teil von V1.

---

## 1. Kern-V1 — was ein Kunde bekommt, der „Zeiterfassung" bestellt

### 1.1 Säule A, vollständig

| Fähigkeit | Umfang in V1 | Warum V1 |
|---|---|---|
| **Stempeln** | App, Kiosk, Terminal, Offline-Queue | Der Kern des Produkts |
| **Zeitmodelle** | Woche, Monat, Jahr, Saison, Gleitzeit | Ohne Zeitmodell kein Soll |
| **2-/3-/4-Schichtmodelle** | Schichtdefinition, Zyklus, Gruppe, Zuordnung | Schichtbetrieb ist eine der beiden Hauptzielgruppen |
| **Arbeitszeitkonto** | Monatsaggregat: Soll/Ist/Überstunden | Der Kunde will sein Stundenkonto sehen |
| **Jahresarbeitszeitkonto** | Jahresaggregat inkl. Übertrag und Auszahlung | Differenzierer gegenüber reinen Monatslösungen |
| **Urlaub/Abwesenheiten** | Katalog, Konten, Anträge, Betriebsferien | Marktkonform — bei allen Wettbewerbern im Basistarif |
| **Soll/Ist-Abgleich** | `arbeitstag`-Aggregat mit Pausen, Rundung, Anomalien | Das Herz der Auswertung |
| **ArbZG/JArbSchG/MiLoG** | Serverseitiges Enforcement | Rechtspflicht, nicht verhandelbar |
| **Feiertage** | 16 Bundesländer + AT/CH, pro Standort auflösbar | Rechtspflicht |
| **Freigabekette** | Stempel-Prüfer → Freigeber → Lohn-Überträger | Die Kette ist der Prozess |
| **Festschreibung** | Schreibsperre nach Stufe 3 | GoBD-Kern |
| **Storno statt Löschen** | Pflichtgrund, Audit-Snapshot | GoBD-Kern |
| **Korrektur-Workflow** | Antrag, Alt/Neu-Snapshot, Entscheidung | Der Prozess, den der Kunde täglich nutzt |
| **Roh↔Bearbeitet-Schalter** | 1-Klick, für Verwalter und Mitarbeiter | Differenzierer #1 |
| **Änderungsprotokoll** | Überall eingebunden, nicht auf 3 Seiten | Differenzierer #1 |
| **Audit-Kette** | Hash-Chain, verifizierbar | GoBD-Kern |
| **Lohn-Pull-API** | CSV, XML, JSON, DATEV + Webhooks **+ Lohnarten-Mapping + Delta-Semantik** | Differenzierer #2 |
| **Lohn-Export-Läufe** | Bestehende LODAS/LUG/INI-Läufe | Bestandsschutz |
| **Lizenz- und Rechtebündel** | **Ein Konto je Person**, zwei Bündel (Verwaltung / Selbst-Zeit), keine Zweitkonten | Differenzierer #5 |
| **Rollenmodell + RBAC** | **8 Rollen** (6 heute + 3 neu − 1 Migration), Matrix, serverseitig durchgesetzt | Ohne das ist alles andere wertlos |
| **DSGVO-Betroffenenrechte** | Art. 15, 16, 17 + **GPS-Widerruf** | Rechtspflicht mit Frist |
| **ERP-Sync** | Aufträge + Mitarbeiter, bidirektional | Primär-Use-Case #1 |
| **Bulk-Import** | Mitarbeiter, Aufträge, Zeitmodelle | Ein Kunde mit 300 MA braucht das |
| **Versionierte API** | `X-API-Version`, OpenAPI 3.1, ReDoc, Swagger, `llms.txt` | Vertrag statt Implementierung |
| **Versions-Footer** | App/API/Build, für alle Rollen | Betriebsinfrastruktur |
| **Smarter Startbildschirm** | Feiertage, Termine, Aufgaben je Rolle | Baustein A |
| **Mandantentrennung** | RLS + `SET LOCAL` | Zweite Verteidigungslinie |
| **Self-Hosting + DR** | Docker Compose, PITR, `restore.sh`, RPO/RTO | Differenzierer #3 |
| **§3b EStG Zuschläge** | Nacht/Sonntag/Feiertag/Samstag/Vorfeiertag, Grundlohn, 50-€-Deckel, Ist-basiert | Steuerpflicht — ohne das ist der Lohn-Export unbrauchbar |
| **Mitbestimmungs-Dokumentation** | Zugriffs- und Auswertungsverzeichnis je Modul, `betriebsrat_readonly` | Voraussetzung für jeden Kunden mit Betriebsrat |

> **Stage-2-Klarstellung (2026-12-09):** Diese Tabelle beschreibt den
> **Bauumfang** von V1, nicht den Reifegrad des Ist-Systems. Fünf der
> Fähigkeiten oben sind in `ENTERPRISE_BLUEPRINT.md` §10.1 als offene
> Entscheidungen geführt — sie sind seit dem 2026-12-09 durch Defaults
> entschieden (`docs/BLUEPRINT_EGM_VETO.md` §5) und blockieren den Bau nicht
> mehr. Der Ist-Zustand steht in `docs/GAP_AUDIT.md`.

### 1.2 Was in V1 **nicht** enthalten ist — und warum

| Nicht in V1 | Warum nicht | Wohin es gehört |
|---|---|---|
| **Team-Chat** | Ein Chat ist ein eigenes Produkt mit eigenem Missbrauchs- und Moderationsproblem. Er ist marktkonform, aber nicht kaufentscheidend für Zeiterfassung. | Modul, Haken 1–4 |
| **Offline-Nano-Moderator** | Setzt den Chat voraus. Die Modellauswahl ist eine eigene Entscheidung. | Option im Chat-Modul |
| **Säule B (Planung)** | Der größte Funktionsblock. Ohne Stammdaten (Artikel, Abteilung, Phase) wäre er ein zweites, unverbundenes System. | Stufe S6, Haken 1–4 |
| **Artikel/Material** | Gehört zu Säule B. Die Artikel-Quelle (ERP-Import vs. Pflege) ist eine offene Frage. | Stufe S2 als Stammdatum, Säule B als Nutzung |
| **Maschinen-/Geräteverwaltung** | Ein eigenes Geschäftsfeld. 123erfasst hat dafür ein eigenes Modul mit Telematik-Portalen. | Spätere Ausbaustufe |
| **Nachkalkulation** | Setzt Artikel und Phasen voraus. | Säule B |
| **Fahrtenbuch (steuerkonform)** | Eigenes Rechtsgebiet. Das Fahrzeit-Protokoll ist der Einstieg, nicht das Fahrtenbuch. | Spätere Ausbaustufe |
| **Lagerverwaltung** | Ein Handwerksbetrieb ohne Lager soll nicht gezwungen werden, eines zu führen. | Optional, `artikel.lagerbestand` nullable |
| **Kostenlose Einstiegsstufe** | Eine Preismodellentscheidung, keine Architekturfrage. | Kaufmännisch |
| **i18n** | Der Markt ist DACH. Ein Kunde, der Deutsch nicht spricht, ist nicht die Zielgruppe. | Bei Bedarf |
| **Mobile App (nativ)** | PWA mit Offline-Queue deckt den Bedarf. Eine native App ist ein eigenes Projekt. | Spätere Ausbaustufe |
| **Rechnungsstellung** | Alle Wettbewerber haben es — aber es ist ein anderes Produkt. TimeStamps ist Zeiterfassung, kein Rechnungsprogramm. | Integration über ERP-Sync |

**Zur Rechnungsstellung:** Das ist die bewussteste Auslassung. Hero, Craftnote
und 123erfasst sind Rechnungsprogramme mit Zeiterfassung — TimeStamps ist
Zeiterfassung mit ERP-Anbindung. Der Kunde, der eine Rechnung schreiben will,
bringt ein Rechnungsprogramm mit. Diese Positionierung ist eine Entscheidung,
keine Lücke.

---

## 2. Die vier Erweiterungshaken

Jedes Modul dockt an genau vier definierte Punkte an. Ein Modul, das einen
fünften braucht, ist ein Hinweis, dass die Grenze falsch gezogen ist.

### Haken 1 — Datenbank

```
Regeln:
  · Kern-Tabellen bleiben unverändert
  · Module fündigen eigene Tabellen mit eigenem Präfix hinzu
  · Fremdschlüssel auf Kern-Tabellen: nur ON DELETE RESTRICT
  · Jede Modul-Tabelle trägt tenant_id und unterliegt RLS
  · Migrationen sind additiv — kein Umbau von Kern-Spalten
```

**Die Prüfung:** Ein Modul darf eine Kern-Tabelle **lesen**, aber nicht
**umbauen**. Wenn ein Modul eine neue Spalte an einer Kern-Tabelle braucht,
ist das ein Signal — entweder gehört die Entität in den Kern, oder das Modul
braucht eine eigene Tabelle.

**Der Wächter:** `scripts/check_schema_drift.py` prüft, ob eine Modellspalte
in der Datenbank fehlt. Er wird um eine Prüfung erweitert, die Kern-Tabellen
gegen unerlaubte Modul-Änderungen schützt.

**Warum `ON DELETE RESTRICT` und nicht `CASCADE`:** Ein Modul, das beim
Löschen eines Auftrags dessen Stempelungen mitlöscht, zerstört die
GoBD-Nachvollziehbarkeit. `RESTRICT` erzwingt, dass das Modul die Reihenfolge
selbst entscheidet — und dass ein Fehler sichtbar wird statt still zu
kaskadieren.

### Haken 2 — API

```
Regeln:
  · Jedes Modul registriert einen Router mit eigenem Präfix
  · Jeder Modul-Router hängt eine Lizenz- und Aktivierungs-Vorbedingung ein
  · Jeder Modul-Endpunkt deklariert seine Scopes
  · Jeder Modul-Endpunkt erscheint in derselben OpenAPI-Spezifikation
  · Modul-Endpunkte nutzen dieselben Service-Layer-Konventionen
```

**Die wichtigste Regel:** Ein Modul darf **keinen zweiten Weg** zu einer
Kern-Fähigkeit bauen. Wenn ein Chat-Modul Lohn-Daten braucht, ruft es den
Lohn-Service auf — es baut keinen eigenen Lohn-Export. Das ist die Regel, deren
Verletzung P0-1 erzeugt hat.

**Die Vorbedingung als Code:**

```python
# Jeder Modul-Router
router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
    dependencies=[Depends(require_modul_aktiv("chat"))],
)
```

```python
async def require_modul_aktiv(modul: str):
    """403 wenn das Modul nicht aktiv oder nicht lizenziert ist."""
    async def pruefer(...):
        if not aktiv(modul) or not lizenziert(modul):
            raise HTTPException(
                403,
                {"code": "modul_nicht_verfuegbar",
                 "message": f"Das Modul '{modul}' ist nicht aktiviert.",
                 "hinweis": "Aktivieren Sie das Modul unter Einstellungen → Branchen."}
            )
    return pruefer
```

**Die Reihenfolge ist nicht verhandelbar:** Erst die API-Grenze, dann die
UI-Grenze. Eine UI, die etwas ausblendet, das die API erlaubt, ist Kosmetik.
Eine API, die etwas verweigert, das die UI anbietet, ist ein Support-Ticket.

**Und die Abgrenzung:** Modul-Aktivierung ist **keine** Sicherheitsgrenze
(`ENTERPRISE_BLUEPRINT.md` B.1). Sie verweigert den Zugriff auf ein
**Produktfeature**, nicht auf **Daten**. Die Rollenberechtigung bleibt davon
unberührt.

### Haken 3 — Berechtigungen

```
Regeln:
  · Jedes Modul deklariert seine eigenen Rechte
  · Rechte werden in der zentralen RBAC-Matrix registriert
  · Ein Modul darf keine bestehenden Kern-Rechte verändern
  · Ein Modul darf Rechte nur einschränken, nie erweitern
```

**Die Regel, die zählt:** Ein Modul kann einem Nutzer **niemals** mehr Rechte
geben, als er im Kern hat. Ein Chat-Modul macht einen `mitarbeiter` nicht zum
Admin. Ein Planungsmodul macht einen `kolonnenfuehrer` nicht zum
`projektleiter`.

**Die Registrierung:**

```python
# Jedes Modul deklariert seine Rechte
MODUL_RECHTE = {
    "chat": [
        ("chat:lesen", "Nachrichten lesen", {ALLE_ROLLEN}),
        ("chat:schreiben", "Nachrichten schreiben", {ALLE_ROLLEN}),
        ("chat:moderieren", "Nachrichten moderieren", {VERWALTUNG}),
        ("chat:exportieren", "Chat exportieren", {VERWALTUNG}),
    ],
}
```

**Der Wächter:** Die RBAC-Matrix wird parametrisiert getestet — jede Rolle ×
jedes Recht. Eine Lücke in der Matrix ist ein Testfehler.

### Haken 4 — UI-Slots

```
Regeln:
  · Der Kern definiert benannte Slots
  · Module registrieren Komponenten für Slots
  · Ein Slot zeigt nur Komponenten von Modulen, die aktiv UND lizenziert sind
  · Der Slot rendert nie eine Komponente, deren Modul nicht geladen werden konnte
```

**Die definierten Slots:**

| Slot | Wo | Was ein Modul hier einhängen darf |
|---|---|---|
| `navigation` | Sidebar | Einen Navigationseintrag |
| `startbildschirm` | Startbildschirm | Eine Kachel oder Aufgabenliste |
| `detail` | Detailansicht eines Fachobjekts | Einen zusätzlichen Abschnitt |
| `aktion` | Aktionsleiste eines Fachobjekts | Eine zusätzliche Aktion |
| `kontext` | Kontextmenü | Einen Menüpunkt |
| `einstellungen` | Einstellungsseite | Einen Einstellungsblock |

**Die Regel:** Ein Slot ist eine Erweiterungsmöglichkeit, **keine
Sicherheitsgrenze**. Die Durchsetzung liegt in der API (Haken 2). Ein Slot, der
eine Aktion anbietet, die das Backend verweigert, ist genau der Fehler, den
`docs/GAP_AUDIT.md` P2-6 beschreibt.

**Die fail-open-Regel für Slots:** Wenn ein Modul nicht geladen werden kann,
rendert der Slot **nichts** — er wirft keinen Fehler. Ein Netzwerkfehler darf
niemanden seine Navigation nehmen
(`zeitralle/frontend/src/store/moduleFlagsStore.ts:7-10`). Das ist bewusst so
und bleibt so.

---

## 3. Wie ein Modul andockt — am Beispiel Chat

Ein konkretes Beispiel macht die vier Haken greifbar.

### 3.1 Haken 1 — Datenbank

```
chat_kanal            (id, tenant_id, name, typ, referenz_id)
chat_mitglied         (id, tenant_id, kanal_id, mitarbeiter_id)
chat_nachricht        (id, tenant_id, kanal_id, absender_id, inhalt, erstellt_am)
chat_anhang           (id, tenant_id, nachricht_id, dateiname, mime_typ, groesse, sha256)
chat_moderation       (id, tenant_id, nachricht_id, regel, aktion, score, moderiert_am)
chat_signatur         (id, tenant_id, anhang_id, unterzeichner, zeitstempel, hash)
```

**Beziehungen zum Kern:**
- `chat_mitglied.mitarbeiter_id → mitarbeiter.id ON DELETE RESTRICT`
- `chat_nachricht.absender_id → mitarbeiter.id ON DELETE RESTRICT`

**Kein `ON DELETE CASCADE`.** Wird ein Mitarbeiter deaktiviert, bleiben seine
Nachrichten erhalten — sie sind Teil der Projektkommunikation und damit
Nachweis.

### 3.2 Haken 2 — API

```
GET    /api/v1/chat/kanaele              Scope: chat:lesen
POST   /api/v1/chat/kanaele              Scope: chat:schreiben
GET    /api/v1/chat/kanaele/{id}/nachrichten   Scope: chat:lesen
POST   /api/v1/chat/kanaele/{id}/nachrichten   Scope: chat:schreiben
POST   /api/v1/chat/nachrichten/{id}/anhang    Scope: chat:schreiben
POST   /api/v1/chat/anhaenge/{id}/signieren    Scope: chat:schreiben
POST   /api/v1/chat/nachrichten/{id}/moderieren  Scope: chat:moderieren
GET    /api/v1/chat/export                Scope: chat:exportieren
```

Alle mit `dependencies=[Depends(require_modul_aktiv("chat"))]`.

**Was der Chat nicht tut:** Er ruft den Lohn-Service nicht auf, er exportiert
keine Lohn-Daten, und er baut keinen eigenen Export-Weg. Wenn ein
Chat-Anhang eine Lohn-Datei ist, ist sie ein Anhang wie jeder andere — mit
DLP-Regeln.

### 3.3 Haken 3 — Berechtigungen

```
chat:lesen        → alle Rollen
chat:schreiben    → alle Rollen
chat:moderieren   → Verwaltungsrollen
chat:exportieren  → Verwaltungsrollen
```

**Kein Recht erweitert ein Kern-Recht.** `chat:moderieren` gibt einem
`mitarbeiter` keine Verwaltungsrechte — es ist ein eigenes Recht, das nur
Verwaltungsrollen haben.

### 3.4 Haken 4 — UI-Slots

```
navigation:      "Chat" (mit Badge für ungelesene Nachrichten)
startbildschirm: "Ungelesene Nachrichten: 3"
detail:          Chat-Abschnitt in der Auftragsdetailansicht
aktion:          "Im Chat teilen" in der Regiebericht-Detailansicht
kontext:         "Im Chat erwähnen"
einstellungen:   Chat-Einstellungen (DLP-Regeln, Moderator)
```

---

## 4. Die Wand im Code durchsetzen

Eine dokumentierte Grenze, die niemand prüft, ist keine Grenze. Fünf Wächter:

| Wächter | Was er prüft | Existiert? |
|---|---|---|
| **Schema-Drift** | Modellspalte fehlt in der Datenbank | ✅ `scripts/check_schema_drift.py` |
| **SQL-Objekte** | Roh-SQL nennt eine Relation, die nie angelegt wurde | ✅ `scripts/check_sql_objects.py` |
| **Migrationskette** | Zwei Alembic-Köpfe, fehlender Vorfahre | ✅ `test_migration_chain.py` |
| **Vertrag** | Router ruft eine Methode auf, die nicht existiert | ✅ `tests/contract_check.py` |
| **Kern-Schutz** | Modul baut eine Kern-Tabelle um | ❌ **neu** |
| **RBAC-Matrix** | Jede Rolle × jedes Recht ist getestet | ❌ **neu** |
| **OpenAPI-Konformität** | Implementierung erfüllt die Spezifikation | ❌ **neu** |
| **Modul-Grenzen** | Ein Modul importiert ein anderes Modul | ❌ **neu** |
| **Parallele Wege** | Zwei Endpunkte liefern dasselbe Format | ❌ **neu** |

**Die vier neuen Wächter sind der eigentliche Wert dieses Dokuments.** Sie
machen aus der Wand eine Prüfung.

**Zum Wächter „Parallele Wege":** Er ist der wichtigste, weil er genau den
Fehler verhindert, der P0-1 erzeugt hat. Er prüft, ob zwei Endpunkte
dasselbe Ausgabeformat liefern. Wenn ja, muss einer verschwinden oder beide
müssen denselben Service benutzen.

---

## 5. Was V1 nicht ist — die ehrliche Liste

Diese Liste ist unangenehm, aber sie gehört in ein Spec-Dokument. Sie
benennt, was ein Kunde in V1 **nicht** bekommt, obwohl es der Wettbewerb hat.

| Fehlt in V1 | Wettbewerber, der es hat | Warum es trotzdem okay ist |
|---|---|---|
| **Angebote und Rechnungen** | Hero, Craftnote, 123erfasst, Plancraft | TimeStamps ist Zeiterfassung, kein Rechnungsprogramm. Der Kunde bringt eines mit — oder nutzt den ERP-Sync. |
| **GAEB/DATANORM-Import** | Plancraft, Craftnote, 123erfasst | Über `external_id` und Bulk-Import anschlussfähig. DATANORM ist ein Adapter, kein Kern. |
| **Kostenlose Einstiegsstufe** | Clockodo (1 User), 123erfasst (bis 10 MA) | Eine kaufmännische Entscheidung. Technisch ist ein Free-Tier eine Lizenzvariante. |
| **Maschinen-/Gerätetelematik** | 123erfasst (eigenes Modul) | Ein eigenes Geschäftsfeld mit Herstellerportalen. |
| **Native Mobile App** | alle | PWA mit Offline-Queue deckt den Bedarf. |
| **KI-Funktionen** | Clockodo, Hero, 123erfasst | Der Offline-Nano-Moderator ist die Antwort — aber er ist ein Modul, nicht V1. |
| **Fahrtenbuch** | Craftnote (steuerkonform) | Das Fahrzeit-Protokoll ist der Einstieg. Das Fahrtenbuch ist ein eigenes Rechtsgebiet. |

**Zur ehrlichen Einordnung:** Die ersten drei Zeilen sind die
schmerzhaftesten. Ein Handwerkskunde, der heute zu 123erfasst wechselt,
bekommt Angebote, Rechnungen und GAEB in einem System. TimeStamps verlangt
dafür ein zweites System. **Das ist eine Positionierungsentscheidung, keine
technische Unfähigkeit** — aber sie muss bewusst getroffen und im Vertrieb
klar kommuniziert werden.

**Der Trost:** Plancraft verkauft „MCP + API Connect" als Add-on für 19,90 €
und Hero liefert API-Zugang erst ab dem mittleren Plan
(`docs/COMPETITOR_BENCHMARK.md` §2.3, §2.5). Eine **offene** Enterprise-API
ist ein Verkaufsargument, das die fehlende Rechnungsstellung teilweise
kompensiert — für Kunden, die bereits ein Rechnungsprogramm haben, ist
TimeStamps damit die bessere Wahl.

---

## 6. Die Reihenfolge der Stufen

Vollständige Beschreibung in `docs/ENTERPRISE_BLUEPRINT.md` §9. Hier nur die
Zuordnung zur Wand:

| Stufe | Was | Seite der Wand |
|---|---|---|
| **S0 — Stopfen** | `require_admin` verengen, DATEV-Rollenprüfung, Festschreibung, CORS | V1, zwingend |
| **S1 — Fundament** | RLS, Rollenkette, GPS-Consent-API, CI scharf, toter Code | V1, zwingend |
| **S2 — Stammdaten** | `MitarbeiterService`, Artikel, Abteilung, Phase, Standort | V1 (Stammdaten), Vorbereitung für Säule B |
| **S3 — Vertrag** | API-Versionierung, OpenAPI, Keys, Scopes, Idempotenz, Webhooks, Pull-API | V1, zwingend |
| **S4 — Lizenz** | Lizenzmodell, Rechtebündel je Konto, Selbst-Stempel-Recht | V1, zwingend |
| **S5 — Sichtbarkeit** | Versions-Footer, Roh↔Bearbeitet, Startbildschirm | V1, zwingend |
| **S6 — Säule B** | Auftrags-/Phasenplanung, Einsatzplanung, Abnahme, Regiebericht | **jenseits der Wand** |
| **S7 — Betrieb** | PITR, `restore.sh`, Monitoring, RPO/RTO-Nachweis | V1, zwingend |
| **S8 — Module** | Chat mit DLP, Nano-Moderator, Konto-Sperre | **jenseits der Wand** (Konto-Sperre: V1) |

**Eine Korrektur zur Zuordnung:** Die **Admin-Zugriffssperre** (Baustein
B.6) ist **V1**, nicht S8. Sie ist eine Sicherheitsfunktion und unterliegt
dem fail-closed-Prinzip — sie gehört nicht in eine spätere Stufe. In der
Tabelle steht sie bei S8, weil sie technisch mit den Modulen zusammen
gebaut wird; das ist ein Fehler in der Tabelle, nicht in der Sache.

**Die Reihenfolge ist nicht beliebig:** S0 und S1 sind die Voraussetzung für
alles Weitere. Ein Modul auf einem Fundament mit offenen
Autorisierungslücken zu bauen heißt, die Lücken zu multiplizieren.

---

## 7. Wann die Wand verschoben wird

Die Wand ist ein Vertrag, kein Naturgesetz. Sie wird verschoben, wenn eines
von drei Kriterien zutrifft — und nur dann:

| Kriterium | Beispiel |
|---|---|
| **Ein Kunde verlangt es verbindlich** | Ein Großkunde macht den Chat zur Vertragsbedingung. Dann wird er V1 — mit den Konsequenzen für den Zeitplan. |
| **Es ist eine Rechtspflicht** | Der GPS-Widerruf war zuerst als „später" geplant und ist jetzt V1, weil er eine Frist hat. |
| **Die Wand erzeugt einen technischen Bruch** | Wenn ein Haken sich als unzureichend erweist, wird er korrigiert — bevor das Modul gebaut wird. |

**Was die Wand nicht verschiebt:** Ein Wettbewerber hat es. Ein Kunde
„wünscht" es. Es wäre „schön". Das sind Argumente für die Roadmap, nicht für
V1.

**Die Pflicht bei jeder Verschiebung:** Die Wand wird im Dokument
nachgezogen — mit Begründung und Datum. Eine Wand, die still verschoben wird,
ist keine Wand mehr.

---

## 8. Offene Entscheidungen zur Wand

> **Stage-2-Nachtrag (2026-12-09):** Sechs der sieben Fragen sind entschieden.
> Frage 7 bleibt bewusst offen — sie ist eine Produktentscheidung, keine
> Spezifikationsfrage. Die Defaults gelten, solange der Auftraggeber nicht
> widerspricht. Begründungen: `docs/BLUEPRINT_EGM_VETO.md` §5.

| # | Frage | Default-Empfehlung |
|---|---|---|
| 1 | Team-Chat: Modul oder Grundausstattung? | **Modul hinter der Wand, nicht V1.** Ein Kunde, der „Zeiterfassung" bestellt, erwartet keinen Chat. Stufe S8 |
| 2 | Nano-Moderator: Standard im Chat-Modul oder Add-on? | **Add-on im Chat-Modul.** Reihenfolge: Chat (S8) → Eval-Datensatz aus dem Betrieb → Moderator (S9). Nicht parallel. Der Moderator ist unterbestimmt (`BLUEPRINT_EGM_VETO.md` §2.7, Score 1,17/4) und braucht ein Eval-Set, das erst entstehen kann, wenn der Chat läuft |
| 3 | Säule B in einem oder zwei Schritten? | **Zwei Schritte.** Erst Planung (Phasen, Ressourcen, Termine), dann Abnahme. Die Abnahme braucht die digitale Kundenabnahme mit Unterschrift — die im Kern schon existiert — aber die Planung ist die größere Arbeit |
| 4 | Wird ein Lager geführt? | **Nein, nicht in V1.** `artikel.lagerbestand` bleibt ein Feld ohne Logik. Lager ist ein eigenes Modul hinter der Wand |
| 5 | Kostenlose Einstiegsstufe? | **Nein.** Eine kostenlose Stufe braucht ein Lizenzmodell, das es nicht gibt (`subscription_tier` hat keinen Leser). Ohne Lizenzzählung ist „kostenlos" nicht abgrenzbar. Nach dem Lizenzmodell neu entscheiden |
| 6 | Native Mobile App oder PWA? | **PWA bleibt.** Aber die PWA muss zuerst die Offline-Kernfunktion richtig machen — der Server-Timestamp-Bug (`docs/GAP_AUDIT.md` P0-8) macht das Offline-Stempeln heute falsch. Eine native App würde denselben Fehler nur schöner ausliefern |
| 7 | Rechnungsstellung jemals Teil des Produkts? | **Bleibt offen.** Siehe unten |

**Zu Frage 7:** Das ist die strategischste Frage. Sie entscheidet, ob
TimeStamps ein Zeiterfassungs-Spezialist bleibt oder eine Handwerker-Suite
wird. Beides ist legitim — aber die Antwort bestimmt alles Weitere: den
Kern, die Haken, die Lizenzen, den Vertrieb. Sie gehört in eine
Produktentscheidung, nicht in dieses Dokument.

**Was die Gegenprüfung zu Frage 7 beiträgt:** Die Handwerks-Zielgruppe hat
zwei Lücken, die in dieselbe Richtung zeigen — **Maschinen-Stundensätze**
(`app/models/maschine.py:25-58` hat keine Kostenspalte) und
**Foto/Aufmaß** (nur ein Freitextfeld, `app/models/aussendienst.py:110-114`).
Beide sind Leistungsabrechnung, nicht Rechnungsstellung. Sie können gebaut
werden, **ohne** die Frage 7 zu beantworten — und sie schließen die größte
Kluft zur Handwerks-Konkurrenz. Die Rechnungsstellung selbst bleibt hinter
der Wand.

---

## 9. Verifikation

**Was geprüft wurde:**
- Jede V1-Fähigkeit ist gegen `docs/GAP_AUDIT.md` abgeglichen — die
  Fähigkeiten, die dort als „trägt der Kern" stehen, sind in V1
  wiederzufinden
- Jede Fähigkeit jenseits der Wand hat einen benannten Haken
- Die vier Haken sind gegen die vorhandenen Wächter geprüft

**Was nicht geprüft wurde:**
- Ob die Haken ausreichen — das zeigt sich erst beim ersten Modul
- Die Aufwandsschätzung der Stufen
- Die Reihenfolge der Stufen S6/S8 gegeneinander
