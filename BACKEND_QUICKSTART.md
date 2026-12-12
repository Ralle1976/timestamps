# TimeStamps Backend API - Quick Start

## 🚀 First Steps

### 1. Setup Virtual Environment
```bash
cd ./zeitralle/backend
python -m venv venv
source venv/bin/activate
pip install fastapi uvicorn sqlalchemy pydantic
```

### 2. Core API Endpoints

#### **POST /api/time/start**
Start new time entry
```json
{
  "employee_id": 1,
  "project_id": 5,
  "notes": "Working on feature X"
}
```

#### **POST /api/time/stop**
Stop current time entry
```json
{
  "entry_id": 123
}
```

#### **GET /api/time/entries**
Get all time entries for employee
``json
{
  "employee_id": 1,
  "start_date": "2026-02-01",
  "end_date": "2026-02-28"
}
```

#### **POST /api/time/break**
Start/stop break
```json
{
  "entry_id": 123,
  "break_type": "lunch"  // lunch, short_break, long_break
}
```

### 3. Database Schema (SQLite for MVP)
```sql
CREATE TABLE employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    hourly_rate DECIMAL(10,2),
    is_active BOOLEAN DEFAULT 1
);

CREATE TABLE time_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL,
    project_id INTEGER,
    start_time DATETIME NOT NULL,
    end_time DATETIME,
    break_minutes INTEGER DEFAULT 0,
    notes TEXT,
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

CREATE TABLE projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    client TEXT,
    is_active BOOLEAN DEFAULT 1
);
```

### 4. Simple FastAPI App
```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
import sqlite3

app = FastAPI(title="TimeStamps API")

# Models
class TimeStart(BaseModel):
    employee_id: int
    project_id: Optional[int] = None
    notes: Optional[str] = None

class TimeStop(BaseModel):
    entry_id: int

# Database
def get_db():
    conn = sqlite3.connect('./data/zeiterfassung.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.post("/api/time/start")
async def start_time(data: TimeStart):
    """Start a new time entry"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO time_entries (employee_id, project_id, start_time, notes) VALUES (?, ?, ?, ?)",
        (data.employee_id, data.project_id, datetime.now(), data.notes)
    )
    conn.commit()
    return {"entry_id": cursor.lastrowid, "status": "started"}

@app.post("/api/time/stop")
async def stop_time(data: TimeStop):
    """Stop a time entry"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE time_entries SET end_time = ? WHERE id = ?",
        (datetime.now(), data.entry_id)
    )
    conn.commit()
    return {"status": "stopped", "entry_id": data.entry_id}

@app.get("/api/time/entries/{employee_id}")
async def get_entries(employee_id: int, start_date: Optional[str] = None, end_date: Optional[str] = None):
    """Get time entries for employee"""
    conn = get_db()
    cursor = conn.cursor()
    
    query = "SELECT * FROM time_entries WHERE employee_id = ?"
    params = [employee_id]
    
    if start_date:
        query += " AND date(start_time) >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date(start_time) <= ?"
        params.append(end_date)
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    return {"entries": [dict(row) for row in rows]}

@app.on_event("startup")
async def startup():
    """Initialize database"""
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            hourly_rate DECIMAL(10,2),
            is_active BOOLEAN DEFAULT 1
        );
        
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            client TEXT,
            is_active BOOLEAN DEFAULT 1
        );
        
        CREATE TABLE IF NOT EXISTS time_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            project_id INTEGER,
            start_time DATETIME NOT NULL,
            end_time DATETIME,
            break_minutes INTEGER DEFAULT 0,
            notes TEXT,
            FOREIGN KEY (employee_id) REFERENCES employees(id)
        );
        
        INSERT OR IGNORE INTO employees (id, name, email, hourly_rate) 
        VALUES (1, 'Demo Employee', 'demo@example.com', 25.00);
    """)
    conn.commit()
```

### 5. Run the API
```bash
cd ./zeitralle/backend
uvicorn main:app --reload --port 8000
```

### 6. Test with curl
```bash
# Start time entry
curl -X POST http://localhost:8000/api/time/start \
  -H "Content-Type: application/json" \
  -d '{"employee_id": 1, "notes": "Working on backend"}'

# Stop time entry (replace ENTRY_ID)
curl -X POST http://localhost:8000/api/time/stop \
  -H "Content-Type: application/json" \
  -d '{"entry_id": ENTRY_ID}'

# Get entries
curl http://localhost:8000/api/time/entries/1
```

---

## 📋 Next Steps:
1. [ ] Run this basic API
2. [ ] Add break tracking
3. [ ] Add export functionality (CSV, PDF)
4. [ ] Add admin endpoints
5. [ ] Connect to Supabase later
