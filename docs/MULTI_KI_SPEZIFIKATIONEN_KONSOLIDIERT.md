# Multi-KI Spezifikationen - Konsolidiertes Dokument

**Dokument-Version**: 1.0
**Erstellt**: 2025-11-23
**Methodik**: Multi-KI-Orchestrierung (Kimi 2, Gemini 2.5-pro, ChatGPT 5.1)
**Projekt**: TimeStamps - Multi-Tenant Zeiterfassungssystem

---

## Executive Summary

Dieses Dokument konsolidiert alle durch Multi-KI-Analyse generierten Spezifikationen:

| Bereich | KI-System | Anforderungen | Status |
|---------|-----------|---------------|--------|
| JArbSchG (Jugendarbeitsschutz) | Kimi 2 | 35 | Vollstaendig |
| MuSchG (Mutterschutz) | Kimi 2 | 25 | Vollstaendig |
| Data Breach (DSGVO Art. 33/34) | Gemini 2.5-pro | 20 | Vollstaendig |
| Betriebspruefungs-Exports | Kimi 2 | 24 | Vollstaendig |
| Offline-Sync-Algorithmus | Gemini 2.5-pro | 20 | Vollstaendig |
| Performance-SLOs | Kimi 2 | 18 | Vollstaendig |
| API-Design | ChatGPT 5.1 | 22 | Vollstaendig |
| **GESAMT** | - | **164** | - |

---

# TEIL 1: JArbSchG - Jugendarbeitsschutzgesetz

**Quelle**: Kimi 2 mit Web-Recherche
**Rechtsgrundlage**: JArbSchG (Jugendarbeitsschutzgesetz)

## 1.1 Altersgruppen-Definition

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-001 | MUSS | Automatische Klassifizierung in Altersgruppen: Kinder (<15), Jugendliche (15-17), Volljaehrige (18+) | § 2 Abs. 1 |
| JA-002 | MUSS | Vollzeitschulpflicht-Pruefung und gesonderte Kennzeichnung | § 2 Abs. 3 |
| JA-003 | SOLL | Automatische Altersaktualisierung bei Vollendung des 18. Lebensjahres | § 2 Abs. 1 |

## 1.2 Arbeitszeitgrenzen

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-004 | MUSS | Maximale Tagesarbeitszeit 8 Stunden mit harter Blockierung | § 8 Abs. 1 |
| JA-005 | MUSS | Maximale Wochenarbeitszeit 40 Stunden (4-Wochen-Durchschnitt) | § 8 Abs. 1 |
| JA-006 | MUSS | Arbeitszeitfenster 6:00-20:00 Uhr (Standardregelung) | § 14 Abs. 1 |
| JA-007 | SOLL | Konfigurierbare Ausnahmen (Gaststaetten bis 22:00, Mehrschicht bis 23:00) | § 14 Abs. 2-5 |
| JA-008 | MUSS | Berufsschultag-Pruefung: Vor 9:00 Uhr = Vortag max. 20:00 Uhr | § 14 Abs. 4 |

## 1.3 Pausenregelungen

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-009 | MUSS | Pause bei 4,5-6 Stunden: mindestens 30 Minuten | § 11 Abs. 1 |
| JA-010 | MUSS | Pause bei ueber 6 Stunden: mindestens 60 Minuten (aufteilbar 30+30) | § 11 Abs. 1 |
| JA-011 | MUSS | Keine Arbeit ueber 4,5 Stunden ohne Pause | § 11 Abs. 1 |
| JA-012 | SOLL | Pausenzeit-Flexibilitaet: mindestens 15 Minuten pro Abschnitt | § 11 Abs. 2 |

## 1.4 Nachtarbeitsverbot

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-013 | MUSS | Nachtarbeitsverbot 20:00-6:00 Uhr mit Blockierung | § 14 Abs. 1 |
| JA-014 | SOLL | Konfigurierbare Ausnahmen fuer bestimmte Branchen | § 14 Abs. 2-3 |
| JA-015 | MUSS | Mindestfreizeit nach Nachtarbeit: 14 Stunden | § 14 Abs. 7 |

## 1.5 Sonn- und Feiertagsverbot

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-016 | MUSS | Sonntagsarbeitsverbot mit Blockierung | § 17 Abs. 1 |
| JA-017 | MUSS | Feiertagsarbeitsverbot mit Blockierung | § 18 Abs. 1 |
| JA-018 | SOLL | Konfigurierbare Ausnahmen (Gaststaetten, Kultur) | § 17 Abs. 2-3 |
| JA-019 | MUSS | Ersatzruhetag bei Sonntagsarbeit innerhalb 2 Wochen | § 17 Abs. 3 |

## 1.6 Systemvalidierungen

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-020 | MUSS | Echtzeit-Warnungen bei drohenden Verstoessen | § 8, § 11, § 14 |
| JA-021 | MUSS | Harte Blockierung bei kritischen Verstoessen | § 8, § 14 |
| JA-022 | SOLL | Prognose-Funktion bei Arbeitsbeginn | § 8, § 11, § 14 |
| JA-023 | MUSS | Genehmigungsworkflow fuer Ausnahmen | § 14 Abs. 5 |

## 1.7 Edge Cases

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-024 | MUSS | Uebergang Volljaehrigkeit mit Audit-Log | § 2 Abs. 1 |
| JA-025 | MUSS | Berufsschulzeiten in Arbeitszeitberechnung | § 9 Abs. 1 |
| JA-026 | SOLL | Unterscheidung Arbeit vs. Ausbildung | § 9 |
| JA-027 | MUSS | Pruefungstage-Freistellung | § 10 Abs. 1 |

## 1.8 Dokumentation

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-028 | MUSS | Revisionssichere Dokumentation aller JArbSchG-Aktivitaeten | § 42 |
| JA-029 | MUSS | Export fuer Aufsichtsbehoerden | § 42 |
| JA-030 | MUSS | Mindestaufbewahrungsfrist 2 Jahre | § 42 |

## 1.9 UI/UX

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-031 | SOLL | Visuelle Alterskennzeichnung | Usability |
| JA-032 | MUSS | JArbSchG-Compliance-Status (gruen/gelb/rot) | § 8, § 11, § 14 |
| JA-033 | SOLL | Elterninformation bei kritischen Verstoessen | § 6 Abs. 2 |

## 1.10 Integration

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| JA-034 | MUSS | Schnittstelle zu Berufsschulsystemen | § 9 Abs. 1 |
| JA-035 | MUSS | Automatische Meldung an Aufsichtsbehoerden | § 41 |

---

# TEIL 2: MuSchG - Mutterschutzgesetz

**Quelle**: Kimi 2 mit Web-Recherche
**Rechtsgrundlage**: MuSchG (Mutterschutzgesetz)

## 2.1 Schwangerschafts-Management

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-001 | MUSS | Erfassung Schwangerschaftsmeldung mit errechnetem Entbindungstermin | § 15 Abs. 1 |
| MU-002 | MUSS | Automatische Berechnung Schutzfristen (6 Wochen vor, 8/12 Wochen nach) | § 3 Abs. 1-2 |
| MU-003 | MUSS | Verlaengerung bei Frueh-/Mehrlingsgeburten auf 12 Wochen | § 3 Abs. 2 |
| MU-004 | MUSS | Dokumentation der aerztlichen Bescheinigung | § 15 Abs. 1 |

## 2.2 Beschaeftigungsverbote

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-005 | MUSS | Absolutes Beschaeftigungsverbot 6 Wochen vor ET | § 3 Abs. 1 |
| MU-006 | MUSS | Absolutes Beschaeftigungsverbot 8 Wochen nach Geburt | § 3 Abs. 2 |
| MU-007 | MUSS | Individuelles Beschaeftigungsverbot (aerztliches Attest) | § 16 Abs. 1 |
| MU-008 | SOLL | Betriebliches Beschaeftigungsverbot bei Gefaehrdungen | § 13 |

## 2.3 Arbeitszeitbeschraenkungen

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-009 | MUSS | Max. 8,5 Stunden/Tag (unter 18: max. 8 Stunden) | § 4 Abs. 1 |
| MU-010 | MUSS | Max. 90 Stunden/Doppelwoche | § 4 Abs. 1 |
| MU-011 | MUSS | Nachtarbeitsverbot 20:00-6:00 Uhr | § 5 Abs. 1 |
| MU-012 | MUSS | Sonn- und Feiertagsarbeitsverbot | § 6 Abs. 1 |
| MU-013 | SOLL | Ausnahmen mit behoerdlicher Genehmigung konfigurierbar | § 5 Abs. 2, § 6 Abs. 2 |

## 2.4 Stillzeiten

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-014 | MUSS | Stillzeiterfassung (mind. 30 Min. 2x/Tag oder 1x 60 Min.) | § 7 Abs. 2 |
| MU-015 | MUSS | Stillzeiten gelten als bezahlte Arbeitszeit | § 7 Abs. 2 |
| MU-016 | SOLL | Stillzeit-Nachweis bis 12 Monate nach Geburt | § 7 Abs. 2 |

## 2.5 Gefaehrdungsbeurteilung

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-017 | MUSS | Dokumentation Gefaehrdungsbeurteilung bei Schwangerschaftsmeldung | § 10 Abs. 1 |
| MU-018 | MUSS | Unzulaessige Taetigkeiten automatisch blockieren | § 11, § 12 |
| MU-019 | SOLL | Checkliste fuer Gefaehrdungsfaktoren (Gefahrstoffe, Laerm, etc.) | § 11, § 12 |

## 2.6 Systemfunktionen

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-020 | MUSS | Echtzeit-Warnung bei MuSchG-Verstoessen | § 4-6 |
| MU-021 | MUSS | Harte Blockierung bei Beschaeftigungsverboten | § 3 |
| MU-022 | MUSS | Compliance-Status-Anzeige (gruen/gelb/rot) | § 4-6 |
| MU-023 | SOLL | Automatische Berechnung Elternzeit-Anspruch | BEEG |

## 2.7 Dokumentation & Audit

| Req-ID | Prio | Beschreibung | Paragraf |
|--------|------|--------------|----------|
| MU-024 | MUSS | Revisionssichere Dokumentation aller MuSchG-Aktivitaeten | § 27 |
| MU-025 | MUSS | Export fuer Aufsichtsbehoerden | § 27 |

---

# TEIL 3: Data Breach Workflow (DSGVO Art. 33/34)

**Quelle**: Gemini 2.5-pro
**Rechtsgrundlage**: DSGVO Art. 33, Art. 34

## 3.1 Erkennung & Klassifizierung

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DB-001 | MUSS | Automatische Erkennung von Sicherheitsvorfaellen | Art. 33 Abs. 1 |
| DB-002 | MUSS | Klassifizierung: Kein Risiko / Risiko / Hohes Risiko | Art. 33 Abs. 1, Art. 34 Abs. 1 |
| DB-003 | MUSS | Risikobewertungsmatrix (Wahrscheinlichkeit x Auswirkung) | Art. 33 Abs. 1 |
| DB-004 | SOLL | Automatische Erkennung typischer Breach-Muster | Art. 33 Abs. 1 |

## 3.2 72-Stunden-Meldepflicht

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DB-005 | MUSS | Countdown-Timer ab Breach-Erkennung (72h) | Art. 33 Abs. 1 |
| DB-006 | MUSS | Eskalationsworkflow bei < 24h / < 12h / < 6h Restzeit | Art. 33 Abs. 1 |
| DB-007 | MUSS | Formular fuer Aufsichtsbehoerden-Meldung (Standard-Format) | Art. 33 Abs. 3 |
| DB-008 | MUSS | Dokumentation der Meldung mit Zeitstempel | Art. 33 Abs. 5 |

## 3.3 Betroffenen-Benachrichtigung

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DB-009 | MUSS | Identifikation betroffener Personen bei Breach | Art. 34 Abs. 1 |
| DB-010 | MUSS | Automatische Benachrichtigung bei hohem Risiko | Art. 34 Abs. 1 |
| DB-011 | MUSS | Klare, verstaendliche Sprache in Benachrichtigung | Art. 34 Abs. 2 |
| DB-012 | SOLL | Multi-Channel-Benachrichtigung (E-Mail, SMS, App) | Art. 34 Abs. 3c |

## 3.4 Dokumentation & Audit

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DB-013 | MUSS | Vollstaendige Breach-Dokumentation (Verzeichnis) | Art. 33 Abs. 5 |
| DB-014 | MUSS | Unveraenderbare Protokollierung aller Aktionen | Art. 33 Abs. 5 |
| DB-015 | MUSS | Aufbewahrung mindestens 3 Jahre | Art. 33 Abs. 5 |
| DB-016 | SOLL | Breach-Statistiken und Trends | Art. 33 Abs. 5 |

## 3.5 Massnahmen & Nachverfolgung

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DB-017 | MUSS | Abhilfemassnahmen dokumentieren | Art. 33 Abs. 3d |
| DB-018 | MUSS | Nachverfolgung der Massnahmen-Umsetzung | Art. 33 Abs. 3d |
| DB-019 | SOLL | Lessons-Learned-Prozess nach Breach | Best Practice |
| DB-020 | SOLL | Automatische Anpassung Sicherheitsrichtlinien | Best Practice |

---

# TEIL 4: Betriebspruefungs-Exports

**Quelle**: Kimi 2
**Rechtsgrundlage**: SGB IV, AO, GoBD, SchwarzArbG

## 4.1 SV-Pruefung (DRV, Sozialversicherung)

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| BP-001 | MUSS | Vollstaendige Exportmoeglichkeit Arbeitszeitdaten (Beginn, Ende, Pausen) | § 28 Abs. 1 SGB IV |
| BP-002 | MUSS | Unveraenderbare Speicherung mit Zeitstempel und Ersteller | § 147 AO, GoBD |
| BP-003 | SOLL | Automatisierte monatliche Zusammenfassungen pro Mitarbeiter | § 28 Abs. 2 SGB IV |
| BP-004 | MUSS | Export Ueberstundenkonten mit Einwilligungsnachweis | § 5 ArbZG, § 94 BetrVG |
| BP-005 | SOLL | Nachverfolgung Schicht-/Nachtarbeit mit Klassifizierung | § 6 ArbZG |
| BP-006 | MUSS | Dokumentation Fehlzeiten (Urlaub, Krankheit) mit Nachweis | § 28 Abs. 1 SGB IV |

## 4.2 Lohnsteuerpruefung (Finanzamt)

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| BP-007 | MUSS | Export lohnrelevante Zeitdaten mit Abrechnungsmonat | § 41 EStG, § 108 AO |
| BP-008 | MUSS | Berechnungsgrundlagen geldwerte Vorteile/Sachbezuege | § 8 EStG |
| BP-009 | SOLL | Zuordnung Reise-/Bereitschaftszeiten zu steuerlichen Kategorien | § 9 EStG |
| BP-010 | MUSS | Homeoffice-Dokumentation mit Nachweis Voraussetzungen | § 9 EStG |
| BP-011 | SOLL | Dienstwagen-Fahrtenbuch mit Privatfahrt-Erfassung | § 8 EStG |
| BP-012 | MUSS | GoBD-Archivierung mit Finanzamtzugriff | § 147 AO |

## 4.3 FKS-Pruefung (Zoll, Schwarzarbeit)

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| BP-013 | MUSS | Lueckenlose Dokumentation Beschaeftigungszeiten mit ID | § 2 SchwarzArbG |
| BP-014 | MUSS | Mindestlohnnachweise mit stuendlicher Aufschluesselung | § 16 MiLoG |
| BP-015 | SOLL | Automatische Pruefung Mindestlohn-Unterschreitung | § 17 MiLoG |
| BP-016 | MUSS | Nachverfolgung Leiharbeitszeiten (Entleiher/Verleiher) | § 3 AUEG |
| BP-017 | SOLL | Export grenzueberschreitende Dienstleistungen | § 2 SchwarzArbG |
| BP-018 | MUSS | Ausweis-/Beschaeftigungsnachweise mit Zeitstempel | § 2 SchwarzArbG |

## 4.4 Export-Formate (GoBD-konform)

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| BP-019 | MUSS | Standardisierter CSV-Export (UTF-8, definiertes Schema) | GoBD |
| BP-020 | SOLL | XML-Export nach XRechnung-Standard | GoBD, E-Government |
| BP-021 | MUSS | Datenintegritaetspruefung mit Pruefsummen | GoBD |
| BP-022 | SOLL | Digitale Signatur mit Zeitstempel | GoBD, eIDAS |
| BP-023 | MUSS | Maschinelle Lesbarkeit ohne proprietaere Software | GoBD |
| BP-024 | SOLL | Versionsverwaltung mit Aenderungshistorie | GoBD, DS-GVO |

---

# TEIL 5: Offline-Sync-Algorithmus

**Quelle**: Gemini 2.5-pro
**Technologie**: CRDT-basierte Konfliktaufloesung

## 5.1 Sync-Strategie

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| SYNC-001 | MUSS | Last-Write-Wins (LWW) als Standard-Strategie |
| SYNC-002 | MUSS | Lamport-Timestamps fuer kausale Ordnung |
| SYNC-003 | MUSS | Vector-Clocks fuer Multi-Device-Szenarien |
| SYNC-004 | SOLL | CRDT-Bibliothek (Automerge oder Yjs) |

## 5.2 Konfliktaufloesung

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| SYNC-005 | MUSS | Automatische Aufloesung bei eindeutigen LWW-Faellen |
| SYNC-006 | MUSS | Manuelle Aufloesung bei echten Konflikten |
| SYNC-007 | SOLL | Drei-Wege-Merge fuer komplexe Aenderungen |
| SYNC-008 | SOLL | Konflikt-Historie zur Nachvollziehbarkeit |

## 5.3 Offline-Queue

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| SYNC-009 | MUSS | Persistente Offline-Queue (IndexedDB) |
| SYNC-010 | MUSS | FIFO-Verarbeitung mit Retry-Mechanismus |
| SYNC-011 | MUSS | Exponential-Backoff bei Fehlern |
| SYNC-012 | SOLL | Queue-Priorisierung (kritische Ops zuerst) |

## 5.4 Datenintegritaet

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| SYNC-013 | MUSS | Checksummen fuer Datenkonsistenz |
| SYNC-014 | MUSS | Idempotente Operationen |
| SYNC-015 | SOLL | Delta-Sync (nur Aenderungen uebertragen) |
| SYNC-016 | SOLL | Komprimierung fuer Bandbreiten-Optimierung |

## 5.5 Recovery & Resilience

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| SYNC-017 | MUSS | Automatische Recovery bei App-Absturz |
| SYNC-018 | MUSS | Transaktionale Konsistenz (Alles-oder-nichts) |
| SYNC-019 | SOLL | Manueller Sync-Trigger durch Benutzer |
| SYNC-020 | SOLL | Sync-Status-Anzeige in UI |

---

# TEIL 6: Performance-SLOs

**Quelle**: Kimi 2
**Standard**: Google SRE Principles

## 6.1 Frontend Performance

| Req-ID | Prio | Beschreibung | SLO |
|--------|------|--------------|-----|
| SLO-001 | MUSS | Login-Seite Time-to-Interactive | P50 < 1s, P95 < 2s, P99 < 3s |
| SLO-002 | MUSS | Dashboard-Ladezeit | P50 < 1.5s, P95 < 3s |
| SLO-003 | SOLL | PWA Offline-Start | < 500ms |
| SLO-004 | SOLL | First Contentful Paint | P50 < 1s |

## 6.2 API Performance

| Req-ID | Prio | Beschreibung | SLO |
|--------|------|--------------|-----|
| SLO-005 | MUSS | Stempel-API (POST /zeitbuchung) | P50 < 200ms, P95 < 500ms |
| SLO-006 | MUSS | Abfrage-API (GET /zeitbuchungen) | P50 < 300ms, P95 < 800ms |
| SLO-007 | MUSS | Auth-API (POST /login) | P50 < 500ms, P95 < 1s |
| SLO-008 | SOLL | Batch-API (POST /bulk) | P50 < 1s, P95 < 3s |

## 6.3 Datenbank Performance

| Req-ID | Prio | Beschreibung | SLO |
|--------|------|--------------|-----|
| SLO-009 | MUSS | Simple Queries | P95 < 50ms |
| SLO-010 | MUSS | Complex Joins | P95 < 200ms |
| SLO-011 | SOLL | Report-Queries | P95 < 5s |
| SLO-012 | MUSS | Connection Pool Exhaustion | < 0.1% |

## 6.4 Verfuegbarkeit

| Req-ID | Prio | Beschreibung | SLO |
|--------|------|--------------|-----|
| SLO-013 | MUSS | API Uptime | 99.9% (8.76h Downtime/Jahr) |
| SLO-014 | MUSS | Scheduled Maintenance Window | Max. 4h/Monat |
| SLO-015 | SOLL | Mean Time to Recovery (MTTR) | < 30 Minuten |
| SLO-016 | SOLL | Error Budget Policy | 0.1% der Requests |

## 6.5 Throughput

| Req-ID | Prio | Beschreibung | SLO |
|--------|------|--------------|-----|
| SLO-017 | MUSS | Concurrent Users (pro Tenant) | 100 gleichzeitig |
| SLO-018 | MUSS | Requests per Second | 500 RPS |

---

# TEIL 7: API-Design Spezifikationen

**Quelle**: ChatGPT 5.1
**Standard**: REST Best Practices, OpenAPI 3.0

## 7.1 Versionierung

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| API-001 | MUSS | URL-basierte Versionierung (/api/v1/, /api/v2/) |
| API-002 | MUSS | Sunset-Header fuer Deprecation (RFC 8594) |
| API-003 | MUSS | Mindestens 6 Monate Deprecation-Periode |
| API-004 | SOLL | Changelog-Endpoint (/api/changelog) |

## 7.2 Rate-Limiting

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| API-005 | MUSS | Token-Bucket-Algorithmus |
| API-006 | MUSS | Rate-Limit-Header (X-RateLimit-*) |
| API-007 | MUSS | HTTP 429 mit Retry-After |
| API-008 | SOLL | Tier-basierte Limits (Free/Pro/Enterprise) |

## 7.3 Authentifizierung

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| API-009 | MUSS | JWT mit RS256 (asymmetrisch) |
| API-010 | MUSS | Access-Token (15 Min) + Refresh-Token (7 Tage) |
| API-011 | MUSS | Token-Revocation-Endpoint |
| API-012 | SOLL | API-Key fuer Service-to-Service |

## 7.4 Error-Handling

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| API-013 | MUSS | RFC 7807 Problem Details Format |
| API-014 | MUSS | Konsistente Error-Codes (ZR-xxxx) |
| API-015 | MUSS | Keine sensiblen Daten in Error-Responses |
| API-016 | SOLL | Error-Catalog-Endpoint (/api/errors) |

## 7.5 Webhooks

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| API-017 | MUSS | HMAC-SHA256-Signatur fuer Authentizitaet |
| API-018 | MUSS | Retry mit Exponential-Backoff (max. 5 Versuche) |
| API-019 | MUSS | Webhook-Events: created, updated, deleted |
| API-020 | SOLL | Webhook-Management-UI |

## 7.6 Idempotenz

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| API-021 | MUSS | Idempotency-Key Header fuer POST/PATCH |
| API-022 | MUSS | Key-Gueltigkeit: 24 Stunden |

---

# Anhang A: Implementierungsprioritaeten

## Phase 1 (MVP) - KRITISCH

| Bereich | Anforderungen | Prioritaet |
|---------|---------------|------------|
| JArbSchG | JA-001 bis JA-021 | KRITISCH |
| MuSchG | MU-001 bis MU-022 | KRITISCH |
| Data Breach | DB-001 bis DB-015 | KRITISCH |
| BP-Export | BP-001, -002, -006, -007, -013, -014 | KRITISCH |
| Sync | SYNC-001 bis SYNC-014 | HOCH |
| SLOs | SLO-005 bis SLO-013 | HOCH |
| API | API-001 bis API-015 | HOCH |

## Phase 2 - WICHTIG

Alle verbleibenden MUSS und SOLL Anforderungen

## Phase 3 - OPTIONAL

Alle KANN/SOLL Anforderungen (Optimierungen, KI-Features)

---

# Anhang B: KI-Orchestrierungs-Protokoll

| Schritt | KI-System | Aufgabe | Ergebnis |
|---------|-----------|---------|----------|
| 1 | Kimi 2 | JArbSchG-Recherche + Spec | 35 Anforderungen |
| 2 | Kimi 2 | MuSchG-Recherche + Spec | 25 Anforderungen |
| 3 | Gemini 2.5-pro | Data Breach Workflow | 20 Anforderungen |
| 4 | Kimi 2 | Betriebspruefungs-Exports | 24 Anforderungen |
| 5 | Gemini 2.5-pro | Offline-Sync-Algorithmus | 20 Anforderungen |
| 6 | Kimi 2 | Performance-SLOs | 18 Anforderungen |
| 7 | ChatGPT 5.1 | API-Design-Specs | 22 Anforderungen |

**Gesamt: 164 neue spezifizierte Anforderungen**

---

**Dokument-Ende**

*Erstellt durch Multi-KI-Orchestrierung am 2025-11-23*
*Konsolidiert durch Claude Code*
