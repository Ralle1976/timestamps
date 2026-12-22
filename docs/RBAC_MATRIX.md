# RBAC-Matrix — Rollen, Rechte, Freigabekette

> **Zugehörig zu:** `docs/ENTERPRISE_BLUEPRINT.md`, Bausteine B, C, E
> **Ist-Basis:** `main @ 9fc9a15` · **Stand:** 2026-12-09
> **Pfade sind relativ zum Repository-Root.**

---

## 0. Die drei Fehler im heutigen Rollenmodell

Bevor die Zielmatrix steht, müssen drei Fehler benannt sein — sie sind die
Ursache dafür, dass die Zielmatrix anders aussieht als der Ist-Stand.

### Fehler 1 — Zwei Wahrheiten über dieselbe Rollenmenge

```
app/models/rollen.py:11-21      MitarbeiterRolle: 6 Rollen
app/models/rollen.py:24-31      BACKOFFICE_ROLES: 4 Verwaltungsrollen
app/core/auth.py:250            ADMIN_ROLES = ("admin", "kolonnenführer")
```

`BACKOFFICE_ROLES` und `ADMIN_ROLES` sind **verschiedene Mengen über dieselben
Rollen**. `require_admin` benutzt die zweite. Damit gilt ein
`kolonnenführer` als Admin — obwohl er laut Rollenmodell eine **Feld-Rolle**
mit Stempel-Zugang ist (`app/models/rollen.py:33-36`).

**Ziel:** Es gibt **eine** Rollenquelle. Alle Prüfungen benutzen das Enum oder
`ist_backoffice_rolle()`. Keine String-Literale in Prüfungen.

### Fehler 2 — Die Rollenkette ist invertiert

| Rolle | Soll laut Rollenmodell | Darf heute Lohn-Export? |
|---|---|---|
| `sachbearbeiter_lohn` | Lohn-Verantwortlicher | **nein** |
| `kolonnenführer` | Feld-Rolle | **ja** |

Der Lohn-Verantwortliche darf nicht, die Feldrolle darf. Siehe
`docs/GAP_AUDIT.md` P0-3.

### Fehler 3 — Backoffice-Rollen sind im Analytics-Scope blind

```
app/services/analytics_service.py:104-115   prüft nur "admin" und "kolonnenführer"
app/services/analytics_service.py:177-178  alle anderen → nur eigene Zeile
```

`projektleiter`, `sachbearbeiter_lohn` und `pruefer_readonly` sehen in
Auswertungen **nur sich selbst**. Ein Prüfer, der nur sich selbst prüfen kann,
ist kein Prüfer.

---

## 1. Rollenmodell (Ziel)

### 1.1 Die Rollen

| Rolle | Typ | Stempelt? | Kurzbeschreibung |
|---|---|---|---|
| `admin` | Verwaltung | optional | Mandantenverwaltung, Stammdaten, Einstellungen, Rollen |
| `projektleiter` | Verwaltung | optional | Aufträge, Phasen, Einsatzplanung, Projektauswertung (Disposition) |
| `freigeber` | Verwaltung | optional | **neu** — entscheidet über Korrekturen und Stundenzettel, schließt Monat Stufe 2 |
| `lohn_uebertraeger` | Verwaltung | optional | **neu** — schreibt den Monat fest, löst Lohn-Export-Läufe aus |
| `pruefer_readonly` | Verwaltung | nein | **nur lesen** — für Betriebsprüfung, Revision, externe Prüfer |
| `stempel_pruefer` | Verwaltung | optional | **neu** — prüft Stempelungen, schlägt Korrekturen vor |
| `kolonnenfuehrer` | Feld | ja | Kolonnenleitung, eigene Stempelungen + Kolonnen-Übersicht |
| `mitarbeiter` | Feld | ja | Stempeln, eigene Zeiten, eigene Anträge |

**„optional" (Stage-2-Patch 2026-12-10):** Die Rolle blockiert das
Selbst-Stempeln nicht mehr. Maßgeblich ist `erfasst_eigene_zeit=true`; ein
Konto kann sein eigenes Stempelrecht im Profil aktivieren (auditiert). Ein
`pruefer_readonly` bleibt ausgeschlossen — Read-only ist eine Schreibgrenze.
Die frühere Zwei-Konten-Regel ist aufgehoben; Ersatzkontrollen (Vier-Augen,
Unveränderlichkeit, Endpunkt-Segregation) stehen in
`docs/BLUEPRINT_REDESIGN_PATCH.md` §1.4.

**Zur Benennung:** `kolonnenfuehrer` ohne Umlaut — der Datenbankwert bleibt
`kolonnenführer` (Bestandsschutz), aber die Rolle wird im Code über das Enum
referenziert, nicht über String-Literale. Die Anzeige heißt „Kolonnenführung".

**Zur Außendarstellung:** Nach außen heißen die Verwaltungsrollen
„Verwaltung", nicht „Admin". Die Rolle `admin` heißt in der Oberfläche
„Verwaltung · Administration". Heute ist das halb umgesetzt — Navigation und
Seiten sagen „Verwaltung", Rolle und URL sagen „admin"
(`docs/GAP_AUDIT.md` P2-11).

### 1.2 Rollen- und Rechtetrennung

Eine Person hat **ein Konto**. Sie kann darin das Verwaltungs-Bündel, das
Selbst-Zeit-Bündel oder beide tragen — aber es gibt **keinen Kontowechsel**
für die eigene Zeit.

```
Person
 └── EIN Konto
      ├── Rechtebündel Verwaltung (nach Rolle)
      └── Rechtebündel Selbst-Zeit (erfasst_eigene_zeit, optional)
```

**Regeln:**

1. Ein Konto ist **eine Identität** mit zwei möglichen Rechtebündeln. Das
   Selbst-Zeit-Bündel ist ein Recht (`erfasst_eigene_zeit`), kein Kontotyp.
2. Ein Konto mit einer Feldrolle kann **nie** Verwaltungsrechte erben.
   Umgekehrt gilt: Ein Verwaltungskonto mit Selbst-Stempel-Recht erhält
   dadurch **keine** fremden Daten und **keine** Lohn-Rechte.
3. Ein stempelnder Admin braucht **kein** zweites Konto. Er aktiviert
   `erfasst_eigene_zeit` für sich; die Änderung wird auditiert.
   `pruefer_readonly` bleibt ausgeschlossen.
4. Die Trennung, die zählt, ist die der **Rechte und Freigaben**:
   eigene Zeit nie selbst prüfen oder festschreiben (Vier-Augen), fremde
   Zeit nur mit Rollenrecht, Lohn nur mit Lohn-Rolle.

**Begründung:** Siehe `ENTERPRISE_BLUEPRINT.md` C.2 und
`docs/BLUEPRINT_REDESIGN_PATCH.md` §1.4.

---

## 2. Die Freigabekette

### 2.1 Stufen

```mermaid
flowchart LR
    A[Mitarbeiter<br/>stempelt] --> B[Stempel-Prüfer<br/>prüft Stempelungen]
    B --> C[Freigeber<br/>entscheidet Korrekturen]
    C --> D[Lohn-Überträger<br/>schreibt fest]
    D --> E[(Lohn-Pull-API<br/>payroll:read_approved)]

    B -.->|Nachbesserung| A
    C -.->|Nachbesserung| B
    D -.->|Nachbesserung| C
    B -.->|Abgelehnt| A
    C -.->|Abgelehnt| B
    D -.->|Abgelehnt| C
```

### 2.2 Was jede Stufe darf

| Stufe | Darf | Darf **nicht** | Kann zurück an |
|---|---|---|---|
| **Stempel-Prüfer** | Stempelungen der eigenen Kolonne/Abteilung prüfen, Korrekturen vorschlagen, Rückfragen stellen, Anomalien sehen | Korrekturen genehmigen, Monat abschließen, Lohn-Daten sehen, fremde Kolonnen sehen | — |
| **Freigeber** | Über Korrekturen entscheiden, Stundenzettel freigeben, Monat auf Stufe 2 abschließen, Monat ablehnen | Monat festschreiben, Lohn-Export auslösen, Entscheidung der eigenen Stufe zurücknehmen, nachdem die nächste Stufe erreicht ist | Stempel-Prüfer |
| **Lohn-Überträger** | Monat auf Stufe 3 festschreiben, Lohn-Export-Läufe auslösen, Vier-Augen-Wiedereröffnung anfordern | Festschreibung ohne vollständige Kette, eigene Festschreibung zurücknehmen | Freigeber |

### 2.3 Die Regeln der Kette

1. **Jede Stufe braucht eine Entscheidung.** Kein automatisches
   Weiterreichen — eine Stufe ohne Entscheidung blockiert die Kette.
2. **Nachbesserung geht zurück an die vorherige Stufe**, nicht an den Anfang.
   Ein Freigeber, der eine Nachbesserung verlangt, gibt den Monat an den
   Stempel-Prüfer zurück, nicht an den Mitarbeiter.
3. **Ablehnung ist endgültig für diese Runde** — der Mitarbeiter kann
   Widerspruch einlegen, aber die Ablehnung bleibt dokumentiert.
4. **Zurücknehmen geht nur nach oben, nicht nach unten.** Ein Freigeber kann
   seine Entscheidung zurücknehmen, solange der Lohn-Überträger noch nicht
   entschieden hat. Danach ist sie fest.
5. **Vier-Augen für die Wiedereröffnung.** Ein festgeschriebener Monat kann
   nur über `vier_augen` mit zwei Berechtigten wieder geöffnet werden.
6. **Jede Entscheidung ist protokolliert** — wer, wann, warum, mit welchem
   Kenntnisstand (Blocker-Snapshot).

### 2.4 Was heute fehlt

| Element | Ist | Beleg |
|---|---|---|
| Rolle `stempel_pruefer` | fehlt | — |
| Rolle `freigeber` | fehlt | — |
| Rolle `lohn_uebertraeger` | fehlt | `sachbearbeiter_lohn` existiert, darf aber keinen Lohn-Export |
| Stufenmodell | 3 Stufen im Monatsabschluss vorhanden, aber ohne Rollenbindung | `app/models/monatsabschluss.py:33-107` |
| Festschreibungs-Durchsetzung | **fehlt** | `app/services/monatsabschluss_service.py:352` hat keinen Aufrufer |
| Vier-Augen-Wiedereröffnung | Gutschein ohne Konsument | `app/services/vier_augen_service.py:178-181` |
| Nachbesserung als Status | fehlt | Status-Kette kennt sie nicht |
| Ablehnung mit Widerspruchsmöglichkeit | fehlt | — |

---

## 3. Die Rechtematrix

**Legende:** ● = darf · ○ = darf nicht · ◐ = eingeschränkt (siehe Fußnote)

### 3.1 Stempeln und eigene Zeit

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| Stempeln | ● | ● | ◐⁶ | ◐⁶ | ◐⁶ | ◐⁶ | ○ | ◐⁶ |
| Eigene Stempelungen sehen | ● | ● | ● | ● | ● | ● | ● | ● |
| Eigene Stempelung stornieren | ●¹ | ●¹ | ●¹ | ●¹ | ●¹ | ●¹ | ○ | ●¹ |
| Eigene Notiz ändern | ● | ● | ● | ● | ● | ● | ○ | ● |
| Eigene Historie sehen | ● | ● | ● | ● | ● | ● | ● | ● |
| Eigenen Korrekturantrag stellen | ● | ● | ● | ● | ● | ● | ○ | ● |
| **Fremde** Stempelungen sehen | ○ | ◐² | ◐² | ◐³ | ● | ◐³ | ● | ● |
| Fremde Stempelungen ändern | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |
| Fremde Stempelung klonen | ○ | ○ | ◐² | ● | ● | ● | ○ | ● |
| Fremde Stempelung stornieren | ○ | ○ | ○ | ◐³ | ● | ◐³ | ○ | ● |

**Fußnoten:**
¹ Nur im eigenen Scope und nur solange der Monat nicht festgeschrieben ist.
² Nur die eigene Kolonne (über `Kolonne.kolonnenfuehrer_id` oder
  `KolonneMitglied.rolle == "fuehrer"`).
³ Nur der eigene Verantwortungsbereich (Abteilung/Auftrag), nicht der
  gesamte Mandant.
⁶ Nur mit `erfasst_eigene_zeit=true` und nur die **eigene** Zeit; kein
  Fremd-Stempeln, kein Lohn-Recht. `pruefer_readonly` bleibt ausgeschlossen.

**Die Regel hinter „Fremde Stempelungen ändern: überall ○":** Eine Stempelung
wird **nie** direkt geändert. Jede Änderung ist ein Korrekturantrag, der die
Kette durchläuft. Das ist P4 (Rohdaten sind heilig).

### 3.2 Korrekturen und Freigabe

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| Korrekturantrag stellen | ● | ● | ● | ● | ● | ● | ○ | ● |
| Eigene Korrekturanträge sehen | ● | ● | ● | ● | ● | ● | ● | ● |
| Korrekturanträge prüfen | ○ | ○ | ● | ● | ● | ○ | ● | ● |
| Korrektur **vorschlagen** | ○ | ○ | ● | ● | ● | ○ | ○ | ● |
| Korrektur **genehmigen** | ○ | ○ | ○ | ● | ● | ○ | ○ | ● |
| Korrektur **ablehnen** | ○ | ○ | ○ | ● | ● | ○ | ○ | ● |
| Nachbesserung anfordern | ○ | ○ | ● | ● | ● | ○ | ○ | ● |
| Stundenzettel freigeben | ○ | ○ | ○ | ● | ● | ◐³ | ● | ● |
| Monatsabschluss Stufe 1 | ● | ● | ● | ● | ● | ○ | ○ | ● |
| Monatsabschluss Stufe 2 | ○ | ○ | ○ | ● | ● | ○ | ○ | ● |
| Monatsabschluss Stufe 3 | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● |
| Monat **festschreiben** | ○ | ○ | ○ | ○ | ● | ○ | ○ | ◐⁴ |
| Wiedereröffnung anfordern | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● |
| Wiedereröffnung genehmigen | ○ | ○ | ○ | ○ | ◐⁵ | ○ | ○ | ◐⁵ |

**Fußnoten:**
⁴ Der Admin darf festschreiben, aber **nicht** ohne vollständige Kette. Die
  Kette ist eine Vorbedingung, keine Empfehlung.
⁵ Nicht der Anforderer selbst — `app/models/vier_augen.py:126-133` erzwingt
  „Anforderer ≠ Freigeber".

### 3.3 Lohn und Export

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| **DATEV-Lohnartenexport** | **○** | **○** | ○ | ○ | ● | ○ | ○ | ● |
| Lohn-Export-Lauf auslösen | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● |
| Lohn-Export-Lauf ansehen | ○ | ○ | ○ | ◐⁶ | ● | ○ | ● | ● |
| Lohnarten-Mapping pflegen | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● |
| DATEV-Konfiguration | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● |
| Lohn-Pull-API nutzen | ○ | ○ | ○ | ○ | ● | ○ | ○ | ● |
| **Eigener CSV-Export** | ● | ● | ● | ● | ● | ● | ● | ● |
| **Eigener PDF-Export** | ● | ● | ● | ● | ● | ● | ● | ● |
| Mandantenweiter CSV-Export | ○ | ◐² | ◐² | ● | ● | ◐³ | ● | ● |
| Mandantenweiter PDF-Export | ○ | ◐² | ◐² | ● | ● | ◐³ | ● | ● |
| GoBD-Export-Jobs | ○ | ○ | ○ | ○ | ● | ○ | ● | ● |

**Fußnoten:**
⁶ Nur Lesen, kein Auslösen.

**Die kritischste Zeile:** `DATEV-Lohnartenexport` ist für `mitarbeiter` und
`kolonnenfuehrer` **○**. Heute ist es für beide ● — der `mitarbeiter` bekommt
HTTP 200 mit einem Lohnarten-CSV seiner eigenen Daten
(`docs/GAP_AUDIT.md` P0-1).

**Wichtig:** „Eigener CSV/PDF-Export" bleibt für alle Rollen ●. Ein
Mitarbeiter darf seine eigenen Zeiten als CSV oder PDF exportieren — das ist
sein Recht aus Art. 15 DSGVO und kein Lohn-Geheimnis. Nur das **Lohnformat**
ist gesperrt.

### 3.4 Auswertung und Suche

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| Eigene Auswertung | ● | ● | ● | ● | ● | ● | ● | ● |
| Kolonnen-Auswertung | ○ | ◐² | ◐² | ● | ● | ◐³ | ● | ● |
| Abteilungs-Auswertung | ○ | ○ | ◐³ | ● | ● | ● | ● | ● |
| Mandanten-Auswertung | ○ | ○ | ○ | ○ | ● | ○ | ● | ● |
| **Jahresauswertung** | ○ | ○ | ◐³ | ● | ● | ● | ● | ● |
| **Mehrjahres-Auswertung** | ○ | ○ | ○ | ◐⁶ | ● | ● | ● | ● |
| **Mehrjahres-Suche** | ○ | ○ | ○ | ◐⁶ | ● | ● | ● | ● |
| Roh↔Bearbeitet-Schalter | ● | ● | ● | ● | ● | ● | ● | ● |
| Änderungsprotokoll (eigenes) | ● | ● | ● | ● | ● | ● | ● | ● |
| Änderungsprotokoll (fremd) | ○ | ◐² | ◐² | ● | ● | ◐³ | ● | ● |

### 3.5 Stammdaten

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| Eigene Stammdaten sehen | ● | ● | ● | ● | ● | ● | ● | ● |
| Eigene Stammdaten ändern | ◐⁷ | ◐⁷ | ◐⁷ | ◐⁷ | ◐⁷ | ◐⁷ | ○ | ◐⁷ |
| **Mitarbeiter anlegen** | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| **Mitarbeiter ändern** | ○ | ○ | ○ | ○ | ◐⁸ | ○ | ○ | ● |
| **Mitarbeiter deaktivieren** | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Abteilung anlegen/ändern | ○ | ○ | ○ | ○ | ○ | ◐³ | ○ | ● |
| Kolonne anlegen/ändern | ○ | ◐² | ○ | ○ | ○ | ◐³ | ○ | ● |
| Zeitmodell anlegen/ändern | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Schichtplan definieren | ○ | ○ | ○ | ○ | ○ | ◐³ | ○ | ● |
| **Artikel/Material pflegen** | ○ | ○ | ○ | ○ | ○ | ● | ○ | ● |
| Auftrag anlegen/ändern | ○ | ◐² | ○ | ○ | ○ | ● | ○ | ● |
| Standort/Bundesland pflegen | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Lizenzen verwalten | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Rollen vergeben | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |

**Fußnoten:**
⁷ Nur selbst änderbare Felder (Kontaktdaten, Notfallkontakt) — niemals Rolle,
  Lizenz, Personalnummer, SV-Nummer oder Stundenlohn.
⁸ Nur lohnrelevante Felder (Stundenlohn, Steuer-ID, SV-Nummer) — nicht Rolle
  oder Lizenz.

### 3.6 Planung (Säule B)

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| Eigene Einsätze sehen | ● | ● | ● | ● | ● | ● | ● | ● |
| Kolonnen-Einsatzplanung | ○ | ◐² | ◐² | ○ | ○ | ● | ● | ● |
| Abteilungs-Einsatzplanung | ○ | ○ | ○ | ○ | ○ | ● | ● | ● |
| Maschinen-Einsatzplanung | ○ | ○ | ○ | ○ | ○ | ● | ● | ● |
| Projektphasen pflegen | ○ | ○ | ○ | ○ | ○ | ● | ○ | ● |
| **Kundenabnahme durchführen** | ○ | ◐² | ○ | ○ | ○ | ● | ○ | ● |
| Regiebericht anlegen | ○ | ● | ● | ○ | ○ | ● | ○ | ● |
| Regiebericht stornieren | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| GPS-Erfassung (eigene) | ◐⁹ | ◐⁹ | ◐⁹ | ○ | ○ | ○ | ○ | ○ |
| GPS-Protokoll einsehen (fremd) | ○ | ○ | ○ | ○ | ○ | ◐³ | ● | ● |

**Fußnote:**
⁹ Nur mit wirksamer Einwilligung. Der Widerruf ist jederzeit möglich und wirkt
  sofort.

### 3.7 DSGVO und Audit

| Recht | mitarbeiter | kolonnenfuehrer | stempel_pruefer | freigeber | lohn_uebertraeger | projektleiter | pruefer_readonly | admin |
|---|---|---|---|---|---|---|---|---|
| Art.-15-Auskunft (eigene) | ● | ● | ● | ● | ● | ● | ● | ● |
| Art.-17-Löschung (eigene) | ◐¹⁰ | ◐¹⁰ | ◐¹⁰ | ◐¹⁰ | ◐¹⁰ | ◐¹⁰ | ○ | ◐¹⁰ |
| **GPS-Einwilligung widerrufen** | ● | ● | ● | ● | ● | ● | ○ | ● |
| Eigene GPS-Einwilligungen einsehen | ● | ● | ● | ● | ● | ● | ● | ● |
| Fremde GPS-Einwilligungen einsehen | ○ | ○ | ○ | ○ | ○ | ○ | ● | ● |
| Audit-Log (eigenes) | ● | ● | ● | ● | ● | ● | ● | ● |
| Audit-Log (Mandant) | ○ | ○ | ○ | ○ | ○ | ○ | ● | ● |
| **Audit-Kette verifizieren** | ○ | ○ | ○ | ○ | ○ | ○ | ● | ● |
| Data-Breach-Meldung einsehen | ○ | ○ | ○ | ○ | ○ | ○ | ● | ● |
| Data-Breach-Meldung erstellen | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| **DSGVO-Anonymisierung** | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ◐⁵ |
| Archiv-Pipeline bedienen | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |

**Fußnote:**
¹⁰ Nur im Rahmen der Aufbewahrungsfristen. Eine Löschanfrage wird geprüft, nicht
  blind ausgeführt — siehe `ENTERPRISE_BLUEPRINT.md` B.3.

### 3.8 Konto- und Sicherheitsverwaltung

| Recht | alle Rollen | admin | Plattform-Betreiber |
|---|---|---|---|
| Eigenes Passwort ändern | ● | ● | ● |
| Eigenen Passkey verwalten | ● | ● | ● |
| Eigenes MFA verwalten | ● | ● | ● |
| Eigene Sitzungen beenden | ● | ● | ● |
| **Fremdes Konto sperren** | ○ | ● | ● |
| **Fremdes Konto entsperren** | ○ | ◐⁵ | ◐⁵ |
| Fremdes MFA zurücksetzen | ○ | ◐⁵ | ◐⁵ |
| Fremde API-Keys widerrufen | ○ | ● | ● |
| API-Keys anlegen | ○ | ● | ● |
| **Letzten Admin sperren** | ○ | **○** | ◐¹¹ |

**Fußnote:**
¹¹ Nur über einen Notfallzugang mit Vier-Augen und Protokollierung. Siehe
  `ENTERPRISE_BLUEPRINT.md` §10.1, Frage 8 — das ist eine offene
  Entscheidung.

---

## 4. Durchsetzung

### 4.1 Wo geprüft wird

| Schicht | Was sie prüft | Versagen |
|---|---|---|
| **Datenbank** | Rollenwerte (CHECK), Stempel-Trennung (CHECK), Mandant (RLS — heute wirkungslos: die Anwendungsrolle hat `BYPASSRLS`, #282), Unveränderlichkeit (Trigger), Festschreibung (Constraint) | `23514` / `42501` — nicht umgehbar |
| **API** | Rolle, Lizenz, Scope, Mandant, Festschreibung, Modul-Aktivierung | `403` / `404` mit maschinenlesbarem Grund |
| **Service** | Geschäftsregeln, Scope-Berechnung, Kettenregeln | `PermissionError` → `403` |
| **UI** | Navigation, Routen, Aktionen, Felder | Ausblenden — **nur Kosmetik** |

**Die Regel:** Von unten nach oben. Die Datenbank ist die letzte Instanz. Wenn
die API eine Prüfung vergisst, hält die Datenbank. Wenn die Datenbank eine
Prüfung nicht kennt, ist sie nicht durchgesetzt.

### 4.2 Was die UI ausblenden muss

Eine Rolle darf in der Oberfläche **nur** das sehen, was sie darf — und sie
darf **nichts** sehen, was sie nicht darf. Der zweite Teil ist der wichtigere.

Heute ist das verletzt:
- `/auswertung` hat kein `requiredRole` → ein `mitarbeiter` sieht den
  DATEV-Button (`docs/GAP_AUDIT.md` P2-6)
- `pruefer_readonly` hat im Frontend keine Read-only-Durchsetzung
- Der Storno-Button ist für jeden sichtbar
  (`frontend/src/components/time/TimeEntryRow.tsx:57-65`)
- `/cockpit` ist per Direkt-URL für `mitarbeiter` erreichbar

**Zielregel:** Die UI leitet ihre Sichtbarkeit aus **derselben**
Rechtequelle ab wie die API. Nicht aus einer zweiten, gepflegten Liste.

### 4.3 Prüf- und Testpflicht

| Was | Wie |
|---|---|
| Jede Rolle × jedes Recht | Parametrisierter Test über die gesamte Matrix. Eine Lücke in der Matrix ist ein Testfehler. |
| Jeder Schreib-Endpunkt | Test: „Rolle X darf nicht" → `403` |
| Jeder Authentifizierungspfad | Test: gesperrtes Konto wird abgewiesen — Login, Refresh, Kiosk, API-Key, Passkey |
| Festschreibung | Test: Schreibzugriff auf festgeschriebenen Monat → `403` |
| Mandantentrennung | RLS-Test: Mandant A sieht nie Daten von Mandant B |
| Lizenz | Test: ohne Lizenz → `403` beim Anlegen und beim Stempeln |
| Modul-Aktivierung | Test: deaktiviertes Modul → `403`, nicht nur ausgeblendet |

**Heute fehlt:** `tests/unit/test_analytics_rbac.py:285-304` prüft nur „401 ohne
Token" statt der Rolle, und die CI-Security-Suite läuft mit
`continue-on-error` (`docs/GAP_AUDIT.md` P2-3). Der RLS-Test der Zeile
„Mandantentrennung" existiert seit dem 2026-12-21 (#282) und läuft:
`backend/tests/integration/test_rls_isolation.py` unter einer Rolle
ohne `BYPASSRLS` gegen echte Policies — die geskippte
`tests/security/test_rls_isolation.py` ist entfernt. Er läuft lokal gegen die
Testdatenbank, nicht in CI (`docs/GAP_AUDIT.md` P0-5).

---

## 5. Migrationspfad

| Schritt | Was | Adressiert |
|---|---|---|
| 1 | `require_admin` auf `MitarbeiterRolle.ADMIN` verengen | Fehler 1 |
| 2 | Rollenprüfung an `/analytics/export/datev` | Fehler 2 (teilweise) |
| 3 | `AnalyticsService` auf `ist_backoffice_rolle()` umstellen | Fehler 3 |
| 4 | Neue Rollen `stempel_pruefer`, `freigeber`, `lohn_uebertraeger` als Enum ergänzen — additiv, ohne Bestandsrollen zu entfernen | Rollenkette |
| 5 | Freigabekette an die neuen Rollen binden | Rollenkette |
| 6 | `ist_festgeschrieben` in alle Schreibpfade | Festschreibung |
| 7 | `sachbearbeiter_lohn` → `lohn_uebertraeger` migrieren (Datenmigration mit Mapping) | Fehler 2 |
| 8 | `kolonnenfuehrer` aus `require_admin` entfernen und eigene Rechte definieren | Fehler 1 |
| 9 | UI-Sichtbarkeit aus derselben Rechtequelle ableiten | UI-Durchsetzung |
| 10 | Parametrisierte Matrix-Tests über alle Rollen × Rechte | Testpflicht |

**Zur Schritt-Reihenfolge:** Schritte 1–3 sind Voraussetzung für alles
Weitere. Ohne eine einzige Rollenquelle ist jede neue Rolle eine weitere
Abweichung. Schritt 7 (Datenmigration einer Bestandsrolle) braucht eine
Generalprobe auf einer Datenbankkopie.

**Zu Schritt 4:** Die neuen Rollen werden **additiv** ergänzt. Bestehende
Konten behalten ihre Rolle, bis sie explizit umgestellt werden. Ein
automatischer Rollenwechsel würde Bestandskunden ohne Ankündigung Rechte
entziehen — das ist ein Bruch, keine Migration.

---

## 6. Offene Fragen

> **Stage-2-Nachtrag (2026-12-09):** Alle sechs Fragen sind entschieden. Die
> Defaults gelten, solange der Auftraggeber nicht widerspricht. Vollständige
> Begründungen: `docs/BLUEPRINT_EGM_VETO.md` §5.

| # | Frage | Default-Empfehlung |
|---|---|---|
| 1 | Stufen und Rücknahme | **Drei Stufen:** `stempel_pruefer` → `freigeber` → `lohn_uebertraeger`. Zurücknehmen nur die eigene Stufe, nur solange die nächste nicht erreicht ist. Eine Festschreibung hebt nur die Vier-Augen-Wiedereröffnung auf — und die erzeugt ein **Delta** (`DATA_MODEL.md` §3.2c), keine Periodenänderung |
| 2 | Kolonne vs. Abteilung | **Kolonne = Teilmenge einer Abteilung.** Kaskade `Abteilung → Kolonne → Mitarbeiter` |
| 3 | Eigene Stammdaten | **Nur `notiz`, `telefon_privat`, `notfallkontakt`.** Alles andere ist Lohn- oder Vertragsdatum. Jede Änderung ist protokolliert und im Roh↔Bearbeitet-Schalter sichtbar |
| 4 | Letzter Admin | **Notfallzugang über den Plattform-Betreiber** — verifizierter Antrag, Identitätsprüfung außerhalb des Systems, zwei Berechtigte des Betreibers, zeitlich begrenzter Zugang (z. B. 4 h), Benachrichtigung des Kunden, Audit-Eintrag im Mandanten |
| 5 | Lizenz / Selbst-Zeit-Bündel | **Personengebunden, ein Konto**, kein Kontingent. Selbst-Stempeln ist ein Recht am Konto, keine zweite Lizenz. Keine automatische Freigabe bei Deaktivierung |
| 6 | `sachbearbeiter_lohn` → `lohn_uebertraeger` | **Migrieren, mit Bestandsschutz.** Bestehende Konten behalten ihre Rechte, bis der Admin sie zuweist. Die Migration fügt die Rolle hinzu, sie entzieht niemandem etwas |

**Zu Frage 6:** Die Migration ist sauberer, aber sie entzieht Bestandskunden
Rechte, wenn `sachbearbeiter_lohn` heute mehr darf als die neue Rolle. Die
Entscheidung hängt davon ab, was `sachbearbeiter_lohn` in der Praxis tut — das
ist beim Kunden zu erheben, nicht im Code zu entscheiden. **Deshalb die
Bestandsschutz-Klausel:** Die Migration darf keine Rechte entziehen, nur
hinzufügen.

---

## 7. Stage-2-Ergänzung: `betriebsrat_readonly`

> **Stage-2-Nachtrag (2026-12-09):** Diese Rolle fehlte in Stage 1. Sie ist
> kein Komfortwunsch, sondern die Voraussetzung für jeden Kunden mit
> Betriebsrat. Siehe `docs/BLUEPRINT_EGM_VETO.md` §2.3.

**Warum:** Ein Betrieb mit Betriebsrat braucht einen lesenden Zugriff auf
aggregierte Arbeitszeitdaten, **ohne** Einzelleistungsbezug. § 87 Abs. 1
Nr. 6 BetrVG greift bei jeder technischen Einrichtung zur Überwachung von
Verhalten oder Leistung — Stempeluhr, GPS, Auswertungen und der
Offline-Nano-Moderator eingeschlossen.

| Rolle | Typ | Stempelt? | Darf | Darf nicht |
|---|---|---|---|---|
| `betriebsrat_readonly` | Verwaltung | nein | Aggregierte Arbeitszeitdaten je Abteilung und Zeitraum, ArbZG-Verstoßstatistik, Schichtpläne, Saldenverteilung | Einzelleistungsbezug, Notizen, Korrekturgründe, Storno-Gründe, GPS-Daten, Chat-Inhalte, Lohndaten, personenbezogene Stammdaten |

**Regeln:**

1. **Kein Einzelleistungsbezug.** Jede Sicht ist über mindestens 5 Personen
   aggregiert. Wo das nicht möglich ist, wird die Sicht verweigert — nicht
   vergröbert.
2. **Kein Drilldown.** Kein Klick von der Abteilung auf die Person.
3. **Keine Notizen.** Freitextfelder sind Verhaltensdaten.
4. **Protokolliert.** Jeder Zugriff wird im Audit-Log ausgewiesen — der
   Arbeitgeber soll sehen, was der Betriebsrat eingesehen hat.

**Was zusätzlich zu liefern ist:** ein **Zugriffs- und Auswertungsverzeichnis**
je Modul — welche Felder, wer sieht sie, wie lange, zu welchem Zweck — als
maschinenlesbares Artefakt, das eine Betriebsvereinbarung referenzieren kann.
Das ist ein Liefergegenstand, kein Feature.

**Zu `gps_consent`:** Die Einwilligung im Arbeitsverhältnis ist nach § 26 BDSG
regelmäßig nicht freiwillig. Das Modell sollte eine `rechtsgrundlage`-Spalte
führen (`einwilligung` | `betriebsvereinbarung` | `tarifvertrag` | `gesetz`).
