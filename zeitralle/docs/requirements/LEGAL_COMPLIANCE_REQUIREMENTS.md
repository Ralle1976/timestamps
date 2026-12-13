# Rechtliche und Compliance-Anforderungen an TimeStamps

**Dokument-ID**: REQ-LEGAL-001
**Version**: 1.0
**Erstellt**: 2025-01-16
**Perspektive**: Compliance / Recht / Betriebsrat
**Status**: Draft zur Freigabe

---

## Inhaltsverzeichnis

1. [EU-Arbeitszeitrichtlinie (2003/88/EG)](#1-eu-arbeitszeitrichtlinie-200388eg)
2. [Deutsches Arbeitszeitgesetz (ArbZG)](#2-deutsches-arbeitszeitgesetz-arbzg)
3. [Mindestlohngesetz (MiLoG)](#3-mindestlohngesetz-milog)
4. [DSGVO und Datenschutz](#4-dsgvo-und-datenschutz)
5. [Betriebsrat und Mitbestimmung](#5-betriebsrat-und-mitbestimmung)
6. [EuGH-Urteil zur Zeiterfassung (2019)](#6-eugh-urteil-zur-zeiterfassung-2019)
7. [Beweissicherung und Audit](#7-beweissicherung-und-audit)
8. [Branchenspezifische Regelungen](#8-branchenspezifische-regelungen)
9. [Internationale Compliance](#9-internationale-compliance)
10. [Technische Compliance-Anforderungen](#10-technische-compliance-anforderungen)
11. [Anforderungs-Traceability-Matrix](#11-anforderungs-traceability-matrix)

---

## 1. EU-Arbeitszeitrichtlinie (2003/88/EG)

Die Richtlinie 2003/88/EG des Europaeischen Parlaments und des Rates vom 4. November 2003 setzt Mindestvorschriften fuer Sicherheit und Gesundheitsschutz bei der Arbeitszeitgestaltung.

### 1.1 Maximale Wochenarbeitszeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EU-001 | Das System MUSS die durchschnittliche Wochenarbeitszeit ueber einen Bezugszeitraum von max. 4 Monaten erfassen und berechnen koennen | Art. 6 lit. b RL 2003/88/EG | MUSS |
| EU-002 | Das System MUSS eine Warnung ausgeben, wenn die durchschnittliche Wochenarbeitszeit 48 Stunden (inkl. Ueberstunden) ueberschreitet | Art. 6 lit. b RL 2003/88/EG | MUSS |
| EU-003 | Das System MUSS Ausgleichszeitraeume von bis zu 6 Monaten (bei Tarifvertrag: 12 Monate) konfigurierbar machen | Art. 16 lit. b, Art. 19 RL 2003/88/EG | SOLL |
| EU-004 | Das System MUSS Opt-Out-Vereinbarungen (Art. 22) separat dokumentieren und die tatsaechliche Arbeitszeit dieser Mitarbeiter erfassen | Art. 22 Abs. 1 lit. c RL 2003/88/EG | SOLL |

### 1.2 Taegliche Ruhezeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EU-005 | Das System MUSS die Ruhezeit zwischen zwei Arbeitstagen berechnen | Art. 3 RL 2003/88/EG | MUSS |
| EU-006 | Das System MUSS eine Warnung ausgeben, wenn die Ruhezeit unter 11 zusammenhaengenden Stunden liegt | Art. 3 RL 2003/88/EG | MUSS |
| EU-007 | Das System MUSS Ausnahmen fuer bestimmte Taetigkeiten (Art. 17) konfigurierbar machen (z.B. Schichtarbeit, Notdienste) | Art. 17 RL 2003/88/EG | SOLL |
| EU-008 | Bei Unterschreitung der Ruhezeit MUSS das System dokumentieren, ob ein gleichwertiger Ausgleichsruhezeitraum gewaehrt wurde | Art. 17 Abs. 2 RL 2003/88/EG | SOLL |

### 1.3 Woechentliche Ruhezeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EU-009 | Das System MUSS pro Siebentageszeitraum mindestens 24 Stunden ununterbrochene Ruhezeit plus 11 Stunden taegliche Ruhezeit (= 35h) berechnen | Art. 5 RL 2003/88/EG | MUSS |
| EU-010 | Das System MUSS alternativ einen 14-Tage-Bezugszeitraum mit 2x24h Mindestruhezeit ermoeglichen | Art. 5 Abs. 2 RL 2003/88/EG | SOLL |
| EU-011 | Das System SOLL Abweichungen bei objektiven, technischen oder arbeitsorganisatorischen Gruenden dokumentieren | Art. 17 Abs. 3 RL 2003/88/EG | SOLL |

### 1.4 Pausenregelungen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EU-012 | Das System MUSS Ruhepausen bei einer Arbeitszeit von mehr als 6 Stunden erfassen | Art. 4 RL 2003/88/EG | MUSS |
| EU-013 | Die Einzelheiten der Pausen (Dauer, Bedingungen) MUESSEN nach nationalem Recht konfigurierbar sein | Art. 4 RL 2003/88/EG | MUSS |

### 1.5 Nachtarbeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EU-014 | Das System MUSS Nachtarbeit identifizieren (Arbeitszeit von mindestens 3 Stunden waehrend der Nachtzeit) | Art. 2 Nr. 4 RL 2003/88/EG | MUSS |
| EU-015 | Das System MUSS die Nachtzeit konfigurierbar machen (mindestens 7 Stunden, die die Zeit von 24:00-05:00 Uhr einschliessen) | Art. 2 Nr. 3 RL 2003/88/EG | MUSS |
| EU-016 | Das System MUSS sicherstellen, dass Nachtarbeiter im Durchschnitt nicht mehr als 8 Stunden pro 24-Stunden-Zeitraum arbeiten | Art. 8 lit. a RL 2003/88/EG | MUSS |
| EU-017 | Das System MUSS bei Nachtarbeit mit besonderen Gefahren oder erheblicher koerperlicher/geistiger Anspannung das 8-Stunden-Limit ohne Durchschnittsberechnung durchsetzen | Art. 8 lit. b RL 2003/88/EG | MUSS |
| EU-018 | Das System SOLL Nachtarbeiter kennzeichnen und deren Gesundheitsueberpruefungen verwalten koennen | Art. 9 RL 2003/88/EG | KANN |

---

## 2. Deutsches Arbeitszeitgesetz (ArbZG)

Das Arbeitszeitgesetz (ArbZG) vom 6. Juni 1994, zuletzt geaendert durch Artikel 6 des Gesetzes vom 22. Dezember 2020 (BGBl. I S. 3334).

### 2.1 Hoechstarbeitszeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AZ-001 | Das System MUSS die werktaegliche Arbeitszeit auf 8 Stunden begrenzen und Ueberschreitungen kennzeichnen | § 3 Satz 1 ArbZG | MUSS |
| AZ-002 | Das System MUSS Verlaengerungen auf bis zu 10 Stunden ermoeglichen, wenn innerhalb von 6 Kalendermonaten oder 24 Wochen ein Durchschnitt von 8 Stunden erreicht wird | § 3 Satz 2 ArbZG | MUSS |
| AZ-003 | Das System MUSS den Ausgleichszeitraum berechnen und anzeigen, ob die durchschnittliche Arbeitszeit eingehalten wird | § 3 Satz 2 ArbZG | MUSS |
| AZ-004 | Das System MUSS bei tarifvertraglichen Abweichungen laengere Ausgleichszeitraeume konfigurierbar machen | § 7 Abs. 1 Nr. 1 ArbZG | SOLL |

### 2.2 Ruhepausen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AZ-005 | Das System MUSS bei einer Arbeitszeit von mehr als 6 bis zu 9 Stunden eine Mindestpause von 30 Minuten erzwingen/warnen | § 4 Satz 1 ArbZG | MUSS |
| AZ-006 | Das System MUSS bei einer Arbeitszeit von mehr als 9 Stunden eine Mindestpause von 45 Minuten erzwingen/warnen | § 4 Satz 1 ArbZG | MUSS |
| AZ-007 | Das System MUSS die Aufteilung der Pausen in Zeitabschnitte von mindestens 15 Minuten unterstuetzen | § 4 Satz 2 ArbZG | MUSS |
| AZ-008 | Das System MUSS sicherstellen, dass laengstens nach 6 Stunden Arbeit eine Pause genommen wird | § 4 Satz 3 ArbZG | MUSS |
| AZ-009 | Das System SOLL bei Schichtbetrieb und Verkehrsbetrieben abweichende Pausenregelungen konfigurierbar machen | § 7 Abs. 1 Nr. 2 ArbZG | SOLL |
| AZ-010 | Bei automatischer Pausenabzugslogik MUSS das System die tatsaechliche Pausenzeit dokumentieren und nicht nur pauschal abziehen | BAG Urteil 5 AZR 517/09 | MUSS |

### 2.3 Ruhezeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AZ-011 | Das System MUSS die Einhaltung der 11-stuendigen ununterbrochenen Ruhezeit nach Beendigung der taeglichen Arbeitszeit ueberwachen | § 5 Abs. 1 ArbZG | MUSS |
| AZ-012 | Das System MUSS Kuerzungen der Ruhezeit in Krankenhaeusern, Pflegeeinrichtungen, Gaststaetten, etc. auf 10 Stunden konfigurierbar machen, wenn ein Ausgleich erfolgt | § 5 Abs. 2 ArbZG | SOLL |
| AZ-013 | Das System MUSS bei Rufbereitschaft die Ruhezeit-Unterbrechung und den erforderlichen Ausgleich dokumentieren | § 5 Abs. 3 ArbZG | MUSS |
| AZ-014 | Das System SOLL den Ausgleich der gekuerzten Ruhezeit durch Verlaengerung einer anderen Ruhezeit nachverfolgen | § 5 Abs. 2 ArbZG | SOLL |

### 2.4 Sonn- und Feiertagsarbeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AZ-015 | Das System MUSS Sonntage und gesetzliche Feiertage kennzeichnen (bundeslandspezifisch) | § 9 Abs. 1 ArbZG | MUSS |
| AZ-016 | Das System MUSS bei Sonntagsarbeit einen Ersatzruhetag innerhalb von 2 Wochen einfordern und nachverfolgen | § 11 Abs. 3 ArbZG | MUSS |
| AZ-017 | Das System MUSS bei Feiertagsarbeit einen Ersatzruhetag innerhalb von 8 Wochen einfordern und nachverfolgen | § 11 Abs. 3 ArbZG | MUSS |
| AZ-018 | Das System MUSS mindestens 15 arbeitsfreie Sonntage im Jahr pro Arbeitnehmer sicherstellen | § 11 Abs. 1 ArbZG | MUSS |
| AZ-019 | Das System MUSS Ausnahmen gemaess § 10 ArbZG (Notdienste, Gaststaetengewerbe, etc.) konfigurierbar machen | § 10 ArbZG | SOLL |

### 2.5 Aufzeichnungspflicht

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AZ-020 | Das System MUSS die ueber 8 Stunden werktaeglich hinausgehende Arbeitszeit dokumentieren | § 16 Abs. 2 ArbZG | MUSS |
| AZ-021 | Das System MUSS Arbeit an Sonn- und Feiertagen vollstaendig dokumentieren | § 16 Abs. 2 ArbZG | MUSS |
| AZ-022 | Das System MUSS diese Aufzeichnungen mindestens 2 Jahre aufbewahren | § 16 Abs. 2 ArbZG | MUSS |
| AZ-023 | Das System MUSS die Aufzeichnungen fuer Aufsichtsbehoerden zugaenglich machen koennen (Export) | § 16 Abs. 2 ArbZG | MUSS |

### 2.6 Sonderregelungen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AZ-024 | Das System MUSS besondere Regelungen fuer jugendliche Arbeitnehmer (JArbSchG) konfigurierbar machen | JArbSchG | SOLL |
| AZ-025 | Das System MUSS Mutterschutzzeiten (Beschaeftigungsverbote, Stillzeiten) beruecksichtigen koennen | MuSchG | SOLL |
| AZ-026 | Das System SOLL schwerbehinderte Menschen von Mehrarbeit freistellen koennen (auf Verlangen) | § 207 SGB IX | SOLL |

---

## 3. Mindestlohngesetz (MiLoG)

Das Gesetz zur Regelung eines allgemeinen Mindestlohns (MiLoG) vom 11. August 2014, zuletzt geaendert durch Artikel 1 des Gesetzes vom 28. Juni 2024 (BGBl. 2024 I Nr. 214).

### 3.1 Dokumentationspflicht

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| ML-001 | Das System MUSS fuer Arbeitnehmer in den in § 2a SchwarzArbG genannten Wirtschaftszweigen Beginn, Ende und Dauer der taeglichen Arbeitszeit aufzeichnen | § 17 Abs. 1 Satz 1 MiLoG | MUSS |
| ML-002 | Das System MUSS die Aufzeichnung spaetestens bis zum Ablauf des siebten auf den Tag der Arbeitsleistung folgenden Kalendertages ermoeglichen | § 17 Abs. 1 Satz 2 MiLoG | MUSS |
| ML-003 | Das System MUSS die Dokumentation fuer geringfuegig Beschaeftigte (§ 8 Abs. 1 SGB IV) sicherstellen | § 17 Abs. 1 Satz 1 MiLoG | MUSS |
| ML-004 | Das System MUSS bei Entleiher-Einsatz die dortige Arbeitszeit dokumentieren | § 17 Abs. 2 MiLoG | SOLL |

### 3.2 Aufbewahrungspflicht

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| ML-005 | Das System MUSS Arbeitszeitaufzeichnungen mindestens 2 Jahre aufbewahren | § 17 Abs. 2 MiLoG | MUSS |
| ML-006 | Das System MUSS die Aufzeichnungen in Deutschland aufbewahren oder auf Verlangen im Inland zugaenglich machen | § 17 Abs. 2 MiLoG | MUSS |
| ML-007 | Das System MUSS die Aufzeichnungen zur Pruefung durch Zollbehoerden bereithalten koennen (lesbar, strukturiert) | § 17 Abs. 2 MiLoG i.V.m. § 2 MiLoDokV | MUSS |

### 3.3 Berechnung und Nachweis

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| ML-008 | Das System SOLL den effektiven Stundenlohn berechnen koennen (Gesamtverguetung / Arbeitsstunden) | § 1 Abs. 2 MiLoG | SOLL |
| ML-009 | Das System SOLL Unterschreitungen des Mindestlohns markieren und warnen | § 20 MiLoG (Bussgeld bis 500.000 EUR) | SOLL |
| ML-010 | Das System MUSS Arbeitszeitkonten so fuehren, dass die Mindestlohn-Compliance nachweisbar bleibt | § 2 Abs. 2 MiLoG | MUSS |

### 3.4 Mindestlohndokumentationsverordnung (MiLoDokV)

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| ML-011 | Das System MUSS bei Vertrauensarbeitszeit die Aufzeichnung auf Beginn und Dauer beschraenken koennen | § 1 Abs. 1 Satz 2 MiLoDokV | SOLL |
| ML-012 | Das System DARF bei Verguetung ueber 4.641 EUR/Monat (brutto) auf detaillierte Aufzeichnung verzichten | § 1 Abs. 1 Satz 1 MiLoDokV | SOLL |

---

## 4. DSGVO und Datenschutz

Verordnung (EU) 2016/679 (DSGVO) sowie Bundesdatenschutzgesetz (BDSG) in der Fassung vom 30. Juni 2017.

### 4.1 Rechtsgrundlage der Verarbeitung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-001 | Das System MUSS die Verarbeitung von Arbeitszeitdaten auf § 26 BDSG (Durchfuehrung Beschaeftigungsverhaeltnis) stuetzen koennen | Art. 6 Abs. 1 lit. b/c DSGVO, § 26 BDSG | MUSS |
| DS-002 | Das System DARF KEINE Einwilligung als Rechtsgrundlage fuer Pflicht-Zeiterfassung verwenden (Freiwilligkeit fehlt im Arbeitsverhaeltnis) | Art. 7 Abs. 4 DSGVO, BAG 1 ABR 14/20 | MUSS |
| DS-003 | Das System MUSS zwischen Pflichtdaten (Arbeitszeit) und optionalen Daten (z.B. GPS) differenzieren | Art. 5 Abs. 1 lit. c DSGVO | MUSS |

### 4.2 Informationspflichten

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-004 | Das System MUSS Mitarbeiter vor erstmaliger Nutzung ueber Zweck, Rechtsgrundlage, Speicherdauer und Empfaenger informieren | Art. 13 DSGVO | MUSS |
| DS-005 | Das System MUSS die Kontaktdaten des Verantwortlichen und ggf. des DSB anzeigen | Art. 13 Abs. 1 lit. a/b DSGVO | MUSS |
| DS-006 | Das System MUSS auf das Beschwerderecht bei der Aufsichtsbehoerde hinweisen | Art. 13 Abs. 2 lit. d DSGVO | MUSS |

### 4.3 Auskunftsrecht

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-007 | Das System MUSS Mitarbeitern Zugang zu ihren eigenen Arbeitszeitdaten gewaehren | Art. 15 DSGVO | MUSS |
| DS-008 | Das System MUSS einen vollstaendigen Datenexport in maschinenlesbarem Format (JSON, CSV) ermoeglichen | Art. 15 Abs. 3 DSGVO, Art. 20 DSGVO | MUSS |
| DS-009 | Das System MUSS Auskunftsanfragen innerhalb eines Monats beantworten koennen (Workflow) | Art. 12 Abs. 3 DSGVO | MUSS |
| DS-010 | Das System MUSS eine Kopie aller verarbeiteten personenbezogenen Daten bereitstellen koennen | Art. 15 Abs. 3 DSGVO | MUSS |

### 4.4 Recht auf Berichtigung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-011 | Das System MUSS Mitarbeitern die Korrektur fehlerhafter Arbeitszeitdaten ermoeglichen | Art. 16 DSGVO | MUSS |
| DS-012 | Das System MUSS Aenderungen im Audit-Log dokumentieren (wer, wann, was) | Art. 5 Abs. 2 DSGVO | MUSS |
| DS-013 | Das System MUSS einen Genehmigungs-Workflow fuer Korrekturen bereitstellen (4-Augen-Prinzip) | Best Practice | SOLL |

### 4.5 Recht auf Loeschung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-014 | Das System MUSS personenbezogene Daten nach Wegfall des Zwecks loeschen | Art. 17 DSGVO | MUSS |
| DS-015 | Das System MUSS gesetzliche Aufbewahrungspflichten (ArbZG: 2J, HGB: 10J) bei Loeschanfragen beruecksichtigen | Art. 17 Abs. 3 lit. b DSGVO | MUSS |
| DS-016 | Das System SOLL statt vollstaendiger Loeschung eine Pseudonymisierung durchfuehren (Compliance vs. Datenschutz) | Art. 4 Nr. 5 DSGVO | SOLL |
| DS-017 | Das System MUSS automatische Loeschung nach 10 Jahren implementieren (HGB § 257) | § 257 HGB, Art. 17 DSGVO | MUSS |

### 4.6 Datenminimierung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-018 | Das System DARF nur Daten erfassen, die fuer Zeiterfassung erforderlich sind (keine ueberfluessigen Felder) | Art. 5 Abs. 1 lit. c DSGVO | MUSS |
| DS-019 | GPS/Standortdaten DUERFEN nur bei betrieblicher Erforderlichkeit und mit separater Rechtsgrundlage erfasst werden | Art. 5 Abs. 1 lit. c DSGVO, § 26 BDSG | MUSS |
| DS-020 | Das System DARF KEINE biometrischen Daten ohne Einwilligung und Erforderlichkeit verarbeiten | Art. 9 Abs. 2 lit. b DSGVO | MUSS |
| DS-021 | Das System SOLL Default-Einstellungen datenschutzfreundlich setzen (Privacy by Default) | Art. 25 Abs. 2 DSGVO | MUSS |

### 4.7 Zweckbindung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-022 | Das System DARF Arbeitszeitdaten nur fuer definierte Zwecke verwenden (Lohnabrechnung, Compliance, Projektabrechnung) | Art. 5 Abs. 1 lit. b DSGVO | MUSS |
| DS-023 | Das System DARF KEINE Leistungsanalyse oder Verhaltenskontrolle auf Basis von Zeitdaten ermoeglichen | § 87 Abs. 1 Nr. 6 BetrVG, Art. 5 DSGVO | MUSS |
| DS-024 | Jede Zweckaenderung erfordert neue Rechtsgrundlage (im System dokumentierbar) | Art. 6 Abs. 4 DSGVO | MUSS |

### 4.8 Aufbewahrungsfristen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-025 | Das System MUSS konfigurierbare Aufbewahrungsfristen pro Datenart unterstuetzen | Art. 5 Abs. 1 lit. e DSGVO | MUSS |
| DS-026 | Zeiterfassungsdaten: Mindestens 2 Jahre (MiLoG), maximal 10 Jahre (HGB) | § 17 MiLoG, § 257 HGB | MUSS |
| DS-027 | Das System MUSS nach Ablauf der Frist automatisch pseudonymisieren/loeschen | Art. 5 Abs. 1 lit. e DSGVO | MUSS |
| DS-028 | Das System MUSS die Fristen dokumentieren und revisionssicher nachweisen | Art. 5 Abs. 2 DSGVO | MUSS |

### 4.9 Technisch-organisatorische Massnahmen (TOMs)

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-029 | Das System MUSS Verschluesselung bei Uebertragung (TLS 1.2+) und Speicherung implementieren | Art. 32 Abs. 1 lit. a DSGVO | MUSS |
| DS-030 | Das System MUSS Zugriffskontrollen mit Rollen-basiertem Berechtigungskonzept implementieren | Art. 32 Abs. 1 lit. b DSGVO | MUSS |
| DS-031 | Das System MUSS Mandantentrennung (Multi-Tenant-Isolation) sicherstellen | Art. 32 DSGVO | MUSS |
| DS-032 | Das System MUSS regelmaessige Backups mit Wiederherstellbarkeit implementieren | Art. 32 Abs. 1 lit. c DSGVO | MUSS |
| DS-033 | Das System MUSS Verfahren zur regelmaessigen Ueberpruefung der Sicherheit haben | Art. 32 Abs. 1 lit. d DSGVO | MUSS |

### 4.10 Auftragsverarbeitung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-034 | Der Systembetreiber (SaaS) MUSS einen Auftragsverarbeitungsvertrag (AVV) mit jedem Kunden abschliessen | Art. 28 DSGVO | MUSS |
| DS-035 | Unterauftragsverarbeiter (PostgreSQL 16, Railway, Vercel) MUESSEN vertraglich gebunden sein | Art. 28 Abs. 4 DSGVO | MUSS |
| DS-036 | Datenverarbeitung MUSS in der EU/EWR erfolgen oder SCCs/Angemessenheitsbeschluss vorliegen | Art. 44-49 DSGVO | MUSS |

### 4.11 Datenschutz-Folgenabschaetzung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| DS-037 | Eine DSFA SOLL durchgefuehrt werden bei systematischer Ueberwachung (GPS, biometrisch) | Art. 35 Abs. 3 lit. c DSGVO | SOLL |
| DS-038 | Bei reiner Zeiterfassung ohne Ueberwachungsfunktionen ist DSFA nicht zwingend erforderlich | DSK Positivliste | INFO |

---

## 5. Betriebsrat und Mitbestimmung

Betriebsverfassungsgesetz (BetrVG) in der Fassung der Bekanntmachung vom 25. September 2001, zuletzt geaendert durch Artikel 6 des Gesetzes vom 20. Mai 2020.

### 5.1 Mitbestimmung bei technischen Einrichtungen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| BR-001 | Die Einfuehrung des Systems BEDARF der Zustimmung des Betriebsrats (erzwingbare Mitbestimmung) | § 87 Abs. 1 Nr. 6 BetrVG | MUSS |
| BR-002 | Das System DARF KEINE Funktionen zur Leistungs- oder Verhaltensüberwachung ohne BR-Zustimmung enthalten | § 87 Abs. 1 Nr. 6 BetrVG | MUSS |
| BR-003 | Das System MUSS eine Betriebsvereinbarung als Konfigurationsgrundlage unterstuetzen (Regeln exportierbar) | § 77 BetrVG | MUSS |
| BR-004 | Das System SOLL Aenderungen an Ueberwachungsparametern dem BR anzeigen koennen | § 80 Abs. 1 Nr. 1 BetrVG | SOLL |

### 5.2 Keine Leistungsueberwachung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| BR-005 | Das System DARF KEINE automatisierten Leistungsbewertungen auf Basis von Zeitdaten erstellen | § 87 Abs. 1 Nr. 6 BetrVG | MUSS |
| BR-006 | Das System DARF KEINE Rankings oder Vergleiche zwischen Mitarbeitern basierend auf Arbeitszeit anzeigen | § 75 Abs. 2 BetrVG | MUSS |
| BR-007 | Reporting-Funktionen MUESSEN aggregiert sein (keine Einzelauswertung ohne Einwilligung) | BAG 1 ABR 7/83 | MUSS |
| BR-008 | GPS-Tracking DARF NICHT zur Bewegungsprofilierung genutzt werden | § 87 Abs. 1 Nr. 6 BetrVG, BAG 1 ABR 16/17 | MUSS |

### 5.3 Einsichtsrechte

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| BR-009 | Der Betriebsrat MUSS auf Verlangen Zugang zu anonymisierten/aggregierten Arbeitszeitauswertungen erhalten | § 80 Abs. 2 BetrVG | MUSS |
| BR-010 | Das System SOLL einen BR-Zugang mit eingeschraenkten Rechten (nur Statistiken, keine Einzeldaten) ermoeglichen | § 80 Abs. 2 BetrVG | SOLL |
| BR-011 | Das System MUSS Ueberstundenstatistiken und Pausenverletzungen aggregiert bereitstellen | § 80 Abs. 1 Nr. 1 BetrVG | MUSS |
| BR-012 | Bei Einzelfallpruefung MUSS der betroffene Mitarbeiter informiert werden | § 83 BetrVG | MUSS |

### 5.4 Schutz der Persoenlichkeitsrechte

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| BR-013 | Das System MUSS die freie Entfaltung der Persoenlichkeit der Arbeitnehmer wahren | § 75 Abs. 2 BetrVG | MUSS |
| BR-014 | Das System DARF KEINE permanente Ueberwachung ermoeglichen (z.B. Live-Tracking ohne Anlass) | BAG 1 ABR 16/17, Art. 1 GG | MUSS |
| BR-015 | Das System MUSS eine Unterscheidung zwischen Anwesenheits- und Taetigkeitskontrolle ermoeglichen | BAG 1 ABR 7/83 | SOLL |

### 5.5 Betriebsvereinbarung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| BR-016 | Das System SOLL eine Muster-Betriebsvereinbarung als Vorlage bereitstellen | Best Practice | SOLL |
| BR-017 | Das System MUSS alle in der BV festgelegten Parameter konfigurierbar machen (Rundung, Pausen, etc.) | § 77 BetrVG | MUSS |
| BR-018 | Das System SOLL Aenderungen an BV-relevanten Einstellungen protokollieren | § 77 Abs. 6 BetrVG | SOLL |

---

## 6. EuGH-Urteil zur Zeiterfassung (2019)

EuGH, Urteil vom 14. Mai 2019, Rs. C-55/18 (CCOO gegen Deutsche Bank SAE).

### 6.1 Pflicht zur Arbeitszeiterfassung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EG-001 | Das System MUSS ein objektives System zur Messung der taeglichen Arbeitszeit jedes Arbeitnehmers bereitstellen | EuGH C-55/18, Rn. 60 | MUSS |
| EG-002 | Das System MUSS verlaesslich sein (keine nachtraegliche Manipulation ohne Nachweis) | EuGH C-55/18, Rn. 60 | MUSS |
| EG-003 | Das System MUSS zugaenglich sein (Arbeitnehmer muessen auf eigene Daten zugreifen koennen) | EuGH C-55/18, Rn. 60 | MUSS |
| EG-004 | Das System MUSS die Einhaltung von Hoechstarbeitszeiten, Ruhezeiten und Pausen nachvollziehbar machen | EuGH C-55/18, Rn. 47 | MUSS |

### 6.2 Nationale Umsetzung (Deutschland)

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EG-005 | Das System MUSS die BAG-Entscheidung (1 ABR 22/21) beruecksichtigen: Arbeitgeber sind JETZT zur Zeiterfassung verpflichtet | BAG 1 ABR 22/21 (13.09.2022) | MUSS |
| EG-006 | Das System MUSS die vollstaendige Arbeitszeit erfassen (nicht nur Ueberstunden) | BAG 1 ABR 22/21 | MUSS |
| EG-007 | Das System MUSS auch bei Vertrauensarbeitszeit die Erfassung ermoeglichen | BAG 1 ABR 22/21 | MUSS |
| EG-008 | Das System SOLL mobile Erfassung (Aussendienst) unterstuetzen | Praktische Anforderung | SOLL |

### 6.3 Erwartete Gesetzesaenderungen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EG-009 | Das System SOLLTE auf zu erwartende Aenderungen im ArbZG vorbereitet sein (Referentenentwurf BMAS) | ArbZG-Reform (erwartet) | INFO |
| EG-010 | Das System SOLLTE elektronische Erfassung als Standard vorsehen | ArbZG-E § 16 Abs. 2 (Entwurf) | INFO |
| EG-011 | Das System SOLLTE eine taggleiche Aufzeichnung ermoeglichen | ArbZG-E § 16 Abs. 2 (Entwurf) | SOLL |

---

## 7. Beweissicherung und Audit

### 7.1 Manipulationssicherheit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AU-001 | Das System MUSS nachtraegliche Aenderungen an Zeitbuchungen nachvollziehbar protokollieren | GoBD, AO § 147, EuGH C-55/18 | MUSS |
| AU-002 | Das System DARF KEINE physische Loeschung von Zeitbuchungen ohne Audit-Eintrag ermoeglichen | GoBD Tz. 58-63 | MUSS |
| AU-003 | Das System MUSS Stornobuchungen statt Loeschungen verwenden (Originaldaten bleiben erhalten) | GoBD Tz. 63 | MUSS |
| AU-004 | Das System MUSS Zeitstempel aller Aenderungen serverseitig und manipulationssicher erfassen | GoBD Tz. 107 | MUSS |

### 7.2 Audit-Trail

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AU-005 | Das System MUSS einen lueckenlosen Audit-Trail aller Datenoperationen fuehren | GoBD Tz. 108 | MUSS |
| AU-006 | Der Audit-Trail MUSS enthalten: Zeitstempel, Benutzer-ID, Aktion, Alt-Wert, Neu-Wert, IP-Adresse | Best Practice, GoBD | MUSS |
| AU-007 | Der Audit-Trail DARF NICHT editierbar sein (Append-Only-Struktur) | GoBD Tz. 109 | MUSS |
| AU-008 | Das System MUSS Audit-Daten mindestens 10 Jahre aufbewahren | § 257 Abs. 4 HGB, § 147 Abs. 3 AO | MUSS |
| AU-009 | Das System SOLL Audit-Trail-Exporte fuer Wirtschaftspruefer bereitstellen | Best Practice | SOLL |

### 7.3 Unveraenderlichkeit von Buchungen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AU-010 | Original-Zeitbuchungen DUERFEN NICHT ueberschrieben werden (Immutability) | GoBD Tz. 58 | MUSS |
| AU-011 | Korrekturen MUESSEN als separate Buchungen mit Verweis auf Original erfolgen | GoBD Tz. 63 | MUSS |
| AU-012 | Das System MUSS den Korrekturgrund dokumentieren | Best Practice | SOLL |
| AU-013 | Das System MUSS ein 4-Augen-Prinzip fuer rueckwirkende Aenderungen ermoeglichen | Best Practice, Compliance | SOLL |

### 7.4 Elektronische Signatur (optional)

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AU-014 | Das System KANN elektronische Signaturen fuer Zeitnachweise unterstuetzen | eIDAS-VO | KANN |
| AU-015 | Bei Signaturen MUESSEN die Anforderungen der eIDAS-VO eingehalten werden | VO (EU) Nr. 910/2014 | KANN |
| AU-016 | Das System KANN qualifizierte Zeitstempel fuer kritische Nachweise verwenden | Art. 41 eIDAS-VO | KANN |

### 7.5 Archivierung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AU-017 | Das System MUSS Zeiterfassungsdaten revisionssicher archivieren | GoBD, § 257 HGB | MUSS |
| AU-018 | Das System MUSS Daten in lesbarem Format waehrend der gesamten Aufbewahrungsfrist vorhalten | § 257 Abs. 3 HGB | MUSS |
| AU-019 | Das System MUSS maschinelle Auswertbarkeit waehrend der Aufbewahrungsfrist gewaehrleisten | GoBD Tz. 124 | MUSS |
| AU-020 | Das System SOLL eine Migration auf Nachfolgesysteme ohne Datenverlust ermoeglichen | Best Practice | SOLL |

---

## 8. Branchenspezifische Regelungen

### 8.1 Baugewerbe

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| BA-001 | Das System MUSS im Baugewerbe Beginn, Ende und Dauer der taeglichen Arbeitszeit aufzeichnen | § 17 MiLoG, § 2a SchwarzArbG | MUSS |
| BA-002 | Das System MUSS Baustellenzuordnung pro Zeitbuchung ermoeglichen | Praktische Anforderung | SOLL |
| BA-003 | Das System SOLL Mindestloehne nach Bau-Tarifvertrag (TV Mindestlohn Bau) pruefen koennen | § 5 TVG i.V.m. AEntG | SOLL |
| BA-004 | Das System MUSS Dokumentation fuer Zollpruefungen (FKS) bereithalten | SchwarzArbG | MUSS |

### 8.2 Gastronomie und Hotellerie

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| GA-001 | Das System MUSS im Gastgewerbe die taegliche Arbeitszeit dokumentieren | § 17 MiLoG, § 2a SchwarzArbG | MUSS |
| GA-002 | Das System MUSS geteilte Dienste (Teildienste) abbilden koennen | § 4 ArbZG | SOLL |
| GA-003 | Das System MUSS Sonntagsarbeit und Ersatzruhetage verwalten | § 9, § 11 ArbZG | MUSS |
| GA-004 | Das System SOLL abweichende Ruhezeiten (10h statt 11h) konfigurierbar machen | § 5 Abs. 2 ArbZG | SOLL |
| GA-005 | Das System MUSS Trinkgelddokumentation ermöglichen (steuerrechtlich relevant) | Best Practice | KANN |

### 8.3 Pflegebranche

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| PF-001 | Das System MUSS Arbeitszeiten in Pflegeeinrichtungen dokumentieren | § 17 MiLoG, § 2a SchwarzArbG | MUSS |
| PF-002 | Das System MUSS Bereitschaftsdienste und Rufdienste separat erfassen | § 7 Abs. 1 Nr. 1a ArbZG | MUSS |
| PF-003 | Das System MUSS Nacht- und Wechselschichten korrekt abbilden | § 6 ArbZG | MUSS |
| PF-004 | Das System SOLL verkuerzte Ruhezeiten (10h) mit Ausgleich konfigurierbar machen | § 5 Abs. 2 ArbZG | SOLL |
| PF-005 | Das System SOLL Pflegemindestlohn-Konformitaet pruefen | PflegeArbbV | SOLL |

### 8.4 Transport und Logistik

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| TL-001 | Das System MUSS Fahrpersonalvorschriften (VO (EG) 561/2006) beruecksichtigen koennen | VO (EG) Nr. 561/2006 | SOLL |
| TL-002 | Das System SOLL mit digitalen Tachographen-Daten synchronisierbar sein | VO (EU) Nr. 165/2014 | KANN |
| TL-003 | Das System MUSS Lenkzeiten (max. 9h/Tag, 2x/Woche 10h) ueberwachen koennen | Art. 6 VO (EG) 561/2006 | SOLL |
| TL-004 | Das System MUSS Fahrtunterbrechungen (45 Min nach 4,5h Lenkzeit) erfassen | Art. 7 VO (EG) 561/2006 | SOLL |
| TL-005 | Das System MUSS woechentliche Ruhezeiten (45h/Woche) ueberwachen | Art. 8 VO (EG) 561/2006 | SOLL |
| TL-006 | Das System MUSS Arbeitszeitnachweise fuer Behoerdenpruefungen exportieren | Art. 10 VO (EG) 561/2006 | SOLL |

### 8.5 Gebaeuereinigung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| GR-001 | Das System MUSS Arbeitszeiten in der Gebauedereinigung dokumentieren | § 17 MiLoG, § 2a SchwarzArbG | MUSS |
| GR-002 | Das System MUSS mehrere Einsatzorte pro Tag abbilden koennen | Praktische Anforderung | SOLL |
| GR-003 | Das System SOLL Branchenmindestlohn (Rahmen-TV Gebauedereinigung) pruefen | AEntG, TV Mindestlohn | SOLL |

### 8.6 Zeitarbeit / Arbeitnehmuerueberlassung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| ZA-001 | Das System MUSS Einsatzzeiten bei Entleihern separat dokumentieren | § 17 MiLoG, AUeG | MUSS |
| ZA-002 | Das System MUSS Entleiher-Zuordnung pro Zeitbuchung ermoeglichen | AUeG | MUSS |
| ZA-003 | Das System MUSS Equal-Pay-Nachweise unterstuetzen (Vergleich Stammarbeitnehmer) | § 8 AUeG | SOLL |

---

## 9. Internationale Compliance

### 9.1 Oesterreich

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| AT-001 | Das System MUSS oesterreichisches Arbeitszeitgesetz (AZG) konfigurierbar machen | AZG (OEsterreich) | SOLL |
| AT-002 | Das System MUSS 10h/Tag und 50h/Woche Regelarbeitszeit unterstuetzen | § 2 AZG | SOLL |
| AT-003 | Das System MUSS Hoechstarbeitszeit von 12h/Tag und 60h/Woche (Ausnahme) konfigurieren | § 9 AZG (12h-Regelung) | SOLL |
| AT-004 | Das System MUSS 11h taegliche Ruhezeit und 36h woechentliche Ruhezeit ueberwachen | § 12 AZG | SOLL |
| AT-005 | Das System MUSS oesterreichische Feiertage (bundeslandspezifisch) kennen | FeiertagsruheG | SOLL |

### 9.2 Schweiz

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| CH-001 | Das System MUSS Schweizer Arbeitsgesetz (ArG) konfigurierbar machen | ArG (Schweiz) | SOLL |
| CH-002 | Das System MUSS 45h/Woche (Industrie/Buero) bzw. 50h/Woche (andere) als Standard unterstuetzen | Art. 9 ArG | SOLL |
| CH-003 | Das System MUSS Hoechstarbeitszeit von 14h/Tag unterstuetzen | Art. 9 ArG | SOLL |
| CH-004 | Das System MUSS Aufzeichnungspflicht nach Art. 46 ArV (Verordnung) umsetzen | Art. 46 ArGV 1 | SOLL |
| CH-005 | Das System MUSS Schweizer Feiertage (kantonsspezifisch) kennen | Kantonale Regelungen | SOLL |
| CH-006 | Das System MUSS vereinfachte Erfassung bei Vertrauensarbeitszeit (Art. 73a ArGV 1) ermoeglichen | Art. 73a ArGV 1 | SOLL |

### 9.3 Andere EU-Laender (Mindestanforderungen)

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| EU-INT-001 | Das System SOLLTE nationale Arbeitszeitgesetze anderer EU-Laender konfigurierbar machen | EU-Richtlinie 2003/88/EG | KANN |
| EU-INT-002 | Das System MUSS Feiertage pro Land/Region konfigurierbar machen | Nationale Regelungen | SOLL |
| EU-INT-003 | Das System SOLL mehrere Zeitzonen unterstuetzen | Praktische Anforderung | SOLL |
| EU-INT-004 | Das System SOLL Mehrsprachigkeit unterstuetzen (mind. DE, EN, FR) | Praktische Anforderung | SOLL |

---

## 10. Technische Compliance-Anforderungen

### 10.1 Server-Standort und Datenresidenz

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| TC-001 | Primaerdaten MUESSEN in der EU/EWR gespeichert werden | Art. 44 ff. DSGVO | MUSS |
| TC-002 | Bei Drittlandtransfers MUESSEN SCCs oder Angemessenheitsbeschluesse vorliegen | Art. 46 DSGVO | MUSS |
| TC-003 | Das System SOLL Datenresidenz pro Mandant konfigurierbar machen | Best Practice | KANN |

### 10.2 Authentifizierung und Autorisierung

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| TC-004 | Das System MUSS sichere Authentifizierung implementieren (Passwortrichtlinien, MFA-Option) | Art. 32 DSGVO | MUSS |
| TC-005 | Das System MUSS Sitzungs-Timeout implementieren (max. 30 Min Inaktivitaet) | Best Practice | MUSS |
| TC-006 | Das System MUSS Rollen-basierte Zugriffssteuerung (RBAC) implementieren | Art. 32 DSGVO | MUSS |
| TC-007 | Das System MUSS Mandantentrennung auf Datenbankebene (Row Level Security) sicherstellen | Art. 32 DSGVO | MUSS |

### 10.3 Verfuegbarkeit

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| TC-008 | Das System SOLL 99% Verfuegbarkeit gewaehrleisten | SLA-Anforderung | SOLL |
| TC-009 | Das System MUSS Offline-Faehigkeit (PWA) fuer mobile Erfassung bieten | Praktische Anforderung | SOLL |
| TC-010 | Das System MUSS bei Wiederverbindung Offline-Daten synchronisieren | Praktische Anforderung | SOLL |

### 10.4 Schnittstellen

| Req-ID | Anforderung | Rechtsgrundlage | Prioritaet |
|--------|-------------|-----------------|------------|
| TC-011 | Das System MUSS einen Export in Lohnabrechnungssoftware ermoeglichen (DATEV, Lexware, etc.) | Praktische Anforderung | MUSS |
| TC-012 | Das System SOLL eine API fuer Drittintegration bereitstellen | Praktische Anforderung | SOLL |
| TC-013 | Das System MUSS Daten in standardisierten Formaten exportieren (CSV, JSON, XML) | Art. 20 DSGVO | MUSS |

---

## 11. Anforderungs-Traceability-Matrix

### 11.1 Zusammenfassung nach Kategorie

| Kategorie | MUSS | SOLL | KANN | INFO | Gesamt |
|-----------|------|------|------|------|--------|
| EU-Arbeitszeitrichtlinie | 11 | 7 | 1 | 0 | 19 |
| Deutsches ArbZG | 18 | 8 | 0 | 0 | 26 |
| Mindestlohngesetz | 8 | 4 | 0 | 0 | 12 |
| DSGVO/Datenschutz | 26 | 7 | 0 | 1 | 34 |
| Betriebsrat | 10 | 8 | 0 | 0 | 18 |
| EuGH-Urteil | 7 | 2 | 0 | 2 | 11 |
| Beweissicherung | 14 | 3 | 3 | 0 | 20 |
| Branchenspezifisch | 8 | 16 | 3 | 0 | 27 |
| International | 2 | 16 | 2 | 0 | 20 |
| Technisch | 8 | 5 | 1 | 0 | 14 |
| **GESAMT** | **112** | **76** | **10** | **3** | **201** |

### 11.2 Kritische Anforderungen (Quick Reference)

Die folgenden Anforderungen sind geschaeftskritisch und muessen VOR Go-Live erfuellt sein:

1. **AZ-020/AZ-022**: Aufzeichnung und 2-Jahres-Aufbewahrung (Bussgeld bis 30.000 EUR)
2. **ML-001/ML-005**: MiLoG-Dokumentation (Bussgeld bis 500.000 EUR)
3. **DS-029/DS-030**: Verschluesselung und Zugriffsschutz (DSGVO-Bussgeld bis 20 Mio EUR)
4. **BR-001**: Betriebsrats-Zustimmung (Unterlassungsanspruch)
5. **AU-001/AU-007**: Audit-Trail (Beweissicherung vor Gericht)
6. **EG-001/EG-002**: Objektives, verlaessliches System (EuGH-Pflicht)

### 11.3 Bussgeld-Risiko-Matrix

| Verstoss | Max. Bussgeld | Rechtsgrundlage |
|----------|---------------|-----------------|
| ArbZG-Verstoss | 30.000 EUR | § 22 ArbZG |
| MiLoG-Verstoss | 500.000 EUR | § 21 MiLoG |
| DSGVO-Verstoss | 20 Mio EUR oder 4% Jahresumsatz | Art. 83 DSGVO |
| SchwarzArbG-Verstoss | 500.000 EUR | § 8 SchwarzArbG |
| BetrVG-Verstoss | Unterlassung + Schadensersatz | § 23 BetrVG |

---

## Anhang

### A. Abkuerzungsverzeichnis

| Abkuerzung | Bedeutung |
|------------|-----------|
| ArbZG | Arbeitszeitgesetz |
| AVV | Auftragsverarbeitungsvertrag |
| BAG | Bundesarbeitsgericht |
| BDSG | Bundesdatenschutzgesetz |
| BetrVG | Betriebsverfassungsgesetz |
| BR | Betriebsrat |
| DSFA | Datenschutz-Folgenabschaetzung |
| DSGVO | Datenschutz-Grundverordnung |
| EuGH | Europaeischer Gerichtshof |
| FKS | Finanzkontrolle Schwarzarbeit |
| GoBD | Grundsaetze ordnungsmaessiger Buchfuehrung und Dokumentation |
| HGB | Handelsgesetzbuch |
| MiLoG | Mindestlohngesetz |
| RLS | Row Level Security |
| SCC | Standard Contractual Clauses |
| TOM | Technisch-organisatorische Massnahme |

### B. Relevante Rechtsprechung

1. **EuGH C-55/18 (14.05.2019)**: Pflicht zur Arbeitszeiterfassung
2. **BAG 1 ABR 22/21 (13.09.2022)**: Arbeitgeber-Pflicht zur Zeiterfassung in Deutschland
3. **BAG 1 ABR 16/17 (25.04.2017)**: GPS-Ueberwachung und Mitbestimmung
4. **BAG 1 ABR 7/83 (06.12.1983)**: Grenzen der technischen Ueberwachung
5. **BAG 5 AZR 517/09 (16.05.2012)**: Pausenabzug nur bei tatsaechlicher Pause

### C. Referenz-Dokumente

- EU-Richtlinie 2003/88/EG (Arbeitszeitrichtlinie)
- Arbeitszeitgesetz (ArbZG)
- Mindestlohngesetz (MiLoG)
- Verordnung (EU) 2016/679 (DSGVO)
- Bundesdatenschutzgesetz (BDSG)
- Betriebsverfassungsgesetz (BetrVG)
- GoBD (BMF-Schreiben vom 28.11.2019)
- BMAS-Referentenentwurf ArbZG-Reform (Stand: 2023)

---

**Dokumenten-Historie**

| Version | Datum | Autor | Aenderung |
|---------|-------|-------|-----------|
| 1.0 | 2025-01-16 | Requirements-Analyst (Compliance) | Initiale Erstellung |

---

*Dieses Dokument ersetzt keine Rechtsberatung. Bei Unklarheiten ist juristische Fachberatung einzuholen.*
