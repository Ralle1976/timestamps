# JArbSchG (Jugendarbeitsschutz) Implementierung

## Übersicht

Diese Implementierung bietet vollständige Unterstützung für das Jugendarbeitsschutzgesetz (JArbSchG) in der Zeiterfassungs-App. Sie umfasst die Altersklassifizierung, Arbeitszeitbeschränkungen, Verbotsregeln und die Dokumentation von Verstößen.

## Models

### 1. JugendschutzProfil
**Zweck**: Speichert altersbezogene Informationen und Schulpflicht-Status

**Wichtige Felder**:
- `geburtsdatum`: Geburtsdatum für Altersberechnung
- `altersgruppe`: Automatisch berechnete Gruppe (KIND/JUGENDLICH/VOLLJAEHRIG)
- `vollzeitschulpflicht`: Vollzeitschulpflicht nach JArbSchG §2
- `berufsschultage`: Anzahl Berufsschultage pro Woche
- `ausbildungsverhaeltnis`: Ob es sich um ein Ausbildungsverhältnis handelt

**Besonderheiten**:
- Automatische Altersgruppen-Berechnung via Datenbank-Trigger
- Eindeutige Zuordnung pro Mitarbeiter (1:1 Beziehung)

### 2. JugendschutzRestriktion
**Zweck**: Definiert arbeitsrechtliche Beschränkungen basierend auf Alter

**Standardwerte für Jugendliche**:
- `max_tagesarbeitszeit`: 8 Stunden (JArbSchG §8)
- `max_wochenarbeitszeit`: 40 Stunden (JArbSchG §8)
- `arbeitszeitfenster`: 06:00 - 20:00 Uhr (JArbSchG §14)
- `nachtarbeitsverbot`: true (20:00-06:00 Uhr)
- `sonntagsarbeitsverbot`: true (JArbSchG §17)
- `feiertagsarbeitsverbot`: true (JArbSchG §18)

**Konfigurierbare Ausnahmen**:
- `ausnahme_genehmigt`: Für behördlich genehmigte Ausnahmen
- `ausnahme_gueltig_bis`: Gültigkeitsdatum der Ausnahme

### 3. JugendschutzVerstoss
**Zweck**: Dokumentation aller JArbSchG-Verstöße für Audit-Trail

**Verstoß-Typen**:
- `MAX_TAGESARBEITSZEIT`: Überschreitung der 8-Stunden-Grenze
- `MAX_WOCHENARBEITSZEIT`: Überschreitung der 40-Stunden-Woche
- `ARBEITSZEITFENSTER`: Arbeit außerhalb der erlaubten Zeiten
- `NACHTARBEIT`: Arbeit zwischen 20:00-06:00 Uhr
- `SONNTAGSARBEIT`: Arbeit an Sonntagen
- `FEIERTAGSARBEIT`: Arbeit an Feiertagen
- `PAUSE_NICHT_EINGEHALTEN`: Fehlende oder zu kurze Pausen
- `KEINE_ERSATZRUHETAG`: Fehlender Ersatzruhetag nach Sonntagsarbeit
- `MIN_DESTFREIZEIT`: Unterschreitung der Mindestfreizeit

**Schweregrade**:
- `INFO`: Hinweis, keine Gesetzesverletzung
- `WARNUNG`: Leichte Verletzung, keine sofortige Maßnahme
- `KRITISCH`: Schwere Verletzung, Meldung erforderlich
- `BLOCKIERUNG`: Sofortige Unterbrechung der Arbeit

## Verwendung

### 1. Profil erstellen
```python
from app.models.jugendschutz import JugendschutzProfil, Altersgruppe

profil = JugendschutzProfil(
    tenant_id=tenant_id,
    employee_id=employee_id,
    geburtsdatum=date(2008, 5, 15),  # 16 Jahre alt
    altersgruppe=Altersgruppe.JUGENDLICH.value,
    vollzeitschulpflicht=False,
    berufsschultage=2,
    ausbildungsverhaeltnis=True
)
```

### 2. Konformität prüfen
```python
from app.models.jugendschutz import JugendschutzRestriktion

# Hole Restriktionen für Mitarbeiter
restriktion = await db.execute(
    select(JugendschutzRestriktion)
    .where(JugendschutzRestriktion.employee_id == employee_id)
)

# Prüfe Arbeitszeit
if arbeitsstunden_heute > restriktion.max_tagesarbeitszeit:
    # Verstoß dokumentieren
    await create_verstoss(...)
```

### 3. Verstoß dokumentieren
```python
from app.models.jugendschutz import JugendschutzVerstoss, VerstossTyp, Schweregrad

verstoss = JugendschutzVerstoss(
    tenant_id=tenant_id,
    employee_id=employee_id,
    profil_id=profil_id,
    datum=date.today(),
    verstoss_typ=VerstossTyp.MAX_TAGESARBEITSZEIT.value,
    schweregrad=Schweregrad.KRITISCH.value,
    beschreibung="Jugendlicher hat 9 Stunden gearbeitet (max 8 erlaubt)",
    gemeldet_an="vorgesetzter@firma.de, aufsicht@example.com",
    blockierung_erfolgt=True  # Harte Blockierung
)
```

## Datenbank-Features

### Automatische Altersberechnung
- Datenbank-Trigger berechnet `altersgruppe` automatisch aus `geburtsdatum`
- Funktioniert bei Geburtstagen und Datenänderungen

### Row Level Security (RLS)
- Isolation der Daten nach Tenant
- Automatische Filterung basierend auf `current_setting('app.current_tenant')`
- **Ohne Wirkung für die Anwendung** (#282, gemessen am 2026-12-21): Die
  Policies gelten `TO ROLE authenticated`; die Anwendungsrolle ist weder
  `authenticated` noch ohne `BYPASSRLS`, und `app.current_tenant` setzt kein
  Code der Anwendung. Unter einer Rolle ohne `BYPASSRLS` läge ohne weitere
  Migration überall 0 Zeilen vor (Nachtrag in
  `docs/adr/ADR-001-isolation-architecture.md`).

### Performance-Optimierung
- Strategisch platzierte Indexe für häufige Abfragen
- Composite-Indexe für Tenant+Date Bereichsabfragen
- Partitionsfähiges Design für große Verstoß-Tabellen

### Audit-Trail
- Alle Verstöße werden mit Zeitstempel und Details gespeichert
- Mindestaufbewahrungsfrist von 2 Jahren (JArbSchG §42)
- Exportfähigkeit für Behörden-Prüfungen

## Views für Reporting

### jugendschutz_uebersicht
Vollständige Übersicht über alle jugendlichen Mitarbeiter mit:
- Alter und Altersgruppe
- Aktuellen Restriktionen
- Anzahl offener/gesamter Verstöße
- Compliance-Status

### kritische_jugendschutz_verstoesse
Alle kritischen Verstöße die:
- Schweregrad KRITISCH oder BLOCKIERUNG haben
- Noch nicht abgeschlossen sind
- Für Management-Reports relevant sind

## Integration mit Zeiterfassung

Die JArbSchG-Models sind vollständig in das bestehende Zeiterfassungssystem integriert:

1. **Automatische Prüfung**: Bei jedem Zeiteintrag wird die Konformität geprüft
2. **Warnsystem**: Bei drohenden Verstößen werden Warnungen ausgegeben
3. **Blockierung**: Bei kritischen Verstößen wird die weitere Zeiterfassung blockiert
4. **Reporting**: Monatliche/Aktuelle Reports für Management und Behörden

## Beispiel-Workflow

1. **Mitarbeiter anlegen** → Automatische Altersprüfung
2. **Profil erstellen** → Basierend auf Alter und Schulstatus
3. **Restriktionen anwenden** → Standard-JArbSchG-Regeln
4. **Zeiterfassung** → Echtzeit-Prüfung der Konformität
5. **Verstoß erkennen** → Automatische Dokumentation und Benachrichtigung
6. **Meldung senden** → An Vorgesetzte und ggf. Behörden
7. **Abhilfe dokumentieren** → Maßnahmen und Fristen
8. **Abschluss** → Verstoß als "abgeschlossen" markieren

## Erweiterungsmöglichkeiten

### Eltern-Benachrichtigung
- Automatische Email-Benachrichtigung bei Verstößen
- Konfigurierbar pro Tenant

### Genehmigungs-Workflow
- Digitale Genehmigung von Ausnahmen
- Integration mit Behörden-Systemen

### Prognose-Funktion
- Vorhersage von möglichen Verstößen
- Bei Arbeitsbeginn basierend auf geplanten Zeiten

### Mobile Alerts
- Push-Benachrichtigungen für Mitarbeiter
- Warnung vor drohenden Verstößen

## Compliance & Audit

Die Implementierung erfüllt die Anforderungen aus:
- **JArbSchG §2**: Begriffsbestimmungen und Altersklassen
- **JArbSchG §8**: Arbeitszeitdauer (8h/Tag, 40h/Woche)
- **JArbSchG §11**: Ruhepausen (nicht in diesem Model, separat implementiert)
- **JArbSchG §14**: Arbeitszeitfenster und Nachtarbeit
- **JArbSchG §17-18**: Sonn- und Feiertagsarbeit
- **JArbSchG §42**: Aufzeichnungspflicht (2 Jahre)

## Testing

Beispiel-Code und Test-Daten finden Sie in:
- `/examples/jugendschutz_beispiel.py` - Vollständige Beispiel-Nutzung
- `/migrations/2025_11_23_jugendschutz_tables.sql` - SQL-Migration mit Test-Daten

## Wartung & Updates

Bei Gesetzesänderungen müssen angepasst werden:
1. Enum-Werte in den Python-Models
2. Standardwerte in den Restriktionen
3. Datenbank-Constraints und Check-Constraints
4. Dokumentation und Beispiele

Die automatische Altersberechnung und Tenant-Isolation bleiben davon unberührt.