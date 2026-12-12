# FLOWCHART: Zeiterfassung-Prozess

## Clock-In/Out Ablauf (Mermaid)

```mermaid
flowchart TD
    Start([Mitarbeiter öffnet PWA]) --> Auth{Authentifiziert?}
    Auth -->|Nein| Login[Login via JWT]
    Auth -->|Ja| Dashboard[Dashboard anzeigen]
    Login --> Dashboard

    Dashboard --> CheckStatus{Aktueller Status?}

    CheckStatus -->|Nicht eingestempelt| ShowClockIn[Button: KOMMEN anzeigen]
    CheckStatus -->|Eingestempelt| ShowClockOut[Button: GEHEN anzeigen]
    CheckStatus -->|Auf Pause| ShowPauseEnd[Button: PAUSE ENDE anzeigen]

    ShowClockIn --> ClickClockIn[User klickt KOMMEN]
    ClickClockIn --> OptionalInput1{Optionale Eingaben?}
    OptionalInput1 -->|Ja| InputForm1[Auftrag, Kolonne, Notiz, GPS]
    OptionalInput1 -->|Nein| SendRequest1[Request an Backend]
    InputForm1 --> SendRequest1

    SendRequest1 --> ValidateJWT[JWT validieren]
    ValidateJWT --> ValidateTenant[Tenant-ID prüfen]
    ValidateTenant --> CheckDoubleClockIn{Bereits eingestempelt?}

    CheckDoubleClockIn -->|Ja| Error1[Fehler: Doppel-Clock-In]
    CheckDoubleClockIn -->|Nein| ServerTimestamp[Server-Timestamp NOW]

    ServerTimestamp --> FetchRounding[Rundungsregel laden tenant_settings]
    FetchRounding --> CalculateRounding[Rundung berechnen mathematisch]
    CalculateRounding --> InsertDB1[INSERT in zeiteintrag via Trigger]

    InsertDB1 --> TriggerEnforce[Trigger: enforce_server_timestamp_and_round]
    TriggerEnforce --> OverrideTimestamp[timestamp := NOW überschreiben]
    OverrideTimestamp --> ApplyRounding[timestamp_gerundet berechnen]
    ApplyRounding --> AuditLog1[Audit-Log: clockin]

    AuditLog1 --> TriggerAudit[Trigger: log_zeiteintrag_change]
    TriggerAudit --> InsertAudit1[INSERT in audit_log aktion=clockin]
    InsertAudit1 --> Response1[Response: tatsächliche + gerundete Zeit]
    Response1 --> DisplayConfirm1[Bestätigung anzeigen]

    DisplayConfirm1 --> End1([Clock-In erfolgreich])
    Error1 --> End2([Fehler angezeigt])

    %% Clock-Out Flow
    ShowClockOut --> ClickClockOut[User klickt GEHEN]
    ClickClockOut --> OptionalInput2{Optionale Eingaben?}
    OptionalInput2 -->|Ja| InputForm2[Notiz hinzufügen]
    OptionalInput2 -->|Nein| SendRequest2[Request an Backend]
    InputForm2 --> SendRequest2

    SendRequest2 --> ValidateJWT2[JWT validieren]
    ValidateJWT2 --> CheckLastEntry{Letzter Eintrag = kommen?}

    CheckLastEntry -->|Nein| Error2[Fehler: Kein Clock-In vorhanden]
    CheckLastEntry -->|Ja| ServerTimestamp2[Server-Timestamp NOW]

    ServerTimestamp2 --> CalculateRounding2[Rundung berechnen]
    CalculateRounding2 --> CalculateDuration[Arbeitsdauer berechnen]
    CalculateDuration --> InsertDB2[INSERT in zeiteintrag typ=gehen]

    InsertDB2 --> TriggerEnforce2[Trigger: enforce_server_timestamp_and_round]
    TriggerEnforce2 --> AuditLog2[Audit-Log: clockout]
    AuditLog2 --> UpdateArbeitszeitkonto[UPDATE arbeitszeitkonto]
    UpdateArbeitszeitkonto --> Response2[Response: Tageszusammenfassung]

    Response2 --> DisplaySummary[Zusammenfassung anzeigen:<br/>Start, Ende, Pausen, Gesamt]
    DisplaySummary --> End3([Clock-Out erfolgreich])
    Error2 --> End4([Fehler angezeigt])

    %% Pause Flow
    ShowClockIn --> ClickPause[User klickt PAUSE START]
    ClickPause --> SendPauseStart[Request: typ=pause_start]
    SendPauseStart --> InsertPause1[INSERT in zeiteintrag]
    InsertPause1 --> AuditPause1[Audit-Log: pause_start]
    AuditPause1 --> DisplayPauseTimer[Pause-Timer anzeigen]
    DisplayPauseTimer --> WaitPauseEnd{User klickt PAUSE ENDE?}

    WaitPauseEnd -->|Ja| SendPauseEnd[Request: typ=pause_ende]
    SendPauseEnd --> ValidatePauseDuration{Pause ≥ 5 Min?}
    ValidatePauseDuration -->|Nein| ErrorPause[Warnung: Pause zu kurz]
    ValidatePauseDuration -->|Ja| InsertPause2[INSERT in zeiteintrag]
    InsertPause2 --> AuditPause2[Audit-Log: pause_ende]
    AuditPause2 --> End5([Pause beendet])
    ErrorPause --> End6([Warnung angezeigt])

    %% GPS-Tracking
    InputForm1 --> GPSConsent{GPS-Consent vorhanden?}
    GPSConsent -->|Nein| ShowGPSDialog[GPS-Consent-Dialog anzeigen]
    ShowGPSDialog --> UserConsent{User stimmt zu?}
    UserConsent -->|Ja| SaveConsent[gps_consent=true speichern]
    UserConsent -->|Nein| SkipGPS[GPS-Tracking überspringen]
    SaveConsent --> GetLocation[Browser Geolocation API]
    GetLocation --> StoreGPS[gps_lat, gps_lng speichern]
    StoreGPS --> SendRequest1
    SkipGPS --> SendRequest1
    GPSConsent -->|Ja| GetLocation
```

---

## Erklärung der Prozessschritte

### 1. Authentifizierung
- **Eingabe**: User öffnet PWA (https://zeitralle.de)
- **Prüfung**: JWT-Token im LocalStorage vorhanden und gültig?
- **Ja**: Dashboard anzeigen
- **Nein**: Redirect zu Login-Seite

### 2. Status-Prüfung
- **Query**: Letzter Zeiteintrag des Users aus `zeiteintrag` Tabelle
- **Logik**:
  - Letzter Typ = `kommen` → Button "GEHEN" anzeigen
  - Letzter Typ = `gehen` → Button "KOMMEN" anzeigen
  - Letzter Typ = `pause_start` → Button "PAUSE ENDE" anzeigen

### 3. Clock-In Validierung
- **Doppel-Clock-In Prüfung**: Trigger `prevent_double_clockin()`
- **Fehler**: Wenn bereits `kommen` ohne `gehen`
- **Success**: Eintrag erlaubt

### 4. Server-Timestamp-Enforcement
- **KRITISCH**: Client-Zeit wird **ignoriert**
- **Trigger**: `enforce_server_timestamp_and_round()`
  - `NEW.timestamp := NOW()` überschreibt Client-Wert
  - Rundung wird server-seitig berechnet

### 5. Rundungslogik
- **Rundungsregel**: Aus `tenant_settings.rundung` geladen
- **Berechnung**: `calculate_rounded_timestamp(timestamp, tenant_id)`
- **Beispiel**:
  - Tatsächlich: 07:02:30
  - Gerundet (5 Min): 07:00:00
  - Differenz: -2,5 Min

### 6. Audit-Logging
- **Trigger**: `log_zeiteintrag_change()`
- **Aktion**: `clockin`
- **Daten**:
  - `alt_wert`: NULL (neuer Eintrag)
  - `neuer_wert`: {typ, timestamp, timestamp_gerundet, ...}
  - `ip_adresse`, `user_agent`

### 7. Bestätigung
- **Response**:
  ```json
  {
    "id": "uuid",
    "typ": "kommen",
    "timestamp": "2025-11-19T07:02:30Z",
    "timestamp_gerundet": "2025-11-19T07:00:00Z",
    "differenz_sekunden": -150
  }
  ```

---

## Automatische Ausstempelung (Optional)

```mermaid
flowchart TD
    Cronjob([Cronjob: 23:59 Uhr täglich]) --> CheckSetting{auto_ausstempelung = true?}
    CheckSetting -->|Nein| EndCron1([Cronjob beendet])
    CheckSetting -->|Ja| FindUsers[Finde User mit Clock-In ohne Clock-Out]

    FindUsers --> LoopUsers{Für jeden User}
    LoopUsers --> GetAutoTime[auto_ausstempelung_zeit laden z.B. 18:00]
    GetAutoTime --> InsertAutoClockOut[INSERT zeiteintrag:<br/>typ=gehen<br/>timestamp=18:00<br/>is_manual=true]

    InsertAutoClockOut --> AuditAuto[Audit-Log:<br/>aktion=auto_clockout]
    AuditAuto --> NextUser{Weitere User?}
    NextUser -->|Ja| LoopUsers
    NextUser -->|Nein| EndCron2([Cronjob beendet])
```

---

## GPS-Tracking Consent Flow

```mermaid
flowchart TD
    ClockIn([User klickt KOMMEN]) --> CheckGPSSetting{GPS-Feature aktiviert?}
    CheckGPSSetting -->|Nein| SkipGPS1([GPS-Tracking überspringen])
    CheckGPSSetting -->|Ja| CheckConsent{gps_consent in DB?}

    CheckConsent -->|Nein| ShowDialog[GPS-Consent-Dialog anzeigen]
    ShowDialog --> DialogContent[Dialog-Inhalt:<br/>- Zweck erklären<br/>- Freiwillig<br/>- Widerrufbar<br/>- Link Datenschutz]

    DialogContent --> UserDecision{User Entscheidung}
    UserDecision -->|Ablehnen| UpdateDB1[gps_consent=false speichern]
    UserDecision -->|Zustimmen| ShowZweckInput[Zweck-Eingabefeld anzeigen]

    ShowZweckInput --> UserEnterZweck[User gibt Zweck ein:<br/>z.B. Standort-Nachweis für Baustellen]
    UserEnterZweck --> UpdateDB2[gps_consent=true<br/>gps_zweck=... speichern]
    UpdateDB2 --> AuditConsent[Audit-Log:<br/>gps_consent_given]

    AuditConsent --> RequestLocation[Browser Geolocation API aufrufen]
    RequestLocation --> BrowserPrompt{Browser-Berechtigung?}
    BrowserPrompt -->|Verweigert| ErrorGPS[Fehler: GPS-Zugriff verweigert]
    BrowserPrompt -->|Erlaubt| GetCoords[GPS-Koordinaten abrufen]

    GetCoords --> StoreCoords[gps_lat, gps_lng in zeiteintrag speichern]
    StoreCoords --> ValidateConstraint{Constraint gps_requires_consent}
    ValidateConstraint -->|FAIL| ErrorConstraint[Fehler: GPS ohne Consent]
    ValidateConstraint -->|OK| SuccessGPS([GPS-Daten gespeichert])

    UpdateDB1 --> SkipGPS2([GPS-Tracking überspringen])
    ErrorGPS --> SkipGPS3([GPS-Tracking überspringen])
    ErrorConstraint --> SkipGPS4([Fehler angezeigt])

    CheckConsent -->|Ja, consent=true| RequestLocation
```

---

## Fehlerbehandlung

### Mögliche Fehler

| **Fehlercode** | **Beschreibung** | **Aktion** |
|----------------|------------------|------------|
| **401 Unauthorized** | JWT ungültig oder abgelaufen | Redirect zu Login |
| **403 Forbidden** | Doppel-Clock-In erkannt | Fehler anzeigen: "Bereits eingestempelt" |
| **429 Too Many Requests** | Rate Limit überschritten | Warnung: "Zu viele Anfragen, bitte warten" |
| **500 Internal Server Error** | Database-Fehler | Fehler anzeigen + Support kontaktieren |

---

## Performance-Optimierung

### Caching
- **Rundungsregel**: Cache in Redis (TTL: 1 Stunde)
- **Tenant-Settings**: Cache in Memory

### Indizes
```sql
CREATE INDEX idx_zeiteintrag_user_tenant ON zeiteintrag(user_id, tenant_id);
CREATE INDEX idx_zeiteintrag_timestamp ON zeiteintrag(timestamp DESC);
```

---

**Ende des Flowcharts: Zeiterfassung-Prozess**
