#!/usr/bin/env python3
"""
TimeStamps CLI - Command Line Interface
Usage: python3 zeitralle_cli.py [command]
"""

import sqlite3
import os
import sys
import json
from datetime import datetime, timedelta

DB_PATH = os.environ.get("ZEITRALLE_CLI_DB", os.path.join(".", "data", "zeiterfassung.db"))

def init_db():
    """Initialize database"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            hourly_rate REAL DEFAULT 0,
            is_active INTEGER DEFAULT 1
        );
        
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            client TEXT,
            is_active INTEGER DEFAULT 1
        );
        
        CREATE TABLE IF NOT EXISTS time_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            project_id INTEGER,
            start_time TEXT NOT NULL,
            end_time TEXT,
            break_minutes INTEGER DEFAULT 0,
            notes TEXT
        );
        
        CREATE TABLE IF NOT EXISTS antraege (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            typ TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            reason TEXT,
            status TEXT DEFAULT 'offen'
        );
    """)
    
    # Insert demo data if empty
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM employees")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO employees (name, email, hourly_rate) VALUES (?, ?, ?)", 
                  ("Demo Mitarbeiter", "demo@zeitralle.de", 25.0))
        c.execute("INSERT INTO projects (name, client) VALUES (?, ?)", 
                  ("Allgemeine Arbeiten", "Intern"))
        conn.commit()
    
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def cmd_start(employee_id=1, project_id=1):
    """Start time tracking"""
    conn = get_db()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO time_entries (employee_id, project_id, start_time) VALUES (?, ?, ?)",
        (employee_id, project_id, now)
    )
    conn.commit()
    entry_id = cursor.lastrowid
    conn.close()
    print(f"✅ Timer gestartet (Entry ID: {entry_id}) um {now}")

def cmd_stop(entry_id=None):
    """Stop time tracking"""
    conn = get_db()
    cursor = conn.cursor()
    
    if entry_id is None:
        # Find active entry
        cursor.execute(
            "SELECT id FROM time_entries WHERE employee_id = 1 AND end_time IS NULL ORDER BY start_time DESC LIMIT 1"
        )
        row = cursor.fetchone()
        if not row:
            print("❌ Kein aktiver Timer")
            return
        entry_id = row[0]
    
    now = datetime.now().isoformat()
    cursor.execute("UPDATE time_entries SET end_time = ? WHERE id = ?", (now, entry_id))
    conn.commit()
    conn.close()
    print(f"⏹️ Timer gestoppt um {now}")

def cmd_status():
    """Show current status"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Active entries
    cursor.execute("""
        SELECT te.id, te.start_time, p.name as project_name 
        FROM time_entries te 
        LEFT JOIN projects p ON te.project_id = p.id 
        WHERE te.end_time IS NULL 
        ORDER BY te.start_time DESC LIMIT 1
    """)
    active = cursor.fetchone()
    
    if active:
        start = datetime.fromisoformat(active['start_time'])
        duration = datetime.now() - start
        hours = duration.total_seconds() / 3600
        print(f"⏱️ Aktiver Timer: #{active['id']} ({active['project_name']}) - {hours:.2f}h")
    else:
        print("💤 Kein aktiver Timer")
    
    # Today's summary
    today = datetime.now().strftime('%Y-%m-%d')
    cursor.execute("""
        SELECT COUNT(*), SUM(end_time - start_time) 
        FROM time_entries 
        WHERE date(start_time) = ? AND end_time IS NOT NULL
    """, (today,))
    row = cursor.fetchone()
    print(f"📊 Heute: {row[0]} Einträge")
    
    conn.close()

def cmd_entries(employee_id=1, limit=10):
    """List recent entries"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT te.*, p.name as project_name 
        FROM time_entries te 
        LEFT JOIN projects p ON te.project_id = p.id 
        WHERE te.employee_id = ? 
        ORDER BY te.start_time DESC LIMIT ?
    """, (employee_id, limit))
    
    print(f"\n📋 Letzte {limit} Einträge:")
    print("-" * 60)
    for row in cursor.fetchall():
        start = datetime.fromisoformat(row['start_time'])
        if row['end_time']:
            end = datetime.fromisoformat(row['end_time'])
            hours = (end - start).total_seconds() / 3600
            status = "✅"
        else:
            hours = (datetime.now() - start).total_seconds() / 3600
            status = "⏱️"
        print(f"{status} {start.strftime('%Y-%m-%d %H:%M')} - {row['project_name']} ({hours:.2f}h)")
    
    conn.close()

def cmd_projects():
    """List projects"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE is_active = 1")
    
    print("\n📁 Projekte:")
    for row in cursor.fetchall():
        print(f"  [{row['id']}] {row['name']} ({row['client']})")
    
    conn.close()

def cmd_antrag_create(typ, start_date, end_date, reason=""):
    """Create vacation/sick request"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO antraege (employee_id, typ, start_date, end_date, reason) VALUES (?, ?, ?, ?, ?)",
        (1, typ, start_date, end_date, reason)
    )
    conn.commit()
    conn.close()
    print(f"📝 Antrag erstellt: {typ} ({start_date} bis {end_date})")

def cmd_help():
    """Show help"""
    print("""
TimeStamps CLI

Commands:
  start [emp_id] [proj_id]   Start timer
  stop [entry_id]            Stop timer (or current)
  status                     Show status
  entries [limit]            Show recent entries
  projects                   List projects
  antrag <typ> <start> <end> Create vacation/sick request
  help                       Show this help

Examples:
  python3 zeitralle_cli.py start
  python3 zeitralle_cli.py stop
  python3 zeitralle_cli.py status
  python3 zeitralle_cli.py entries 20
  python3 zeitralle_cli.py antrag urlaub 2024-12-24 2024-12-31
    """)

if __name__ == "__main__":
    init_db()
    
    if len(sys.argv) < 2:
        cmd_status()
    else:
        cmd = sys.argv[1].lower()
        
        if cmd == "start":
            emp_id = int(sys.argv[2]) if len(sys.argv) > 2 else 1
            proj_id = int(sys.argv[3]) if len(sys.argv) > 3 else 1
            cmd_start(emp_id, proj_id)
        elif cmd == "stop":
            entry_id = int(sys.argv[2]) if len(sys.argv) > 2 else None
            cmd_stop(entry_id)
        elif cmd == "status":
            cmd_status()
        elif cmd == "entries":
            limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
            cmd_entries(limit=limit)
        elif cmd == "projects":
            cmd_projects()
        elif cmd == "antrag":
            if len(sys.argv) < 5:
                print("Usage: antrag <typ> <start_date> <end_date> [reason]")
            else:
                typ = sys.argv[2]
                start = sys.argv[3]
                end = sys.argv[4]
                reason = sys.argv[5] if len(sys.argv) > 5 else ""
                cmd_antrag_create(typ, start, end, reason)
        else:
            cmd_help()
