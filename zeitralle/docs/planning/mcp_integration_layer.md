# MCP-Integration-Layer für TimeStamps

## Übersicht

Dieses Dokument definiert **wie Multi-Provider-CLI-Chat-Plugins in den TimeStamps Entwicklungs-Workflow integriert werden**.

**Verfügbare Provider**:
- **Claude (Sonnet 4.5)**: Primär-Entwickler, Orchestrierung
- **Gemini (2.5-pro)**: Algorithmus-Optimierung, Analyse
- **Codex (o3-mini, gpt-4.1)**: Code-Generierung, Tests

---

## Provider-Auswahl-Matrix

| Aufgabentyp | Primär | Fallback | Rationale |
|-------------|--------|----------|-----------|
| **Projekt-Planung** | Claude | - | Beste Kontextualisierung |
| **Architektur-Entscheidungen** | Claude | - | Holistische Sicht |
| **FastAPI Backend-Code** | Codex | Claude | Spezialisierung auf Python-Frameworks |
| **React Frontend-Code** | Claude | Codex | TypeScript + React-Hooks Expertise |
| **Unit-Test-Generierung** | Codex | Claude | Pytest/Vitest Erfahrung |
| **SQL-Query-Optimierung** | Gemini | Claude | Algorithmus-Stärke |
| **Rundungslogik-Algorithmen** | Gemini | Claude | Mathematische Optimierung |
| **Security-Audits** | Claude | - | OWASP-Wissen |
| **DSGVO-Compliance** | Claude | - | Rechtliche Aspekte |
| **Performance-Profiling** | Gemini | - | Komplexitäts-Analyse |
| **Code-Refactoring** | Claude | - | Strukturelles Verständnis |
| **Git-Operationen** | Claude | - | Nativ integriert |

---

## Command-Templates

### Template 1: Gemini für Algorithmus-Optimierung

```bash
/gemini-cli {
  "prompt": "Analysiere diese Rundungslogik und optimiere für <5ms Latenz:\n\n<CODE>\ndef runde_zeitstempel(timestamp: datetime, intervall: str) -> datetime:\n    # ... bestehender Code ...\n</CODE>\n\nOptimierungs-Ziele:\n1. Latenz <5ms bei 1000 concurrent Requests\n2. Memory-Efficient (keine großen Lookup-Tables)\n3. Thread-Safe (async/await kompatibel)\n\nBitte output:\n- Optimierten Code\n- Benchmark-Vergleich (alt vs. neu)\n- Big-O Komplexitäts-Analyse",
  "model": "gemini-2.5-pro"
}
```

**Verwendung**: Meilenstein 2, Agent: performance-engineer

---

### Template 2: Codex für Pydantic Model-Generierung

```bash
/openai-cli {
  "prompt": "Generiere Pydantic Models für diese PostgreSQL 16-Tabelle:\n\n<SQL>\nCREATE TABLE zeiteintrag (\n  id UUID PRIMARY KEY,\n  user_id UUID REFERENCES mitarbeiter(id),\n  typ TEXT NOT NULL,\n  timestamp TIMESTAMPTZ DEFAULT NOW(),\n  gerundet_to TIMESTAMPTZ,\n  tenant_id UUID NOT NULL\n);\n</SQL>\n\nAnforderungen:\n1. Vollständige Request/Response Models\n2. Validators für 'typ' (Enum: komm, pause_start, pause_ende, ende)\n3. Tenant-ID validation (muss UUID sein)\n4. Timestamp-Validation (gerundet_to >= timestamp)\n\nOutput als Python-Code mit Type-Hints.",
  "model": "o3-mini",
  "sandbox": "workspace-write",
  "approval_policy": "on-request"
}
```

**Verwendung**: Meilenstein 2, Agent: api-architect

---

### Template 3: Codex für Unit-Test-Erstellung

```bash
/openai-cli {
  "prompt": "Erstelle vollständige pytest Unit-Tests für dieses Modul:\n\n<CODE>\n# backend/app/utils/time_rounding.py\ndef runde_zeitstempel(...) -> datetime:\n    ...\n</CODE>\n\nTest-Cases:\n1. Normale Rundung (5min, 15min, 30min Intervalle)\n2. Edge Cases:\n   - Midnight-Rollover (23:58 → 00:00)\n   - Leap Seconds (falls relevant)\n   - Daylight Saving Time (DST) Transitions\n3. Performance-Test (10.000 Iterationen in <50ms)\n4. Thread-Safety (100 concurrent Calls)\n\nOutput:\n- pytest-Datei mit allen Tests\n- Fixtures für Test-Daten\n- Parametrized Tests für Intervalle",
  "model": "o3-mini",
  "sandbox": "workspace-write",
  "approval_policy": "on-request"
}
```

**Verwendung**: Meilenstein 2, Agent: performance-engineer (nach Code-Fertigstellung)

---

### Template 4: Gemini für SQL-Query-Analyse

```bash
/gemini-cli {
  "prompt": "Analysiere diese PostgreSQL-Query auf Performance-Probleme:\n\n<SQL>\nSELECT\n  u.name,\n  DATE(z.timestamp) as tag,\n  SUM(EXTRACT(EPOCH FROM (z.gerundet_to - z.timestamp))) as stunden\nFROM zeiteintrag z\nJOIN mitarbeiter u ON z.user_id = u.id\nWHERE z.tenant_id = '...' AND z.timestamp >= NOW() - INTERVAL '30 days'\nGROUP BY u.name, DATE(z.timestamp)\nORDER BY tag DESC;\n</SQL>\n\nKontext:\n- 10.000 zeiteintrag Rows\n- 100 mitarbeiter\n- Abfrage läuft 500ms (Ziel: <100ms)\n\nBitte output:\n1. Index-Empfehlungen\n2. Query-Rewrite (falls nötig)\n3. EXPLAIN ANALYZE Interpretation\n4. Materialized View als Alternative?",
  "model": "gemini-2.5-pro"
}
```

**Verwendung**: Meilenstein 4, Agent: performance-engineer

---

### Template 5: Gemini für Big-O Komplexitäts-Analyse

```bash
/gemini-cli {
  "prompt": "Bewerte die algorithmische Komplexität dieser Funktion:\n\n<CODE>\ndef berechne_arbeitsstunden(user_id: UUID, monat: int, jahr: int) -> timedelta:\n    eintraege = db.query(ZeitEintrag).filter(\n        ZeitEintrag.user_id == user_id,\n        extract('month', ZeitEintrag.timestamp) == monat,\n        extract('year', ZeitEintrag.timestamp) == jahr\n    ).all()\n\n    gesamt = timedelta()\n    for eintrag in eintraege:\n        if eintrag.typ == 'komm':\n            naechster = db.query(ZeitEintrag).filter(\n                ZeitEintrag.user_id == user_id,\n                ZeitEintrag.timestamp > eintrag.timestamp,\n                ZeitEintrag.typ == 'ende'\n            ).first()\n            if naechster:\n                gesamt += naechster.timestamp - eintrag.timestamp\n    return gesamt\n</CODE>\n\nAnalysiere:\n1. Time Complexity (Big-O)\n2. Space Complexity\n3. Database Query Anzahl (N+1 Problem?)\n4. Optimierungs-Vorschlag",
  "model": "gemini-2.5-pro"
}
```

**Verwendung**: Meilenstein 4, Agent: performance-engineer

---

## Integration in Agent-Workflows

### Workflow 1: Performance-Engineer nutzt Gemini

**Szenario**: Meilenstein 2, Rundungslogik-Optimierung

```mermaid
sequenceDiagram
    participant Claude as Claude (Orchestrator)
    participant PE as Performance-Engineer Agent
    participant Gemini as Gemini 2.5-pro
    participant Code as Codebase

    Claude->>PE: Starte Rundungslogik-Optimierung
    PE->>Code: Lese backend/app/utils/rundung.py
    PE->>Gemini: /gemini-cli { "prompt": "Optimiere...", "model": "gemini-2.5-pro" }
    Gemini-->>PE: Optimierter Code + Benchmark
    PE->>PE: Validiere Output (Syntax, Tests)
    PE->>Code: Schreibe optimierten Code
    PE->>Claude: Task complete (Benchmark: 2.3ms)
    Claude->>Claude: Logge MCP-Call in mcp_call_log.md
```

**Logging** (automatisch):
```markdown
### MCP-Call #001

**Timestamp**: 2025-01-16 15:45
**Agent**: performance-engineer
**Plugin**: Gemini
**Model**: gemini-2.5-pro
**Task**: Rundungslogik-Optimierung

**Prompt**: "Optimiere diese Rundungslogik für <5ms Latenz..."

**Response**:
- Verwendung von `decimal.Decimal` statt `float`
- Lookup-Table für 5min/15min/30min Schritte
- Benchmark: 2.3ms (Vorher: 8.7ms)

**Integration**:
- [x] Code übernommen (mit Anpassungen)
- [x] Unit-Tests erweitert (3 neue Test-Cases)
- [x] Dokumentation aktualisiert
```

---

### Workflow 2: API-Architect nutzt Codex

**Szenario**: Meilenstein 2, Pydantic Models generieren

```mermaid
sequenceDiagram
    participant Claude as Claude (Orchestrator)
    participant API as API-Architect Agent
    participant Codex as Codex (o3-mini)
    participant Code as Codebase

    Claude->>API: Erstelle Pydantic Models für Zeit

erfassung
    API->>Code: Lese backend/migrations/base_sql/*.sql (DB-Schema)
    API->>Codex: /openai-cli { "prompt": "Generiere Pydantic...", "model": "o3-mini" }
    Codex-->>API: Pydantic Models (Request/Response)
    API->>API: Review: Validators, Type-Hints korrekt?
    API->>Code: Schreibe backend/app/models/time_entry.py
    API->>Claude: Task complete (Models ready)
    Claude->>Claude: Logge MCP-Call
```

---

### Workflow 3: Fallback bei MCP-Fehler

**Szenario**: Codex Rate-Limit erreicht → Fallback zu Gemini/Claude

```mermaid
sequenceDiagram
    participant Claude as Claude (Orchestrator)
    participant Agent as Beliebiger Agent
    participant Codex as Codex
    participant Gemini as Gemini
    participant Code as Codebase

    Agent->>Codex: /openai-cli { "prompt": "...", "model": "o3-mini" }
    Codex-->>Agent: ERROR: Rate limit exceeded (retry in 60s)
    Agent->>Agent: Entscheide Fallback-Strategie

    alt Task ist Gemini-kompatibel
        Agent->>Gemini: /gemini-cli { "prompt": "...", "model": "gemini-2.5-pro" }
        Gemini-->>Agent: Success
    else Task ist Claude-only
        Agent->>Claude: Delegiere zurück (manuelle Bearbeitung)
    end

    Agent->>Code: Schreibe Output
    Agent->>Claude: Task complete (via Fallback)
    Claude->>Claude: Logge MCP-Fehler + Fallback in Log
```

**Fehler-Logging**:
```markdown
### MCP-Call #045 (FEHLER + FALLBACK)

**Timestamp**: 2025-01-16 18:20
**Agent**: api-architect
**Plugin**: Codex → **FALLBACK zu Gemini**
**Fehler**: Rate limit exceeded (429)

**Ursprünglicher Call**:
```bash
/openai-cli { "prompt": "Generiere pytest Tests...", "model": "o3-mini" }
```

**Fehler-Details**:
```json
{
  "provider": "codex",
  "error_type": "limit",
  "message": "Rate limit exceeded. Try again in 60 seconds."
}
```

**Fallback-Action**:
```bash
/gemini-cli { "prompt": "Generiere pytest Tests...", "model": "gemini-2.5-pro" }
```

**Ergebnis**: Success via Gemini
**Lesson Learned**: Gemini kann pytest-Tests gleich gut generieren → Primary für Tests wechseln?
```

---

## MCP-Call-Logging-Automation

### Automatisches Logging-Script

**Datei**: `scripts/log_mcp_call.py`

```python
from datetime import datetime
import json

def log_mcp_call(
    agent: str,
    plugin: str,
    model: str,
    task: str,
    prompt: str,
    response: str,
    integration_status: dict
):
    """
    Loggt jeden MCP-Call in docs/planning/mcp_call_log.md
    """
    log_file = "docs/planning/mcp_call_log.md"

    call_id = get_next_call_id()  # Auslesen aus bestehenden Logs
    timestamp = datetime.now().isoformat()

    log_entry = f"""
### MCP-Call #{call_id:03d}

**Timestamp**: {timestamp}
**Agent**: {agent}
**Plugin**: {plugin}
**Model**: {model}
**Task**: {task}

**Prompt**:
```
{prompt[:500]}...  # Erste 500 Zeichen
```

**Response Summary**:
{response[:300]}...

**Integration**:
- {'[x]' if integration_status.get('code_adopted') else '[ ]'} Code übernommen
- {'[x]' if integration_status.get('tests_added') else '[ ]'} Unit-Tests erweitert
- {'[x]' if integration_status.get('docs_updated') else '[ ]'} Dokumentation aktualisiert

---
"""

    with open(log_file, "a") as f:
        f.write(log_entry)

    print(f"✅ MCP-Call #{call_id} logged to {log_file}")
```

**Verwendung** (durch Agents):
```python
# Nach jedem MCP-Call
log_mcp_call(
    agent="performance-engineer",
    plugin="Gemini",
    model="gemini-2.5-pro",
    task="Rundungslogik-Optimierung",
    prompt="Optimiere diese Rundungslogik...",
    response=gemini_response,
    integration_status={
        "code_adopted": True,
        "tests_added": True,
        "docs_updated": False
    }
)
```

---

## Provider-Kosten-Tracking

### Kosten-Kalkulation (Optional)

**Zweck**: Monitoring der MCP-Plugin-Kosten

**Datei**: `docs/planning/mcp_cost_tracking.md`

**Format**:
```markdown
## MCP-Kosten-Tracking

### Monat: Januar 2025

| Provider | Calls | Total Tokens | Kosten (€) |
|----------|-------|--------------|------------|
| Codex (o3-mini) | 45 | 2.3M | 4.60€ |
| Gemini (2.5-pro) | 28 | 1.8M | 3.20€ |
| **TOTAL** | **73** | **4.1M** | **7.80€** |

### Top-3 teuerste Calls

1. **MCP-Call #023** (Codex, 80k Tokens) - Code-Generation für komplettes Backend-Modul
2. **MCP-Call #047** (Gemini, 65k Tokens) - Komplexitäts-Analyse gesamte Codebase
3. **MCP-Call #012** (Codex, 52k Tokens) - Unit-Test-Suite-Generierung
```

**Tracking-Script**:
```python
# scripts/track_mcp_costs.py

PRICING = {
    "codex": {
        "o3-mini": {"input": 0.0001, "output": 0.0002},  # € pro 1k Tokens
        "gpt-4.1": {"input": 0.0003, "output": 0.0006}
    },
    "gemini": {
        "gemini-2.5-pro": {"input": 0.00008, "output": 0.00016}
    }
}

def calculate_cost(provider: str, model: str, tokens: dict):
    """
    Berechnet Kosten eines MCP-Calls

    tokens = {"input": 1500, "output": 800}
    """
    pricing = PRICING[provider][model]
    cost = (
        (tokens["input"] / 1000) * pricing["input"] +
        (tokens["output"] / 1000) * pricing["output"]
    )
    return cost
```

---

## Best Practices

### 1. Provider-Wahl

**Checkliste vor MCP-Call**:
- [ ] Ist Claude (Sonnet 4.5) ausreichend?
- [ ] Benötigt Task wirklich Gemini-Spezialisierung (Algorithmen)?
- [ ] Benötigt Task wirklich Codex-Spezialisierung (Code-Gen)?
- [ ] Ist MCP-Call kosten-effektiv? (vs. manuelle Implementierung)

**Regel**: **Claude First** - nur bei klarem Mehrwert MCP-Plugins

---

### 2. Prompt-Engineering

**Gute Prompts für MCP-Calls**:

✅ **GUT**:
```
"Optimiere diese Python-Funktion für <5ms Latenz:

<CODE>
def runde_zeitstempel(...):
    ...
</CODE>

Kontext:
- 1000 concurrent Requests erwartet
- Memory-Limit 100MB
- Async/await kompatibel erforderlich

Output:
1. Optimierter Code
2. Benchmark (alt vs. neu)
3. Big-O Analyse
"
```

❌ **SCHLECHT**:
```
"Mach das schneller"
```

---

### 3. Output-Validierung

**Checkliste nach MCP-Call**:
- [ ] Syntax-Check (Code läuft ohne Fehler?)
- [ ] Logic-Check (Erfüllt Code die Anforderungen?)
- [ ] Test-Check (Bestehen existierende Unit-Tests?)
- [ ] Security-Check (Keine neuen Vulnerabilities?)
- [ ] Integration-Check (Passt Code in bestehende Architektur?)

**Nie blind MCP-Output übernehmen!**

---

### 4. Sandbox-Policy

**Sicherheits-Stufen**:

| Sandbox | Use Case | Risiko |
|---------|----------|--------|
| `read-only` | Code-Review, Analyse | ❌ Kein |
| `workspace-write` | Code-Generierung, Tests | ⚠️ Mittel |
| `danger-full-access` | **NIEMALS ohne User-Confirm** | 🚨 Hoch |

**Regel**: Immer `read-only` wenn möglich, `workspace-write` nur mit `approval_policy: on-request`

---

## Troubleshooting

### Problem 1: MCP-Plugin nicht gefunden

**Symptom**:
```
Error: Command '/openai-cli' not found
```

**Lösung**:
```bash
# 1. Prüfe Installation
which codex

# 2. Neu installieren (falls nicht gefunden)
npm install -g @openai/codex

# 3. Claude Settings prüfen
cat ~/.claude/settings.json | grep -A 10 "plugins"
```

---

### Problem 2: Authentication-Fehler

**Symptom**:
```json
{
  "provider": "codex",
  "success": false,
  "error_type": "auth",
  "message": "Authentication failed. Please login again."
}
```

**Lösung**:
```bash
# Login erneuern
codex login

# Für Gemini
gemini auth login
```

---

### Problem 3: Rate-Limit erreicht

**Symptom**:
```json
{
  "error_type": "limit",
  "message": "Rate limit exceeded. Try again in 60 seconds."
}
```

**Lösung**:
1. Warte 60 Sekunden
2. **ODER** Fallback zu anderem Provider
3. **ODER** Claude übernimmt manuell

**Präventiv**:
- Rate-Limiting-Statistik führen (`docs/planning/mcp_rate_limits.md`)
- Provider-Rotation nutzen (Codex → Gemini bei Limit)

---

## Zusammenfassung

### MCP-Integration in 3 Schritten

1. **Provider wählen** (Matrix oben)
2. **Template nutzen** (Command-Templates)
3. **Output validieren** (Checkliste)
4. **Logging** (Automatisch via Script)

### Erfolgskriterien

- ✅ MCP-Calls loggen (jeden einzelnen)
- ✅ Kosten tracken (optional, aber empfohlen)
- ✅ Fallback-Strategie definiert
- ✅ Output IMMER validieren (nie blind übernehmen)

---

**Dieses MCP-Integration-Layer ist SOFORT EINSETZBAR** - alle Templates, Workflows und Logging-Mechanismen sind definiert.
