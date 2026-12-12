# TECHNISCHE SPEZIFIKATION: JArbSchG-Konformität für Zeiterfassungssystem

**Dokument-ID**: TECH-JARBSCHG-001  
**Version**: 1.0  
**Erstellt**: 2025-11-23  
**Status**: Technische Spezifikation  
**Gültig für**: Jugendarbeitsschutzgesetz (JArbSchG)  

---

## Übersicht

Diese technische Spezifikation definiert die Implementierungsanforderungen für die JArbSchG-Konformität in einem Zeiterfassungssystem. Die Anforderungen sind nach Priorität geordnet und mit den entsprechenden Paragraphen des Jugendarbeitsschutzgesetzes verknüpft.

---

## 1. Altersgruppen-Definition

### JA-001 MUSS: Altersbasierte Klassifizierung
**Beschreibung**: Das System MUSS Mitarbeiter automatisch in JArbSchG-relevante Altersgruppen klassifizieren:  
- **Kinder**: unter 15 Jahre (§ 5 Abs. 1)  
- **Jugendliche**: 15-17 Jahre (§ 2 Abs. 1)  
- **Volljährige**: 18+ Jahre (nicht mehr JArbSchG-relevant)  
**Paragraf**: § 2 Abs. 1 JArbSchG

### JA-002 MUSS: Vollzeitschulpflicht-Prüfung
**Beschreibung**: Das System MUSS zusätzlich zur Altersprüfung die Vollzeitschulpflicht berücksichtigen und Kinder/Jugendliche mit Vollzeitschulpflicht gesondert kennzeichnen.  
**Paragraf**: § 2 Abs. 3 JArbSchG

### JA-003 SOLL: Automatische Altersaktualisierung
**Beschreibung**: Das System SOLL bei Vollendung des 18. Lebensjahres automatisch die JArbSchG-Restriktionen aufheben und den Mitarbeiter als volljährig markieren.  
**Paragraf**: § 2 Abs. 1 JArbSchG

---

## 2. Arbeitszeitgrenzen

### JA-004 MUSS: Maximale Tagesarbeitszeit 8 Stunden
**Beschreibung**: Das System MUSS sicherstellen, dass Jugendliche nicht mehr als 8 Stunden täglich arbeiten. Bei Überschreitung muss eine harte Blockierung erfolgen.  
**Paragraf**: § 8 Abs. 1 Satz 1 JArbSchG

### JA-005 MUSS: Maximale Wochenarbeitszeit 40 Stunden
**Beschreibung**: Das System MUSS die wöchentliche Arbeitszeit auf 40 Stunden begrenzen und über einen Zeitraum von 4 Wochen berechnen.  
**Paragraf**: § 8 Abs. 1 Satz 1 JArbSchG

### JA-006 MUSS: Arbeitszeitfenster 6:00-20:00 Uhr
**Beschreibung**: Das System MUSS sicherstellen, dass Jugendliche nur zwischen 6:00 und 20:00 Uhr beschäftigt werden (Standardregelung).  
**Paragraf**: § 14 Abs. 1 JArbSchG

### JA-007 SOLL: Ausnahmen Arbeitszeitfenster konfigurierbar
**Beschreibung**: Das System SOLL Ausnahmen für das Arbeitszeitfenster konfigurierbar machen (z.B. Gaststätten bis 22:00, mehrschichtige Betriebe bis 23:00).  
**Paragraf**: § 14 Abs. 2-5 JArbSchG

### JA-008 MUSS: Berufsschultag-Prüfung
**Beschreibung**: Das System MUSS bei Berufsschulbeginn vor 9:00 Uhr die Beschäftigung am Vortag spätestens um 20:00 Uhr beenden.  
**Paragraf**: § 14 Abs. 4 JArbSchG

---

## 3. Pausenregelungen

### JA-009 MUSS: Pause bei 4,5-6 Stunden Arbeitszeit
**Beschreibung**: Das System MUSS bei Arbeitszeiten von mehr als 4,5 bis zu 6 Stunden eine Pause von mindestens 30 Minuten erzwingen.  
**Paragraf**: § 11 Abs. 1 JArbSchG

### JA-010 MUSS: Pause bei über 6 Stunden Arbeitszeit
**Beschreibung**: Das System MUSS bei Arbeitszeiten über 6 Stunden eine Pause von mindestens 60 Minuten erzwingen (aufteilbar in 30+30 Minuten).  
**Paragraf**: § 11 Abs. 1 JArbSchG

### JA-011 MUSS: Keine Arbeit über 4,5 Stunden ohne Pause
**Beschreibung**: Das System MUSS verhindern, dass Jugendliche länger als 4,5 Stunden hintereinander ohne Pause beschäftigt werden.  
**Paragraf**: § 11 Abs. 1 JArbSchG

### JA-012 SOLL: Pausenzeit-Flexibilität
**Beschreibung**: Das System SOLL ermöglichen, dass Pausen in Zeitabschnitten von mindestens 15 Minuten aufgeteilt werden können.  
**Paragraf**: § 11 Abs. 2 JArbSchG

---

## 4. Nachtarbeitsverbot

### JA-013 MUSS: Nachtarbeitsverbot 20:00-6:00 Uhr
**Beschreibung**: Das System MUSS standardmäßig jede Beschäftigung von Jugendlichen zwischen 20:00 und 6:00 Uhr blockieren.  
**Paragraf**: § 14 Abs. 1 JArbSchG

### JA-014 SOLL: Ausnahmen Nachtarbeit konfigurierbar
**Beschreibung**: Das System SOLL Ausnahmen für bestimmte Branchen (Gaststätten, Landwirtschaft, Bäckereien) konfigurierbar machen.  
**Paragraf**: § 14 Abs. 2-3 JArbSchG

### JA-015 MUSS: Mindestfreizeit nach Nachtarbeit
**Beschreibung**: Das System MUSS nach Beendigung von Nachtarbeit eine ununterbrochene Freizeit von mindestens 14 Stunden sicherstellen.  
**Paragraf**: § 14 Abs. 7 JArbSchG

---

## 5. Sonn- und Feiertagsverbot

### JA-016 MUSS: Sonntagsarbeitsverbot
**Beschreibung**: Das System MUSS grundsätzlich jede Beschäftigung von Jugendlichen an Sonntagen blockieren.  
**Paragraf**: § 17 Abs. 1 JArbSchG

### JA-017 MUSS: Feiertagsarbeitsverbot
**Beschreibung**: Das System MUSS jede Beschäftigung von Jugendlichen an gesetzlichen Feiertagen blockieren.  
**Paragraf**: § 18 Abs. 1 JArbSchG

### JA-018 SOLL: Ausnahmen Sonntagsarbeit konfigurierbar
**Beschreibung**: Das System SOLL Ausnahmen für bestimmte Branchen (z.B. Gaststätten, Kultureinrichtungen) konfigurierbar machen.  
**Paragraf**: § 17 Abs. 2-3 JArbSchG

### JA-019 MUSS: Ersatzruhetag bei Sonntagsarbeit
**Beschreibung**: Das System MUSS bei genehmigter Sonntagsarbeit einen Ersatzruhetag innerhalb von 2 Wochen verlangen und dokumentieren.  
**Paragraf**: § 17 Abs. 3 JArbSchG

---

## 6. Systemvalidierungen und Warnungen

### JA-020 MUSS: Echtzeit-Warnungen bei Verstößen
**Beschreibung**: Das System MUSS bei drohenden JArbSchG-Verstößen sofort Warnungen an Vorgesetzte und den Jugendlichen ausgeben.  
**Paragraf**: § 8, § 11, § 14 JArbSchG

### JA-021 MUSS: Harte Blockierung bei kritischen Verstößen
**Beschreibung**: Das System MUSS bei Überschreitung von 8 Stunden/Tag, 40 Stunden/Woche oder Nachtarbeit eine harte Blockierung der Zeiterfassung durchführen.  
**Paragraf**: § 8, § 14 JArbSchG

### JA-022 SOLL: Prognose-Funktion
**Beschreibung**: Das System SOLL bei Arbeitsbeginn eine Prognose erstellen, ob die geplanten Arbeitszeiten JArbSchG-konform sind.  
**Paragraf**: § 8, § 11, § 14 JArbSchG

### JA-023 MUSS: Genehmigungsworkflow für Ausnahmen
**Beschreibung**: Das System MUSS einen Genehmigungsworkflow für JArbSchG-Ausnahmen bereitstellen (z.B. für Ausnahmen nach § 14 Abs. 5).  
**Paragraf**: § 14 Abs. 5 JArbSchG

---

## 7. Edge Cases und Spezialfälle

### JA-024 MUSS: Übergang Volljährigkeit
**Beschreibung**: Das System MUSS bei Vollendung des 18. Lebensjahres automatisch die JArbSchG-Restriktionen aufheben und dies im Audit-Log dokumentieren.  
**Paragraf**: § 2 Abs. 1 JArbSchG

### JA-025 MUSS: Berufsschulzeiten berücksichtigen
**Beschreibung**: Das System MUSS Berufsschulzeiten erfassen und bei der Arbeitszeitberechnung berücksichtigen (max. 40h Gesamtbelastung).  
**Paragraf**: § 9 Abs. 1 JArbSchG

### JA-026 SOLL: Ausbildungsverhältnisse
**Beschreibung**: Das System SOLL zwischen regulären Arbeitsverhältnissen und Ausbildungsverhältnissen unterscheiden können.  
**Paragraf**: § 9 JArbSchG

### JA-027 MUSS: Prüfungstage freistellen
**Beschreibung**: Das System MUSS sicherstellen, dass Jugendliche an Prüfungstagen und dem Vortag von schriftlichen Abschlussprüfungen freigestellt werden.  
**Paragraf**: § 10 Abs. 1 JArbSchG

---

## 8. Dokumentation und Audit

### JA-028 MUSS: Vollständige Dokumentation aller JArbSchG-Aktivitäten
**Beschreibung**: Das System MUSS alle JArbSchG-relevanten Aktivitäten (Arbeitszeiten, Pausen, Ausnahmen) revisionssicher dokumentieren.  
**Paragraf**: § 42 JArbSchG

### JA-029 MUSS: JArbSchG-konformer Export
**Beschreibung**: Das System MUSS einen Export aller JArbSchG-relevanten Daten für Aufsichtsbehörden ermöglichen.  
**Paragraf**: § 42 JArbSchG

### JA-030 MUSS: Mindestaufbewahrungsfrist 2 Jahre
**Beschreibung**: Das System MUSS JArbSchG-relevante Aufzeichnungen mindestens 2 Jahre aufbewahren.  
**Paragraf**: § 42 JArbSchG

---

## 9. Benutzeroberfläche und UX

### JA-031 SOLL: Visuelle Alterskennzeichnung
**Beschreibung**: Das System SOLL jugendliche Mitarbeiter in der UI optisch kennzeichnen (z.B. andersfarbiger Rahmen, Symbol).  
**Paragraf**: Usability-Anforderung

### JA-032 MUSS: JArbSchG-Status-Anzeige
**Beschreibung**: Das System MUSS für jeden Jugendlichen einen JArbSchG-Compliance-Status anzeigen (grün/gelb/rot).  
**Paragraf**: § 8, § 11, § 14 JArbSchG

### JA-033 SOLL: Elterninformation
**Beschreibung**: Das System SOLL Eltern von jugendlichen Mitarbeitern automatisch über kritische Verstöße informieren können.  
**Paragraf**: § 6 Abs. 2 JArbSchG

---

## 10. Integration und Schnittstellen

### JA-034 MUSS: Schnittstelle zu Berufsschulsystemen
**Beschreibung**: Das System MUSS Schnittstellen zu Berufsschulsystemen bereitstellen, um Berufsschulzeiten automatisch zu importieren.  
**Paragraf**: § 9 Abs. 1 JArbSchG

### JA-035 MUSS: Meldung an Aufsichtsbehörden
**Beschreibung**: Das System MUSS bei schwerwiegenden JArbSchG-Verstößen automatisch Meldungen an die zuständige Aufsichtsbehörde versenden können.  
**Paragraf**: § 41 JArbSchG

---

## Anhang A: JArbSchG-Paragrafen-Referenz

| Paragraf | Thema | Abgedeckt durch |
|----------|--------|-----------------|
| § 2 | Begriffsbestimmungen | JA-001, JA-002, JA-024 |
| § 5 | Beschäftigung von Kindern | JA-001, JA-002 |
| § 8 | Dauer der Arbeitszeit | JA-004, JA-005 |
| § 9 | Berufsschule | JA-025, JA-026 |
| § 10 | Prüfungen | JA-027 |
| § 11 | Ruhepausen | JA-009, JA-010, JA-011, JA-012 |
| § 14 | Arbeitszeitfenster | JA-006, JA-007, JA-008, JA-013, JA-014, JA-015 |
| § 17 | Sonntagsarbeit | JA-016, JA-018, JA-019 |
| § 18 | Feiertagsarbeit | JA-017 |
| § 42 | Aufzeichnungspflicht | JA-028, JA-029, JA-030 |

---

## Anhang B: Implementierungsprioritäten

**Kritisch (MUSS vor Go-Live)**:
- JA-001 bis JA-011 (Grundlegende Arbeitszeit- und Pausenregeln)
- JA-013, JA-016, JA-017 (Nacht- und Sonntagsarbeitsverbot)
- JA-020, JA-021 (Warnungen und Blockierungen)

**Wichtig (SOLL innerhalb 3 Monate)**:
- JA-012, JA-014, JA-018 (Flexibilität bei Ausnahmen)
- JA-023, JA-024, JA-025 (Workflows und Edge Cases)
- JA-028, JA-029, JA-030 (Dokumentation)

**Optional (KANN später)**:
- JA-031, JA-032, JA-033 (UI/UX-Verbesserungen)
- JA-034, JA-035 (Integrationen)

---

**Dokumenten-Historie**

| Version | Datum | Autor | Änderung |
|---------|-------|-------|-----------|
| 1.0 | 2025-11-23 | JArbSchG-Experte | Initiale technische Spezifikation |

---

*Diese technische Spezifikation basiert auf dem Jugendarbeitsschutzgesetz in der aktuellen Fassung. Bei Gesetzesänderungen muss diese Spezifikation angepasst werden.*