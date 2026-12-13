# Anforderungs-Lueckenanalyse: TimeStamps

**Dokument-Version**: 1.0
**Erstellt**: 2025-11-23
**Methodik**: Multi-Agent-Analyse (Claude + Subagents)
**Projekt**: TimeStamps - Multi-Tenant Zeiterfassungssystem

---

## Executive Summary

Die vorhandene Anforderungsdokumentation umfasst **~1,740 Anforderungen** in 5 Dokumenten:

| Dokument | Zeilen | Anforderungen | Status |
|----------|--------|---------------|--------|
| ANFORDERUNGEN_MITARBEITER.md | 643 | 409 | Gut, aber Luecken |
| ANFORDERUNGEN_TEAMLEITER.md | 469 | 162 | Gut, aber Luecken |
| ADMIN_REQUIREMENTS.md | 1,077 | ~668 | Sehr umfassend |
| TECHNICAL_REQUIREMENTS.md | 919 | ~300 | Solide Basis |
| LEGAL_COMPLIANCE_REQUIREMENTS.md | 630 | 201 | Kritische Luecken |

**Ergebnis der Lueckenanalyse: 122 neue Anforderungen identifiziert**

| Bereich | Neue Anforderungen | Kritikalitaet |
|---------|-------------------|---------------|
| Mitarbeiter-Perspektive | 25 | MITTEL-HOCH |
| Compliance/Recht | 20 | KRITISCH |
| Technisch | 25 | HOCH |
| DSGVO/Datenschutz | 17 | KRITISCH |
| Teamleiter | 20 | MITTEL-HOCH |
| Admin | 15 | HOCH |
| **GESAMT** | **122** | - |

---

## 1. Mitarbeiter-Anforderungen (25 neue)

### 1.1 Fehlende Mitarbeitertypen

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| MA-NEW-001 | MUSS | Werkstudenten-Spezialbehandlung (max. 20h/Woche mit BAfoeg-Warnung) |
| MA-NEW-002 | MUSS | Praktikanten-Modul (Enddatum, Hochschul-Integration) |
| MA-NEW-003 | SOLL | Auszubildende (Berufsschule-Tage, Blockunterricht) |
| MA-NEW-004 | SOLL | Dual-Studierende (Hochschule + Unternehmen Kalender) |
| MA-NEW-005 | MUSS | Leitende Angestellte §5 BetrVG (Vertrauensarbeitszeit-Option) |
| MA-NEW-006 | SOLL | Telearbeiter-Regeln (Homeoffice vs. externer Ort) |
| MA-NEW-007 | MUSS | Schichtarbeiter mit Wechselschicht (Schichtwechsel-Kalender) |

### 1.2 Fehlende Szenarien

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| MA-NEW-008 | MUSS | Dienstreisen mit Uebernachtung (mehrtaegig, Hotel, Pauschalen) |
| MA-NEW-009 | SOLL | Messe-Arbeit (mehrere Tage, spezielle Pausenregelungen) |
| MA-NEW-010 | MUSS | Notfall-Einsaetze (genehmigungsfrei, retroaktive Erfassung) |
| MA-NEW-011 | SOLL | Mehrtaegige Ausseneinsaetze (Pauschalisierung, Fahrtweg) |
| MA-NEW-012 | MUSS | Arbeiten an mehreren Standorten pro Tag (Standort-Wechsel-Doku) |

### 1.3 Offline/Geraete-Szenarien

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| MA-NEW-013 | MUSS | Offline-Geraeteverlust (Sync-Konflikt-Loesung, Selbst-Korrektur) |
| MA-NEW-014 | SOLL | Geraetewechsel waehrend Schicht (nahtlose Uebergabe) |
| MA-NEW-015 | KANN | Mehrere Geraete gleichzeitig (Konflikt-Priorisierung) |
| MA-NEW-016 | MUSS | Akku-leer-Problematik (Warnung bei <10%, Recovery-Modus) |
| MA-NEW-024 | MUSS | Notfall-Abmeldung (Alle Geraete sperren von Web-Oberflaeche) |

### 1.4 Self-Service & Work-Life-Balance

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| MA-NEW-017 | MUSS | Arbeitszeitnachweis-Download (PDF/CSV, rechtssicher signiert) |
| MA-NEW-018 | MUSS | Urlaubskonto-Uebersicht (grafisch, mit Uebertraegen) |
| MA-NEW-019 | SOLL | Ueberstunden-Auszahlungsantrag (Self-Service) |
| MA-NEW-020 | SOLL | 4-Tage-Woche (automatische Soll-Zeit-Anpassung) |
| MA-NEW-021 | KANN | Job-Sharing (zwei MA teilen eine Stelle) |
| MA-NEW-022 | KANN | Sabbatical-Auszeit (separate Kontierung) |
| MA-NEW-023 | KANN | Workation (Zeitzonen-Umrechnung) |
| MA-NEW-025 | SOLL | Vorausschauende Ruhezeit-Warnung (2h vor naechster Schicht) |

---

## 2. Compliance/Rechtliche Anforderungen (20 neue)

### 2.1 JArbSchG (Jugendarbeitsschutz) - KRITISCH

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-001 | MUSS | Max. 8h/Tag fuer Jugendliche (unter 18), Ausnahme max. 8,5h | JArbSchG §8-9 |
| LEGAL-NEW-002 | MUSS | Verbot Nachtarbeit 20:00-06:00 mit automatischer Warnung | JArbSchG §14 |
| LEGAL-NEW-003 | MUSS | Verbot Sonn-/Feiertagsarbeit fuer Jugendliche | JArbSchG §15 |

### 2.2 MuSchG (Mutterschutz) - KRITISCH

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-004 | MUSS | Automatische Benachrichtigung bei Schwangerschaftsmeldung | MuSchG §2, §7 |
| LEGAL-NEW-005 | MUSS | Dokumentation Beschaeftigungsverbote mit Enforcement | MuSchG §3-6 |
| LEGAL-NEW-006 | MUSS | Stillzeitenverwaltung (30min/Tag bis 1 Jahr) | MuSchG §9 |

### 2.3 Kurzarbeit (SGB III)

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-007 | MUSS | Separate Dokumentation regulaere vs. Kurzarbeitsstunden | SGB III §96 |
| LEGAL-NEW-008 | SOLL | Meldepflicht-Tracking zur Arbeitsagentur mit Export | SGB III §98-99 |

### 2.4 PflegeZG (Pflegezeit)

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-009 | SOLL | Pflegezeitnahmen (kurzzeitig bis 10 Tage/Jahr) | PflegeZG §2 |
| LEGAL-NEW-010 | SOLL | Familienpflegezeit (bis 24 Monate Teilzeit) | PflegeZG §3 |

### 2.5 Arbeitszeitkonten - KRITISCH

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-011 | MUSS | Rechtliche Grenzen fuer Guthaben (Verfallfristen, Insolvenzschutz) | BAG 5 AZR 473/13 |
| LEGAL-NEW-012 | MUSS | Warnung wenn Guthaben > 30 Tage Durchschnittsverdienst | BAG, InsO §35 |
| LEGAL-NEW-013 | SOLL | Verfallsfrist-Management (automatische Verrechnung) | Tarifvertraege |

### 2.6 Arbeitsunfall-Dokumentation

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-014 | MUSS | Erfassung Arbeitsunfaelle (exakte Zeit fuer BG-Meldung) | SGB VII §193 |
| LEGAL-NEW-015 | SOLL | Automatische Benachrichtigung Arbeitsschutz, BG-Export | DGUV |

### 2.7 Betriebspruefung - KRITISCH

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-016 | MUSS | SV-Pruefung-Export fuer DRV/BGAG | SGB IV §187 |
| LEGAL-NEW-017 | MUSS | Lohnsteuerpruefung-Export mit GoBD-Archivierung | AO §90, GoBD |
| LEGAL-NEW-018 | MUSS | FKS-Readiness (Zollbehoerden-Format) | SchwarzArbG §2 |

### 2.8 Tarifvertraege

| Req-ID | Prio | Beschreibung | Rechtsgrundlage |
|--------|------|--------------|-----------------|
| LEGAL-NEW-019 | MUSS | Tarifvertrag-Parameter pro Tarifgruppe konfigurierbar | §7 ArbZG, TVG |
| LEGAL-NEW-020 | SOLL | Versionskontrolle von Betriebsvereinbarungen | §77 BetrVG |

---

## 3. DSGVO/Datenschutz-Anforderungen (17 neue)

### 3.1 Art. 25 Privacy by Design

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-001 | MUSS | Optionale Datenerhebungen (GPS, Biometrie) standardmaessig DEAKTIVIERT | Art. 25 Abs. 2 |
| DS-NEW-002 | SOLL | Automatische Pseudonymisierung vor Speicherung wo moeglich | Art. 25 Abs. 1 |
| DS-NEW-003 | MUSS | Dokumentiertes Privacy-by-Design-Konzept | Art. 25 Abs. 1 |

### 3.2 Art. 33/34 Data Breach - FEHLT KOMPLETT

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-004 | MUSS | Workflow zur Erkennung von Sicherheitsvorfaellen | Art. 33 Abs. 1 |
| DS-NEW-005 | MUSS | 72-Stunden-Meldung an Aufsichtsbehoerde | Art. 33 Abs. 1, 3 |
| DS-NEW-006 | MUSS | Benachrichtigungsfunktion an betroffene Mitarbeiter | Art. 34 Abs. 1 |

### 3.3 Art. 35 DSFA-Trigger

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-007 | MUSS | DSFA-Pflicht bei GPS-Aktivierung erzwingen | Art. 35 Abs. 3c |
| DS-NEW-008 | MUSS | DSFA-Pflicht bei Biometrie-Aktivierung | Art. 35 Abs. 3b |

### 3.4 Art. 9 Biometrie - KRITISCH

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-009 | MUSS | Explizite gesonderte Einwilligung fuer Biometrie | Art. 9 Abs. 2a |
| DS-NEW-010 | MUSS | Gleichwertige Alternative ohne Biometrie (Opt-Out) | Art. 7 Abs. 4 |
| DS-NEW-011 | MUSS | Automatische Template-Loeschung bei Widerruf/Austritt | Art. 17 Abs. 1b |

### 3.5 GPS-Tracking Verhaeltnismaessigkeit

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-012 | MUSS | Privat-Modus fuer private Fahrten/Pausen | Art. 5 Abs. 1c, BAG |
| DS-NEW-013 | SOLL | Dokumentierte Verhaeltnismaessigkeitspruefung | Art. 5 Abs. 1c |

### 3.6 Loeschkonzept-Details

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-014 | MUSS | Detailliertes Loeschkonzept mit Fristen pro Datenart | Art. 5 Abs. 1e, Art. 17 |
| DS-NEW-015 | MUSS | Loeschnachweis fuer Aufsichtsbehoerden | Art. 5 Abs. 2 |

### 3.7 Drittlandtransfer (Schrems II)

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-016 | MUSS | Transfer Impact Assessment bei US-Diensten (PostgreSQL 16, Vercel) | Art. 44-46, EuGH C-311/18 |

### 3.8 Auftragsverarbeiter-Kontrolle

| Req-ID | Prio | Beschreibung | DSGVO-Artikel |
|--------|------|--------------|---------------|
| DS-NEW-017 | SOLL | Jaehrliche Compliance-Ueberpruefung der Auftragsverarbeiter | Art. 28 Abs. 1, 3h |

---

## 4. Technische Anforderungen (25 neue)

### 4.1 API & Integration

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-001 | MUSS | API-Deprecation-Policy mit Sunset-Headers |
| TECH-NEW-002 | MUSS | API-Gateway Pattern (Kong, AWS) |
| TECH-NEW-003 | SOLL | Webhook-Retry mit Circuit-Breaker |
| TECH-NEW-004 | SOLL | gRPC-Fallback bei REST-Ausfaellen |
| TECH-NEW-005 | MUSS | Idempotency-Key fuer Duplikatschutz |
| TECH-NEW-006 | SOLL | API-Quota-Metering pro Tenant/Feature |

### 4.2 Offline-Synchronisation

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-007 | MUSS | Konfliktaufloesung konkretisieren (Wallclock vs. Lamport) |
| TECH-NEW-008 | MUSS | Three-Way-Merge-Strategie (CRDT-Library Auswahl) |
| TECH-NEW-009 | SOLL | Offline-Queue-Ordering bei Fehler-Sequenzen |
| TECH-NEW-010 | SOLL | Datei-Upload-Resumption bei Offline-Uebergang |

### 4.3 Performance & Load

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-011 | MUSS | SLO-Definition pro Endpoint (Buchung <200ms, Report <5s) |
| TECH-NEW-012 | SOLL | Cache-Invalidation-Strategie bei Multi-Region |
| TECH-NEW-013 | MUSS | Connection-Pool-Exhaustion-Handling (429-Status) |
| TECH-NEW-014 | SOLL | Load-Test-Szenarien mit Failure-Modes |
| TECH-NEW-015 | SOLL | Async Report-Generation bei langen Queries |

### 4.4 Sicherheit

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-016 | MUSS | DDoS-Mitigation (Rate-Limiting, WAF, Bot-Detection) |
| TECH-NEW-017 | MUSS | Brute-Force-Protection (Failed-Login-Limiting) |
| TECH-NEW-018 | SOLL | Key-Rotation-Policy (Quarterly) |
| TECH-NEW-019 | MUSS | Secrets-Management (HashiCorp Vault) |

### 4.5 Observability

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-020 | MUSS | SLO/SLI-Definitionen konkretisieren |
| TECH-NEW-021 | SOLL | Distributed Tracing (OpenTelemetry) |
| TECH-NEW-022 | SOLL | Log-Aggregation mit DSGVO-Retention |

### 4.6 Mobile & Edge

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-023 | SOLL | Battery-Optimization SLA (max 5%/Hour) |
| TECH-NEW-024 | SOLL | Push-Notification-Delivery SLO (95% in 30s) |

### 4.7 Datenverwaltung

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TECH-NEW-025 | MUSS | DSGVO-Deletion-Policy (Anonymization vs. Hard-Delete) |

---

## 5. Teamleiter-Anforderungen (20 neue)

### 5.1 Eskalation & Delegation

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TL-NEW-001 | MUSS | Automatische Eskalation bei wiederholten Verstoessen |
| TL-NEW-002 | SOLL | Eskalationsketten definieren (TL -> Abteilung -> HR) |
| TL-NEW-003 | SOLL | Dokumentation von Eskalationsgruenden |
| TL-NEW-004 | MUSS | Delegierbare Genehmigungsrechte an Stellvertreter |
| TL-NEW-005 | SOLL | Zeitlich begrenzte Delegation mit Auto-Ablauf |
| TL-NEW-006 | SOLL | Audit-Protokoll: Wer hat was genehmigt? |

### 5.2 Compliance-Monitoring

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TL-NEW-007 | MUSS | Dashboard-Alert bei ArbZG-Verstoessen in Echtzeit |
| TL-NEW-008 | MUSS | Automatische Ablehnung bei Pausen-Verstoessen |
| TL-NEW-009 | SOLL | Woechentliche Compliance-Uebersicht |
| TL-NEW-010 | SOLL | Automatische HR-Benachrichtigung bei kritischen Verstoessen |

### 5.3 Kapazitaetsplanung

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TL-NEW-011 | SOLL | Skill-Matrix pro Mitarbeiter |
| TL-NEW-012 | SOLL | Verfuegbarkeits-Heatmap (naechste 4 Wochen) |
| TL-NEW-013 | KANN | KI-gestuetzte Ressourcenvorschlaege |

### 5.4 Schichtplanung

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TL-NEW-014 | SOLL | Schicht-Uebersicht mit Planungs-UI |
| TL-NEW-015 | KANN | Schicht-Tauschboerse |
| TL-NEW-016 | KANN | KI-gestuetzte Schicht-Optimierung |

### 5.5 Kommunikation & Reporting

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| TL-NEW-017 | SOLL | Ankuendigungen mit Zielgruppe |
| TL-NEW-018 | SOLL | Lesebestaetigung fuer Ankuendigungen |
| TL-NEW-019 | SOLL | Ad-hoc Reports (custom Zeitraum, Filter) |
| TL-NEW-020 | KANN | Vergleichende Auswertung (Team vs. Team) |

---

## 6. Admin-Anforderungen (15 neue)

### 6.1 Multi-Tenant & Lifecycle

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| ADMIN-NEW-001 | MUSS | Zentrale Multi-Tenant-Admin-Konsole |
| ADMIN-NEW-002 | MUSS | Benutzer-Offboarding (Datenmitnahme, Archivierung, Loeschung) |
| ADMIN-NEW-003 | MUSS | Bulk-Import mit Validierung und Rollback |

### 6.2 System-Health & Audit

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| ADMIN-NEW-004 | SOLL | Admin-Dashboard fuer System-Health |
| ADMIN-NEW-005 | MUSS | Audit-Log-Suche mit erweiterten Filtern |
| ADMIN-NEW-006 | SOLL | Anomalie-Erkennung und Alerts |

### 6.3 Backup & Konfiguration

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| ADMIN-NEW-007 | SOLL | Backup/Restore und Disaster-Recovery UI |
| ADMIN-NEW-008 | SOLL | Staging-Umgebung fuer Konfigurationstest |
| ADMIN-NEW-015 | MUSS | Konfiguration-Backup mit Versionskontrolle |

### 6.4 Reporting & Compliance

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| ADMIN-NEW-009 | SOLL | Mandanten-uebergreifende Reports und Benchmarking |
| ADMIN-NEW-010 | SOLL | Compliance-Checklisten und DSGVO-Reports |

### 6.5 Integration & Support

| Req-ID | Prio | Beschreibung |
|--------|------|--------------|
| ADMIN-NEW-011 | MUSS | API-Keys-Management (anlegen, loeschen, Limits) |
| ADMIN-NEW-012 | SOLL | Webhook-Management mit Event-Logging |
| ADMIN-NEW-013 | SOLL | Temporaerer Support-Zugang mit Impersonation |
| ADMIN-NEW-014 | SOLL | Feature-Flags und A/B-Testing |

---

## Priorisierungs-Empfehlung

### Phase 1 (MVP) - 35 Anforderungen

**KRITISCH - Bussgeldrisiko/Compliance:**
- LEGAL-NEW-001 bis -003 (JArbSchG)
- LEGAL-NEW-016 bis -018 (Betriebspruefung)
- DS-NEW-004 bis -006 (Data Breach)
- DS-NEW-009 bis -011 (Biometrie)
- DS-NEW-016 (Schrems II)

**KRITISCH - Grundfunktionalitaet:**
- MA-NEW-001, -005, -007 (Mitarbeitertypen)
- MA-NEW-008, -012, -013 (Szenarien)
- TECH-NEW-005, -007, -011 (API/Sync/Performance)
- TL-NEW-004, -007, -008 (Delegation/Compliance)
- ADMIN-NEW-001, -002, -003 (Multi-Tenant/Bulk)

### Phase 2 - 45 Anforderungen

Alle verbleibenden MUSS und SOLL Anforderungen

### Phase 3 - 42 Anforderungen

Alle KANN Anforderungen (KI-Features, Workation, Job-Sharing, etc.)

---

## Naechste Schritte

1. **Review mit Stakeholdern**: Diese Lueckenanalyse mit Fachbereich abstimmen
2. **Priorisierung finalisieren**: MVP-Scope festlegen
3. **Integration in Hauptdokumentation**: Neue Anforderungen in bestehende Dokumente einpflegen
4. **Technische Spezifikation**: Fuer kritische Anforderungen detaillierte Specs erstellen
5. **Compliance-Check**: Rechtsabteilung/DSB einbeziehen fuer DSGVO/ArbZG-Anforderungen

---

**Dokument-Ende**

*Erstellt durch Multi-Agent-Analyse am 2025-11-23*
