# ANHANG C: Schulungskonzept

**Schulung für TimeStamps Zeiterfassungssystem**

---

## Dokumenteninformationen

| **Attribut** | **Wert** |
|--------------|----------|
| **Dokumenttitel** | Schulungskonzept TimeStamps |
| **Version** | 1.0 |
| **Datum** | 2025-11-19 |
| **Gültigkeit** | Alle TimeStamps-Nutzer |
| **Verantwortlich** | Personalabteilung + IT-Administrator |

---

## Inhaltsverzeichnis

1. [Schulungspflicht & Rechtsgrundlagen](#1-schulungspflicht--rechtsgrundlagen)
2. [Schulungsarten](#2-schulungsarten)
3. [Schulungsinhalte](#3-schulungsinhalte)
4. [Schulungsmaterialien](#4-schulungsmaterialien)
5. [Erfolgskontrolle](#5-erfolgskontrolle)
6. [Auffrischungsschulungen](#6-auffrischungsschulungen)

---

# 1. SCHULUNGSPFLICHT & RECHTSGRUNDLAGEN

## 1.1 Warum Schulungen?

### Rechtliche Anforderungen
- **GoBD**: Mitarbeiter müssen Zeiterfassungsprozess verstehen (Nachvollziehbarkeit)
- **DSGVO Art. 32**: Schulung als Sicherheitsmaßnahme
- **EuGH C-55/18**: Korrekte Nutzung des Zeiterfassungssystems

### Praktische Gründe
- Fehlerhafte Zeiterfassung → Falsche Lohnabrechnung
- GPS-Consent → DSGVO-Compliance
- Datenschutz-Awareness

---

## 1.2 Schulungspflicht

| **Rolle** | **Schulung vor** | **Zeitaufwand** | **Pflicht** |
|-----------|------------------|-----------------|-------------|
| **Mitarbeiter** | Erster Nutzung | 60 Minuten | ✅ Ja |
| **Kolonnenführer** | Rollenzuweisung | 90 Minuten | ✅ Ja |
| **Administrator** | Admin-Rechten | 4 Stunden | ✅ Ja |

---

# 2. SCHULUNGSARTEN

## 2.1 Mitarbeiter-Schulung (60 Min)

**Zielgruppe**: Alle Mitarbeiter mit Zeiterfassungspflicht

**Format**:
- **Online-Video** (30 Min) + **Praxis-Session** (30 Min)
- **Sprache**: Deutsch (optional: Englisch, Türkisch)
- **Ort**: Remote (Zoom) oder Vor-Ort

**Verantwortlich**: Personalabteilung

---

### Lernziele

Nach der Schulung können Mitarbeiter:
1. ✅ Clock-In/Out durchführen
2. ✅ Pausen korrekt erfassen
3. ✅ GPS-Consent erteilen/widerrufen
4. ✅ Notizen bearbeiten (Edit-Window)
5. ✅ Urlaubsanträge stellen
6. ✅ Datenexport durchführen (DSGVO Art. 15)

---

### Agenda

| **Zeit** | **Thema** | **Methode** |
|----------|-----------|-------------|
| 0-10 Min | Begrüßung & Einführung | Vortrag |
| 10-25 Min | Video: Zeiterfassung-Grundlagen | Video |
| 25-40 Min | Praxis: Clock-In/Out üben | Live-Demo + Hands-On |
| 40-50 Min | GPS-Tracking & Datenschutz | Vortrag + Demo |
| 50-55 Min | Q&A | Diskussion |
| 55-60 Min | Test & Teilnahmebestätigung | Quiz (80% Erfolgsquote) |

---

### Schulungsmaterialien

1. **Video**: "TimeStamps Grundlagen" (YouTube, 15 Min)
2. **Handout**: Quick-Start-Guide (PDF, 2 Seiten)
3. **Demo-Account**: Test-Environment (sandbox.zeitralle.de)
4. **Quiz**: 10 Fragen (Multiple-Choice)

---

## 2.2 Kolonnenführer-Schulung (90 Min)

**Zielgruppe**: Kolonnenführer und Stellvertreter

**Format**:
- **Präsenzschulung** (empfohlen) oder **Online**
- **Sprache**: Deutsch
- **Ort**: Büro oder Remote

**Verantwortlich**: IT-Administrator + Personalabteilung

---

### Lernziele

Nach der Schulung können Kolonnenführer:
1. ✅ Alle Mitarbeiter-Funktionen nutzen
2. ✅ Anträge genehmigen/ablehnen
3. ✅ Kolonnen-Zeiterfassung einsehen
4. ✅ Aufträge zuweisen
5. ✅ Reports erstellen
6. ✅ Anomalien erkennen (fehlende Clock-Outs)

---

### Agenda

| **Zeit** | **Thema** | **Methode** |
|----------|-----------|-------------|
| 0-15 Min | Wiederholung Mitarbeiter-Inhalte | Vortrag |
| 15-30 Min | Antrags-Genehmigung | Live-Demo |
| 30-45 Min | Kolonnen-Verwaltung | Hands-On |
| 45-60 Min | Reporting & Auswertungen | Live-Demo |
| 60-75 Min | Praxis: Szenarien durchspielen | Hands-On |
| 75-85 Min | Q&A | Diskussion |
| 85-90 Min | Test & Zertifikat | Quiz (80% Erfolgsquote) |

---

### Schulungsmaterialien

1. **Handbuch**: "Kolonnenführer-Leitfaden" (PDF, 10 Seiten)
2. **Video**: "Antrags-Genehmigung" (10 Min)
3. **Szenarien**: Übungsfälle (z.B. "Mitarbeiter hat vergessen zu stempeln")
4. **Quiz**: 15 Fragen

---

## 2.3 Administrator-Schulung (4 Stunden)

**Zielgruppe**: System-Administratoren

**Format**:
- **Tech-Training** (Präsenz oder Online)
- **Sprache**: Deutsch
- **Ort**: Büro (empfohlen für Hands-On)

**Verantwortlich**: Externer Trainer oder Lead-Developer

---

### Lernziele

Nach der Schulung können Administratoren:
1. ✅ Alle Mitarbeiter- und Kolonnenführer-Funktionen nutzen
2. ✅ Systemkonfiguration durchführen (Rundung, Auto-Ausstempelung)
3. ✅ RLS-Policies und Multi-Tenant-Isolation verstehen
4. ✅ Backup & Restore durchführen
5. ✅ Audit-Log auswerten
6. ✅ DSGVO-Compliance gewährleisten (Export, Löschung)
7. ✅ Incident Response durchführen
8. ✅ Datev-Export erstellen

---

### Agenda

| **Zeit** | **Thema** | **Methode** |
|----------|-----------|-------------|
| 0-30 Min | System-Architektur & Tech-Stack | Vortrag |
| 30-60 Min | Multi-Tenant-Isolation & RLS | Live-Demo + SQL |
| 60-90 Min | Systemkonfiguration (Tenant-Settings) | Hands-On |
| 90-120 Min | Pause | - |
| 120-150 Min | Audit-Log-Auswertung | Hands-On |
| 150-180 Min | DSGVO-Compliance (Export/Löschung) | Live-Demo |
| 180-210 Min | Backup & Restore (Praxis-Test) | Hands-On |
| 210-225 Min | Incident Response (Szenarien) | Diskussion |
| 225-235 Min | Q&A | - |
| 235-240 Min | Test & Zertifikat | Quiz (90% Erfolgsquote) |

---

### Schulungsmaterialien

1. **Handbuch**: "Administrator-Handbuch" (PDF, 50 Seiten)
2. **Videos**:
   - "Systemarchitektur" (15 Min)
   - "RLS-Policies" (20 Min)
   - "Backup & Restore" (15 Min)
3. **SQL-Scripts**: Backup, Restore, Audit-Queries
4. **Incident-Response-Playbook** (PDF, 10 Seiten)
5. **Quiz**: 20 Fragen (technisch)

---

# 3. SCHULUNGSINHALTE

## 3.1 Mitarbeiter-Inhalte

### Modul 1: Einführung (10 Min)
- Was ist TimeStamps?
- Warum Zeiterfassung? (Rechtliche Pflicht: EuGH C-55/18)
- Login & Authentifizierung (JWT)

### Modul 2: Zeiterfassung-Grundlagen (20 Min)
- **Clock-In/Out**:
  - Button "KOMMEN" klicken
  - Optionale Eingaben: Auftrag, Kolonne, Notiz
  - Rundungslogik verstehen (Beispiel: 07:02 → 07:00)
- **Pausen**:
  - Pause Start/Ende
  - Mindestdauer: 5 Minuten
  - Pausenpflicht: >6h Arbeitszeit
- **Dienstgang**:
  - Was ist ein Dienstgang?
  - Wie erfassen?

### Modul 3: GPS-Tracking & Datenschutz (10 Min)
- **GPS-Consent**:
  - Warum GPS? (Standort-Nachweis für Baustellen)
  - Freiwillig! (DSGVO Art. 6 Abs. 1 lit. a)
  - Zweck angeben (z.B. "Standort-Nachweis")
  - Widerruf jederzeit möglich
- **Datenschutz**:
  - Wer sieht meine Daten? (Nur Kolonnenführer/Admin)
  - Aufbewahrung: 10 Jahre (HGB §257)
  - DSGVO-Rechte: Datenexport, Löschung

### Modul 4: Notizen bearbeiten & Edit-Window (5 Min)
- **Edit-Window**: 7 Tage rückwirkend
- **Was darf geändert werden**: Nur Notizen (nicht Timestamp!)
- **Wie bearbeiten**: Entry auswählen → Edit → Speichern

### Modul 5: Anträge (10 Min)
- **Urlaubsantrag**:
  - Von-Datum, Bis-Datum
  - Mindestvorlaufzeit: 14 Tage (empfohlen)
  - Genehmigung durch Kolonnenführer
- **Krankmeldung**:
  - Sofort erfassen
  - AU-Bescheinigung ab Tag 4 hochladen

### Modul 6: DSGVO-Rechte (5 Min)
- **Datenexport**: /gdpr/export-my-data (JSON/CSV)
- **Account-Löschung**: Pseudonymisierung (Zeiteinträge bleiben 10 Jahre)

---

## 3.2 Kolonnenführer-Zusatzinhalte

### Modul 7: Antrags-Genehmigung (15 Min)
- **Offene Anträge** einsehen
- **Urlaubsantrag prüfen**:
  - Verfügbare Urlaubstage
  - Personalbedarf
- **Genehmigen/Ablehnen**:
  - Bei Ablehnung: Grund angeben (Pflicht)
- **Krankmeldung**: Kenntnisnahme (Auto-Genehmigung)

### Modul 8: Kolonnen-Verwaltung (15 Min)
- **Mitarbeiter zuweisen**
- **Aufträge zuweisen**
- **Zeiterfassung der Kolonne einsehen**

### Modul 9: Reporting (15 Min)
- **Monatliche Auswertung**: Arbeitsstunden, Überstunden
- **Anomalien erkennen**: Fehlende Clock-Outs
- **CSV-Export**: Kolonne exportieren

---

## 3.3 Administrator-Zusatzinhalte

### Modul 10: System-Architektur (30 Min)
- **Frontend**: React PWA (Vercel)
- **Backend**: FastAPI (Railway)
- **Datenbank**: PostgreSQL (PostgreSQL 16)
- **Multi-Tenant-Isolation**: RLS

### Modul 11: Systemkonfiguration (30 Min)
- **Tenant-Settings**:
  - Rundung (keine, 5_min, 15_min, 30_min)
  - Auto-Ausstempelung (aktivieren/deaktivieren)
  - Edit-Window (7 Tage → empfohlen: 2 Tage)
- **Mitarbeiter-Verwaltung**:
  - Erstellen, Bearbeiten, Deaktivieren
  - Rollen zuweisen (Mitarbeiter/Kolonnenführer/Admin)
- **Kolonnen-Verwaltung**

### Modul 12: Audit-Log-Auswertung (30 Min)
- **Was wird geloggt**: Alle Änderungen
- **Audit-Log-Query**:
  ```sql
  SELECT * FROM audit_log
  WHERE tenant_id = 'xxx'
    AND user_id = 'xxx'
  ORDER BY timestamp DESC;
  ```
- **Forensik**: Wer hat was wann geändert?

### Modul 13: DSGVO-Compliance (30 Min)
- **Datenexport** (Art. 15): `/gdpr/export-my-data`
- **Account-Löschung** (Art. 17): Pseudonymisierung
- **GPS-Consent-Management**

### Modul 14: Backup & Restore (30 Min)
- **Backup-Strategie**: Täglich, Monatlich, Jährlich
- **Wiederherstellung**: `pg_restore`
- **Praxis-Test**: Backup abrufen und wiederherstellen

### Modul 15: Incident Response (15 Min)
- **Security-Incidents**: Kategorien (Critical/High/Medium/Low)
- **Response-Prozess**: Eindämmen, Untersuchen, Beheben
- **DSGVO-Meldepflicht**: 72h bei Datenpanne

---

# 4. SCHULUNGSMATERIALIEN

## 4.1 Videos

### Video 1: "TimeStamps Grundlagen" (15 Min)
**Inhalt**:
- Login
- Clock-In/Out
- Pausen
- Notizen bearbeiten

**Plattform**: YouTube (Unlisted)
**Sprachen**: Deutsch, Englisch, Türkisch

---

### Video 2: "GPS-Tracking & Datenschutz" (10 Min)
**Inhalt**:
- GPS-Consent-Dialog
- Warum GPS?
- Widerruf
- DSGVO-Rechte

---

### Video 3: "Antrags-Genehmigung" (Kolonnenführer, 10 Min)
**Inhalt**:
- Offene Anträge
- Genehmigen/Ablehnen
- AU-Bescheinigung prüfen

---

### Video 4: "Systemarchitektur" (Admin, 15 Min)
**Inhalt**:
- Multi-Tenant-Architektur
- RLS-Policies
- Backend/Frontend/Datenbank

---

## 4.2 Handouts (PDF)

### Quick-Start-Guide (Mitarbeiter, 2 Seiten)
**Inhalt**:
- Login-URL: https://zeitralle.de
- Clock-In: Button "KOMMEN" klicken
- Clock-Out: Button "GEHEN" klicken
- Pause: "PAUSE START" → "PAUSE ENDE"
- Support: support@zeitralle.de

---

### Kolonnenführer-Leitfaden (10 Seiten)
**Kapitel**:
1. Mitarbeiter-Funktionen (Wiederholung)
2. Antrags-Genehmigung
3. Kolonnen-Verwaltung
4. Reporting
5. FAQ

---

### Administrator-Handbuch (50 Seiten)
**Kapitel**:
1. System-Architektur
2. Installation & Deployment
3. Systemkonfiguration
4. Multi-Tenant-Verwaltung
5. Audit-Log & Compliance
6. DSGVO-Funktionen
7. Backup & Restore
8. Incident Response
9. Troubleshooting
10. FAQ

---

## 4.3 Demo-Accounts

### Sandbox-Environment
**URL**: https://sandbox.zeitralle.de
**Accounts**:
- **Mitarbeiter**: `demo-user@zeitralle.de` / Passwort: `DemoUser123`
- **Kolonnenführer**: `demo-kf@zeitralle.de` / Passwort: `DemoKF123`
- **Administrator**: `demo-admin@zeitralle.de` / Passwort: `DemoAdmin123`

**Tenant**: `Demo GmbH`
**Hinweis**: Daten werden täglich zurückgesetzt

---

## 4.4 Quiz (Erfolgskontrolle)

### Mitarbeiter-Quiz (10 Fragen)
**Erfolgsquote**: 80% (8/10 richtig)

**Beispielfragen**:
1. **Wie stempeln Sie ein?**
   - [ ] Email an Chef senden
   - [x] Button "KOMMEN" in der App klicken
   - [ ] Anruf beim Büro

2. **Was wird bei Rundung 5_min aus 07:02:30?**
   - [x] 07:00:00
   - [ ] 07:05:00
   - [ ] 07:02:00

3. **GPS-Tracking ist...**
   - [x] Freiwillig (DSGVO-Consent)
   - [ ] Pflicht
   - [ ] Nicht erlaubt

4. **Wie lange können Sie Notizen bearbeiten?**
   - [ ] Unbegrenzt
   - [x] 7 Tage rückwirkend
   - [ ] Nur am selben Tag

5. **Wer sieht Ihre Zeiterfassung?**
   - [ ] Alle Kollegen
   - [x] Kolonnenführer und Admin
   - [ ] Niemand

---

### Kolonnenführer-Quiz (15 Fragen)
**Erfolgsquote**: 80% (12/15 richtig)

**Beispielfragen** (zusätzlich zu Mitarbeiter-Quiz):
6. **Was müssen Sie bei Ablehnung eines Urlaubsantrags angeben?**
   - [ ] Nichts
   - [x] Ablehnungsgrund (Pflichtfeld)
   - [ ] Alternative Termine

7. **Ab wann ist AU-Bescheinigung Pflicht?**
   - [ ] Ab Tag 1
   - [ ] Ab Tag 3
   - [x] Ab Tag 4

8. **Können Sie Zeiteinträge der Kolonne ändern?**
   - [x] Ja, Notiz/Auftrag (7 Tage rückwirkend)
   - [ ] Ja, alles
   - [ ] Nein

---

### Administrator-Quiz (20 Fragen)
**Erfolgsquote**: 90% (18/20 richtig)

**Beispielfragen** (zusätzlich zu KF-Quiz):
9. **Was verhindert Cross-Tenant-Zugriff?**
   - [ ] Backend-Logik
   - [x] Row Level Security (RLS)
   - [ ] Firewall

10. **Wie oft wird täglich Backup erstellt?**
    - [ ] Stündlich
    - [x] Täglich um 03:00 Uhr UTC
    - [ ] Manuell

11. **Was passiert bei DSGVO-Löschung (Art. 17)?**
    - [ ] Alle Daten sofort gelöscht
    - [x] Pseudonymisierung (Zeiteinträge bleiben 10 Jahre)
    - [ ] Nichts (Löschung verweigert)

12. **Innerhalb welcher Frist muss Datenpanne gemeldet werden?**
    - [ ] 24 Stunden
    - [x] 72 Stunden (DSGVO Art. 33)
    - [ ] 7 Tage

---

# 5. ERFOLGSKONTROLLE

## 5.1 Test-Durchführung

### Online-Quiz (Google Forms / Typeform)
- **Zeitlimit**: Keine
- **Versuche**: Max. 3
- **Bestanden**: ≥80% (Mitarbeiter/KF) oder ≥90% (Admin)

### Praxis-Test (Hands-On)
- **Format**: Live-Session mit Trainer
- **Aufgaben**:
  - Mitarbeiter: Clock-In durchführen
  - Kolonnenführer: Urlaubsantrag genehmigen
  - Admin: Backup wiederherstellen

---

## 5.2 Teilnahmebestätigung

### Muster-Zertifikat

```
═══════════════════════════════════════════════════
              TEILNAHMEBESTÄTIGUNG
                  TimeStamps Schulung
═══════════════════════════════════════════════════

Hiermit wird bestätigt, dass

        [Name des Teilnehmers]

am [Datum] erfolgreich an der Schulung

    "[Mitarbeiter/Kolonnenführer/Administrator]-Schulung"

teilgenommen und den Abschlusstest mit [X]% bestanden hat.

Ausgestellt am: [Datum]
Unterschrift Trainer: ________________

═══════════════════════════════════════════════════
```

---

## 5.3 Dokumentation

### Schulungsnachweis (Excel/CSV)
| **Name** | **Rolle** | **Datum** | **Ergebnis** | **Bestanden** | **Zertifikat** |
|----------|-----------|-----------|--------------|---------------|----------------|
| Max Mustermann | Mitarbeiter | 2025-11-20 | 90% | Ja | Cert-001 |
| Anna Schmidt | Kolonnenführer | 2025-11-20 | 86% | Ja | Cert-002 |
| Tom Admin | Administrator | 2025-11-21 | 95% | Ja | Cert-003 |

**Speicherort**: `docs/compliance/schulungsnachweise/`

---

# 6. AUFFRISCHUNGSSCHULUNGEN

## 6.1 Turnus

| **Rolle** | **Auffrischung** | **Dauer** | **Anlass** |
|-----------|------------------|-----------|------------|
| **Mitarbeiter** | Jährlich | 30 Min | Neue Features, DSGVO-Updates |
| **Kolonnenführer** | Jährlich | 60 Min | Neue Features, Compliance |
| **Administrator** | Bei Major-Update | 2 Stunden | System-Updates, Security |

---

## 6.2 Inhalte (Auffrischung)

### Mitarbeiter (30 Min)
- Neue Features (z.B. Offline-Sync)
- DSGVO-Updates
- Häufige Fehler & Best Practices

### Kolonnenführer (60 Min)
- Mitarbeiter-Inhalte
- Neue Reporting-Features
- Compliance-Updates

### Administrator (2 Stunden)
- System-Updates (z.B. neue Datenbank-Version)
- Security-Patches
- Neue DSGVO-Features

---

## 6.3 Automatische Erinnerung

### Email-Erinnerung
**Wann**: 30 Tage vor Ablauf (1 Jahr seit letzter Schulung)

**Betreff**: Auffrischungsschulung TimeStamps fällig

**Body**:
```
Hallo [Name],

Ihre letzte TimeStamps-Schulung liegt nun fast 1 Jahr zurück.
Bitte nehmen Sie an der Auffrischungsschulung teil:

Datum: [Termin]
Dauer: 30 Minuten
Link: https://schulung.zeitralle.de

Viele Grüße,
Personalabteilung
```

---

# 7. SUPPORT & HILFE

## 7.1 FAQ (Frequently Asked Questions)

### Mitarbeiter-FAQ

**F: Ich habe vergessen auszustempeln. Was tun?**
A: Kontaktieren Sie Ihren Kolonnenführer oder Admin. Diese können manuell einen Eintrag nachtragen.

**F: Kann ich meine Zeiterfassung ändern?**
A: Ja, Notizen können Sie 7 Tage rückwirkend ändern. Zeitstempel können NICHT geändert werden.

**F: Ist GPS-Tracking Pflicht?**
A: Nein! GPS-Tracking ist freiwillig und nur mit Ihrer Einwilligung (DSGVO).

**F: Wie kann ich meine Daten exportieren?**
A: Unter "Einstellungen" → "DSGVO" → "Datenexport" (JSON/CSV).

---

### Kolonnenführer-FAQ

**F: Kann ich nachträglich Zeiteinträge für Mitarbeiter erstellen?**
A: Nein, nur Admins können manuelle Einträge erstellen. Sie können aber Notizen/Aufträge bearbeiten.

**F: Wie genehmige ich Urlaubsanträge?**
A: "Anträge" → "Offene Anträge" → Antrag auswählen → "Genehmigen" oder "Ablehnen".

---

### Administrator-FAQ

**F: Wie ändere ich die Rundungsregel?**
A: "Einstellungen" → "Tenant-Settings" → "Rundung" → Auswählen (keine, 5_min, 15_min, 30_min).

**F: Wie stelle ich ein Backup wieder her?**
A: Siehe Administrator-Handbuch Kapitel 7 "Backup & Restore".

**F: Wie bearbeite ich DSGVO-Anfragen?**
A: Siehe Administrator-Handbuch Kapitel 6 "DSGVO-Funktionen".

---

## 7.2 Support-Kanäle

| **Kanal** | **Für** | **Reaktionszeit** |
|-----------|---------|-------------------|
| **Email** | support@zeitralle.de | Alle | 24h (Werktag) |
| **Telefon** | +49 123 456789 | Kritisch | Sofort (08:00-17:00) |
| **Ticket** | https://support.zeitralle.de | Alle | 48h |
| **Chat** | In-App (TODO) | Alle | Echtzeit (KI-Bot) |

---

## 7.3 Eskalation

1. **Level 1**: Personalabteilung (Basis-Support)
2. **Level 2**: IT-Administrator (Technisch)
3. **Level 3**: Entwickler (Bugs, Features)

---

# 8. ZUSAMMENFASSUNG

## 8.1 Schulungsübersicht

| **Rolle** | **Dauer** | **Format** | **Turnus** | **Test** |
|-----------|-----------|------------|------------|----------|
| **Mitarbeiter** | 60 Min | Video + Praxis | Vor Nutzung + Jährlich | 80% |
| **Kolonnenführer** | 90 Min | Präsenz/Online | Vor Rollenzuweisung + Jährlich | 80% |
| **Administrator** | 4 Stunden | Tech-Training | Vor Admin-Rechten + Bei Updates | 90% |

---

## 8.2 Checkliste: Schulung durchgeführt

- [ ] **Mitarbeiter**:
  - [ ] Schulungstermin festgelegt
  - [ ] Teilnehmer eingeladen
  - [ ] Video vorbereitet
  - [ ] Demo-Accounts bereitgestellt
  - [ ] Quiz erstellt (Google Forms)
  - [ ] Schulung durchgeführt
  - [ ] Test absolviert (≥80%)
  - [ ] Teilnahmebestätigung ausgestellt
  - [ ] Nachweis archiviert

- [ ] **Kolonnenführer**: (wie Mitarbeiter)
- [ ] **Administrator**: (wie Mitarbeiter)

---

## 8.3 Nächste Schritte

1. **Schulungsmaterialien erstellen**:
   - Videos produzieren (YouTube)
   - Handouts schreiben (PDF)
   - Quiz erstellen (Google Forms)

2. **Demo-Environment einrichten**:
   - sandbox.zeitralle.de
   - Demo-Accounts anlegen

3. **Schulungen durchführen**:
   - Termine festlegen
   - Teilnehmer einladen
   - Schulungen abhalten

4. **Erfolgskontrolle**:
   - Tests durchführen
   - Zertifikate ausstellen
   - Nachweise archivieren

5. **Auffrischung planen**:
   - Jährliche Termine festlegen
   - Erinnerungen automatisieren

---

**Ende Anhang C: Schulungskonzept**
