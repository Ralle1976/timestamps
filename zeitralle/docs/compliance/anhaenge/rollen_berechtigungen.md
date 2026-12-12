# ANHANG A: Rollen & Berechtigungen

**Teil der Verfahrensdokumentation TimeStamps**

---

## Rollenmodell

### Rollenübersicht

```mermaid
graph TD
    Admin[Administrator] -->|verwaltet| KF[Kolonnenführer]
    Admin -->|verwaltet| MA[Mitarbeiter]
    KF -->|leitet| Team[Kolonne]
    Team -->|enthält| MA
    MA -->|erfasst| Zeit[Zeiteinträge]
```

---

## Rollendefinitionen

### 1. Administrator

**Definition**: Volle System-Verwaltungsrechte für den Tenant

**Anzahl**: 1-5 pro Tenant (empfohlen: mind. 2 für Redundanz)

**Aufgaben**:
- Verwaltung von Mitarbeitern und Kolonnen
- Systemkonfiguration (Rundung, Auto-Ausstempelung)
- Datenpflege und Korrekturen
- DSGVO-Anfragen bearbeiten
- Export für Lohnabrechnung
- Compliance-Reporting
- Incident Response

**Berechtigungen**:

| **Bereich** | **Berechtigung** | **Einschränkung** |
|-------------|------------------|-------------------|
| **Zeiteinträge** | Lesen: Alle | - |
| **Zeiteinträge** | Ändern: Alle | Mit Begründung (Audit-Log) |
| **Zeiteinträge** | Löschen: Alle | Nur <24h alt (oder mit Begründung) |
| **Zeiteinträge** | Erstellen: Alle | Manueller Eintrag (is_manual=true) |
| **Anträge** | Lesen: Alle | - |
| **Anträge** | Genehmigen/Ablehnen: Alle | - |
| **Mitarbeiter** | Erstellen/Ändern/Löschen | - |
| **Kolonnen** | Erstellen/Ändern/Löschen | - |
| **Aufträge** | Erstellen/Ändern/Löschen | - |
| **Tenant-Settings** | Ändern | - |
| **Audit-Log** | Lesen: Alle | Keine Änderung/Löschung |
| **Exports** | DATEV, CSV | - |
| **DSGVO** | Datenexport, Pseudonymisierung | - |

---

### 2. Kolonnenführer

**Definition**: Team-Leiter mit erweiterten Rechten für zugeordnete Kolonne

**Anzahl**: 1 pro Kolonne (optional mehrere Stellvertreter)

**Aufgaben**:
- Leitung und Organisation der Kolonne
- Genehmigung von Anträgen (Urlaub, Krankmeldung)
- Einsicht in Kolonnen-Zeiterfassung
- Zuordnung zu Aufträgen/Baustellen
- Überprüfung von Zeiteinträgen der Kolonne

**Berechtigungen**:

| **Bereich** | **Berechtigung** | **Einschränkung** |
|-------------|------------------|-------------------|
| **Zeiteinträge** | Lesen: Eigene Kolonne | Nur User in eigener Kolonne |
| **Zeiteinträge** | Ändern: Eigene Kolonne | Nur Notiz/Auftrag, Edit-Window 7 Tage |
| **Zeiteinträge** | Löschen: Keine | - |
| **Zeiteinträge** | Erstellen: Eigene | - |
| **Anträge** | Lesen: Eigene Kolonne | - |
| **Anträge** | Genehmigen/Ablehnen: Eigene Kolonne | - |
| **Mitarbeiter** | Lesen: Eigene Kolonne | Keine Änderung |
| **Kolonnen** | Lesen: Eigene | Keine Änderung |
| **Aufträge** | Lesen: Zugeordnete | Zuordnung zu Kolonne |
| **Aufträge** | Zuweisen: Eigene Kolonne | - |
| **Audit-Log** | Lesen: Eigene Kolonne | - |
| **Exports** | CSV: Eigene Kolonne | - |

---

### 3. Mitarbeiter

**Definition**: Standard-Benutzer mit Zeiterfassungs-Rechten

**Anzahl**: Alle Arbeitnehmer des Tenants

**Aufgaben**:
- Zeiterfassung (Clock-In/Out, Pausen)
- Urlaubsanträge stellen
- Krankmeldungen erfassen
- Eigene Zeiteinträge einsehen
- Notizen bearbeiten (Edit-Window)

**Berechtigungen**:

| **Bereich** | **Berechtigung** | **Einschränkung** |
|-------------|------------------|-------------------|
| **Zeiteinträge** | Lesen: Eigene | Nur eigene Einträge |
| **Zeiteinträge** | Ändern: Eigene | Nur Notiz, Edit-Window 7 Tage |
| **Zeiteinträge** | Löschen: Eigene | Nur <24h alt |
| **Zeiteinträge** | Erstellen: Eigene | Clock-In/Out, Pause, Dienstgang |
| **Anträge** | Lesen: Eigene | - |
| **Anträge** | Erstellen: Eigene | Urlaub, Krankmeldung, Gleitzeit |
| **Anträge** | Zurückziehen: Eigene | Nur Status=offen |
| **Mitarbeiter** | Lesen: Eigene Daten | - |
| **Kolonnen** | Lesen: Eigene | - |
| **Aufträge** | Lesen: Zugeordnete | - |
| **Audit-Log** | Lesen: Eigene Aktionen | - |
| **Exports** | CSV: Eigene Zeiten | - |
| **DSGVO** | Datenexport: Eigene Daten | Art. 15 DSGVO |
| **DSGVO** | Löschung: Eigener Account | Art. 17 DSGVO (Pseudonymisierung) |

---

## Berechtigungsmatrix (Detailliert)

### Zeiteinträge

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Clock-In/Out** | ✅ Eigene | ✅ Eigene | ✅ Alle (mit is_manual=true) |
| **Pause Start/Ende** | ✅ Eigene | ✅ Eigene | ✅ Alle |
| **Dienstgang** | ✅ Eigene | ✅ Eigene | ✅ Alle |
| **Notiz bearbeiten** | ✅ Eigene (<7d) | ✅ Kolonne (<7d) | ✅ Alle (unbegrenzt) |
| **Auftrag ändern** | ❌ | ✅ Kolonne (<7d) | ✅ Alle |
| **Kolonne ändern** | ❌ | ✅ Kolonne (<7d) | ✅ Alle |
| **Timestamp ändern** | ❌ | ❌ | ❌ (Server-kontrolliert!) |
| **Typ ändern** | ❌ | ❌ | ❌ (Immutable) |
| **Eintrag löschen** | ✅ Eigene (<24h) | ❌ | ✅ Alle (mit Begründung) |
| **Historie einsehen** | ✅ Eigene | ✅ Kolonne | ✅ Alle |

---

### Anträge (Urlaub, Krankmeldung, Gleitzeit)

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Antrag erstellen** | ✅ Eigene | ✅ Eigene | ✅ Alle |
| **Antrag einsehen** | ✅ Eigene | ✅ Kolonne + Eigene | ✅ Alle |
| **Antrag zurückziehen** | ✅ Eigene (offen) | ✅ Eigene (offen) | ✅ Alle (offen) |
| **Antrag genehmigen** | ❌ | ✅ Kolonne | ✅ Alle |
| **Antrag ablehnen** | ❌ | ✅ Kolonne | ✅ Alle |
| **AU-Bescheinigung hochladen** | ✅ Eigene | ❌ | ✅ Alle |
| **AU-Bescheinigung einsehen** | ✅ Eigene | ✅ Kolonne | ✅ Alle |

---

### Mitarbeiter-Verwaltung

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Mitarbeiter erstellen** | ❌ | ❌ | ✅ |
| **Mitarbeiter bearbeiten** | ✅ Eigene Daten (begrenzt) | ❌ | ✅ Alle |
| **Mitarbeiter löschen** | ❌ | ❌ | ✅ (Pseudonymisierung) |
| **Mitarbeiter deaktivieren** | ❌ | ❌ | ✅ |
| **Mitarbeiter Liste einsehen** | ✅ Kolonne (Namen) | ✅ Kolonne | ✅ Alle |
| **Personaldaten einsehen** | ✅ Eigene | ❌ | ✅ Alle |

---

### Kolonnen-Verwaltung

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Kolonne erstellen** | ❌ | ❌ | ✅ |
| **Kolonne bearbeiten** | ❌ | ❌ (nur einsehen) | ✅ |
| **Kolonne löschen** | ❌ | ❌ | ✅ |
| **Kolonne einsehen** | ✅ Eigene | ✅ Eigene | ✅ Alle |
| **Mitarbeiter zu Kolonne zuweisen** | ❌ | ❌ | ✅ |
| **Kolonnenführer zuweisen** | ❌ | ❌ | ✅ |

---

### Aufträge/Projekte

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Auftrag erstellen** | ❌ | ❌ | ✅ |
| **Auftrag bearbeiten** | ❌ | ❌ | ✅ |
| **Auftrag löschen** | ❌ | ❌ | ✅ |
| **Auftrag einsehen** | ✅ Zugeordnete | ✅ Kolonne | ✅ Alle |
| **Auftrag zuweisen (Clock-In)** | ✅ Aus Liste | ✅ Aus Liste | ✅ Alle |
| **Auftragsstatus ändern** | ❌ | ❌ | ✅ |

---

### Reporting & Exports

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **CSV-Export (eigene Zeiten)** | ✅ | ✅ | ✅ |
| **CSV-Export (Kolonne)** | ❌ | ✅ | ✅ |
| **CSV-Export (Alle)** | ❌ | ❌ | ✅ |
| **DATEV-Export** | ❌ | ❌ | ✅ |
| **Monatlicher Report (eigene)** | ✅ | ✅ | ✅ |
| **Monatlicher Report (Kolonne)** | ❌ | ✅ | ✅ |
| **Monatlicher Report (Tenant)** | ❌ | ❌ | ✅ |
| **Arbeitszeitkonto einsehen** | ✅ Eigenes | ✅ Kolonne | ✅ Alle |

---

### System-Verwaltung

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Tenant-Settings ändern** | ❌ | ❌ | ✅ |
| **Rundungsregel ändern** | ❌ | ❌ | ✅ |
| **Auto-Ausstempelung konfigurieren** | ❌ | ❌ | ✅ |
| **Edit-Window ändern** | ❌ | ❌ | ✅ |
| **Audit-Log einsehen** | ✅ Eigene Aktionen | ✅ Kolonne | ✅ Alle |
| **Audit-Log löschen** | ❌ | ❌ | ❌ (Immutable!) |

---

### DSGVO-Funktionen

| **Aktion** | **Mitarbeiter** | **Kolonnenführer** | **Administrator** |
|------------|-----------------|---------------------|-------------------|
| **Datenexport (Art. 15)** | ✅ Eigene Daten | ✅ Eigene Daten | ✅ Alle (mit Berechtigung) |
| **Account-Löschung (Art. 17)** | ✅ Eigener Account | ✅ Eigener Account | ✅ Alle (Pseudonymisierung) |
| **GPS-Consent erteilen** | ✅ | ✅ | ✅ |
| **GPS-Consent widerrufen** | ✅ | ✅ | ✅ |
| **GPS-Daten einsehen** | ✅ Eigene | ❌ | ✅ Alle |

---

## Technische Umsetzung

### Backend (FastAPI)

#### Dependency: get_current_user
```python
from app.core.auth import get_current_user, TokenPayload

@router.get("/zeiterfassung/history")
async def get_history(
    current_user: TokenPayload = Depends(get_current_user)
):
    # current_user enthält:
    # - user_id
    # - tenant_id
    # - role (mitarbeiter/kolonnenführer/admin)
    ...
```

#### Dependency: require_role
```python
from app.core.auth import require_role

@router.post("/mitarbeiter")
@require_role("admin")
async def create_mitarbeiter(...):
    # Nur Admins können Mitarbeiter erstellen
    ...
```

#### Rollen-Check
```python
async def check_user_role(user_id: uuid.UUID, required_role: str) -> bool:
    user = await db.get(Mitarbeiter, user_id)
    return user.rolle == required_role
```

---

### Database (Row Level Security)

#### RLS Policy: Zeiteinträge
```sql
-- Mitarbeiter: Nur eigene Einträge
CREATE POLICY "mitarbeiter_own_entries"
    ON zeiteintrag FOR SELECT
    USING (
        user_id = auth.user_id()
        AND tenant_id = auth.tenant_id()
    );

-- Kolonnenführer: Eigene + Kolonne
CREATE POLICY "kolonnenführer_kolonne_entries"
    ON zeiteintrag FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND (
            user_id = auth.user_id()
            OR user_id IN (
                SELECT m.id FROM mitarbeiter m
                JOIN kolonnen k ON m.kolonne_id = k.id
                WHERE k.kolonnenführer_id = auth.user_id()
            )
        )
    );

-- Admin: Alle Einträge
CREATE POLICY "admin_all_entries"
    ON zeiteintrag FOR SELECT
    USING (
        tenant_id = auth.tenant_id()
        AND auth.is_admin()
    );
```

#### Helper Functions
```sql
-- Rolle aus JWT extrahieren
CREATE FUNCTION auth.user_role() RETURNS TEXT AS $$
    SELECT COALESCE(
        current_setting('request.jwt.claims', true)::json->>'role',
        'mitarbeiter'
    )::TEXT;
$$ LANGUAGE SQL STABLE;

-- Admin-Check
CREATE FUNCTION auth.is_admin() RETURNS BOOLEAN AS $$
    SELECT auth.user_role() = 'admin';
$$ LANGUAGE SQL STABLE;

-- Kolonnenführer-Check
CREATE FUNCTION auth.is_kolonnenführer() RETURNS BOOLEAN AS $$
    SELECT auth.user_role() IN ('kolonnenführer', 'admin');
$$ LANGUAGE SQL STABLE;
```

---

## Rollenzuweisung & Änderung

### Prozess: Rolle zuweisen

1. **Admin** öffnet Mitarbeiter-Verwaltung
2. **Mitarbeiter auswählen**
3. **Rolle ändern**: Dropdown (mitarbeiter/kolonnenführer/admin)
4. **Speichern**: `UPDATE mitarbeiter SET rolle = 'admin' WHERE id = ...`
5. **Audit-Log**: `aktion = 'change_role'`, `alt_wert`, `neuer_wert`
6. **Token-Refresh**: User muss sich neu einloggen (JWT mit neuer Rolle)

### SQL
```sql
UPDATE mitarbeiter
SET rolle = 'admin',
    updated_at = NOW()
WHERE id = $user_id
  AND tenant_id = $tenant_id;

-- Audit-Log
INSERT INTO audit_log (
    tenant_id, aktion, entitaet_typ, entitaet_id,
    user_id, alt_wert, neuer_wert
) VALUES (
    $tenant_id,
    'change_role',
    'mitarbeiter',
    $user_id,
    $admin_id,
    jsonb_build_object('rolle', 'mitarbeiter'),
    jsonb_build_object('rolle', 'admin')
);
```

---

## Best Practices

### Least Privilege Principle
- **Standard-Rolle**: Mitarbeiter (minimale Rechte)
- **Kolonnenführer**: Nur wenn Team-Leitung erforderlich
- **Admin**: Nur für System-Verwaltung (max. 2-3 Admins pro Tenant)

### Rollentrennung
- ❌ **NICHT**: Alle als Admin anlegen
- ✅ **JA**: Rollentrennung nach Verantwortung

### Vier-Augen-Prinzip (Optional)
- **Admin-Korrekturen**: Optional zweiter Admin muss genehmigen
- **Konfiguration**: `tenant_settings.vier_augen_prinzip = true`

### Audit-Logging
- **Jede Rollen-Änderung** wird geloggt
- **Kritische Aktionen** (z.B. Löschungen) werden extra markiert

---

## Sicherheitshinweise

### Session-Management
- **JWT-Gültigkeit**: 30 Minuten
- **Refresh-Token**: 7 Tage
- **Bei Rollen-Änderung**: Sofortiger Logout + Neu-Login erforderlich

### Passwort-Richtlinien
- **Mindestlänge**: 8 Zeichen
- **Komplexität**: Buchstaben + Zahlen
- **Admin**: Mind. 12 Zeichen empfohlen

### 2FA (Optional, TODO)
- **Admin**: 2FA pflicht
- **Kolonnenführer**: Optional
- **Mitarbeiter**: Optional

---

**Ende Anhang A: Rollen & Berechtigungen**
