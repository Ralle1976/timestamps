# FLOWCHART: Genehmigungsworkflow

## Urlaubsantrag & Krankmeldung

```mermaid
flowchart TD
    Start([Mitarbeiter öffnet Anträge]) --> ChooseType{Antragstyp?}

    %% URLAUBSANTRAG
    ChooseType -->|Urlaub| FormUrlaub[Urlaubsantrag-Formular]
    FormUrlaub --> InputUrlaub[Eingabe:<br/>Von-Datum, Bis-Datum,<br/>Typ urlaub/sonderurlaub,<br/>Optional: Grund/Notiz]

    InputUrlaub --> ValidateDates{Daten valide?}
    ValidateDates -->|Nein| ErrorDates[Fehler: Bis-Datum muss nach Von-Datum]
    ValidateDates -->|Ja| CalculateDuration[Dauer berechnen:<br/>Arbeitstage zählen<br/>Stunden = Tage × 8h]

    CalculateDuration --> CheckKontingent[Verfügbare Urlaubstage prüfen]
    CheckKontingent --> KontingentOK{Genug Urlaub?}
    KontingentOK -->|Nein| WarnKontingent[Warnung: Nicht genug Urlaubstage<br/>Fortfahren?]
    WarnKontingentUser{User bestätigt?}
    WarnKontingent --> WarnKontingentUser
    WarnKontingentUser -->|Nein| CancelUrlaub([Antrag abgebrochen])
    WarnKontingentUser -->|Ja| CheckOverlap
    KontingentOK -->|Ja| CheckOverlap[Überschneidungen prüfen]

    CheckOverlap --> OverlapExists{Bereits Urlaub?}
    OverlapExists -->|Ja| ErrorOverlap[Fehler: Überschneidung mit bestehendem Urlaub]
    OverlapExists -->|Nein| CheckMinVorlauf[Mindestvorlaufzeit prüfen]

    CheckMinVorlauf --> VorlaufOK{Vorlauf ≥ 14 Tage?}
    VorlaufOK -->|Nein| WarnVorlauf[Warnung: Weniger als 14 Tage Vorlauf<br/>Genehmigung unwahrscheinlicher]
    VorlaufOK -->|Ja| SubmitUrlaub[POST /antraege]

    WarnVorlauf --> UserContinue{Trotzdem absenden?}
    UserContinue -->|Nein| CancelUrlaub2([Antrag abgebrochen])
    UserContinue -->|Ja| SubmitUrlaub

    SubmitUrlaub --> ValidateJWT[JWT validieren]
    ValidateJWT --> InsertAntrag[INSERT INTO antrag:<br/>tenant_id, user_id,<br/>typ=urlaub,<br/>von_datum, bis_datum,<br/>dauer_stunden,<br/>grund, status=offen]

    InsertAntrag --> AuditAntrag[Audit-Log: antrag_erstellt]
    AuditAntrag --> GetApprover[Genehmiger ermitteln:<br/>Kolonnenführer oder Admin]

    GetApprover --> NotifyApprover[Benachrichtigung an Genehmiger:<br/>Email/Push:<br/>Neuer Urlaubsantrag von User]
    NotifyApprover --> ResponseAntrag[Response: Antrag erstellt<br/>Status = offen]
    ResponseAntrag --> DisplayConfirmUrlaub[Bestätigung anzeigen:<br/>Ihr Antrag wurde eingereicht]
    DisplayConfirmUrlaub --> WaitApproval[Warten auf Genehmigung...]

    %% GENEHMIGER BEARBEITET
    WaitApproval --> ApproverLogin([Genehmiger loggt ein])
    ApproverLogin --> ViewAntraege[Offene Anträge anzeigen]
    ViewAntraege --> SelectAntrag[Antrag auswählen]
    SelectAntrag --> ViewDetails[Antrags-Details:<br/>User, Zeitraum, Dauer,<br/>Verfügbare Urlaubstage,<br/>Team-Kapazität]

    ViewDetails --> ApproverDecision{Entscheidung?}

    %% GENEHMIGUNG
    ApproverDecision -->|Genehmigen| ConfirmApprove[Genehmigung bestätigen]
    ConfirmApprove --> UpdateStatusApproved[UPDATE antrag SET:<br/>status=genehmigt,<br/>genehmigt_von=approver_id,<br/>genehmigt_am=NOW]

    UpdateStatusApproved --> UpdateKontingent[UPDATE user.urlaub_resttage:<br/>urlaub_resttage -= dauer_tage]
    UpdateKontingent --> CreateKalender[Urlaub in Kalender eintragen:<br/>Zeiten als urlaub markieren]
    CreateKalender --> AuditApprove[Audit-Log:<br/>aktion=approve_antrag]
    AuditApprove --> NotifyUserApprove[User benachrichtigen:<br/>Email/Push:<br/>Ihr Urlaubsantrag wurde genehmigt]
    NotifyUserApprove --> EndApprove([Urlaub genehmigt])

    %% ABLEHNUNG
    ApproverDecision -->|Ablehnen| ShowReasonForm[Ablehnungsgrund-Formular:<br/>Pflichtfeld]
    ShowReasonForm --> ApproverEnterReason[Genehmiger gibt Grund ein:<br/>z.B. Personalbedarf zu hoch]
    ApproverEnterReason --> UpdateStatusRejected[UPDATE antrag SET:<br/>status=abgelehnt,<br/>ablehnungsgrund=...,<br/>genehmigt_von=approver_id,<br/>genehmigt_am=NOW]

    UpdateStatusRejected --> AuditReject[Audit-Log:<br/>aktion=reject_antrag]
    AuditReject --> NotifyUserReject[User benachrichtigen:<br/>Email/Push:<br/>Ihr Urlaubsantrag wurde abgelehnt<br/>Grund: ...]
    NotifyUserReject --> EndReject([Urlaub abgelehnt])

    %% KRANKMELDUNG
    ChooseType -->|Krankheit| FormKrank[Krankmeldung-Formular]
    FormKrank --> InputKrank[Eingabe:<br/>Von-Datum heute,<br/>Bis-Datum optional,<br/>Typ = krank]

    InputKrank --> CheckAU{AU-Bescheinigung erforderlich?}
    CheckAU -->|Ja ab Tag 4| WarnAU[Hinweis: AU-Bescheinigung hochladen bis spätestens Tag 4]
    CheckAU -->|Nein <4 Tage| SubmitKrank[POST /antraege]

    WarnAU --> UploadAU[Optional: AU-Bescheinigung hochladen]
    UploadAU --> SubmitKrank

    SubmitKrank --> ValidateJWTKrank[JWT validieren]
    ValidateJWTKrank --> InsertAntragKrank[INSERT INTO antrag:<br/>typ=krank,<br/>status=offen]

    InsertAntragKrank --> AuditKrank[Audit-Log: krankmeldung_erstellt]
    AuditKrank --> NotifyAdminKrank[Admin/Kolonnenführer benachrichtigen:<br/>Krankmeldung von User]
    NotifyAdminKrank --> AutoApproveKrank[Auto-Status = genehmigt<br/>= Kenntnisnahme]

    AutoApproveKrank --> UpdateArbeitszeitkontoKrank[UPDATE arbeitszeitkonto:<br/>krank_stunden += dauer]
    UpdateArbeitszeitkontoKrank --> EndKrank([Krankmeldung erfasst])

    %% GLEITZEIT-ANTRAG
    ChooseType -->|Gleitzeit| FormGleitzeit[Gleitzeit-Antrag-Formular]
    FormGleitzeit --> InputGleitzeit[Eingabe:<br/>Datum, Stunden,<br/>Grund]
    InputGleitzeit --> CheckGleitzeitKonto{Gleitzeit-Guthaben?}
    CheckGleitzeitKonto -->|Nein| ErrorGleitzeit[Fehler: Kein Gleitzeit-Guthaben]
    CheckGleitzeitKonto -->|Ja| SubmitGleitzeit[POST /antraege]
    SubmitGleitzeit --> InsertGleitzeit[INSERT antrag typ=gleitzeit]
    InsertGleitzeit --> NotifyApproverGZ[Genehmiger benachrichtigen]
    NotifyApproverGZ --> WaitApprovalGZ[Warten auf Genehmigung...]
    WaitApprovalGZ --> EndGleitzeit([Gleitzeit-Antrag eingereicht])

    ErrorDates --> EndError1([Fehler])
    ErrorOverlap --> EndError2([Fehler])
    ErrorGleitzeit --> EndError3([Fehler])
```

---

## Zurückziehen eines Antrags

```mermaid
flowchart TD
    Start([User öffnet Anträge]) --> ViewOwnAntraege[Eigene Anträge anzeigen:<br/>Filter: Status=offen]
    ViewOwnAntraege --> SelectAntrag[Antrag auswählen]
    SelectAntrag --> ShowActions{Aktionen}

    ShowActions --> ClickZurueckziehen[Button: Zurückziehen klicken]
    ClickZurueckziehen --> ConfirmZurueck{Wirklich zurückziehen?}
    ConfirmZurueck -->|Nein| Cancel([Abgebrochen])
    ConfirmZurueck -->|Ja| UpdateStatus[UPDATE antrag SET:<br/>status=zurückgezogen]

    UpdateStatus --> AuditZurueck[Audit-Log:<br/>aktion=antrag_zurueckgezogen]
    AuditZurueck --> NotifyApprover[Genehmiger benachrichtigen:<br/>Antrag wurde zurückgezogen]
    NotifyApprover --> End([Antrag zurückgezogen])
```

---

## AU-Bescheinigung Upload (Krankmeldung)

```mermaid
flowchart TD
    KrankTag3([Tag 3 der Krankmeldung]) --> CheckAU{AU-Bescheinigung hochgeladen?}
    CheckAU -->|Ja| EndOK([OK])
    CheckAU -->|Nein| SendReminder[Erinnerung an User senden:<br/>Email/Push:<br/>Bitte AU-Bescheinigung hochladen]

    SendReminder --> UserOpensApp([User öffnet App])
    UserOpensApp --> ViewKrankmeldung[Krankmeldung öffnen]
    ViewKrankmeldung --> ShowUploadButton[Button: AU-Bescheinigung hochladen]
    ShowUploadButton --> UserSelectFile[User wählt Datei:<br/>PDF/JPG max 5MB]

    UserSelectFile --> ValidateFile{Datei valide?}
    ValidateFile -->|Nein| ErrorFile[Fehler: Ungültiges Format oder zu groß]
    ValidateFile -->|Ja| UploadFile[Upload zu Storage Supabase Storage]

    UploadFile --> UploadSuccess{Upload erfolgreich?}
    UploadSuccess -->|Nein| ErrorUpload[Fehler: Upload fehlgeschlagen]
    UploadSuccess -->|Ja| UpdateAntrag[UPDATE antrag SET:<br/>au_bescheinigung_url=...,<br/>au_hochgeladen_am=NOW]

    UpdateAntrag --> AuditAU[Audit-Log:<br/>aktion=au_bescheinigung_hochgeladen]
    AuditAU --> NotifyAdmin[Admin benachrichtigen:<br/>AU-Bescheinigung eingegangen]
    NotifyAdmin --> EndUpload([AU-Bescheinigung gespeichert])

    ErrorFile --> EndError1([Fehler])
    ErrorUpload --> EndError2([Fehler])
```

---

## Business Rules

### Urlaubsantrag

| **Regel** | **Wert** | **Konfigurierbar?** |
|-----------|----------|---------------------|
| **Mindestvorlaufzeit** | 14 Tage | Ja (tenant_settings) |
| **Maximale Dauer** | 30 Tage | Ja |
| **Überschneidungen** | Nicht erlaubt | Nein |
| **Resturlaub-Prüfung** | Warnung, nicht blockierend | Ja |

### Krankmeldung

| **Regel** | **Wert** | **Konfigurierbar?** |
|-----------|----------|---------------------|
| **AU-Bescheinigung** | Ab Tag 4 Pflicht | Ja (tenant_settings) |
| **Rückwirkend** | Bis zu 3 Tage | Ja |
| **Auto-Genehmigung** | Ja (= Kenntnisnahme) | Nein |

### Gleitzeit-Antrag

| **Regel** | **Wert** | **Konfigurierbar?** |
|-----------|----------|---------------------|
| **Guthaben-Prüfung** | Erforderlich | Nein |
| **Maximale Entnahme** | 8 Stunden/Tag | Ja |
| **Genehmigung** | Erforderlich | Ja |

---

## Genehmiger-Ermittlung

### Logik

```mermaid
flowchart TD
    AntragErstellt([Antrag erstellt]) --> CheckKolonne{User hat Kolonne?}
    CheckKolonne -->|Nein| FindAdmin[Ermittle Admin des Tenants]
    CheckKolonne -->|Ja| FindKolonnenfuehrer[Ermittle Kolonnenführer der Kolonne]

    FindKolonnenfuehrer --> KFExists{Kolonnenführer vorhanden?}
    KFExists -->|Nein| FindAdmin
    KFExists -->|Ja| SetApprover1[Genehmiger = Kolonnenführer]

    FindAdmin --> AdminExists{Admin vorhanden?}
    AdminExists -->|Nein| ErrorNoApprover[Fehler: Kein Genehmiger gefunden]
    AdminExists -->|Ja| SetApprover2[Genehmiger = Admin]

    SetApprover1 --> NotifyApprover[Benachrichtigung senden]
    SetApprover2 --> NotifyApprover

    NotifyApprover --> End([Genehmiger benachrichtigt])
    ErrorNoApprover --> EndError([Fehler])
```

### SQL-Query
```sql
-- Genehmiger ermitteln
SELECT COALESCE(
    -- 1. Kolonnenführer (falls User in Kolonne)
    (SELECT kolonnenführer_id
     FROM kolonnen k
     JOIN mitarbeiter m ON m.kolonne_id = k.id
     WHERE m.id = $user_id),

    -- 2. Erster Admin des Tenants (Fallback)
    (SELECT id
     FROM mitarbeiter
     WHERE tenant_id = $tenant_id
       AND rolle = 'admin'
     ORDER BY created_at
     LIMIT 1)
) AS approver_id;
```

---

## Benachrichtigungen

### Email-Template: Urlaubsantrag

**Betreff**: Neuer Urlaubsantrag von [User-Name]

**Body**:
```
Hallo [Genehmiger-Name],

[User-Name] hat einen Urlaubsantrag eingereicht:

Zeitraum: [Von-Datum] bis [Bis-Datum] ([Anzahl] Arbeitstage)
Grund: [Optional: Grund]

Verfügbare Urlaubstage: [Resturlaub] Tage

Bitte prüfen und genehmigen/ablehnen:
[Link zum Antrag]

---
TimeStamps Zeiterfassungssystem
```

### Push-Notification
```json
{
  "title": "Neuer Urlaubsantrag",
  "body": "[User-Name]: [Von-Datum] - [Bis-Datum]",
  "data": {
    "type": "antrag",
    "antrag_id": "uuid",
    "action": "view"
  }
}
```

---

## Reporting für Genehmiger

### Offene Anträge Dashboard

```mermaid
flowchart LR
    Dashboard([Genehmiger-Dashboard]) --> Tab1[Offene Anträge]
    Dashboard --> Tab2[Genehmigte Anträge]
    Dashboard --> Tab3[Abgelehnte Anträge]
    Dashboard --> Tab4[Statistiken]

    Tab1 --> FilterTyp[Filter: Typ urlaub/krank/gleitzeit]
    Tab1 --> FilterUser[Filter: User]
    Tab1 --> SortDatum[Sort: Eingangsdatum]

    Tab1 --> ListeOffen[Liste mit:<br/>User, Typ, Zeitraum, Dauer,<br/>Eingereicht am,<br/>Aktionen Genehmigen/Ablehnen]

    Tab4 --> StatMonat[Urlaub pro Monat]
    Tab4 --> StatUser[Top-User nach Urlaubstagen]
    Tab4 --> StatKrank[Krankheitstage Trend]
```

---

## Audit-Log Beispiele

### Urlaubsantrag genehmigt
```json
{
  "aktion": "approve_antrag",
  "entitaet_typ": "antrag",
  "entitaet_id": "antrag-uuid",
  "user_id": "approver-uuid",
  "alt_wert": {
    "status": "offen"
  },
  "neuer_wert": {
    "status": "genehmigt",
    "genehmigt_von": "approver-uuid",
    "genehmigt_am": "2025-11-19T10:30:00Z"
  },
  "ip_adresse": "192.0.2.100",
  "timestamp": "2025-11-19T10:30:00Z"
}
```

### Urlaubsantrag abgelehnt
```json
{
  "aktion": "reject_antrag",
  "entitaet_typ": "antrag",
  "entitaet_id": "antrag-uuid",
  "user_id": "approver-uuid",
  "alt_wert": {
    "status": "offen"
  },
  "neuer_wert": {
    "status": "abgelehnt",
    "ablehnungsgrund": "Personalbedarf zu hoch in diesem Zeitraum",
    "genehmigt_von": "approver-uuid",
    "genehmigt_am": "2025-11-19T10:35:00Z"
  },
  "ip_adresse": "192.0.2.100",
  "timestamp": "2025-11-19T10:35:00Z"
}
```

---

## Integration mit Arbeitszeitkonto

### Urlaubstage verbuchen
```sql
-- Bei Genehmigung: Urlaub vom Kontingent abziehen
UPDATE mitarbeiter
SET urlaub_resttage = urlaub_resttage - $dauer_tage
WHERE id = $user_id;

-- In Arbeitszeitkonto eintragen
UPDATE arbeitszeitkonto
SET urlaub_stunden = urlaub_stunden + $dauer_stunden
WHERE user_id = $user_id
  AND monat = DATE_TRUNC('month', $von_datum);
```

### Kranktage verbuchen
```sql
-- In Arbeitszeitkonto eintragen
UPDATE arbeitszeitkonto
SET krank_stunden = krank_stunden + $dauer_stunden
WHERE user_id = $user_id
  AND monat = DATE_TRUNC('month', $von_datum);
```

---

## Compliance-Hinweise

### DSGVO
- ✅ **Datenminimierung**: Nur notwendige Daten (Von/Bis, Typ)
- ✅ **Rechtsgrundlage**: Art. 6 Abs. 1 lit. b (Vertrag)
- ✅ **Betroffenenrechte**: Export/Löschung inkl. Anträge

### GoBD
- ✅ **Nachvollziehbarkeit**: Audit-Log bei Genehmigung/Ablehnung
- ✅ **Unveränderbarkeit**: Genehmigte Anträge nicht editierbar
- ✅ **Aufbewahrung**: 10 Jahre (mit Zeiteinträgen)

---

**Ende des Flowcharts: Genehmigungsworkflow**
