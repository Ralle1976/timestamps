# Data Integrity & Versioning — Phase 1.5 (CRITICAL!)

## PROBLEM-ANALYSE

### Aktuelle Lücken (basierend auf User-Feedback)

1. **Historie fehlt teilweise**
   - Nicht alle Datenänderungen sind nachvollziehbar
   - Manche Aktionen sind "final" ohne Undo-Möglichkeit

2. **Kein Rollback-System**
   - Aktionen können nicht zurückgenommen werden
   - Fehlende Korrekturen sind kritisch (Arbeitszeit, Lohn)

3. **Große Auswirkungen**
   - Eine Änderung kann Hunderte von Zeit-Entitäten beeinflussen
   - Batch-Aufträge (z.B. Monatseinstellungen) sind nicht reversibel

4. **Visuelle Nachvollziehbarkeit fehlt**
   - Admin sieht nicht "was wann geändert wurde"
   - Kein "Zurück"-Button im UI

---

## ZIELE

### Phase 1.5: Data Integrity & Versioning (2-3 Wochen)

**Ziel:**
- Jede Änderung ist nachvollziehbar
- Jede Aktion kann rückgängig gemacht werden
- Visuelle Historie für alle wichtigen Daten

---

## TECHNOLOGIE-ANALYSE

### Option 1: Conventional DB Approach (Temporal Tables)

**Vorteile:**
- ✅ Simpel zu implementieren
- ✅ SQL-basiert (PostgreSQL hat System-Versioning)
- ✅ Schnell (kein zusätzlicher Overhead)
- ✅ Bekannte Technologie

**Nachteile:**
- ❌ Begrenzte Historie (manuell bereinigen)
- ❌ Keine Kryptografische Sicherheit
- ❌ Man kann historische Daten theoretisch manipulieren

**Implementierung:**
```sql
-- Temporal Table Beispiel
CREATE TABLE zeiteintrag_versioning (
    id UUID DEFAULT uuid_generate_v4(),
    zeiteintrag_id UUID NOT NULL,
    version INTEGER NOT NULL,
    action TEXT NOT NULL,  -- INSERT, UPDATE, DELETE
    old_data JSONB,
    new_data JSONB,
    changed_by UUID REFERENCES mitarbeiter(id),
    changed_at TIMESTAMP DEFAULT NOW(),
    reason TEXT
);

-- Trigger für automatische Versionierung
CREATE TRIGGER zeiteintrag_versioning_trigger
AFTER INSERT OR UPDATE OR DELETE ON zeiteintrag
FOR EACH ROW EXECUTE FUNCTION zeiteintrag_versioning_func();
```

**Undo-System:**
```python
def undo_action(action_id: UUID):
    """Rückgängig machen einer Aktion"""
    version = get_versioning_record(action_id)

    if version.action == "UPDATE":
        # Restore old data
        zeiteintrag.update(**version.old_data)
    elif version.action == "INSERT":
        # Delete the inserted record
        zeiteintrag.delete()
    elif version.action == "DELETE":
        # Restore deleted record
        zeiteintrag.create(**version.old_data)
```

---

### Option 2: Event Sourcing + Snapshotting

**Vorteile:**
- ✅ Perfekte Historie (Events sind immutable)
- ✅ Time Travel (jeder Standpunkt wiederherstellbar)
- ✅ Skalierbar für große Systeme
- ✅ Event-Driven Architecture

**Nachteile:**
- ❌ Komplex zu implementieren
- ❌ Benötigt Event Store (zusätzliche Infrastruktur)
- ❌ Steile Lernkurve

**Implementierung:**
```python
# Event Store
class Event(Base):
    aggregate_id: UUID  # z.B. zeiteintrag_id
    event_type: str  # ZeitEingetragen, ZeitGeändert, ZeitGelöscht
    event_data: JSONB
    occurred_at: datetime
    version: int  # Sequenznummer

# Aggregate Root
class ZeiteintragAggregate:
    def apply_event(self, event: Event):
        """Event auf den aktuellen Zustand anwenden"""
        if event.event_type == "ZeitEingetragen":
            self.id = event.event_data["id"]
            self.timestamp = event.event_data["timestamp"]
            # ...
        elif event.event_type == "ZeitGeändert":
            self.timestamp = event.event_data["new_timestamp"]
            # ...

# Undo = Revert to Snapshot
def undo_to_version(aggregate_id: UUID, version: int):
    """Aggregat zu einem bestimmten Stand wiederherstellen"""
    snapshot = get_snapshot(aggregate_id, version)
    aggregate = ZeiteintragAggregate.from_snapshot(snapshot)
    aggregate.save()
```

---

### Option 3: Blockchain/Immutable Ledger

**Vorteile:**
- ✅ Kryptografische Sicherheit (nicht manipulierbar)
- ✅ Perfekte Audit Trails
- ✅ Dezentralisierte Speicherung (optional)

**Nachteile:**
- ❌ Sehr komplex
- ❌ Langsam (Block-Validierung)
- ❌ Hohe Infrastruktur-Kosten
- ❌ Overkill für Zeiterfassung?

**Implementierung (Vorschlag: Private Blockchain):**
```python
# IPFS + Ethereum (oder Polygon)
from web3 import Web3
import ipfshttpclient

class BlockchainAuditTrail:
    def __init__(self):
        self.web3 = Web3(Web3.HTTPProvider("https://polygon-rpc.com"))
        self.ipfs = ipfshttpclient.connect("/ip4/127.0.0.1/tcp/5001")

    def log_change(self, action_id: UUID, data: dict):
        """Änderung auf Blockchain loggen"""
        # 1. Hash der Änderung berechnen
        change_hash = hashlib.sha256(json.dumps(data).encode()).hexdigest()

        # 2. Daten auf IPFS speichern (dezentral)
        ipfs_cid = self.ipfs.add_json(data)

        # 3. Hash auf Blockchain schreiben (immutable)
        tx_hash = self.web3.eth.sendTransaction({
            "to": "AUDIT_CONTRACT_ADDRESS",
            "data": change_hash + ipfs_cid
        })

        return {
            "blockchain_tx": tx_hash,
            "ipfs_cid": ipfs_cid,
            "hash": change_hash
        }
```

---

## EMPFEHLUNG: HYBRID-ANSATZ (Pragmatisch!)

### Phase 1.5a: Immediate Undo System (1 Woche)
- **Technik:** Temporal Tables (Conventional DB)
- **Ziel:** Jede Aktion kann rückgängig gemacht werden
- **Implementierung:**
  - `*_versioning` Tables für alle wichtigen Entities
  - Triggers für automatische Versionierung
  - `POST /api/v1/undo/{action_id}` Endpoint
  - UI: "Zurück"-Button in History View

### Phase 1.5b: Enhanced Audit Trail (1 Woche)
- **Technik:** Erweitertes Audit Logging
- **Ziel:** Perfekte Nachvollziehbarkeit
- **Implementierung:**
  - Erweiterung `audit_log` Tabelle
  - Diff-Tracking (old_value vs new_value)
  - Reason/Comment Feld für Änderungen
  - API: `GET /api/v1/audit/zeit/{zeit_id}`

### Phase 1.5c: Visualisierung (1 Woche)
- **Technik:** React Components
- **Ziel:** Admin sieht Historie visuell
- **Implementierung:**
  - `HistoryTimeline.tsx` (Timeline von Änderungen)
  - `DiffViewer.tsx` (old vs new diff highlight)
  - `UndoButton.tsx` (Aktion rückgängig machen)
  - Dashboard Widget: "Letzte Änderungen"

---

## ENTSCHEIDUNG: BLOCKCHAIN?

### Meine Empfehlung: **NEIN (für MVP)**

**Gründe:**
1. Overkill für Zeiterfassung
2. Zu komplex (steile Lernkurve)
3. Langsame Performance (Block-Validierung)
4. Hohe Infrastruktur-Kosten

**Alternative:** **Hash Chaining + Digital Signatures**
- Kryptografische Sicherheit ohne Blockchain
- Jede Änderung hat Hash des vorherigen States (Chain)
- Digitale Signatur mit Admin-Key (nicht manipulierbar)

**Implementierung:**
```python
class HashChainedRecord(Base):
    previous_hash: str  # Hash des vorherigen States
    current_hash: str   # Hash(current_data + previous_hash)
    signature: str      # Admin-Signatur (ECDSA)
    data: JSONB
    created_at: datetime

def verify_chain():
    """Verifiziert dass die Kette nicht manipuliert wurde"""
    records = get_records_sorted()
    for i, record in enumerate(records):
        if i > 0:
            prev = records[i-1]
            assert record.previous_hash == prev.current_hash
        # Verify signature
        assert verify_signature(record.signature, record.data)
```

---

## MODELS ZU ERSTELLEN

### 1. Versioning Tables
```python
class ZeiteintragVersioning(Base):
    zeiteintrag_id: UUID
    version: int
    action: str  # INSERT, UPDATE, DELETE
    old_data: JSONB
    new_data: JSONB
    changed_by: UUID
    changed_at: datetime
    reason: str

class AntragVersioning(Base):
    antrag_id: UUID
    version: int
    action: str
    old_data: JSONB
    new_data: JSONB
    changed_by: UUID
    changed_at: datetime
    reason: str

# ... für alle wichtigen Entities
```

### 2. Undo-Action Model
```python
class UndoAction(Base):
    id: UUID
    user_id: UUID  # Wer hat Undo ausgeführt?
    original_action_id: UUID  # Welche Aktion rückgängig machen?
    executed_at: datetime
    reason: str
    status: str  # PENDING, COMPLETED, FAILED
```

---

## API ENDPOINTS ZU BAUEN

### Undo & History
```python
# Undo System
POST /api/v1/undo/{versioning_id}
GET /api/v1/undo/actions/{user_id}  # History of Undo-Actions

# History
GET /api/v1/history/zeiteintrag/{zeit_id}
GET /api/v1/history/antrag/{antrag_id}
GET /api/v1/history/mitarbeiter/{mitarbeiter_id}
GET /api/v1/history/tenant/{tenant_id}

# Diff
GET /api/v1/diff/{versioning_id}  # old vs new
```

---

## UI COMPONENTS ZU BAUEN

### Frontend
```typescript
// HistoryTimeline.tsx
- Timeline von Änderungen (vertical)
- Color-coded (INSERT=green, UPDATE=yellow, DELETE=red)
- Tooltip mit Details

// DiffViewer.tsx
- Side-by-side Diff (old vs new)
- Highlight changed fields
- JSON pretty-print

// UndoButton.tsx
- Button "Zurück" in History View
- Confirm Dialog: "Möchtest du diese Aktion wirklich rückgängig machen?"
- Success/Error Toast
```

---

## ERFOLGSKRITERIEN

### Phase 1.5a (Undo System)
- [ ] Alle wichtigen Entities haben Versioning Tables
- [ ] POST /api/v1/undo/{id} funktioniert
- [ ] Undo kann rückgängig gemacht werden (Redo!)
- [ ] Tests für Undo-Logik (20+ Szenarien)

### Phase 1.5b (Enhanced Audit Trail)
- [ ] Audit Log enthält Diff (old_value, new_value)
- [ ] Reason/Comment Feld vorhanden
- [ ] GET /api/v1/history/{entity}/{id} zeigt alle Änderungen

### Phase 1.5c (Visualisierung)
- [ ] HistoryTimeline Component zeigt Änderungen visuell
- [ ] DiffViewer zeigt old vs new mit Highlighting
- [ ] UndoButton funktioniert in UI
- [ ] Dashboard Widget: "Letzte 10 Änderungen"

---

## ROADMAP UPDATE

**Neue Phase 1.5 einfügen:**

| Phase | Dauer | Status |
|-------|-------|--------|
| Phase 1 | 4 Wochen | ✅ DONE |
| **Phase 1.5** | **2-3 Wochen** | ⏳ **NEXT (CRITICAL!)** |
| Phase 2 | 4-6 Wochen | PLANNED |
| Phase 3 | 3-4 Wochen | PLANNED |
| Phase 4 | 4-5 Wochen | PLANNED |
| Phase 5 | 6-8 Wochen | PLANNED |
| Phase 6 | 3-4 Wochen | PLANNED |

**Gesamtdauer Enterprise:** 22-30 Wochen (+2-3 Wochen für Phase 1.5)

---

## NÄCHSTE SCHRITTE

### Woche 1: Phase 1.5a (Undo System)
1. Versioning Tables für alle wichtigen Entities erstellen
2. Triggers für automatische Versionierung implementieren
3. Undo-Service implementieren
4. API Endpoints bauen
5. Tests schreiben

### Woche 2: Phase 1.5b (Enhanced Audit Trail)
1. Audit Log erweitern (Diff, Reason)
2. History API implementieren
3. Hash Chaining implementieren (optionell)

### Woche 3: Phase 1.5c (Visualisierung)
1. HistoryTimeline Component
2. DiffViewer Component
3. UndoButton Component
4. Dashboard Widget

---

**Erstellt von:** WortDrauf AI
**Priorität:** KRITISCH (Datensicherheit!)
**Stand:** 28.02.2026
