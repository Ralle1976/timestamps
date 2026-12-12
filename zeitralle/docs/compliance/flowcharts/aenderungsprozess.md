# FLOWCHART: Änderungsprozess

## Notiz-Bearbeitung & Admin-Korrekturen

```mermaid
flowchart TD
    Start([User wählt Zeiteintrag aus]) --> CheckRole{Rolle?}

    %% MITARBEITER-FLOW
    CheckRole -->|Mitarbeiter| CheckOwnership{Eigener Eintrag?}
    CheckOwnership -->|Nein| Error1[Fehler: Zugriff verweigert]
    CheckOwnership -->|Ja| CalculateAge[Entry-Alter berechnen]

    CalculateAge --> FetchEditWindow[erlaubte_edit_tage aus tenant_settings laden]
    FetchEditWindow --> CheckAge{Alter ≤ erlaubte_edit_tage?}

    CheckAge -->|Nein| Error2[Fehler: Entry zu alt<br/>Nur Admin darf editieren]
    CheckAge -->|Ja| ShowEditForm[Edit-Formular anzeigen:<br/>NOTIZ editierbar]

    ShowEditForm --> UserEditNotiz[User ändert Notiz]
    UserEditNotiz --> ValidateInput[Input validieren:<br/>XSS-Schutz, max 500 Zeichen]
    ValidateInput --> SendUpdate[PATCH /entries/entry_id]

    SendUpdate --> ValidateJWT[JWT validieren]
    ValidateJWT --> FetchEntry[Entry aus DB laden]
    FetchEntry --> DoubleCheckAge{Alter nochmal prüfen}
    DoubleCheckAge -->|Zu alt| Error3[403 Forbidden]
    DoubleCheckAge -->|OK| StoreOldValue[alt_wert = entry.notiz speichern]

    StoreOldValue --> UpdateEntry[UPDATE zeiteintrag SET notiz=..., updated_at=NOW]
    UpdateEntry --> TriggerAudit[Trigger: log_zeiteintrag_change]
    TriggerAudit --> InsertAudit[INSERT audit_log:<br/>aktion=edit_zeiteintrag<br/>alt_wert, neuer_wert]

    InsertAudit --> ResponseSuccess[200 OK: Entry aktualisiert]
    ResponseSuccess --> DisplayConfirm[Bestätigung anzeigen]
    DisplayConfirm --> End1([Änderung erfolgreich])

    Error1 --> End2([Fehler angezeigt])
    Error2 --> End3([Fehler angezeigt])
    Error3 --> End4([Fehler angezeigt])

    %% KOLONNENFÜHRER-FLOW
    CheckRole -->|Kolonnenführer| CheckKolonne{Eigene Kolonne?}
    CheckKolonne -->|Nein| Error4[Fehler: Zugriff verweigert]
    CheckKolonne -->|Ja| CalculateAgeKF[Entry-Alter berechnen]

    CalculateAgeKF --> FetchEditWindowKF[erlaubte_edit_tage laden]
    FetchEditWindowKF --> CheckAgeKF{Alter ≤ Edit-Window?}

    CheckAgeKF -->|Nein| Error5[Fehler: Entry zu alt]
    CheckAgeKF -->|Ja| ShowEditFormKF[Edit-Formular:<br/>NOTIZ + AUFTRAG editierbar]

    ShowEditFormKF --> UserEditKF[Kolonnenführer ändert Daten]
    UserEditKF --> SendUpdateKF[PATCH Request]
    SendUpdateKF --> StoreOldValueKF[alt_wert speichern]
    StoreOldValueKF --> UpdateEntryKF[UPDATE zeiteintrag]
    UpdateEntryKF --> AuditKF[Audit-Log: edit_zeiteintrag]
    AuditKF --> End5([Änderung erfolgreich])

    Error4 --> End6([Fehler angezeigt])
    Error5 --> End7([Fehler angezeigt])

    %% ADMIN-FLOW
    CheckRole -->|Administrator| ShowAdminForm[Admin-Korrektur-Formular:<br/>ALLE Felder editierbar außer timestamp]

    ShowAdminForm --> AdminInput[Admin ändert Daten]
    AdminInput --> RequireReason[Pflichtfeld: GRUND der Korrektur]
    RequireReason --> AdminEnterReason[Admin gibt Grund ein:<br/>z.B. Mitarbeiter hat vergessen zu stempeln]

    AdminEnterReason --> CheckVierAugen{Vier-Augen-Prinzip aktiviert?}
    CheckVierAugen -->|Ja| RequireApproval[Zweiter Admin muss genehmigen]
    CheckVierAugen -->|Nein| SendAdminUpdate[PATCH Request mit Grund]

    RequireApproval --> NotifyAdmin2[Benachrichtigung an Admin 2]
    NotifyAdmin2 --> WaitApproval{Admin 2 genehmigt?}
    WaitApproval -->|Abgelehnt| Error6[Änderung abgelehnt]
    WaitApproval -->|Genehmigt| SendAdminUpdate

    SendAdminUpdate --> ValidateAdmin[Admin-Berechtigung prüfen]
    ValidateAdmin --> StoreOldValueAdmin[alt_wert komplett speichern]
    StoreOldValueAdmin --> UpdateEntryAdmin[UPDATE zeiteintrag<br/>ALLE erlaubten Felder]

    UpdateEntryAdmin --> AuditAdmin[Audit-Log:<br/>aktion=admin_correction<br/>grund=...]
    AuditAdmin --> NotifyUser[Optional: User benachrichtigen]
    NotifyUser --> End8([Admin-Korrektur erfolgreich])

    Error6 --> End9([Änderung abgelehnt])
```

---

## Vier-Augen-Prinzip (Optional)

```mermaid
flowchart TD
    AdminRequest([Admin 1 startet Korrektur]) --> FillForm[Korrektur-Formular ausfüllen]
    FillForm --> EnterReason[Grund eingeben]
    EnterReason --> CheckVierAugen{Vier-Augen-Prinzip?}

    CheckVierAugen -->|Nein| DirectUpdate[Direkt speichern]
    CheckVierAugen -->|Ja| CreateApprovalRequest[Approval-Request erstellen]

    CreateApprovalRequest --> InsertApproval[INSERT in approval_requests:<br/>admin_id, entry_id, grund,<br/>alt_wert, neuer_wert]
    InsertApproval --> NotifyAdmin2[Email/Push an Admin 2]

    NotifyAdmin2 --> Admin2Login([Admin 2 loggt ein])
    Admin2Login --> ViewRequest[Approval-Request anzeigen:<br/>Änderungen Diff-Ansicht]
    ViewRequest --> Admin2Review{Admin 2 Entscheidung}

    Admin2Review -->|Ablehnen| UpdateStatus1[Status = abgelehnt]
    Admin2Review -->|Genehmigen| UpdateStatus2[Status = genehmigt]

    UpdateStatus1 --> NotifyAdmin1_Reject[Admin 1 benachrichtigen: Abgelehnt]
    NotifyAdmin1_Reject --> End1([Änderung abgelehnt])

    UpdateStatus2 --> ApplyChanges[Änderungen auf Entry anwenden]
    ApplyChanges --> AuditFourEyes[Audit-Log:<br/>aktion=admin_correction_approved<br/>approved_by=admin2_id]
    AuditFourEyes --> NotifyAdmin1_Approve[Admin 1 benachrichtigen: Genehmigt]
    NotifyAdmin1_Approve --> End2([Änderung genehmigt & angewendet])

    DirectUpdate --> AuditDirect[Audit-Log: admin_correction]
    AuditDirect --> End3([Änderung gespeichert])
```

---

## Edit-Window-Validierung

```mermaid
flowchart TD
    UpdateRequest([PATCH /entries/entry_id]) --> ExtractEntryID[entry_id aus URL]
    ExtractEntryID --> FetchEntry[Entry aus DB laden]
    FetchEntry --> EntryExists{Entry gefunden?}

    EntryExists -->|Nein| Error404[404 Not Found]
    EntryExists -->|Ja| CheckOwnershipDB{Entry.user_id == current_user.id?}

    CheckOwnershipDB -->|Nein| CheckAdmin{is_admin?}
    CheckAdmin -->|Nein| Error403[403 Forbidden:<br/>Nicht dein Eintrag]
    CheckAdmin -->|Ja| AllowAdmin[Admin darf immer editieren]

    CheckOwnershipDB -->|Ja| CalculateAge[age_days = NOW - entry.timestamp]
    CalculateAge --> FetchSetting[tenant_settings.erlaubte_edit_tage laden]
    FetchSetting --> ComparAge{age_days > erlaubte_edit_tage?}

    ComparAge -->|Ja| Error403Edit[403 Forbidden:<br/>Entry zu alt Entry ist X Tage alt,<br/>nur Y Tage erlaubt]
    ComparAge -->|Nein| AllowEdit[Edit erlaubt]

    AllowEdit --> ValidateChanges[Validiere Änderungen]
    AllowAdmin --> ValidateChanges

    ValidateChanges --> CheckTimestamp{Versucht timestamp zu ändern?}
    CheckTimestamp -->|Ja| Error400[400 Bad Request:<br/>timestamp ist immutable]
    CheckTimestamp -->|Nein| CheckTyp{Versucht typ zu ändern?}

    CheckTyp -->|Ja| Error400Typ[400 Bad Request:<br/>typ ist immutable]
    CheckTyp -->|Nein| CheckUserID{Versucht user_id zu ändern?}

    CheckUserID -->|Ja| Error400User[400 Bad Request:<br/>user_id ist immutable]
    CheckUserID -->|Nein| AllowedFields[Nur erlaubte Felder:<br/>notiz, auftrag_id, kolonne_id]

    AllowedFields --> ApplyUpdate[UPDATE ausführen]
    ApplyUpdate --> Success200[200 OK]

    Error404 --> End1([404])
    Error403 --> End2([403])
    Error403Edit --> End3([403])
    Error400 --> End4([400])
    Error400Typ --> End5([400])
    Error400User --> End6([400])
    Success200 --> End7([Erfolgreich])
```

---

## Audit-Log bei Änderungen

```mermaid
flowchart TD
    Trigger([Trigger: log_zeiteintrag_change]) --> CheckOperation{TG_OP?}

    CheckOperation -->|INSERT| SetAction1[aktion = clockin]
    CheckOperation -->|UPDATE| SetAction2[aktion = edit_zeiteintrag]
    CheckOperation -->|DELETE| SetAction3[aktion = delete_zeiteintrag]

    SetAction1 --> PrepareInsert[alt_wert = NULL<br/>neuer_wert = to_jsonb NEW]
    SetAction2 --> PrepareUpdate[alt_wert = to_jsonb OLD<br/>neuer_wert = to_jsonb NEW]
    SetAction3 --> PrepareDelete[alt_wert = to_jsonb OLD<br/>neuer_wert = NULL]

    PrepareInsert --> ExtractMetadata[user_id, ip_adresse, user_agent extrahieren]
    PrepareUpdate --> ExtractMetadata
    PrepareDelete --> ExtractMetadata

    ExtractMetadata --> InsertAuditLog[INSERT INTO audit_log:<br/>tenant_id, aktion, entitaet_typ,<br/>entitaet_id, user_id,<br/>alt_wert, neuer_wert,<br/>ip_adresse, user_agent,<br/>timestamp=NOW]

    InsertAuditLog --> CheckHashChain{Hash-Chain aktiviert?}
    CheckHashChain -->|Ja| CalculateHash[calculate_audit_hash Trigger]
    CheckHashChain -->|Nein| ReturnCoalesce[RETURN COALESCE NEW, OLD]

    CalculateHash --> GetPreviousHash[Letzten current_hash abrufen]
    GetPreviousHash --> ComputeHash[SHA-256 Hash berechnen:<br/>id + aktion + timestamp + neuer_wert]
    ComputeHash --> StoreHash[current_hash speichern<br/>previous_hash = letzter Hash]
    StoreHash --> ReturnCoalesce

    ReturnCoalesce --> End([Trigger beendet])
```

---

## Was darf NICHT geändert werden?

### Immutable Felder

| **Feld** | **Grund** | **Validierung** |
|----------|-----------|-----------------|
| `timestamp` | Server-kontrolliert (GoBD) | Backend: `400 Bad Request` |
| `timestamp_gerundet` | Server-kontrolliert | Backend: `400 Bad Request` |
| `typ` | Geschäftslogik (kommen/gehen) | Backend: `400 Bad Request` |
| `user_id` | Ownership unveränderlich | Backend: `400 Bad Request` |
| `tenant_id` | Multi-Tenant-Isolation | Backend: `400 Bad Request` |
| `created_at` | Timestamp der Erstellung | Backend: ignoriert |

### Erlaubte Felder

| **Feld** | **Rolle** | **Zeitfenster** |
|----------|-----------|-----------------|
| `notiz` | Mitarbeiter, Kolonnenführer, Admin | erlaubte_edit_tage |
| `auftrag_id` | Kolonnenführer, Admin | erlaubte_edit_tage (KF), unbegrenzt (Admin) |
| `kolonne_id` | Kolonnenführer, Admin | erlaubte_edit_tage (KF), unbegrenzt (Admin) |

---

## Backend-Validierung (Code-Snippet)

```python
# backend/app/routers/zeiterfassung.py

@router.patch("/entries/{entry_id}")
async def update_entry(
    entry_id: uuid.UUID,
    update_data: UpdateEntryRequest,  # Pydantic Schema
    current_user: TokenPayload = Depends(get_current_user),
    tenant_id: uuid.UUID = Depends(get_current_tenant_id),
):
    # 1. Fetch Entry
    entry = await db.get(Zeiteintrag, entry_id)
    if not entry or entry.tenant_id != tenant_id:
        raise HTTPException(404, "Entry not found")

    # 2. Check Ownership (unless admin)
    is_admin = await check_user_role(current_user.user_id, "admin")
    if not is_admin and entry.user_id != current_user.user_id:
        raise HTTPException(403, "Not your entry")

    # 3. Check Edit-Window (unless admin)
    if not is_admin:
        age_days = (datetime.now(timezone.utc) - entry.timestamp).days
        erlaubte_edit_tage = await get_tenant_setting(tenant_id, 'erlaubte_edit_tage')

        if age_days > erlaubte_edit_tage:
            raise HTTPException(
                403,
                f"Entry is {age_days} days old, only {erlaubte_edit_tage} days allowed"
            )

    # 4. Validate Immutable Fields
    if 'timestamp' in update_data.dict(exclude_unset=True):
        raise HTTPException(400, "timestamp is immutable")
    if 'typ' in update_data.dict(exclude_unset=True):
        raise HTTPException(400, "typ is immutable")
    if 'user_id' in update_data.dict(exclude_unset=True):
        raise HTTPException(400, "user_id is immutable")

    # 5. Update (only allowed fields)
    old_value = entry.notiz  # Store for audit
    entry.notiz = update_data.notiz
    entry.updated_at = datetime.now(timezone.utc)

    await db.commit()

    # 6. Audit-Log (via Trigger)
    # Trigger log_zeiteintrag_change wird automatisch ausgeführt

    return entry
```

---

## GoBD-Compliance-Hinweise

### Zeitgerechte Buchung
- **Aktuell**: 7 Tage Edit-Window
- **GoBD-Empfehlung**: 24-48 Stunden
- **Aktion**: `erlaubte_edit_tage` auf 2 reduzieren

```sql
UPDATE tenant_settings
SET erlaubte_edit_tage = 2;
```

### Nachvollziehbarkeit
- ✅ **Audit-Log** dokumentiert jede Änderung
- ✅ **Alt-Wert vs. Neu-Wert** gespeichert
- ✅ **Wer, Wann, Was, Warum** (bei Admin-Korrekturen)

### Unveränderbarkeit
- ✅ **Timestamp immutable** (Server-kontrolliert)
- ✅ **Typ immutable** (Geschäftslogik)
- ⚠️ **Audit-Log** sollte immutable sein (TODO: Hash-Chain)

---

**Ende des Flowcharts: Änderungsprozess**
