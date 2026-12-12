# Enterprise-Blueprint — TimeStamps

> **Basis:** `main @ 9fc9a15` · **Stand:** 2026-12-09 · **Status:** Zielbild,
> nicht implementiert · **Geltungsbereich:** Architektur und Produktvertrag
> für die Enterprise-Ausbaustufe
>
> **Zugehörige Dokumente:**
> - `docs/GAP_AUDIT.md` — Ist-Stand mit Datei:Zeile-Belegen
> - `docs/COMPETITOR_BENCHMARK.md` — Wettbewerbsabgleich (6 Anbieter)
> - `docs/RBAC_MATRIX.md` — Rollen, Rechte, Freigabekette
> - `docs/DATA_MODEL.md` — Ziel-Datenmodell
> - `docs/OPENAPI_CONTRACT.md` — API-Vertrag, Versionierung, Sync
> - `docs/SPEC_WALL.md` — Kern-V1-Abgrenzung und Erweiterungshaken
>
> **Lesehilfe:** Dieses Dokument beschreibt, **was** gebaut wird und **warum**.
> Es enthält bewusst keine Implementierungsdetails — die stehen in den
> Teil-Dokumenten. Wo eine Entscheidung offen ist, steht sie in §10 und nicht
> versteckt im Fließtext.

---

## 1. Ausgangslage

### 1.1 Was da ist

TimeStamps ist ein mandantenfähiges Zeiterfassungssystem für Kolonnen-Betriebe
(Bau/Handwerk) mit FastAPI-Backend und React-Frontend, self-hosted auf eigener
Infrastruktur. Der Kern ist ungewöhnlich gut:

- **Unveränderliche Rohdaten** — Stempelungen sind per DB-Trigger gegen
  Überschreiben geschützt, Korrekturen erzeugen Neuanlage + Storno atomar
- **Audit-Hash-Chain v2** in der Datenbank mit Verifikationsfunktion
- **GoBD-Storno statt Löschen** mit Pflichtgrund
- **Rollenmodell mit harter Stempel-Trennung** — per DB-CHECK erzwungen
- **3-Stufen-Monatsabschluss** mit Blocker-Snapshot
- **Lohn-Export-Lauf** mit Prüfsumme und Delta-Idempotenz
- **Digitale Kundenabnahme** mit Unterschrift, Zeitstempel und PDF-Hash
- **Offsite-Backup** mit restic, Encrypt-first-Gate und Restore-Test

Vier Fähigkeiten sind vorhanden, aber in diesem Dokument bisher nicht genannt
— sie sind verkaufsfähig und werden nicht verkauft
(`docs/BLUEPRINT_EGM_VETO.md` §4):

- **§3b-EStG-Engine mit Kaskade** — minutenexakte Aufteilung in Nacht-,
  Sonntags-, Feiertags-, Samstags- und Vorfeiertagsanteile inklusive
  §3b Abs. 5 (`app/services/sfn_3b.py:224-241`). Kein Wettbewerber in
  `COMPETITOR_BENCHMARK.md` rechnet das so.
- **MuSchG- und JArbSchG-Modelle** — Mutterschutz und Jugendschutz sind
  Rechtspflichten, die viele Zeiterfassungen nicht abbilden
  (`app/models/muschutz.py`, `app/models/jugendschutz.py`).
- **Audit-Verifikation im Restore-Test** — der Restore prüft nicht nur
  Dateien, sondern rechnet die Audit-Hash-Chain neu
  (`zeitralle/scripts/server_restore_test.sh:121-132`).
- **Schichtzyklus mit Gruppen-Offset** — echte Wechselschicht-Rotation statt
  Schichtplan-Bastelei (`app/models/schichtplan.py:210-219`).

Details und Belege: `docs/GAP_AUDIT.md` §4.

### 1.2 Was fehlt

Drei Säulen fehlen, und sie fehlen nicht zufällig — sie fehlen, weil das
System als Zeiterfassung gewachsen ist und nicht als Plattform:

1. **Durchgesetzte Autorisierung.** Es gibt zwei Wege zum selben Lohnformat,
   nur einer ist abgesichert. `require_admin` schließt eine Feldrolle ein.
   Die Rollenkette Prüfer → Freigeber → Lohn existiert nicht und ist invertiert.
   Die Monats-Festschreibung wird nicht durchgesetzt.
2. **Stammdaten-Management.** Es gibt keine Mitarbeiter-CRUD-API, keine
   Artikel, keine Abteilungen, keine Projektphasen. Ein Kunde mit 300
   Mitarbeitenden kann diese nicht selbst anlegen.
3. **Betriebsreife.** Keine Mandantentrennung auf DB-Ebene, CI-Security-Gate
   läuft mit `continue-on-error`, 673 Zeilen Archiv-API sind nicht erreichbar,
   kein Monitoring.

Details: `docs/GAP_AUDIT.md` §1–§3.

### 1.3 Wo der Markt steht

Der Wettbewerb ist bei Basisfunktionen gesättigt. Alle untersuchten Anbieter
haben Zeiterfassung, Urlaub, Stundenkonto und Rollen. Fünf Dinge hat **keiner**
von ihnen — und genau dort liegt die Positionierung:

| Differenzierer | Warum er zieht |
|---|---|
| Rohdaten ↔ bearbeitete Daten als sichtbarer Schalter, für Verwalter **und** Mitarbeiter | Der Markt kennt nur „Bearbeitungssperre". Kunden mit Betriebsprüfungsangst kaufen Nachvollziehbarkeit. |
| Provider-unabhängige Lohn-Pull-API statt DATEV-Zwang | Alle Handwerks-Anbieter binden an DATEV. Kunden mit SAP, Sage oder eigener Lohnabrechnung müssen heute einen Umweg gehen. |
| Self-Hosting mit 1-Befehl-Restore, RPO ≤ 15 min / RTO ≤ 30 min | Alle untersuchten Anbieter sind reine Cloud-Produkte. Für DSGVO-sensible Kunden ist das ein Ausschlusskriterium. |
| Lokaler Offline-Nano-Moderator für den Team-Chat, ohne Internet-Abfluss | Hero und 123erfasst verkaufen KI als Cloud-Service mit Credits. Das Gegenmodell ist datenschutzrechtlich die einfachere Position. |
| Ein Konto, zwei Rechtebündel: Büro und Baustelle ohne Kontowechsel | Der Markt trennt „Büro-Lizenz" und „App-Lizenz" preislich, aber oft auch technisch in zwei Apps. Ein Konto mit klaren Rechten ist der einfachere Weg — und der ehrlichere. |

Details: `docs/COMPETITOR_BENCHMARK.md` §4.

---

## 2. Leitprinzipien

Sieben Prinzipien. Sie sind Entscheidungsregeln, keine Dekoration — jede
Architekturfrage wird an ihnen gemessen.

### P1 · Zwei Säulen, ein Fundament

Reine Zeiterfassung und Ressourcenplanung sind **getrennte Produkte auf
gemeinsamen Stammdaten**. Säule A muss vollständig ohne Säule B funktionieren.
Wer nur stempeln will, darf nie eine Planungstafel sehen, und wer plant, muss
nicht stempeln. Siehe Baustein A.

### P2 · Modular heißt nicht beliebig

Module sind schaltbar, Branchen-Presets sind Vorschläge, Lizenzen sind
kontingentierbar. **Sicherheitsgrenzen sind es nicht.** Ein abgeschaltetes
Modul ist kein Sicherheitsfeature, eine ausgeblendete Navigation kein Schutz.
Siehe Baustein B.

### P3 · Jede Grenze wird auf der Server-Seite gezogen

Die UI darf Dinge ausblenden, die das Backend verweigert. Sie darf niemals
Dinge anbieten, die das Backend verweigert. Wer eine Rolle hat, sieht genau das,
was diese Rolle darf — nicht mehr und nicht weniger.

### P4 · Rohdaten sind heilig, Bearbeitung ist sichtbar

Eine Stempelung wird nie überschrieben. Jede Korrektur erzeugt einen neuen
Datensatz und storniert den alten. Beide bleiben sichtbar — für den Verwalter
und für den Mitarbeiter. Siehe Baustein E.

### P5 · Ein Vertrag, eine Wahrheit

Es gibt **eine** versionierte API mit **einer** OpenAPI-Spezifikation. Die
Spezifikation ist der Vertrag, nicht die Implementierung. Kein zweiter,
paralleler Weg zum selben Zweck — das ist die Ursache von P0-1.

### P6 · Der Kunde kann aussteigen

Self-Hosting, offene Exportformate, 1-Befehl-Restore, dokumentiertes
Datenmodell. Ein Kunde, der nicht gehen kann, ist kein Kunde, sondern ein
Gefangener. Das ist ein Verkaufsargument, kein Kostenfaktor.

### P7 · Ehrlichkeit vor Vollständigkeit

Wo eine Funktion nicht existiert, gibt es einen `501` mit Begründung, kein
`200` mit Fantasiedaten. Wo eine Zahl nicht berechenbar ist, steht „—".
Wo ein Test nicht läuft, steht das im CI-Report. Diese Kultur ist im
vorhandenen Code bereits gelebt (`app/routers/auftraege.py:444-450`,
`zeitralle/frontend/src/components/cockpit/CockpitKpiBlock.tsx:5-7`) und wird
nicht aufgegeben.

---

## 3. Baustein A — Zwei-Säulen-Trennung & smarter Startbildschirm

### A.1 Die Trennung

```
┌─────────────────────────────────────────────────────────────────┐
│                     GEMEINSAME STAMMDATEN                        │
│  Mandant · Bundesland · Feiertage · Mitarbeiter · Abteilungen ·  │
│  Kolonnen · Qualifikationen · Aufträge · Artikel · Lizenzen      │
└───────────────────┬─────────────────────────┬───────────────────┘
                    │                         │
      ┌─────────────▼─────────────┐ ┌─────────▼─────────────────────┐
      │  SÄULE A                  │ │  SÄULE B                      │
      │  Reine Zeiterfassung      │ │  Ressourcen-, Phasen- &       │
      │                           │ │  Auftragsplanung              │
      │  · Stempeln (App/Kiosk/   │ │  · Aufträge & Projektphasen   │
      │    Terminal/Offline)      │ │  · Mitarbeiter-Einsatzplanung │
      │  · Zeitmodelle            │ │  · Team-/Kolonnenplanung      │
      │  · 2-/3-/4-Schichtmodelle │ │  · Maschinen-Einsatzplanung   │
      │  · Arbeitszeitkonto       │ │  · Artikel/Material je Phase  │
      │  · Jahresarbeitszeitkonto │ │  · Kundenabnahme mit          │
      │  · Urlaub/Abwesenheiten   │ │    Vor-Ort-Unterschrift       │
      │  · Soll/Ist-Abgleich      │ │  · Regieberichte              │
      │  · ArbZG/JArbSchG/MiLoG   │ │  · GPS-/Fahrzeit-Protokoll    │
      │  · Freigabekette          │ │  · Nachkalkulation            │
      │  · Lohn-Pull-API          │ │                                │
      └───────────────────────────┘ └────────────────────────────────┘
              │                              │
              └──────────────┬───────────────┘
                             │
                    ┌────────▼────────┐
                    │  Schnittmenge   │
                    │  Auftragsbuchung│
                    │  (Stempelung →  │
                    │   Leistung)     │
                    └─────────────────┘
```

### A.2 Was „einzeln aktivier- und lizenzierbar" technisch heißt

| Ebene | Anforderung | Was es verhindert |
|---|---|---|
| **Daten** | Säule-B-Entitäten (Projektphase, Einsatzplanung, Maschineneinsatz) existieren immer, sind aber ohne aktive Säule B nicht schreibbar | Datenverlust beim späteren Zuschalten |
| **API** | Säule-B-Endpunkte prüfen eine **Lizenz- und Aktivierungs-Vorbedingung** serverseitig und antworten `403` mit maschinenlesbarem Grund | „Abgeschaltetes Modul ist über die API voll nutzbar" (heutiger Zustand, P2-5) |
| **UI** | Navigation, Routen und Aktionen werden ausgeblendet | Verwirrung |
| **Lizenz** | Zählung je Lizenztyp, Durchsetzung gegen `tenant.max_users` | Unbegrenztes Anlegen von Konten (heutiger Zustand, P1-8) |

**Die Reihenfolge ist nicht verhandelbar:** Erst die API-Grenze, dann die
UI-Grenze. Eine UI, die etwas ausblendet, das die API erlaubt, ist Kosmetik.
Eine API, die etwas verweigert, das die UI anbietet, ist ein Support-Ticket.

**Kritische Abgrenzung:** Modul-Aktivierung ist **keine** Sicherheitsgrenze
und darf nie als solche benutzt werden. Siehe Baustein B, Doppelprinzip.

### A.3 Die Schnittmenge: Auftragsbuchung

Der einzige Punkt, an dem beide Säulen sich berühren, ist die **Buchung einer
Stempelung auf einen Auftrag oder eine Leistung**. Regeln:

1. Eine Stempelung **ohne** Auftragsbezug ist in Säule A der Normalfall und
   immer erlaubt.
2. Eine Stempelung **mit** Auftragsbezug setzt einen aktiven Auftrag voraus.
3. Ein Auftrag kann aus Säule B kommen oder als einfacher Auftragsstamm in
   Säule A gepflegt werden. Säule A braucht keine Phasen, keine Einsatzplanung
   und keine Abnahme, um auf Aufträge zu buchen.
4. Die Zuordnung ist **nachgelagert** möglich: Erst stempeln, dann dem Auftrag
   zuordnen. Das ist der Arbeitsablauf auf der Baustelle — niemand bucht
   während der Arbeit.

**Was das für die Architektur heißt:** `Zeitbuchung` (`zeiteintrag_leistungen`)
bleibt der einzige Kopplungspunkt. Weder Säule A noch Säule B importiert die
andere. Beide lesen die Stammdaten über dieselben Services.

### A.4 Der smarte Startbildschirm

Der Startbildschirm ist **rollenspezifisch** und zeigt genau drei Dinge — nicht
mehr. Jede weitere Kachel ist eine Entscheidung, die der Nutzer woanders
besser trifft.

```
┌──────────────────────────────────────────────────────────────────┐
│  Guten Morgen, M. Schneider                       Di., 09.12.2026 │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ HEUTE                                                      │  │
│  │ · Feiertag?      Nein (Nordrhein-Westfalen)                │  │
│  │ · Dein Dienst    06:00–14:30, Frühschicht, Kolonne Nord    │  │
│  │ · Deine Termine  2 Einsätze: 07:00 Baustelle A, 11:30 B    │  │
│  └────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ DEINE AUFGABEN (3)                                         │  │
│  │ · 2 Korrekturanträge warten auf deine Freigabe             │  │
│  │ · 1 Stundenzettel liegt zur Prüfung vor                    │  │
│  │ · Monatsabschluss 11/2026: Stufe „vorgesetzt" offen        │  │
│  └────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ KENNZAHLEN                                                 │  │
│  │ · 14 Kacheln, rollenspezifisch gefiltert                   │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

**Was heute fehlt und gebaut werden muss:**

| Element | Ist | Ziel |
|---|---|---|
| Bundesland-Feiertage | Bundesland ist nicht am Kalender-Modell, im Frontend lokaler State mit Default `'DE'` (`docs/GAP_AUDIT.md` P1-9) | Bundesland als **mandantenkonfigurierbares Feld** am Kalender, mit Standort-Übersteuerung je Mitarbeiter |
| Eigene geplante Einsätze/Termine | nur auf `/meine-termine` und im Kalender, nicht im Cockpit (P2-12) | Im Startbildschirm, aus der Einsatzplanung (Säule B) **oder** aus einem einfachen Termin in Säule A |
| Offene Aufgaben/Freigaben je Rolle | nicht vorhanden — `projektleiter`, `sachbearbeiter_lohn`, `pruefer_readonly` sehen dieselben 3 Kacheln wie ein Admin ohne Rechte (P2-12) | Rollenspezifische **Arbeitsliste** statt Kachelwand: „Du hast N Freigaben offen" |
| Kennzahlen | 14 KPI-Kacheln, 1-Minuten-Polling | beibehalten, aber rollenspezifisch gefiltert |

**Zur Feiertagsfrage:** Ein Mandant mit Standorten in mehreren Bundesländern
muss das abbilden können. Deshalb braucht das Modell eine **Standort-Entität**
mit Bundesland, und der Feiertagskalender muss pro Standort auflösbar sein.
Ein einzelnes Bundesland am Mandanten reicht für die Zielgruppe
(Bau/Handwerk mit mehreren Baustellen) nicht aus.

---

## 4. Baustein B — Doppelprinzip: modular & konfigurierbar vs. Security unumgehbar

### B.1 Das Doppelprinzip

Zwei getrennte Konzepte, die niemals vermischt werden dürfen:

| | **Konfiguration** | **Sicherheit** |
|---|---|---|
| **Zweck** | Produkt an den Kunden anpassen | Daten und Berechtigungen schützen |
| **Wer ändert** | Mandanten-Admin, jederzeit | Plattform-Betreiber, kontrolliert |
| **Durchsetzung** | API-Gate + UI-Ausblendung | API-Gate **+ Datenbank-Constraint** |
| **Fehlerverhalten** | **fail-open** (Modul bleibt nutzbar) | **fail-closed** (Zugriff wird verweigert) |
| **Umgehbarkeit** | darf umgehbar sein | darf **nicht** umgehbar sein |
| **Beispiele** | Branchen-Preset, Modul-Flags, Rundung, Pausenautomatik, Zeitmodell | Rollen, Mandantentrennung, Lohn-Export-Berechtigung, Festschreibung, Audit-Kette |

**Die Regel in einem Satz:** Konfiguration darf niemals eine
Sicherheitsentscheidung beeinflussen, und Sicherheit darf niemals von
Konfiguration abhängen.

**Konkret:**

- Ein Branchen-Preset, das das Modul „Schichtplan" abschaltet, blendet die
  Navigation aus und lässt die API `403` antworten. Es ändert **nichts** an
  der Rollenberechtigung eines Nutzers.
- Ein abgeschaltetes Modul ist **keine** Sicherheitsgrenze. Wenn das
  Frontend die Flags nicht laden kann, bleiben alle Module sichtbar — das ist
  bewusst so und bleibt so (`docs/GAP_AUDIT.md` P2-5).
- Die Lohn-Export-Berechtigung hängt **nur** an der Rolle, nie an einem
  Modul-Flag. Auch wenn ein Admin das Modul „Lohn" abschaltet, bleibt ein
  Lohn-Überträger berechtigt — und ein Konto ohne Lohn-Recht bleibt
  unberechtigt.

### B.2 Mandanten- und Branchen-Schalter

**Fünf Branchen-Presets** existieren bereits (`buero_agentur`, `einzelbetrieb`,
`bau_handwerk`, `industrie_schicht`, `gastro_pflege`) mit neun Modul-Flags. Sie
bleiben. Ergänzt wird die **Branchentiefe**:

| Preset | Aktiviert zusätzlich | Warum |
|---|---|---|
| `bau_handwerk` | **Artikel/Material**, **Fahrzeit-Protokoll**, **Kundenabnahme mit Unterschrift**, GPS-Vorschlag, Regiebericht | Ohne diese drei ist Handwerkssoftware im Markt nicht verkäuflich (siehe `COMPETITOR_BENCHMARK.md` §1, Punkt 5) |
| `industrie_schicht` | 2-/3-/4-Schichtmodelle, Schichtgruppen, Jahresarbeitszeitkonto, Zulagen | Schichtbetrieb braucht Schichtfolgen, nicht Wochenstunden |
| `gastro_pflege` | Kurze Pausen, häufige Wechsel, Zuschläge, Schichtplan | Andere Arbeitszeitrealität |
| `buero_agentur` | Projektzeiten, Budgets, Leistungsnachweise | Abrechnung nach Aufwand |
| `einzelbetrieb` | Minimal: Stempeln, Urlaub, Konto | Einstieg ohne Überforderung |

**Wichtig:** Presets sind **Vorschläge**, keine Verträge. Jede Einstellung ist
einzeln überschreibbar. Das Preset setzt nur die Startwerte — und der Admin
sieht, welche Werte vom Preset abweichen. **Ausnahme (Stage-2-Patch
2026-12-10):** Legal-Regeln (Klasse L, z. B. ArbZG §3/§4/§5) sind **nicht
abschaltbar**, nur verschärfbar. Die Branche ist ab jetzt zwei Ebenen:

| Ebene | Verhalten | Durchsetzung |
|---|---|---|
| **UI-Komplexität** (`ui_module`) | fail-open; blendet Navigation/Felder aus | Frontend, keine Sicherheitsgrenze |
| **Pflichtregeln** (`pflichtregeln`) | fail-closed; blockiert Speichern/Plan/Export | Backend-Service, `422/409` |

Die Pflichtregeln sind typisierte Validatoren mit ID, Version, Stufe und
Rechtsgrundlage — kein Regel-DSL. Der Katalog (R-01…R-14), die
Preset-Matrix und die Validierung stehen in
`docs/BLUEPRINT_REDESIGN_PATCH.md` §2.4. Ein Preset darf eine Legal-Regel
nie unterschreiten; ein Tenant darf Branch-Regeln überschreiben, Legal-Regeln
nur verschärfen.

### B.3 DSGVO-Archiv-, Lösch- und Verschiebungs-Pipeline

Heute existiert `app/routers/archive.py` mit **673 Zeilen**, ist aber **nicht
gemountet** (`docs/GAP_AUDIT.md` P2-2). Das ist kein fehlendes Feature, sondern
ein nicht verdrahtetes.

**Die Pipeline:**

```
┌──────────────┐
│  Rohdaten    │
└──────┬───────┘
       │
       ├────► BEREINIGEN ────► personenbezogene Felder anonymisieren
       │                       (Name → Pseudonym, SV-Nr. → Hash)
       │                       Aufbewahrungsfrist noch nicht abgelaufen
       │
       ├────► ARCHIVIEREN ───► in Archiv-Tabelle verschieben
       │                       Zugriff nur für Berechtigte, Export möglich
       │                       Aufbewahrungsfrist (GoBD 10 Jahre) läuft noch
       │
       ├────► VERSCHIEBEN ───► in anderes Mandanten-/System verschieben
       │                       (Mandantenwechsel, Systemmigration)
       │
       └────► LÖSCHEN ───────► endgültig entfernen
                               Aufbewahrungsfrist abgelaufen UND
                               keine offenen Nachweispflichten
```

**Harte Regeln:**

1. **Löschen ist der letzte Schritt, nicht der erste.** Vor jeder Löschung wird
   geprüft: Ist die Aufbewahrungsfrist abgelaufen? Gibt es offene
   Nachweispflichten (Betriebsprüfung, laufender Monatsabschluss, offene
   Korrekturen)? Beides muss verneint werden.
2. **Audit-Kette überlebt die Löschung.** `audit_log.user_id` wird
   anonymisiert (`SET NULL`), nicht gelöscht. Die Hash-Chain bleibt
   verifizierbar — sonst ist der Nachweis wertlos.
3. **Jede Aktion ist protokolliert** — wer, wann, was, warum. Eine
   DSGVO-Löschung ohne Protokoll ist nicht nachweisbar.
4. **Vier-Augen für Massenaktionen.** Eine Sammellöschung braucht zwei
   Berechtigte (`app/models/vier_augen.py` hat das Muster bereits).
5. **Der Betroffene sieht, was passiert.** Einsicht (Art. 15), Berichtigung
   (Art. 16), Löschung (Art. 17) und **Widerruf der GPS-Einwilligung**
   (Art. 7 Abs. 3) brauchen jeweils einen Endpunkt. Der Widerruf fehlt heute
   vollständig (`docs/GAP_AUDIT.md` P1-4) — das ist eine Frist, keine
   Option.

**Was heute fehlt und verdrahtet werden muss:**

| Endpunkt | Zweck | Ist |
|---|---|---|
| `POST /gdpr/consent/gps/revoke` | Widerruf der GPS-Einwilligung | **fehlt** |
| `GET /gdpr/consent/gps` | Einsicht in eigene Einwilligungen | **fehlt** |
| `GET /gdpr/archive/…` | Archiv-Übersicht und Export | Code da, nicht erreichbar |
| `POST /gdpr/pipeline/…` | Bereinigen / Archivieren / Verschieben / Löschen | Code da, nicht erreichbar |

### B.4 Optionaler Team-Chat mit DLP

Der Chat ist ein **optional lizenzierbares Modul**. Er ist marktkonform
(Craftnote, Plancraft und 123erfasst haben ihn), aber bei TimeStamps mit drei
Eigenschaften, die kein Wettbewerber bietet.

**Funktionsumfang:**
- Kanäle je Kolonne, Abteilung, Auftrag und Direktnachrichten
- Datei- und PDF-Versand mit Ablage in der Projektmappe
- **Signaturfunktion** — ein Dokument im Chat gegenzeichnen lassen, mit
  Zeitstempel und Hash (das Muster existiert bereits für Regieberichte)
- Mobile Offline-Queue mit Konfliktmarkierung
- Benachrichtigungen, die abschaltbar sind

**DLP-Regeln (Data Loss Prevention):**

| Regel | Aktion | Begründung |
|---|---|---|
| **PII-Erkennung** (SV-Nr., IBAN, Steuer-ID, Ausweisnr.) | Maskieren + Hinweis | Personenbezogene Daten gehören nicht in Chats |
| **Externe Links** | Warnung + Bestätigung; Domains auf Allowlist/Denylist | Phishing, Datenabfluss |
| **Datei-Typen** | Allowlist (PDF, Bild, Office) — ausführbare Dateien abgelehnt | Malware |
| **Dateigröße** | Limit mit klarem Fehlertext | Speicher, Missbrauch |
| **Anhänge mit Personenbezug** | Markierung „enthält personenbezogene Daten", Aufbewahrung an Aufbewahrungsfrist gekoppelt | DSGVO |
| **Export/Weiterleitung** | nur für Berechtigte, protokolliert | Nachvollziehbarkeit |

**Wichtig:** DLP ist ein **Sicherheitsfeature** und unterliegt damit dem
fail-closed-Prinzip (B.1). Ein Chat, dessen DLP nicht lädt, darf nicht
unkontrolliert Nachrichten zustellen.

### B.5 Optionaler lokaler Offline-Nano-Moderator im Serverkern

**Die Idee:** Ein kleines, lokal im Server laufendes Modell, das Chat-Nachrichten
und Datei-Metadaten klassifiziert — **ohne Internet-Abfluss**. Es ist eine
Option pro Mandant, standardmäßig **aus**.

**Was er tut:**

| Klassifikation | Aktion | Schwere |
|---|---|---|
| **Spam** (Wiederholung, Bot-Muster) | automatisch ausblenden, Zähler | niedrig |
| **Links** (Phishing-Indikatoren, Kurz-URLs, Denylist) | Strike + Ausblenden | mittel |
| **NSFW** | sofort ausblenden + Admin-Hinweis | hoch |
| **PII** (SV-Nr., IBAN, Ausweis) | Maskieren vor Zustellung | hoch |

**Was er ausdrücklich nicht tut:**
- Keine Entscheidung über Beschäftigungsverhalten treffen
- Keine automatische Kündigungsgrundlage erzeugen
- Keine Nachricht ohne menschliche Prüfung **löschen** — er markiert und
  blendet aus, die Löschmarkierung ist ein Vorschlag
- Keine Daten nach außen geben — **kein** Cloud-API-Aufruf, **keine**
  Telemetrie

**Technische Anforderungen:**

```
· Läuft im selben Container wie die Anwendung oder als Sidecar
· Kein Netzwerkzugriff — per Container-Netzwerkrichtlinie erzwungen
· Modellgewichte lokal, Teil des Images oder per signiertem Volume
· CPU-only lauffähig, damit Self-Hosting auf 4 vCPU funktioniert
· Klassifikationsergebnis wird protokolliert (wer, was, warum, Score)
· Abschaltbar pro Mandant, ohne dass die Chat-Funktion ausfällt
```

**Warum das ein Verkaufsargument ist:** Hero verkauft KI mit Credits
(1.000/Monat inkl., danach 2,50 € je 100 — siehe
`COMPETITOR_BENCHMARK.md` §2.5). Ein lokaler Moderator ohne Credits, ohne
Datenabfluss und ohne Cloud-Abhängigkeit ist für DSGVO-sensible Kunden die
einfachere Position — und für den Betreiber die günstigere.

**Ehrliche Einordnung:** Ein „Nano"-Modell ist kein Ersatz für menschliche
Moderation. Es fängt die offensichtlichen Fälle ab und entlastet den Admin.
Die Trefferquote wird nicht versprochen, sondern gemessen — und der Mandant
sieht sie.

### B.6 Admin-Zugriffssperre bei verdächtigen oder kompromittierten Konten

**Anforderung:** Eine Sperre, die **technisch nicht umgehbar** ist — auch
nicht durch den Betreiber, nicht durch einen Datenbankzugriff, nicht durch
einen zweiten Admin.

**Schichten:**

| Schicht | Mechanismus | Was sie verhindert |
|---|---|---|
| 1 | **Sitzung beenden** — alle Tokens invalidieren (`token_version` existiert bereits in `app/models/mitarbeiter.py`) | laufende Sitzung |
| 2 | **Konto sperren** — Login verweigern, auch mit gültigem Passwort | erneute Anmeldung |
| 3 | **Passkey/MFA widerrufen** — alle registrierten Faktoren entfernen | Umgehung über zweiten Faktor |
| 4 | **API-Keys widerrufen** — alle Maschinen-Zugänge des Kontos | Umgehung über Integration |
| 5 | **Audit-Markierung** — Konto als „kompromittiert" markiert, alle Aktionen der letzten N Tage werden hervorgehoben | Schadensbegrenzung |
| 6 | **Vier-Augen für Entsperrung** — Entsperren braucht einen zweiten Berechtigten (`app/models/vier_augen.py` hat das Muster) | Selbstentsperrung |

**„Technisch nicht umgehbar" heißt konkret:**

- Die Sperre ist ein **Datenbank-Constraint**, nicht nur ein Applikationsflag.
  Ein `UPDATE` auf die Rollen-Spalte hebt sie nicht auf.
- Die Sperre wird **in jedem Authentifizierungspfad** geprüft — Login, Token-Refresh,
  Kiosk, API-Key, Passkey. Ein vergessener Pfad ist eine Lücke, kein Detail.
- Der **letzte verbleibende Admin** kann nicht gesperrt werden, ohne dass ein
  anderer Berechtigter existiert — sonst sperrt sich der Mandant selbst aus.
  Diese Regel braucht einen Ausweg (siehe §10).
- Die Sperre ist **protokolliert und nicht löschbar** — auch das Audit-Log
  bleibt verifizierbar.

**Was heute fehlt:** Alle sechs Schichten sind teilweise vorhanden
(`token_version`, `vier_augen`, `mfa_reset`), aber es gibt **keinen
einheitlichen Sperr-Mechanismus** und **keine Prüfung in allen Pfaden**.
Der Kiosk-Pfad (`app/routers/kiosk.py`) ist ein eigener Authentifizierungsweg
und muss explizit einbezogen werden.

---

## 5. Baustein C — Strikte Lizenz- & Rechte-Trennung

### C.1 Das Modell

**Stage-2-Patch (2026-12-10):** **Ein Konto je Person.** Verwaltung und
Selbst-Zeit sind **Rechtebündel auf demselben Konto**, keine Kontotypen.
Eine Person kann beide Bündel tragen; sie wechselt den Kontext in der
Oberfläche, nicht die Identität. Die Zwei-Konten-Regel aus der
Ursprungsfassung ist aufgehoben; Begründung und Ersatzkontrollen stehen in
`docs/BLUEPRINT_REDESIGN_PATCH.md` §1.

| | **Bündel „Verwaltung"** | **Bündel „Selbst-Zeit"** |
|---|---|---|
| **Was der Inhaber darf** | Verwalten, prüfen, freigeben, Lohn übertragen | Eigenes Stempeln, eigene Zeiten sehen, eigene Anträge stellen |
| **Rollen** | `admin`, `projektleiter`, `freigeber`, `lohn_uebertraeger`, `stempel_pruefer`, `pruefer_readonly` | `mitarbeiter`, `kolonnenführer` — und jede Verwaltungsrolle **optional** |
| **Konto** | **dasselbe Konto** | **dasselbe Konto** |
| **Oberfläche** | Cockpit/Verwaltung | Panel „Meine Zeit" im Cockpit oder `/dashboard` |
| **Stempeln möglich?** | **optional** — über `erfasst_eigene_zeit`, nicht über den Kontotyp | ja |
| **Lohn-Daten?** | nach Rolle (Lohn-Überträger: ja) | **nein** |
| **Marktpreis-Anker** | 35–70 €/Nutzer | 5–9 €/Nutzer |

> **Stage-2-Korrektur (2026-12-09):** `kolonnenführer` stand in der
> ursprünglichen Fassung in **beiden** Spalten. Das ist falsch und war die
> Ursache von P0-2. Der Code ist eindeutig: `kolonnenführer` ist eine
> **Feld-Rolle** mit Stempel-Zugang (`app/models/rollen.py:35-37`,
> `STANDARD_STEMPEL_ROLES`) und **nicht** in `BACKOFFICE_ROLES`
> (`app/models/rollen.py:24-31`). `RBAC_MATRIX.md` §1.1 führt ihn korrekt als
> „Feld, stempelt ja". Er bekommt das **Selbst-Zeit-Bündel**, nicht das
> Verwaltungs-Bündel; seine Kolonnen-Übersicht ist ein eigenes Recht
> (`kolonne:sehen`), kein Verwaltungsrecht.
>
> Die Rollenmenge ist an `RBAC_MATRIX.md` §1.1 angeglichen: **8 Rollen**
> (6 heute + 3 neu − 1 Migration). `sachbearbeiter_lohn` migriert zu
> `lohn_uebertraeger`; `freigeber` und `stempel_pruefer` sind neu.
> Siehe `docs/BLUEPRINT_EGM_VETO.md` §2.5.
>
> **Stage-2-Patch (2026-12-10):** Die Spalte „Konto" ist **ein** Konto je
> Person. „Verwaltungs-Lizenz" und „Stempel-Lizenz" sind keine Kontotypen
> mehr, sondern **Rechtebündel** auf demselben Konto. Die Zwei-Konten-Regel
> aus C.2 ist aufgehoben; die Begründung und die Ersatzkontrollen stehen in
> `docs/BLUEPRINT_REDESIGN_PATCH.md` §1.4. `pruefer_readonly` bleibt die
> einzige Rolle ohne Selbst-Stempel-Recht. Maßgeblich ist
> `RBAC_MATRIX.md` §1.1/§1.2 in der Fassung vom 2026-12-10.

**Preisanker stammen aus** `docs/COMPETITOR_BENCHMARK.md` §4: Plancraft Büro
39,92–49,90 € vs. Mobil 15,92–19,90 €; Hero Standard 55,20–69 € vs. App
17,60–22 €; Craftnote Büro 29,90 € vs. Baustelle 14,90 €. **Das sind
Marktanker, keine Festlegung** — die Preisfestsetzung ist kaufmännisch.

### C.2 Der stempelnde Admin

**Die Regel (Stage-2-Patch 2026-12-10):** Jede Person hat **ein** Konto.
Selbst-Stempeln ist ein Recht an diesem Konto (`erfasst_eigene_zeit`), kein
zweiter Account. Ein Administrator, Projektleiter (Disposition) oder
Lohn-Sachbearbeiter stempelt im Cockpit über das Panel „Meine Zeit" — mit
demselben Login, ohne Kontowechsel und ohne Zweit-App.

```
        Person: M. Schneider (Geschäftsführer)
                    │
              ┌─────▼──────────────────────────┐
              │ EIN KONTO                      │
              │ Rolle: admin                   │
              │                                │
              │ Bündel Verwaltung:             │
              │ · Lohn-Export (nach Rolle)     │
              │ · freigeben                    │
              │ · Monatsabschluss              │
              │                                │
              │ Bündel Selbst-Zeit (optional): │
              │ · eigenes Stempeln             │
              │ · eigene Zeiten/Anträge        │
              │ · eigene Historie              │
              └────────────────────────────────┘
                ein Login, ein Konto, zwei Rechtebündel
```

**Warum die alte Zwei-Konten-Regel aufgehoben wird:**

1. **Sie erzeugt Schattenkonten.** Wer stempeln will, legt ein zweites
   Konto an, teilt Passwörter oder lässt sich vertreten. Das ist weniger
   Kontrolle, nicht mehr.
2. **Der Markt trennt Büro- und App-Lizenz preislich, aber nicht
   kontotechnisch** (`docs/COMPETITOR_BENCHMARK.md` §5). Ein Konto mit
   klaren Rechten ist der einfachere und ehrlichere Weg als zwei Identitäten
   für dieselbe Person.
3. **Die Identität bleibt eindeutig.** Bei einer Betriebsprüfung ist „wer
   hat diese Stempelung ausgelöst?" beantwortbar, weil das Konto die Person
   ist — nicht, weil zwei Konten verknüpft wurden.
4. **Die Trennung, die zählt, ist die der Rechte.** Verwalten und selbst
   stempeln sind unterschiedliche Rechte an unterschiedlichen Endpunkten.
   Sie brauchen keine unterschiedliche Identität.

**Was die Trennung jetzt trägt (Ersatzkontrollen, verbindlich):**

| # | Kontrolle | Durchsetzung |
|---|---|---|
| K-1 | **Vier-Augen:** eigene Zeit nie selbst prüfen/festschreiben | Service + DB-Constraint; `geprueft_von != erstellt_von` |
| K-2 | Eigene Rohstempel sind unveränderlich; Korrektur nur als Antrag mit anderem Entscheider | Trigger/Service, Audit |
| K-3 | Stempel-Endpunkte liefern nur eigene Daten; keine Verwaltungs-Query im selben Handler | Endpunkt-Segregation |
| K-4 | Lohn-Export hängt an der Lohn-Kette, nie am Stempel-Flag | `require_*` der Lohn-Routen |
| K-5 | `erfasst_am`, `empfangen_am`, Geräte-ID, Audit-Snapshot | GoBD-Kette, P0-8 |
| K-6 | Flag-Änderung auditiert; Tenant-Admin kann sie sperren | Audit + `stempel_recht_gesperrt` |
| K-7 | Kein `mitarbeiter_id`-Feld im Clock-in-Body | Schema + Handler |

**Was im Code dafür passiert (Stage 3, W-A1…W-A6):**

- `darf_stempeln()` wird die **einzige** Quelle: Flag **und** nicht
  `pruefer_readonly`. Die Backoffice-Rolle blockiert nicht mehr.
- Der DB-CHECK `check_backoffice_kein_stempel` wird durch
  `check_readonly_kein_stempel` ersetzt (nur `pruefer_readonly`).
- Das Gate (`app/core/stempel_gate.py`) prüft nur noch Flag und Rolle;
  Fehlercode `SELBST_STEMPELN_NICHT_FREIGEGEBEN`.
- Das Cockpit erhält das Panel „Meine Zeit"; `/time-tracking` ist für alle
  Flag-Träger erreichbar. Die Startroute bleibt rollenbasiert.
- Der alte MS-11-Test (`test_ms11_admin_trennung.py`) wird bewusst
  umgeschrieben, nicht gelöscht.

**Was ausdrücklich bleibt:**

- `pruefer_readonly` hat **nie** Schreib- oder Stempelrecht.
- Ein Stempel-Flag ersetzt **keine** Lohn-Berechtigung.
- Der Kiosk bleibt ein getrenntes Terminal mit eigener Authentisierung.
- Ein eigener Monat kann **nie** in eigener Verantwortung festgeschrieben
  werden (K-1).
- Ein kompromittiertes Admin-Token kann verwalten **und** stempeln — das
  ist die bewusst akzeptierte Folge. Die Kontrollen verhindern stille
  Vorteilsnahme, nicht jede Handlung eines kompromittierten Kontos.

**Was fehlt (bewusst Stage 3):** Migration, Gate-Umbau, Cockpit-Panel,
Vier-Augen im Monatsabschluss, Audit und Tests. Die vollständige
Arbeitspaketliste steht in `docs/BLUEPRINT_REDESIGN_PATCH.md` §1.6.

### C.3 Lizenzdurchsetzung

**Wo geprüft wird:**

| Punkt | Prüfung | Fehlerverhalten |
|---|---|---|
| Konto anlegen | Ist eine Lizenz (benannter Nutzer) frei? | `402`/`403`: „Keine Lizenz verfügbar. 12 von 12 vergeben." |
| Login | Ist das Konto lizenziert? | `403` |
| Stempeln | Ist Selbst-Stempeln für dieses Konto aktiviert? | `403 SELBST_STEMPELN_NICHT_FREIGEGEBEN` — Flag/Rolle, kein Kontotyp |
| Verwaltungsaktion | Hat das Konto das Verwaltungs-Bündel? | `403` |
| API-Zugriff (ERP) | Ist der API-Zugang lizenziert? | `403` |
| Modul-Nutzung | Ist das Modul lizenziert? | `403` |

**Wo nicht geprüft wird:** Beim Lesen bereits vorhandener Daten. Ein Kunde,
dessen Lizenz ausläuft, muss seine Daten noch exportieren können — das ist
P6 (der Kunde kann aussteigen) und eine DSGVO-Pflicht.

**Die Zählung:** Lizenzen werden nach **benannten Nutzern** gezählt, nicht nach
gleichzeitigen Sitzungen. Ein deaktiviertes Konto gibt seine Lizenz nicht
automatisch frei — sonst würde ein Kunde durch Deaktivieren und Reaktivieren
die Zählung umgehen. Die Freigabe einer Lizenz ist eine explizite
Verwaltungsaktion, die protokolliert wird.

**Stage-2-Patch (2026-12-10):** Die Lizenz ist **personengebunden** und
**ein** Konto. „Verwaltung" und „Selbst-Zeit" sind Rechtebündel auf diesem
Konto, keine getrennten Konten und keine getrennten Zählungen. Selbst-Stempeln
ist im Verwaltungs-Bündel enthalten, wenn die Person es nutzt; wer nur
stempelt, kauft nur das Selbst-Zeit-Bündel. Die frühere Frage „Kontingent
oder Person" ist damit entschieden: **Person** (siehe
`docs/BLUEPRINT_REDESIGN_PATCH.md` §1.5, D-R2).

---

## 6. Baustein D — Offene Enterprise-API & Versionierung

### D.1 Ein Vertrag, eine Wahrheit

**Heute gibt es zwei Wege zum selben Lohnformat**, nur einer ist abgesichert
(`docs/GAP_AUDIT.md` P0-1). Das ist die unmittelbare Ursache für die größte
Autorisierungslücke im System. Die Konsequenz für die Architektur:

> **Jede fachliche Fähigkeit hat genau einen Endpunkt. Es gibt keine
> parallelen Wege.**

Wenn ein Datum in zwei Formaten gebraucht wird, ist das **ein** Endpunkt mit
einem Format-Parameter — nicht zwei Endpunkte mit eigener
Autorisierungslogik.

### D.2 Versionierung

| Aspekt | Festlegung |
|---|---|
| **URL-Präfix** | `/api/v1` (bleibt) |
| **Header** | `X-API-Version: 2026-12-09` — jeder Response enthält die Version, jeder Request darf sie senden |
| **Version-Format** | Datum (wie Stripe), nicht Semver. Eine Version ist ein Vertrag mit einem Datum. |
| **Deprecation** | Eine Version wird mindestens 12 Monate vor Entzug angekündigt, mit `Sunset`-Header und `Deprecation`-Header |
| **Breaking Change** | Nur über eine neue Version. Ein Feld darf nicht entfernt, nur ergänzt werden. |
| **OpenAPI** | **3.1**, automatisch aus dem Code generiert, als Datei im Repository abgelegt und in CI gegen die Implementierung geprüft |
| **Doku** | ReDoc **und** Swagger UI, in Produktion verfügbar (heute abgeschaltet, `docs/GAP_AUDIT.md` P2-1) |
| **KI-Index** | `llms.txt` mit Verweis auf die OpenAPI-Spezifikation und die Doku-Seiten als Markdown — das Muster, das Personio nutzt (`docs/COMPETITOR_BENCHMARK.md` §2.6) |
| **Version im Footer** | App-Version, API-Version und Build-Hash, sichtbar für **alle Rollen**, auf jeder Seite |

**Zum Versions-Footer:** Er ist heute nicht vorhanden
(`docs/GAP_AUDIT.md` P2-8) — ein toter `Footer.tsx` wird nirgends importiert.
Im Enterprise-Betrieb ist die fehlende Versionsreferenz in Support-Tickets ein
echtes Problem: Ohne sie kann niemand sagen, welcher Stand betroffen ist. Der
Footer ist deshalb keine Kosmetik, sondern Betriebsinfrastruktur.

**Zur OpenAPI-Spezifikation als Vertrag:** Die Spezifikation wird im Repository
abgelegt. Ein CI-Gate prüft, dass die Implementierung die Spezifikation erfüllt
— nicht umgekehrt. Wenn ein Endpunkt sich ändert, ohne dass die Spezifikation
nachgezogen wird, schlägt die CI fehl.

### D.3 Primär-Use-Case #1: Bidirektionaler ERP-Sync

**Die Anforderung:** Ein ERP-System synchronisiert **Aufträge** und
**Mitarbeiter** bidirektional. Beide Richtungen laufen über **identische
interne Services** — dieselben, die auch die UI benutzt.

**Warum das die Architektur bestimmt:** Wenn der ERP-Sync einen eigenen
Code-Pfad hat, entstehen zwei Wahrheiten über dieselben Regeln. Jede
Geschäftsregel muss dann zweimal implementiert und zweimal getestet werden.
Deshalb ist `MitarbeiterService`/`AuftragsService` keine Optionalität, sondern
die Voraussetzung — und heute existiert **kein** `MitarbeiterService` und
**keine** Mitarbeiter-CRUD-API (`docs/GAP_AUDIT.md` P1-2).

```
┌──────────┐                                  ┌──────────┐
│   ERP    │                                  │   UI     │
│ (SAP,    │                                  │ (React)  │
│  Sage,   │                                  │          │
│  …)      │                                  │          │
└────┬─────┘                                  └────┬─────┘
     │                                             │
     │  REST /api/v1  +  API-Key  +  Scopes        │  REST /api/v1  +  JWT
     │                                             │
┌────▼─────────────────────────────────────────────▼────┐
│                    API-LAYER                           │
│  · Pydantic-Schemas (ein Schema pro Ressource)         │
│  · 422 mit strukturierten Fehlermeldungen              │
│  · Idempotency-Key, ETag/If-Match                      │
│  · Scopes: orders:write, employees:sync                │
│  · X-API-Version                                       │
└────┬─────────────────────────────────────────────▲────┘
     │                                             │
┌────▼─────────────────────────────────────────────┴────┐
│               SERVICE-LAYER (einzige Wahrheit)         │
│  AuftragsService    MitarbeiterService                 │
│  · Validierung      · Validierung                      │
│  · Geschäftsregeln  · Geschäftsregeln                  │
│  · Audit            · Audit                            │
└────┬───────────────────────────────────────────────────┘
     │
┌────▼───────────────────────────────────────────────────┐
│               REPOSITORY-LAYER                         │
└────┬───────────────────────────────────────────────────┘
     │
┌────▼───────────────────────────────────────────────────┐
│  PostgreSQL (RLS: tenant_id)                           │
└────────────────────────────────────────────────────────┘
```

**Die Vertragsbestandteile:**

| Bestandteil | Festlegung | Warum |
|---|---|---|
| **Pydantic-Schemas** | Ein Schema pro Ressource, für Request und Response getrennt, mit `model_config` für strenge Validierung | Ein Schema, das die UI und die API teilen, verhindert Drift |
| **`422` mit Struktur** | Fehlerkörper mit `feld`, `code`, `message`, `hinweis` — nicht nur eine Zeile Text | Ein ERP-System muss maschinell auswerten können |
| **`external_id` + `external_system`** | An **jedem** synchronisierbaren Stammdatum: Auftrag, Mitarbeiter, Artikel, Abteilung, Kolonne, Leistung | Heute nur am Auftrag (`app/models/auftrag.py:101-113`). Ohne diese Felder ist kein Sync möglich. |
| **Idempotency-Key** | `Idempotency-Key`-Header, 24 h gültig, Antwort wird wiederholt | Ein Retry nach Netzabbruch darf kein Duplikat erzeugen |
| **ETag / If-Match** | Optimistische Concurrency. `409` bei Konflikt. | Zwei Systeme ändern dasselbe Objekt — wer gewinnt? Ohne ETag gewinnt der Letzte, und der Verlust ist still. |
| **Scopes** | `orders:read`, `orders:write`, `employees:read`, `employees:sync`, `payroll:read_approved`, `webhooks:manage` | Ein ERP-System darf Aufträge schreiben, aber keine Löhne lesen |
| **Bulk-Import** | `POST /api/v1/bulk/{resource}` mit Dry-Run-Modus, Teil-Erfolg-Bericht und Transaktionsgrenze | 300 Mitarbeitende einzeln anlegen ist keine Integration |

**Zur Fehlersemantik:** `422` bedeutet „die Anfrage ist verständlich, aber
inhaltlich falsch". `409` bedeutet „Konflikt mit dem aktuellen Zustand". `403`
bedeutet „keine Berechtigung". Ein ERP-System muss diese drei Fälle
unterscheiden können — sonst kann es nicht entscheiden, ob es wiederholen,
korrigieren oder eskalieren soll.

**Referenz:** Personio antwortet beim Löschen eines Projekts mit Attendances
mit `422` statt kaskadierend zu löschen (`docs/COMPETITOR_BENCHMARK.md` §2.6).
Das ist die richtige Semantik für referenzielle Integrität — übernehmen.

### D.4 Provider-unabhängige Lohn-Pull-API

**Die Anforderung:** Kein DATEV-Zwang. Das Lohnbüro oder das Lohnsystem holt
sich die freigegebenen Daten ab — in dem Format, das es braucht.

**Warum das ein Differenzierer ist:** Alle untersuchten Handwerks-Anbieter
binden an DATEV (`docs/COMPETITOR_BENCHMARK.md` §1). Ein Kunde mit SAP, Sage,
lexoffice oder eigener Lohnabrechnung muss heute einen DATEV-Umweg gehen.

**Endpunkte:**

| Endpunkt | Scope | Zweck |
|---|---|---|
| `GET /api/v1/payroll/periods` | `payroll:read_approved` | Freigegebene Perioden auflisten |
| `GET /api/v1/payroll/periods/{id}/status` | `payroll:read_approved` | Status einer Periode (Entwurf, freigegeben, abgeschlossen) |
| `GET /api/v1/payroll/periods/{id}/export?format=…` | `payroll:read_approved` | Daten im gewählten Format |
| `POST /api/v1/webhooks` | `webhooks:manage` | Webhook registrieren |
| `POST /api/v1/webhooks/{id}/ping` | `webhooks:manage` | Test-Event auslösen |
| `GET /api/v1/webhooks/{id}/deliveries` | `webhooks:manage` | Zustellhistorie |
| `POST /api/v1/webhooks/{id}/redeliver` | `webhooks:manage` | Erneut zustellen |

**Formate:** CSV, XML, JSON, DATEV. Jedes Format ist ein **Adapter** hinter
derselben internen Datenstruktur — die Geschäftslogik ist formatunabhängig.

**Was `payroll:read_approved` bedeutet:** Der Scope liefert **nur** Daten von
Perioden, die die Freigabekette vollständig durchlaufen haben. Ein Entwurf ist
nicht abholbar. Das ist die technische Durchsetzung von P0-4
(Festschreibung) — und der Grund, warum die Festschreibung vor der Pull-API
durchgesetzt werden muss, nicht danach.

**Webhooks — „Monat freigegeben → abholbereit":**

```
1. Monat erreicht Stufe „lohn" (Freigabe durch Lohn-Überträger)
2. System erzeugt Event: payroll.period.approved
3. Webhook wird zugestellt, HMAC-signiert
4. Lohnsystem ruft GET /payroll/periods/{id}/export?format=…
5. Lohnsystem quittiert mit eigenem Idempotency-Key
```

**HMAC-Signierung** — das Muster aus der Personio-Dokumentation
(`docs/COMPETITOR_BENCHMARK.md` §2.6):

| Aspekt | Festlegung |
|---|---|
| **Header** | `X-TimeStamps-Signature: t=<timestamp>,v1=<hmac-sha256>` |
| **Payload** | `<timestamp>.<raw-body>` — der Zeitstempel ist Teil der Signatur, damit Replay-Angriffe auffallen |
| **Zeitfenster** | 5 Minuten Toleranz |
| **Secret-Rotation** | Neues Secret aktiv, altes Secret **7 Tage** weiter gültig (Grace-Window), neues Secret wird **genau einmal** zurückgegeben |
| **Zustellung** | Mindestens 3 Versuche mit exponentiellem Backoff, danach `failed` mit Grund |
| **Redelivery** | Bis 30 Tage rückwirkend |
| **Ping** | Test-Event zur Konfigurationsprüfung |

**Warum Secret-Rotation mit Grace-Window wichtig ist:** Ohne Grace-Window
bricht eine Rotation alle laufenden Integrationen. Ohne Rotation gibt es kein
Verfahren bei einem kompromittierten Secret. Beides zusammen ist die
Minimalanforderung für ein produktionsreifes Webhook-System.

### D.5 Bulk-/Batch-Import

| Ressource | Endpunkt | Besonderheit |
|---|---|---|
| Aufträge | `POST /api/v1/bulk/orders` | existiert teilweise (`app/routers/integrations.py:107-179`, CSV/Excel mit Dry-Run) |
| Mitarbeiter | `POST /api/v1/bulk/employees` | **fehlt** — Voraussetzung ist `MitarbeiterService` |
| Artikel | `POST /api/v1/bulk/articles` | **fehlt** — Voraussetzung ist die Artikel-Entität |
| Abteilungen | `POST /api/v1/bulk/departments` | **fehlt** |
| Zeitmodelle | `POST /api/v1/bulk/time-models` | **fehlt** — ein Kunde mit 300 MA braucht das |

**Gemeinsame Semantik für alle Bulk-Endpunkte:**

```
POST /api/v1/bulk/employees
{
  "dry_run": true,          // Prüfung ohne Schreibzugriff
  "on_error": "abort",      // abort | skip | continue
  "items": [ … ]
}

→ 200
{
  "dry_run": true,
  "zusammenfassung": { "gesamt": 300, "ok": 297, "fehler": 3 },
  "fehler": [
    { "index": 42, "feld": "personalnummer", "code": "duplicate",
      "message": "Personalnummer 4711 existiert bereits",
      "hinweis": "Nutzen Sie external_id für Updates" }
  ]
}
```

**Die Regel:** Ein Bulk-Import ist **eine Transaktion pro Modus**, nicht eine
pro Zeile. `abort` bricht alles ab, `skip` überspringt fehlerhafte Zeilen,
`continue` schreibt die gültigen. Der Bericht ist immer vollständig — auch bei
`abort`.

---

## 7. Baustein E — Prozessketten, Bedarfsmatrix, unveränderliche Rohdaten

### E.1 Die Hauptprozesskette

```mermaid
flowchart TD
    A[Stempelung erfassen<br/>App / Kiosk / Terminal / Offline] --> B{Rohdaten-Speicherung}
    B -->|unveränderlich| C[(zeiteintrag<br/>Trigger schützt timestamp)]
    C --> D[Ist-Abgleich<br/>arbeitstag-Aggregat]
    D --> E{Sonderfälle prüfen}
    E -->|Feiertag| F[Feiertagsregel anwenden<br/>Bundesland des Standorts]
    E -->|Krankheit| G[Abwesenheit übersteuert<br/>kein Soll-Abzug]
    E -->|Nachtschicht| H[Tag-Zuordnung nach Start-Tag<br/>Zuschläge berechnen]
    E -->|Auslandsbaustelle| I[Zeitzone + Auslandszuschlag<br/>abweichendes Recht]
    E -->|Normalfall| J[Soll/Ist-Vergleich]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K[Arbeitszeitkonto fortschreiben]
    K --> L{Korrektur nötig?}
    L -->|nein| M[Monatsabschluss Stufe 1<br/>Mitarbeiter bestätigt]
    L -->|ja| N[Korrekturantrag stellen<br/>alt_wert / neu_wert Snapshot]
    N --> O{Stempel-Prüfer prüft}
    O -->|Nachbesserung| P[Rückfrage an Mitarbeiter<br/>Status: nachbesserung]
    P --> N
    O -->|Abgelehnt| Q[Antrag abgelehnt<br/>Original bleibt unverändert]
    Q --> R[Mitarbeiter informiert<br/>Widerspruch möglich]
    O -->|Genehmigt| S[Neuer Eintrag + Storno Original<br/>atomar in einer Transaktion]
    S --> T[Audit-Kette fortschreiben]
    T --> M
    M --> U{Freigeber prüft Monat}
    U -->|Nachbesserung| V[Monat zurück an Stufe 1<br/>Blocker benannt]
    V --> M
    U -->|Abgelehnt| W[Monat abgelehnt<br/>Grund dokumentiert]
    W --> V
    U -->|Genehmigt| X[Stufe 2: vorgesetzt abgeschlossen]
    X --> Y{Lohn-Überträger<br/>Stufe 3}
    Y -->|Nachbesserung| V
    Y -->|Abgelehnt| W
    Y -->|Genehmigt| Z[Festschreibung<br/>Schreibsperre aktiv]
    Z --> AA[Event: payroll.period.approved]
    AA --> AB[Webhook HMAC-signiert]
    AB --> AC[Lohn-Pull-API<br/>payroll:read_approved]
    AC --> AD[(Lohnsystem<br/>CSV / XML / JSON / DATEV)]
    Z --> AE[Änderungen nur noch über<br/>Vier-Augen-Wiedereröffnung]
    AE --> AF{Wiedereröffnung<br/>genehmigt?}
    AF -->|ja| AG[Monat wieder offen<br/>protokolliert]
    AG --> M
    AF -->|nein| AE

    Q --> AH[Änderungsprotokoll<br/>sichtbar für Verwalter UND Mitarbeiter]
    W --> AH
    S --> AH
    AG --> AH
    Z --> AH
```

### E.2 Sonderfälle

```mermaid
flowchart LR
    subgraph SONDERFAELLE["Sonderfälle und ihre Behandlung"]
        direction TB
        K1[Krankheit] --> K2[Abwesenheit übersteuert Stempelung<br/>Soll wird nicht abgezogen<br/>Krankheitstage zählen nicht als Überstunden]
        K2 --> K3[AU-Bescheinigung hinterlegen<br/>Frist überwachen]

        F1[Feiertag] --> F2[Feiertagskalender des Standorts<br/>nicht des Mandanten]
        F2 --> F3[Soll = 0 oder Zuschlag<br/>je nach Zeitmodell]
        F3 --> F4[Arbeit am Feiertag:<br/>Zuschlag + Ausgleich]

        N1[Nachtschicht] --> N2[Tag-Zuordnung nach Start-Tag<br/>nicht nach Mitternacht]
        N2 --> N3[Nachtzuschlag nach Zeitfenster]
        N3 --> N4[Schichtübergabe berücksichtigen<br/>uebergabe_min]

        A1[Abbruch] --> A2[Stempelung ohne Gehen<br/>Anomalie markieren]
        A2 --> A3[Automatische Ausstempelung<br/>nach konfigurierter Frist]
        A3 --> A4[Korrekturvorschlag erzeugen<br/>kein stiller Eingriff]

        X1[Auslandsbaustelle] --> X2[Zeitzone des Einsatzorts]
        X2 --> X3[Abweichendes Arbeitszeitrecht<br/>konfigurierbar je Land]
        X3 --> X4[Auslandszuschlag / VMA<br/>abweichende Sätze]
        X4 --> X5[Nachweis: Auftrag + Standort<br/>im Regiebericht]
    end
```

**Zu jedem Sonderfall die Regel, die heute fehlt oder unklar ist:**

| Sonderfall | Heute | Ziel |
|---|---|---|
| **Krankheit** | Abwesenheitskatalog vorhanden (`app/models/abwesenheitskatalog`); Zusammenspiel mit dem Ist-Abgleich nicht belegt | Abwesenheit übersteuert Stempelung; Soll wird nicht abgezogen; Krankheitstage erzeugen keine Überstunden |
| **Feiertag** | Bundesland nicht am Kalender-Modell, Frontend-Default `'DE'` (`docs/GAP_AUDIT.md` P1-9) | Bundesland am Standort; Feiertagsregel je Zeitmodell; Arbeit am Feiertag mit Zuschlag |
| **Nachtschicht** | Tag-Zuordnung nach Start-Tag ist im Ist-Abgleich umgesetzt (`app/models/arbeitstag.py`) | bleibt; Nachtzuschläge nach konfigurierbarem Zeitfenster; Schichtübergabe aus `SchichtDefinition.uebergabe_min` |
| **Abbruch** | `tenant_settings.auto_ausstempelung` existiert | Anomalie markieren statt still zu korrigieren; Korrekturvorschlag erzeugen; Frist konfigurierbar |
| **Auslandsbaustelle** | nicht adressiert | Zeitzone des Einsatzorts; abweichendes Arbeitszeitrecht je Land; Auslandszuschlag; Nachweis im Regiebericht |

**Zur Auslandsbaustelle:** Das ist der Sonderfall mit dem höchsten
Klärungsbedarf. „Abweichendes Arbeitszeitrecht" ist keine Konfigurationsfrage,
sondern eine Rechtsfrage — und eine Frage der Haftung. Siehe §10.

### E.3 Storno-Kette

```mermaid
sequenceDiagram
    participant MA as Mitarbeiter
    participant API as API
    participant DB as Datenbank
    participant AUD as Audit-Kette
    participant PR as Stempel-Prüfer

    MA->>API: Storno anfordern (Grund ≥ 5 Zeichen)
    API->>API: Ist der Monat festgeschrieben?
    alt festgeschrieben
        API-->>MA: 403 — Monat festgeschrieben<br/>Nur über Vier-Augen-Wiedereröffnung
    else offen
        API->>DB: Transaktion beginnen
        API->>DB: Original als storniert markieren<br/>is_storniert, storniert_am,<br/>storniert_von, storno_grund
        API->>DB: Audit-Snapshot des Originals
        API->>DB: Transaktion bestätigen
        API->>AUD: Hash-Chain fortschreiben
        API-->>MA: 200 — Storno dokumentiert
        Note over DB: Original bleibt erhalten<br/>Kein DELETE
    end
    PR->>API: Storno-Übersicht abrufen
    API-->>PR: Liste mit Grund, Zeitpunkt, Person
```

**Die Regeln, die nicht verhandelbar sind:**

1. **Kein `DELETE` auf Stempelungen.** Storno markiert, löscht nicht.
2. **Der Grund ist Pflicht** — mindestens 5 Zeichen, damit „x" nicht genügt.
3. **Original und Storno bleiben beide sichtbar** — für den Verwalter und für
   den Mitarbeiter.
4. **Festgeschriebene Monate sind gesperrt** — die Prüfung, die heute fehlt
   (`docs/GAP_AUDIT.md` P0-4).
5. **Alles in einer Transaktion** — ein halb durchgeführtes Storno gibt es nicht.

### E.4 Pro-Teil-Bedarfsmatrix

Die Matrix beantwortet: **Welcher Nutzer braucht welche Sicht auf welche
Daten — und wie schnell muss die Antwort sein?**

| Sicht | Zeitraum | Aggregation | Wer | Antwortzeit-Ziel | Heute |
|---|---|---|---|---|---|
| **Wochenzeitkarte** | 1 Woche | Tag → Summe | Mitarbeiter, Kolonnenführer | < 200 ms | vorhanden (`KalenderPage`) |
| **Monatszeitkarte** | 1 Monat | Tag → Woche → Monat | alle | < 400 ms | vorhanden (`KalenderPage`, `AnalyticsPage`) |
| **Jahresauswertung** | 1 Jahr | Monat → Jahr | Verwaltung, Lohn | < 2 s | **nicht vorhanden** |
| **Mehrjahres-Auswertung** | mehrere Jahre | Jahr → Zeitraum | Verwaltung, Prüfer | < 5 s | **nicht vorhanden** |
| **Mehrjahres-Suche** | mehrere Jahre | Einzelereignis | Verwaltung, Prüfer | < 1 s | **nicht vorhanden** |

**Was „schnell über Jahre hinweg durchforstbar" technisch verlangt:**

| Anforderung | Begründung |
|---|---|
| **Partitionierung** der Zeitdaten nach Jahr | Ohne Partitionierung wird eine 10-Jahres-Abfrage zur Volltabellensuche |
| **Indizes** auf `(tenant_id, mitarbeiter_id, tag)` und `(tenant_id, tag)` | Die beiden häufigsten Zugriffsmuster |
| **Cursor-Pagination** statt Offset | Offset wird bei großen Mengen langsam und springt bei Änderungen; Cursor ist stabil |
| **Vorberechnete Aggregate** je Monat | Das `arbeitstag`-Aggregat existiert bereits — es muss nur für längere Zeiträume nutzbar gemacht werden |
| **Volltextsuche** auf Notizen, Korrekturgründen und Storno-Gründen | „Wer hat wann warum korrigiert?" ist die typische Prüfungsfrage |

**Zur Antwortzeit:** Die Ziele sind Zielwerte, keine Zusagen. Wichtig ist die
**Ehrlichkeit**: Wenn eine Abfrage länger dauert, zeigt die UI einen
Fortschrittsindikator statt eines leeren Bildschirms. Und wenn ein Zeitraum
zu groß ist, wird er abgelehnt mit einem konkreten Hinweis — nicht still
gekürzt.

**Zur Suchanforderung:** Die Mehrjahres-Suche ist die Funktion, die bei einer
Betriebsprüfung den Unterschied macht. Die Frage lautet dort typischerweise:
„Zeigen Sie mir alle Korrekturen an Stempelungen von Mitarbeiter X im Jahr
2023 mit Begründung." Wenn das 10 Sekunden dauert, ist das System in der
Prüfung nicht benutzbar.

### E.5 Unveränderliche Rohdaten ↔ bearbeitete Daten

**Der 1-Klick-Schalter:**

```
┌──────────────────────────────────────────────────────────────────┐
│  Zeitraum: November 2026 · Mitarbeiter: M. Schneider             │
│                                                                  │
│  [ ◉ Original-Stempelungen (Roh) ]  [ ○ Nach Bearbeitung ]       │
│                                                                  │
│  ┌────────────┬────────┬────────┬────────┬────────────────────┐  │
│  │ Datum      │ Typ    │ Roh    │ Bearb. │ Status            │  │
│  ├────────────┼────────┼────────┼────────┼────────────────────┤  │
│  │ 02.11.2026 │ kommen │ 06:58  │ 07:00  │ gerundet          │  │
│  │ 02.11.2026 │ gehen  │ 16:31  │ 16:30  │ gerundet          │  │
│  │ 03.11.2026 │ kommen │ 06:02  │ 07:00  │ ⚠ korrigiert      │  │
│  │ 03.11.2026 │ gehen  │ 15:10  │ 16:00  │ ⚠ korrigiert      │  │
│  │ 04.11.2026 │ kommen │ —      │ —      │ Feiertag          │  │
│  └────────────┴────────┴────────┴────────┴────────────────────┘  │
│                                                                  │
│  Änderungsprotokoll (3 Einträge)                                 │
│  · 05.11. 09:12 — M. Weber (Freigeber) — Korrektur genehmigt     │
│    Grund: „Stempelung vergessen, Beleg liegt vor"                │
│    06:02 → 07:00 · 15:10 → 16:00                                │
│  · 05.11. 08:40 — M. Schneider (Mitarbeiter) — Antrag gestellt  │
│  · 04.11. 17:02 — System — Feiertag erkannt (NRW, Allerheiligen) │
└──────────────────────────────────────────────────────────────────┘
```

**Was der Schalter leistet:**

1. **Beide Sichten sind jederzeit verfügbar.** Kein Umschalten in einen
   Spezialmodus, kein Export, kein Ticket an die Verwaltung.
2. **Die Differenz ist sichtbar.** Bei einer korrigierten Zeile stehen Roh- und
   Bearbeitungswert nebeneinander — nicht hintereinander.
3. **Das Änderungsprotokoll gehört zur Zeile**, nicht zu einer separaten Seite.
4. **Für Mitarbeiter und Verwalter identisch** — mit dem Unterschied, dass der
   Mitarbeiter nur seine eigenen Zeilen sieht. Die Einschränkung wird im UI
   ausgewiesen (`nur_eigene`), nicht versteckt.

**Was das technisch verlangt:**

| Anforderung | Ist | Aufwand |
|---|---|---|
| Roh-Werte unveränderlich | ✅ DB-Trigger schützt `timestamp` (`migrations/versions/a1b2c3d4e5f6_…:115-153`) | — |
| Bearbeitete Werte separat | ✅ `timestamp_gerundet`, `herkunft`, `korrektur_von_id` | — |
| Alt/Neu-Snapshot je Korrektur | ✅ `app/models/korrektur_antrag.py:31-140` | — |
| Storno statt Löschen | ✅ `app/models/zeiteintrag.py:157-182` | — |
| Audit-Kette | ✅ Hash-Chain v2 mit Verifikation | — |
| **UI-Schalter** | ❌ nicht vorhanden | mittel |
| **Änderungsprotokoll an jeder Zeile** | ◐ `BereichsHistorieButton` auf 3 von 39 Seiten | klein, aber breit |
| **Mandantenweiter Korrektur-Überblick** | ❌ nicht vorhanden | mittel |

**Die gute Nachricht:** Der Kern ist zu 100 % da. Die Lücke ist eine
**Produkt-Lücke, keine Compliance-Lücke** — der Kunde kann die
Nachvollziehbarkeit nicht sehen, obwohl sie technisch existiert. Das ist
Differenzierer #1 (`docs/COMPETITOR_BENCHMARK.md` §4) und mit dem geringsten
Risiko umsetzbar.

**Was ausdrücklich nicht gebaut wird:** Kein Event-Sourcing, keine
Revisionstabellen, keine `original_*`-Felder. Der vorhandene Mechanismus
(Trigger + Storno-Flags + Audit-Kette) ist für GoBD ausreichend und wird nicht
durch eine zweite, parallele Wahrheit ersetzt — das wäre genau der Fehler, der
P0-1 erzeugt hat.

---

## 8. Baustein F — Kern-V1 vs. modulare Erweiterungshaken, Self-Hosting & DR

### F.1 Die Abgrenzung

**Kern-V1** ist das, was ein Kunde bekommt, der „Zeiterfassung" bestellt.
Alles andere ist ein **Erweiterungshaken** — ein definierter Punkt, an dem ein
Modul andockt, ohne den Kern zu verändern.

| Kern-V1 (Säule A) | Erweiterungshaken (Säule B und Module) |
|---|---|
| Stempeln (App, Kiosk, Terminal, Offline) | Auftrags- und Phasenplanung |
| Zeitmodelle | Mitarbeiter-/Team-/Maschinen-Einsatzplanung |
| 2-/3-/4-Schichtmodelle | Artikel/Material je Phase |
| Arbeitszeitkonto | Kundenabnahme mit Vor-Ort-Unterschrift |
| Jahresarbeitszeitkonto | GPS-/Fahrzeit-Protokoll |
| Urlaub/Abwesenheiten | Regieberichte |
| Soll/Ist-Abgleich | Nachkalkulation |
| ArbZG/JArbSchG/MiLoG | Team-Chat mit DLP |
| Freigabekette | Offline-Nano-Moderator |
| Festschreibung | Archiv-/Lösch-Pipeline |
| Lohn-Pull-API | Maschinen-/Geräteverwaltung |
| Audit-Kette | Branchenspezifische Zuschläge |
| DSGVO-Betroffenenrechte | — |
| Lizenz- und Rechtebündel | — |
| Rollenmodell + RBAC | — |

### F.2 Die vier Haken-Typen

Jedes Modul dockt an genau vier definierte Punkte an. Ein Modul, das einen
fünften braucht, ist ein Hinweis, dass die Grenze falsch gezogen ist.

#### Haken 1 — Datenbank

```
· Kern-Tabellen bleiben unverändert
· Module fügen eigene Tabellen mit einem Präfix hinzu
· Fremdschlüssel auf Kern-Tabellen sind erlaubt, aber nur als
  ON DELETE RESTRICT — ein Modul darf keine Kern-Daten löschen
· Jede Modul-Tabelle trägt tenant_id und unterliegt RLS
· Migrationen sind additiv — kein Umbau von Kern-Spalten
```

**Regel:** Ein Modul darf eine Kern-Tabelle **lesen**, aber nicht
**umbauen**. Wenn ein Modul eine neue Spalte an einer Kern-Tabelle braucht,
ist das ein Signal, dass die Entität in den Kern gehört — oder dass das Modul
eine eigene Tabelle braucht.

#### Haken 2 — API

```
· Jedes Modul registriert einen Router mit eigenem Präfix
· Jeder Modul-Router hängt eine Lizenz- und Aktivierungs-Vorbedingung ein
· Jeder Modul-Endpunkt deklariert seine Scopes
· Jeder Modul-Endpunkt erscheint in derselben OpenAPI-Spezifikation
· Modul-Endpunkte nutzen dieselben Service-Layer-Konventionen
```

**Regel:** Ein Modul darf keinen zweiten Weg zu einer Kern-Fähigkeit bauen.
Wenn ein Modul „Lohn-Daten" braucht, ruft es den Lohn-Service auf — es baut
keinen eigenen Lohn-Export. Das ist P5 (ein Vertrag, eine Wahrheit).

#### Haken 3 — Berechtigungen

```
· Jedes Modul deklariert seine eigenen Rechte
· Rechte werden in der zentralen RBAC-Matrix registriert
· Ein Modul darf keine bestehenden Kern-Rechte verändern
· Ein Modul darf Rechte nur einschränken, nie erweitern
```

**Regel:** Ein Modul kann einem Nutzer niemals mehr Rechte geben, als er im
Kern hat. Ein Chat-Modul macht einen `mitarbeiter` nicht zum Admin.

#### Haken 4 — UI-Slots

```
· Der Kern definiert benannte Slots: Navigation, Startbildschirm,
  Detailansicht, Aktionsleiste, Kontextmenü
· Module registrieren Komponenten für Slots
· Ein Slot zeigt nur Komponenten von Modulen, die aktiv UND lizenziert sind
· Der Slot rendert nie eine Komponente, deren Modul nicht geladen werden konnte
```

**Regel:** Ein Slot ist eine Erweiterungsmöglichkeit, keine
Sicherheitsgrenze. Die Durchsetzung liegt in der API (Haken 2), nicht im Slot.

### F.3 Self-Hosting & Disaster Recovery

**Sizing-Annahme:** 4 vCPU / 8–16 GB RAM für 100–500 Mitarbeitende, ein
Mandant pro Instanz. Das ist eine Annahme, keine Messung — siehe §10.

**Stack:**

```
┌─────────────────────────────────────────────────────────────┐
│  Host (Linux)                                               │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ nginx (TLS, Reverse Proxy, Rate-Limit)                 │  │
│  └────────────────────────┬──────────────────────────────┘  │
│                           │                                 │
│  ┌────────────────────────▼──────────────────────────────┐  │
│  │ Docker Compose                                        │  │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐   │  │
│  │  │ backend      │ │ frontend     │ │ postgres 16  │   │  │
│  │  │ (FastAPI)    │ │ (statisch)   │ │ + WAL-Archiv │   │  │
│  │  └──────────────┘ └──────────────┘ └──────────────┘   │  │
│  │  ┌──────────────┐ ┌──────────────┐                    │  │
│  │  │ redis 7      │ │ offline-     │                    │  │
│  │  │ (Rate-Limit, │ │ moderator    │                    │  │
│  │  │  Cache)      │ │ (optional)   │                    │  │
│  │  └──────────────┘ └──────────────┘                    │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌───────────────────────────────────────────────────────┐  │
│  │ Backup-Kette                                           │  │
│  │  pg_dump (täglich) + WAL-Archiv (kontinuierlich)       │  │
│  │  → restic + age (verschlüsselt)                        │  │
│  │  → S3 / Storage-Box / SFTP (append-only)               │  │
│  │  → restore.sh (ein Befehl, mit Checksummenprüfung)     │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

**Was heute schon da ist:** `zeitralle/scripts/offsite_backup.sh` und
`offsite_restore_test.sh` mit restic, SFTP append-only + S3, Encrypt-first-Gate,
Dry-Run und Restore-Test, der `verify_audit_log_integrity` aufruft — statisch
abgesichert durch `tests/unit/test_offsite_backup_scripts.py:16-60`. Ebenso
vorhanden: `archive_old_data.py`, `audit_integrity_check.py`,
`harden_db_role.sh`, `ms13_cron.py`.

**Was fehlt:**

| Fehlt | Warum es fehlt | Aufwand |
|---|---|---|
| **WAL-Archiv / PITR** | Ohne kontinuierliches WAL-Archiv ist RPO ≤ 15 min nicht erreichbar — ein nächtlicher `pg_dump` hat RPO = 24 h | mittel |
| **1-Befehl-Restore** | Es gibt ein Restore-Test-Skript, aber kein produktives `restore.sh`, das ein System aus dem Backup wiederherstellt | mittel |
| **Checksummenprüfung** beim Restore | restic prüft intern, aber die Anwendung prüft nicht, ob die Audit-Kette nach dem Restore konsistent ist | klein |
| **RPO/RTO verbindlich zugesagt** | Es gibt keine dokumentierte Zielgröße und keinen Test, der sie nachweist | klein |
| **Monitoring** | `app/routers/metrics.py` ist nicht gemountet, keine Alarmierung (`docs/GAP_AUDIT.md` P2-2, P2-13) | mittel |

**Die Zielwerte:**

| Ziel | Wert | Wie es erreicht wird | Wie es nachgewiesen wird |
|---|---|---|---|
| **RPO** | ≤ 15 Minuten | WAL-Archiv mit kontinuierlicher Sicherung | Restore-Test auf einen Zeitpunkt 14 Minuten vor dem Ausfall |
| **RTO** | ≤ 30 Minuten | `restore.sh` in einem Befehl, ohne manuelle Schritte | Vollständiger Restore auf leerer Maschine, Zeitmessung |
| **Integrität** | Audit-Kette verifizierbar | `verify_audit_log_integrity` nach jedem Restore | Automatisch im Restore-Skript, Abbruch bei Fehler |
| **Verschlüsselung** | Backup ist verschlüsselt, bevor es das System verlässt | restic + age, Encrypt-first-Gate | Das Gate verweigert den Upload unverschlüsselter Daten |
| **Aufbewahrung** | GoBD 10 Jahre für lohnrelevante Daten | Aufbewahrungsrichtlinie, automatische Verlängerung | Prüfung im Restore-Test |

**Die Restore-Regel, die nicht verhandelbar ist:**

> **Ein Backup, das nicht wiederhergestellt wurde, ist kein Backup.**

Deshalb läuft der Restore-Test automatisch und regelmäßig, nicht manuell auf
Zuruf. Und der Test prüft nicht nur, ob Dateien da sind, sondern ob die
Anwendung startet und die Audit-Kette verifizierbar ist.

**Zum Sizing:** 4 vCPU / 8–16 GB RAM für 100–500 MA ist eine Annahme für die
Auslegung, keine gemessene Größe. Sie muss mit einem Lasttest validiert
werden, bevor sie einem Kunden zugesagt wird. Der Offline-Nano-Moderator
braucht zusätzliche CPU — er ist deshalb optional und nicht Teil der
Sizing-Grundlage.

---

## 9. Querschnitt: Migrationspfad Ist → Ziel

Die Reihenfolge ist nicht beliebig. Sie folgt drei Regeln:

1. **Erst die Löcher, durch die Daten und Berechtigungen fließen.** Keine
   neue Funktion, solange eine Autorisierungslücke offen ist.
2. **Jeder Schritt ist einzeln reversibel.** Kein Big-Bang, keine
   kombinierte Migration.
3. **Jeder Schritt hat ein Gate.** Tests, nicht Vertrauen.

| Stufe | Inhalt | Adressiert | Gate |
|---|---|---|---|
| **S0 — Stopfen** | `require_admin` verengen, DATEV-Rollenprüfung, Festschreibung durchsetzen, CORS verengen | P0-1, P0-2, P0-3 (teilweise), P0-4, P2-4 | Security-Tests grün, kein `continue-on-error` |
| **S1 — Fundament** | RLS + `SET LOCAL`, Rollenkette definieren und durchsetzen, GPS-Consent-API, CI scharf schalten, toten Code entscheiden | P0-3, P0-5, P1-4, P1-6, P2-2, P2-3 | RLS-Tests laufen, CI blockiert |
| **S2 — Stammdaten** | `MitarbeiterService` + CRUD, Artikel, Abteilung, Projektphase, Standort mit Bundesland | P1-2, P1-3, P1-9 | Stammdaten-Tests, Migrationskette linear |
| **S3 — Vertrag** | API-Versionierung, OpenAPI als Vertrag, API-Keys + Scopes, Idempotency-Key, ETag, HMAC-Webhooks, Bulk-Import, Lohn-Pull-API | P1-7, P2-1 | OpenAPI-Konformitätstest, Vertrags-Tests |
| **S4 — Lizenz** | Lizenzmodell durchsetzen, Rechtebündel je Konto, Selbst-Stempel-Recht, kein Kontowechsel | P1-8, Baustein C | Lizenz-Tests, Selbst-Stempel-Test |
| **S5 — Sichtbarkeit** | Versions-Footer, Roh↔Bearbeitet-Schalter, Stichtag-Klarstellung, Startbildschirm, Änderungsprotokoll überall | P1-11, P2-7, P2-8, P2-12 | Frontend-Tests mit jsdom, Visual Proofs |
| **S6 — Säule B** | Auftrags-/Phasenplanung, Einsatzplanung, Abnahme, Regiebericht, GPS-Protokoll | Baustein A, P1-5 | Modul-Grenzen-Tests, Lizenz-Gate-Tests |
| **S7 — Betrieb** | WAL/PITR, `restore.sh`, Monitoring, RPO/RTO-Nachweis, Fehlergrenze, Retry, Offline-Konflikt-UI | P2-9, P2-11, P2-13, Baustein F | Restore-Test, Lasttest |
| **S8 — Module** | Team-Chat mit DLP, Offline-Nano-Moderator, Admin-Zugriffssperre | Baustein B | DLP-Tests, Sperr-Tests über alle Auth-Pfade |

**Zur Stufe S0:** Sie besteht aus vier kleinen, klar abgegrenzten Änderungen.
Zwei davon sind Einzeiler (`require_admin`-Liste, `Depends(require_…)` am
DATEV-Endpunkt). Sie sind trotzdem die wichtigsten Schritte im ganzen Plan —
weil sie die größten Lücken schließen und die Grundlage für alles Weitere
bilden.

**Zur Stufe S1 und RLS:** RLS einzuführen ist der riskanteste Schritt, weil er
jede Query betrifft. Deshalb kommt er **nach** S0 (damit die Rollen stimmen)
und **vor** S2 (damit neue Stammdaten von Anfang an RLS-geschützt sind). Die
Migration braucht eine Generalprobe auf einer Datenbankkopie.

**Zur Stufe S6:** Säule B ist der größte Funktionsblock. Ihn **nach** S2–S5 zu
bauen ist Absicht: Ohne Stammdaten (S2), ohne Vertrag (S3) und ohne Lizenzen
(S4) wäre Säule B ein zweites, unverbundenes System — genau das, was P5
verhindern soll.

---

## 10. Offene Entscheidungen

> **Stage-2-Nachtrag (2026-12-09):** Diese acht Fragen sind **nicht mehr
> blockierend**. `docs/BLUEPRINT_EGM_VETO.md` §5 liefert für jede eine
> Default-Empfehlung mit Begründung, die gegen den Wettbewerb geprüft ist.
> **Die Defaults gelten, solange der Auftraggeber nicht widerspricht** —
> Stage 3 baut gegen sie, nicht gegen eine offene Frage.
>
> Frage 1 ist darüber hinaus **im Code entschieden**: `SchichtZyklus`
> (`app/models/schichtplan.py:126`) bildet 2-/3-/4-Schicht, feste
> Schichtfolge, rollierende Wochen und Dauernachtschicht als Run-Length-Muster
> ab. Siehe `BLUEPRINT_EGM_VETO.md` §1.1.

### 10.1 Entscheidungsregister mit Defaults

| # | Frage | Default-Empfehlung | Begründung |
|---|---|---|---|
| 1 | **Schichtmodelle** | **Entschieden im Code.** `muster` bleibt Run-Length-String, kein Wochen-Token. Vier `SCHICHTARTEN` bleiben hart kodiert. Zuordnung weiter über `SchichtGruppe`. | `SchichtZyklus` deckt alle drei angefragten Varianten ab. Ein Umbau wäre Aufwand ohne Nutzen. |
| 2 | **Rollenkette** | **Drei Stufen:** `stempel_pruefer` (prüft, schlägt vor) → `freigeber` (entscheidet, schließt Stufe 2) → `lohn_uebertraeger` (schreibt fest, löst Export aus). Zurücknehmen: nur die eigene Stufe, nur solange die nächste nicht erreicht ist. Eine Festschreibung hebt nur die Vier-Augen-Wiedereröffnung auf — und die erzeugt ein **Delta**, keine Periodenänderung. | Die Dreistufigkeit trennt, wer die Zeit *sieht*, von dem, der sie *auszahlt*. Das ist die Antwort auf die Betriebsprüfung; Clockodo und 123erfasst haben nur zwei Stufen. |
| 3 | **Abteilung vs. Kolonne** | **Kolonne = Teilmenge einer Abteilung.** Ein Mitarbeiter hat genau eine Abteilung, kann in mehreren Kolonnen sein. Kaskade `Abteilung → Kolonne → Mitarbeiter`. | Die Abteilung ist die Kostenstellen-Dimension, die Kolonne die Einsatz-Dimension. Eine Kolonne ohne Abteilung wäre eine Kostenstelle ohne Zuordnung. |
| 4 | **Artikel-Quelle** | **Import als Standard, Pflege als Ergänzung.** Jeder Artikel hat `external_id`; das führende System ist der ERP-Sync. Ein Artikel mit `external_id` ist in TimeStamps nicht änderbar. | 3.000 Artikel pflegt niemand in einer Zeiterfassung. Ein Kleinbetrieb ohne ERP braucht trotzdem 20 Artikel. Die Vorrangregel verhindert zwei Wahrheiten. |
| 5 | **Lizenzmodell** | **Benannte Nutzer, personengebunden.** Keine automatische Freigabe bei Deaktivierung. Konto im Langzeiturlaub hält seine Lizenz. Zählung beim Anlegen und beim Login, nie beim Lesen. Überschreitung ist ein weicher Zustand (402 beim Anlegen, bestehende Konten laufen weiter). | 123erfasst bindet an Personen und funktioniert. Ein Kontingent erzeugt die Frage „wer hat die Lizenz gerade?" — bei einer Betriebsprüfung relevant. |
| 6 | **Team-Chat** | **Chat = Modul hinter der Wand. Nano-Moderator = Add-on im Chat-Modul. Beides nicht V1.** Reihenfolge: Chat (S8) → Eval-Datensatz aus dem Betrieb → Moderator (S9). | Der Chat ist marktkonform, aber kein Zeiterfassungs-Kern. Der Moderator ist unterbestimmt (`BLUEPRINT_EGM_VETO.md` §2.7) und braucht ein Eval-Set, das erst entstehen kann, wenn der Chat läuft. |
| 7 | **Auslandsbaustelle** | **Nur Zeitzone und Auslandszuschlag.** Kein abweichendes Arbeitszeitrecht. Zeitzone und Feiertagskalender je **Standort**, nicht je Mandant. Die ArbZG-Prüfung läuft weiter nach deutschem Recht — das muss in der Oberfläche sichtbar sein. | Das ist eine Rechts- und Haftungsfrage. Ein Kunde, der in der Schweiz arbeitet, braucht eine Rechtsberatung, keine Zeiterfassungs-Konfiguration, die ihm suggeriert, sie sei ausreichend. |
| 8 | **Letzter Admin** | **Notfallzugang über den Plattform-Betreiber**, mit Vier-Augen, Protokollierung und einem für den Kunden sichtbaren Audit-Eintrag. Ablauf: verifizierter Antrag → Identitätsprüfung außerhalb des Systems → zwei Berechtigte des Betreibers → zeitlich begrenzter Zugang (z. B. 4 h) → Benachrichtigung des Kunden. | Jede andere Lösung ist unsicher (Hintertür) oder blockierend (Aussperrung). Der Plattform-Betreiber ist die externe Vertrauensbasis, die B.6 ohnehin braucht. |

**Vollständige Begründungen mit Wettbewerbsabgleich:**
`docs/BLUEPRINT_EGM_VETO.md` §5.

### 10.2 Mess- und Validierungsfragen

| # | Frage | Warum sie offen ist |
|---|---|---|
| 9 | **Sizing:** Welche Mandantengröße ist die Auslegungsgrundlage, und wie viele Mandanten pro Instanz? | 4 vCPU / 8–16 GB für 100–500 MA ist eine Annahme, kein Messwert. Der Offline-Moderator braucht zusätzliche CPU |
| 10 | **Antwortzeiten:** Sind die Ziele in E.4 verbindlich? | Sie sind Zielwerte. Ohne Lasttest sind sie nicht belastbar |
| 11 | **RPO/RTO:** Werden ≤ 15 min / ≤ 30 min vertraglich zugesagt? | Wenn ja, muss der Restore-Test automatisch laufen und die Einhaltung nachweisen |
| 12 | **Personio-Tarife:** Für den Wettbewerbsabgleich manuell ergänzen? | Der automatisierte Abruf wurde vom Anbieter gedrosselt (`docs/COMPETITOR_BENCHMARK.md` §5) |

### 10.3 Was bewusst nicht entschieden wurde

- **Preise.** Die Zahlen in `COMPETITOR_BENCHMARK.md` §4 sind Marktanker. Die
  Preisfestsetzung ist eine kaufmännische Entscheidung außerhalb dieses
  Dokuments.
- **Technologie für den Offline-Nano-Moderator.** Die Anforderungen sind
  definiert (lokal, kein Netz, CPU-only, abschaltbar). Die Modellauswahl ist
  eine Implementierungsentscheidung.
- **Ob das Frontend auf React 19 gehoben wird.** Der Ist-Stand ist React 18.2.
  Das ist eine Wartungsentscheidung, keine Architekturfrage.

---

## 11. Glossar

| Begriff | Bedeutung |
|---|---|
| **Säule A** | Reine Zeiterfassung: Stempeln, Zeitmodelle, Konten, Freigabe, Lohn |
| **Säule B** | Ressourcen-, Phasen- und Auftragsplanung |
| **Selbst-Zeit-Bündel** | Recht auf einem Konto: eigenes Stempeln, eigene Daten, eigene Anträge. Keine zweite Lizenz, kein Zweitkonto |
| **Verwaltungs-Bündel** | Recht auf demselben Konto: verwalten, prüfen, freigeben oder Löhne übertragen |
| **Stempel-Prüfer** | Erste Stufe der Freigabekette: prüft Stempelungen, schlägt Korrekturen vor |
| **Freigeber** | Zweite Stufe: entscheidet über Korrekturen und Stundenzettel, schließt Stufe 2 ab |
| **Lohn-Überträger** | Dritte Stufe: schreibt den Monat fest und löst Lohn-Export-Läufe aus |
| **Rohdaten** | Die unveränderlichen Original-Stempelungen |
| **Bearbeitete Daten** | Das Ergebnis aus Rundung, Korrektur und Freigabe |
| **Festschreibung** | Zustand eines Monats, in dem Schreibzugriffe gesperrt sind |
| **Storno** | Markierung eines Datensatzes als ungültig, ohne ihn zu löschen |
| **Klonen** | Erzeugen eines neuen Eintrags aus einem bestehenden, mit Provenienz |
| **RLS** | Row-Level-Security: Mandantentrennung auf Datenbankebene |
| **PITR** | Point-in-Time-Recovery: Wiederherstellung auf einen beliebigen Zeitpunkt |
| **RPO** | Recovery Point Objective: maximal tolerierter Datenverlust |
| **RTO** | Recovery Time Objective: maximal tolerierte Ausfallzeit |
| **DLP** | Data Loss Prevention: Regeln gegen unkontrollierten Datenabfluss |
| **Idempotenz** | Ein wiederholter Aufruf erzeugt dasselbe Ergebnis wie der erste |
| **fail-open** | Bei Fehler bleibt die Funktion nutzbar (Konfiguration) |
| **fail-closed** | Bei Fehler wird der Zugriff verweigert (Sicherheit) |

---

## 12. Verifikation dieses Dokuments

**Was geprüft wurde:**
- Alle Ist-Aussagen sind mit Datei und Zeilennummer belegt und stammen aus
  `docs/GAP_AUDIT.md`
- Alle Marktaussagen stammen aus `docs/COMPETITOR_BENCHMARK.md` (Abruf
  2026-12-09)
- Die Mermaid-Diagramme wurden auf syntaktische Gültigkeit geprüft

**Was nicht geprüft wurde:**
- Laufzeitverhalten der beschriebenen Zielarchitektur
- Performance-Aussagen (Sizing, Antwortzeiten) — es sind Zielwerte, keine
  Messungen
- Die fachliche Richtigkeit der Rollenkette — sie ist ein Vorschlag und
  braucht Bestätigung (siehe §10.1, Frage 2)

**Status:** Dieses Dokument ist ein **Zielbild**, kein Implementierungsplan.
Es beschreibt, was gebaut wird und warum. Die Reihenfolge steht in §9, die
Details in den Teil-Dokumenten.

---

## 13. Stage-2-Gegenprüfung

Dieses Dokument wurde am 2026-12-09 einer kontextblinden Cross-Family-
Gegenprüfung unterzogen. Ergebnis: **`NEEDS_BLUEPRINT_PATCH`**.

**Was die Gegenprüfung gefunden hat** — vollständig in
`docs/BLUEPRINT_EGM_VETO.md`:

| Bereich | Befund |
|---|---|
| §10.1 | Die acht offenen Entscheidungen sind durch Defaults ersetzt — sie blockieren Stage 3 nicht mehr |
| §1.1 | Vier verkaufsfähige Fähigkeiten ergänzt, die bisher nicht genannt waren |
| §5 C.1 | `kolonnenführer` aus dem Verwaltungs-Bündel entfernt — er ist Feld-Rolle mit Selbst-Zeit-Bündel |
| §4 B.5 | Der Nano-Moderator ist unterbestimmt (Score 1,17/4) und bleibt Add-on hinter der Wand |
| §4 B.6 | „Technisch nicht umgehbar" ist in vier Stufen aufgelöst — die Grenze ist ehrlich benannt |
| §6 D.2 | Die OpenAPI-CI-Prüfung ist tautologisch, wenn die Spezifikation aus dem Code generiert wird |
| §6 D.4 | Lohnarten-Mapping und Storno-Delta-Buchung fehlen vollständig — der größte Blocker |
| §8 F.3 | RPO ist real 24 h / RTO 4 h, nicht 15 min / 30 min. Ohne WAL-Archiv nicht zusagbar |
| **neu** | §3b EStG kommt im Blueprint nicht vor, obwohl der Code eine Engine hat — mit vier Defekten |
| **neu** | Betriebsrat-Mitbestimmung (§ 87 BetrVG) und § 26 BDSG fehlen vollständig |

**Sechs neue P0-Befunde** stehen in `docs/GAP_AUDIT.md` §1: P0-6 bis P0-11.

**Die neun Bedingungen für `GO_FOR_RELEASE_REVIEW`** stehen in
`docs/BLUEPRINT_EGM_VETO.md` §9.

### 13.1 Stage-2-Patch vom 2026-12-10

Der Patch `docs/BLUEPRINT_REDESIGN_PATCH.md` ersetzt drei Festlegungen
dieses Dokuments und macht die Stage-3-Arbeit baubar:

| Bereich | Änderung |
|---|---|
| **C.1/C.2** | Zwei-Konten-Regel **aufgehoben**. Ein Konto je Person; „Verwaltung" und „Selbst-Zeit" sind Rechtebündel. Ersatzkontrollen K-1…K-7 (Vier-Augen, Unveränderlichkeit, Endpunkt-Segregation) |
| **B.2** | Branche ist zwei Ebenen: UI-Flags (fail-open) und Pflichtregeln (fail-closed). Legal-Regeln sind nicht abschaltbar |
| **Schichtplan** | Typisiertes Muster, Vorschau, Konfliktprüfung, `FachFehler`-Handler; Alt-Zyklen erzeugen `blocker`, keinen 500 |
| **P0-6…P0-11** | Verbindliche S0-Fixes mit Abnahmetests: Lohn-Buckets, §3b, Offline-Zeitstempel, CRDT löschen, Passwort-Reset, MuSchG löschen |
| **UI/UX** | Handwerk-/Bau-Cockpit mit Tokens, WCAG AA, 44px, Status-Rhythmik und Slop-Veto |

**Damit sind die offenen Punkte aus §13 nicht „erledigt", aber
entscheidbar:** Die Architektur trägt; die verbleibenden Gates sind
Implementierung und Prüfung, nicht Spezifikation.
