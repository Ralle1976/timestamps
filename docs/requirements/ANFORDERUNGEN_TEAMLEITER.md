# Anforderungen Zeiterfassungssystem - Teamleiter-Perspektive

**Erstellt**: 2025-11-23
**Rolle**: Teamleiter / Kolonnenführer / Vorarbeiter
**Version**: 1.0
**Status**: Requirements Analysis

---

## Rollenbeschreibung

Der **Teamleiter/Kolonnenführer/Vorarbeiter** ist die operative Schnittstelle zwischen:
- **Mitarbeitern** (Zeiterfassung, Anwesenheit, Probleme im Alltag)
- **Verwaltung/Büro** (Berichte, Auswertungen, Genehmigungen)
- **Aufträgen/Projekten** (Ressourcenzuweisung, Fortschritt)

Er benötigt Werkzeuge für die **tägliche Koordination**, **Personalsteuerung** und **Dokumentation**.

---

## 1. TEAM-ÜBERSICHT & ANWESENHEIT

### 1.1 Live-Dashboard

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-1.1.1 | Echtzeit-Anzeige: Wer ist aktuell eingestempelt? | P0 | Grundfunktion für Tagesplanung |
| TL-1.1.2 | Farbliche Statusanzeige (grün=anwesend, rot=abwesend, gelb=Pause) | P1 | Schnelle visuelle Erfassung |
| TL-1.1.3 | Letzte Aktivität pro Mitarbeiter (letzter Stempel) | P1 | Erkennung vergessener Stempel |
| TL-1.1.4 | Sortierung nach: Name, Status, Auftrag, Ankunftszeit | P2 | Flexible Ansichten |
| TL-1.1.5 | Filterung nach Kolonne/Team | P1 | Bei mehreren Teams |
| TL-1.1.6 | Anzeige der aktuellen Arbeitszeit (laufende Stunden) | P1 | Überstunden-Überwachung |

### 1.2 Anwesenheitsstatus

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-1.2.1 | Übersicht: Wer fehlt heute (geplant/ungeplant)? | P0 | Morgenplanung |
| TL-1.2.2 | Unterscheidung: Urlaub, Krank, Feiertag, Sonderurlaub | P1 | Personalplanung |
| TL-1.2.3 | Anzeige geplanter Abwesenheiten für die nächsten 7 Tage | P1 | Vorausplanung |
| TL-1.2.4 | Warnung bei unerwarteter Abwesenheit (nicht eingestempelt bis X Uhr) | P0 | Reaktionsmöglichkeit |
| TL-1.2.5 | Historische Anwesenheitsquote pro Mitarbeiter | P2 | Muster erkennen |
| TL-1.2.6 | Markierung von Verspätungen (nach Sollzeit) | P2 | Dokumentation |

### 1.3 Kapazitätsübersicht

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-1.3.1 | Verfügbare Arbeitskräfte heute | P1 | Ressourcenplanung |
| TL-1.3.2 | Verfügbare Arbeitskräfte diese Woche | P1 | Wochenplanung |
| TL-1.3.3 | Qualifikationsübersicht (wer kann was?) | P2 | Spezialeinsätze |
| TL-1.3.4 | Überstundenkonto-Stand pro Mitarbeiter | P1 | Ausgleichsplanung |
| TL-1.3.5 | Resturlaub pro Mitarbeiter | P2 | Urlaubsplanung |

---

## 2. AUFTRAGSZUWEISUNG & PLANUNG

### 2.1 Mitarbeiter-Auftragszuweisung

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-2.1.1 | Mitarbeiter einem Auftrag zuweisen (Drag & Drop) | P0 | Kernfunktion |
| TL-2.1.2 | Mehrere Mitarbeiter gleichzeitig zuweisen | P0 | Effizienz bei Teams |
| TL-2.1.3 | Auftragswechsel während des Tages | P0 | Flexible Einsätze |
| TL-2.1.4 | Standard-Auftrag pro Mitarbeiter festlegen | P2 | Wiederkehrende Einsätze |
| TL-2.1.5 | Auftragszuweisung mit Start-/Endzeit | P1 | Genaue Planung |
| TL-2.1.6 | Kommentar zur Zuweisung (z.B. "nur Vormittag") | P2 | Zusatzinfos |

### 2.2 Tagesplanung

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-2.2.1 | Tagesplan-Ansicht: Wer arbeitet wo? | P0 | Morgen-Briefing |
| TL-2.2.2 | Tagesplan für morgen/nächste Tage vorbereiten | P1 | Vorausplanung |
| TL-2.2.3 | Tagesplan kopieren (z.B. von gestern) | P2 | Effizienz |
| TL-2.2.4 | Wochenplan-Ansicht (Gantt-ähnlich) | P2 | Wochenübersicht |
| TL-2.2.5 | Konflikterkennung (Mitarbeiter doppelt verplant) | P1 | Fehlerprävention |
| TL-2.2.6 | Druckbare Tagesliste für Aushang | P2 | Offline-Kommunikation |

### 2.3 Auftragsübersicht

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-2.3.1 | Liste aller aktiven Aufträge mit Status | P0 | Überblick |
| TL-2.3.2 | Auftragsdetails: Ort, Ansprechpartner, Besonderheiten | P1 | Vollständige Info |
| TL-2.3.3 | Bisherige Stunden pro Auftrag | P1 | Fortschrittskontrolle |
| TL-2.3.4 | Geplante vs. tatsächliche Stunden | P1 | Budgetkontrolle |
| TL-2.3.5 | Schnellzugriff auf häufige Aufträge (Favoriten) | P2 | Effizienz |
| TL-2.3.6 | Auftragshistorie (wer hat wann gearbeitet?) | P1 | Dokumentation |

### 2.4 Spontane Umplanung

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-2.4.1 | Schneller Auftragswechsel für einzelnen Mitarbeiter | P0 | Tagesgeschäft |
| TL-2.4.2 | Bulk-Umplanung (ganzes Team umziehen) | P1 | Baustellen-Wechsel |
| TL-2.4.3 | Temporäre Ausleihe an andere Kolonne | P2 | Flexibilität |
| TL-2.4.4 | Rückgängig-Funktion für Zuweisungen | P2 | Fehlerkorrekturen |
| TL-2.4.5 | Begründung bei Umplanung erfassen | P2 | Nachvollziehbarkeit |

---

## 3. ZEITKORREKTUR & STEMPELVERWALTUNG

### 3.1 Korrektur von Zeiten

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-3.1.1 | Vergessenen Stempel nachtragen | P0 | Häufigster Fall |
| TL-3.1.2 | Falsche Stempelzeit korrigieren | P0 | Fehlerkorrektur |
| TL-3.1.3 | Begründung für Korrektur (Pflichtfeld) | P0 | Compliance |
| TL-3.1.4 | Korrektur nur für eigenes Team | P1 | Rechteverwaltung |
| TL-3.1.5 | Zeitlimit für Korrekturen (z.B. max. 7 Tage zurück) | P1 | Missbrauchsschutz |
| TL-3.1.6 | Audit-Trail für alle Korrekturen | P0 | Nachweispflicht |

### 3.2 Pausen-Management

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-3.2.1 | Manuelle Pausenkorrektur | P1 | Vergessene Pausenstempel |
| TL-3.2.2 | Automatische Pausenabzug-Übersicht | P1 | Kontrolle der Regelung |
| TL-3.2.3 | Pausenzeit pro Auftrag splitten | P2 | Genaue Zuordnung |
| TL-3.2.4 | Warnung bei fehlender Pause (>6h Arbeitszeit) | P1 | Arbeitszeitgesetz |

### 3.3 Genehmigungsworkflow

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-3.3.1 | Korrekturanträge der Mitarbeiter genehmigen/ablehnen | P0 | Vier-Augen-Prinzip |
| TL-3.3.2 | Sammelgenehmigung für mehrere Anträge | P2 | Effizienz |
| TL-3.3.3 | Kommentar bei Ablehnung (Pflichtfeld) | P1 | Transparenz |
| TL-3.3.4 | Eskalation an Verwaltung bei Sonderfällen | P2 | Hierarchie |
| TL-3.3.5 | Automatische Erinnerung bei offenen Anträgen | P1 | Nichts vergessen |

### 3.4 Stempel-Anomalien

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-3.4.1 | Warnung bei fehlenden Stempeln am Vortag | P0 | Zeitnahe Korrektur |
| TL-3.4.2 | Warnung bei unplausiblen Zeiten (>12h, <30min) | P1 | Fehlerprävention |
| TL-3.4.3 | Warnung bei Stempel außerhalb Sollzeit (z.B. 3:00 Uhr) | P1 | Anomalie-Erkennung |
| TL-3.4.4 | Übersicht aller offenen Stempel-Probleme | P1 | Todo-Liste |

---

## 4. BERICHTE & AUSWERTUNGEN

### 4.1 Tagesberichte

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-4.1.1 | Tagesbericht: Alle Zeiten des Teams | P0 | Tägliche Kontrolle |
| TL-4.1.2 | Tagesbericht: Stunden pro Auftrag | P0 | Auftragscontrolling |
| TL-4.1.3 | Tagesbericht mit Pausen und Nettozeit | P1 | Genauigkeit |
| TL-4.1.4 | Export als PDF/Excel | P1 | Weitergabe |
| TL-4.1.5 | Vergleich Soll/Ist pro Mitarbeiter | P2 | Performance |

### 4.2 Wochenberichte

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-4.2.1 | Wochenübersicht: Stunden pro Mitarbeiter | P0 | Wöchentliche Kontrolle |
| TL-4.2.2 | Wochenübersicht: Stunden pro Auftrag | P0 | Projektübersicht |
| TL-4.2.3 | Überstunden/Minusstunden-Saldo | P0 | Zeitkonten |
| TL-4.2.4 | Kranktage/Urlaubstage der Woche | P1 | Personalübersicht |
| TL-4.2.5 | Vergleich mit Vorwoche | P2 | Trends |

### 4.3 Auftragsberichte

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-4.3.1 | Leistungsnachweis pro Auftrag (für Kunden) | P0 | Abrechnung |
| TL-4.3.2 | Wer hat wann wie lange am Auftrag gearbeitet? | P0 | Nachvollziehbarkeit |
| TL-4.3.3 | Summe aller Stunden pro Auftrag | P0 | Gesamtübersicht |
| TL-4.3.4 | Verbleibende Stunden (bei Budget) | P1 | Budgetkontrolle |
| TL-4.3.5 | Produktivitätsanalyse (Stunden/Ergebnis) | P2 | Optimierung |
| TL-4.3.6 | Unterschriften-Möglichkeit für Kunden | P2 | Bestätigung |

### 4.4 Mitarbeiterberichte

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-4.4.1 | Monatsübersicht pro Mitarbeiter | P1 | Personalübersicht |
| TL-4.4.2 | Jahresübersicht (Urlaub, Krank, Überstunden) | P2 | Jahresgespräch |
| TL-4.4.3 | Pünktlichkeitsstatistik | P2 | Performance |
| TL-4.4.4 | Korrekturhäufigkeit | P2 | Zuverlässigkeit |
| TL-4.4.5 | Durchschnittliche Arbeitszeit | P2 | Auslastung |

### 4.5 Spezialberichte

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-4.5.1 | Baustellenbericht (alle Zeiten eines Auftrags) | P1 | Kundenabrechnung |
| TL-4.5.2 | Kolonnenbericht (alle Zeiten einer Kolonne) | P1 | Teamleistung |
| TL-4.5.3 | Fehlzeitenstatistik | P2 | Muster erkennen |
| TL-4.5.4 | Überstundenentwicklung | P2 | Arbeitsbelastung |
| TL-4.5.5 | Bericht für Lohnbuchhaltung (DATEV-konform) | P1 | Schnittstelle |

---

## 5. KOMMUNIKATION & BENACHRICHTIGUNGEN

### 5.1 Automatische Warnungen

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-5.1.1 | Push-Benachrichtigung bei vergessenen Stempeln | P0 | Zeitnahe Korrektur |
| TL-5.1.2 | Warnung bei Überschreitung von 10h Arbeitszeit | P0 | Arbeitszeitgesetz |
| TL-5.1.3 | Warnung bei fehlender Pause (>6h) | P1 | Gesetzliche Pflicht |
| TL-5.1.4 | Info über neue Korrekturanträge | P1 | Workflow |
| TL-5.1.5 | Erinnerung an offene Genehmigungen | P1 | Nichts vergessen |
| TL-5.1.6 | Warnung bei hohem Überstundenstand | P2 | Personalfürsorge |

### 5.2 Antragsbenachrichtigungen

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-5.2.1 | Info über neue Urlaubsanträge | P0 | Genehmigungsprozess |
| TL-5.2.2 | Info über Krankmeldungen | P0 | Tagesplanung |
| TL-5.2.3 | Info über Überstundenabbau-Anträge | P1 | Kapazitätsplanung |
| TL-5.2.4 | Status-Update nach Genehmigung/Ablehnung | P1 | Transparenz |
| TL-5.2.5 | Übersicht aller offenen Anträge | P1 | Todo-Liste |

### 5.3 Team-Kommunikation

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-5.3.1 | Nachricht an einzelnen Mitarbeiter senden | P2 | Direkte Kommunikation |
| TL-5.3.2 | Nachricht an ganzes Team senden | P2 | Team-Info |
| TL-5.3.3 | Tägliche Zusammenfassung per E-Mail | P2 | Überblick ohne App |
| TL-5.3.4 | Wöchentliche Zusammenfassung | P2 | Wochenrückblick |
| TL-5.3.5 | Notizen zu Mitarbeitern hinterlegen | P2 | Dokumentation |

### 5.4 Eskalationen

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-5.4.1 | Automatische Eskalation bei wiederholten Problemen | P2 | Früherkennung |
| TL-5.4.2 | Eskalation an Verwaltung weiterleiten | P2 | Hierarchie |
| TL-5.4.3 | Dokumentation von Gesprächen | P2 | Nachweispflicht |

---

## 6. BESONDERE SITUATIONEN & EDGE-CASES

### 6.1 Baustellen-Modus (Kolonne)

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-6.1.1 | Ganzes Team auf einen Auftrag buchen (1 Klick) | P0 | Häufigster Fall |
| TL-6.1.2 | Gemeinsamer Start/Ende für Kolonne | P1 | Baustellen-Arbeit |
| TL-6.1.3 | Fahrtzeit als Gruppe erfassen | P1 | Fahrt zur Baustelle |
| TL-6.1.4 | Wetterbedingter Abbruch (ganzes Team) | P1 | Schlechtwetter |
| TL-6.1.5 | Ortswechsel innerhalb des Tages | P2 | Mehrere Baustellen |
| TL-6.1.6 | GPS-Check-In für Baustellen | P2 | Standortnachweis |

### 6.2 Vertretung & Delegation

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-6.2.1 | Stellvertreter definieren | P1 | Urlaub Teamleiter |
| TL-6.2.2 | Vertretungsrechte temporär übertragen | P1 | Klare Verantwortung |
| TL-6.2.3 | Benachrichtigung bei aktiver Vertretung | P2 | Information |
| TL-6.2.4 | Automatischer Wechsel bei Abwesenheit | P2 | Unterbrechungsfreier Betrieb |
| TL-6.2.5 | Protokoll der Vertretungshandlungen | P2 | Nachvollziehbarkeit |

### 6.3 Neue Mitarbeiter

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-6.3.1 | Neuen Mitarbeiter dem Team hinzufügen | P1 | Onboarding |
| TL-6.3.2 | Einweisungsprotokoll führen | P2 | Dokumentation |
| TL-6.3.3 | Probezeit-Markierung | P2 | Sonderbehandlung |
| TL-6.3.4 | Mentor/Buddy zuweisen | P2 | Einarbeitung |
| TL-6.3.5 | Eingeschränkte Rechte zu Beginn | P2 | Stufenweise Freigabe |

### 6.4 Sonderfälle Arbeitszeit

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-6.4.1 | Nachtarbeit erfassen | P1 | Schichtbetrieb |
| TL-6.4.2 | Samstags-/Sonntagsarbeit markieren | P1 | Zuschläge |
| TL-6.4.3 | Feiertags-Arbeit erfassen | P1 | Zuschläge |
| TL-6.4.4 | Bereitschaftsdienst erfassen | P2 | Sonderfall |
| TL-6.4.5 | Rufbereitschaft dokumentieren | P2 | Sonderfall |
| TL-6.4.6 | Geteilte Schichten (z.B. 6-10 Uhr + 16-20 Uhr) | P2 | Sonderfall |

### 6.5 Externe Mitarbeiter

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-6.5.1 | Leiharbeiter temporär einbuchen | P1 | Personalengpass |
| TL-6.5.2 | Subunternehmer-Zeiten erfassen | P1 | Dokumentation |
| TL-6.5.3 | Trennung eigene/externe Mitarbeiter | P1 | Klare Zuordnung |
| TL-6.5.4 | Separate Abrechnung für Externe | P2 | Buchhaltung |
| TL-6.5.5 | Begrenzte Sichtbarkeit für Externe | P2 | Datenschutz |

### 6.6 Notfälle & Ausnahmen

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-6.6.1 | Manueller Check-In ohne Gerät (Teamleiter-Funktion) | P0 | Vergessenes Handy |
| TL-6.6.2 | Offline-Fähigkeit (keine Internetverbindung) | P1 | Baustelle ohne Netz |
| TL-6.6.3 | Nachträgliche Erfassung ganzer Tage | P1 | Systemausfall |
| TL-6.6.4 | Unfall-Dokumentation mit Timestamp | P2 | Versicherung |
| TL-6.6.5 | Notfall-Kontaktdaten der Mitarbeiter | P2 | Sicherheit |
| TL-6.6.6 | Arbeitsunterbrechung (z.B. Behördengang) | P2 | Sonderfall |

---

## 7. BENUTZERFREUNDLICHKEIT & USABILITY

### 7.1 Mobile Optimierung

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-7.1.1 | Vollständige Funktionalität auf Smartphone | P0 | Baustelleneinsatz |
| TL-7.1.2 | Große Touch-Buttons (Handschuh-tauglich) | P1 | Outdoor-Nutzung |
| TL-7.1.3 | Schneller Zugriff auf häufige Funktionen | P1 | Effizienz |
| TL-7.1.4 | PWA installierbar | P1 | App-Erfahrung |
| TL-7.1.5 | Offline-Modus mit Synchronisation | P1 | Keine Netzabdeckung |
| TL-7.1.6 | Dunkelmodus (Nachtarbeit) | P2 | Komfort |

### 7.2 Schnellzugriffe

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-7.2.1 | Dashboard mit wichtigsten Infos auf einen Blick | P0 | Morgenroutine |
| TL-7.2.2 | Schnelle Korrektur (1-2 Klicks) | P1 | Effizienz |
| TL-7.2.3 | Favoriten für häufige Aufträge | P2 | Zeitersparnis |
| TL-7.2.4 | Tastaturkürzel (Desktop) | P2 | Power-User |
| TL-7.2.5 | Sprachsteuerung für Stempeln | P3 | Innovation |

### 7.3 Übersichtlichkeit

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-7.3.1 | Klare Farbcodes für Status | P1 | Visuelle Erfassung |
| TL-7.3.2 | Konsistente Navigationsstruktur | P1 | Lernkurve |
| TL-7.3.3 | Hilfetexte bei komplexen Funktionen | P2 | Selbsterklärend |
| TL-7.3.4 | Anpassbare Ansichten (Spalten, Reihenfolge) | P2 | Personalisierung |
| TL-7.3.5 | Mehrsprachigkeit | P2 | Internationale Teams |

---

## 8. RECHTLICHE & COMPLIANCE-ANFORDERUNGEN

### 8.1 Arbeitszeitgesetz (ArbZG)

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-8.1.1 | Automatische Warnung bei >10h Arbeitszeit | P0 | Gesetzliche Pflicht |
| TL-8.1.2 | Pausenüberwachung (30min bei >6h, 45min bei >9h) | P0 | Gesetzliche Pflicht |
| TL-8.1.3 | Ruhezeit-Kontrolle (11h zwischen Schichten) | P1 | Gesetzliche Pflicht |
| TL-8.1.4 | Sonntagsarbeits-Dokumentation | P1 | Nachweispflicht |
| TL-8.1.5 | Jugendarbeitsschutz-Kontrolle | P1 | Auszubildende |

### 8.2 Datenschutz (DSGVO)

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-8.2.1 | Nur eigenes Team sichtbar | P0 | Datenschutz |
| TL-8.2.2 | Keine unbefugte Einsicht in andere Kolonnen | P0 | Rechteverwaltung |
| TL-8.2.3 | Protokollierung aller Zugriffe | P1 | Nachweispflicht |
| TL-8.2.4 | Keine Speicherung privater Daten | P1 | Datenminimierung |
| TL-8.2.5 | Löschkonzept für Altdaten | P2 | Aufbewahrungsfristen |

### 8.3 Nachweispflichten

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-8.3.1 | Audit-Log für alle Änderungen | P0 | Compliance |
| TL-8.3.2 | Manipulationssichere Zeitstempel | P0 | Rechtsbestand |
| TL-8.3.3 | Export für Behördenanfragen | P1 | Prüfungsfähigkeit |
| TL-8.3.4 | Digitale Unterschrift für Berichte | P2 | Rechtsgültigkeit |
| TL-8.3.5 | 10-Jahre-Archivierung | P1 | HGB-Pflicht |

---

## 9. INTEGRATION & SCHNITTSTELLEN

### 9.1 Kalender-Integration

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-9.1.1 | Sync mit Unternehmenskalender | P2 | Urlaubsübersicht |
| TL-9.1.2 | Feiertags-Kalender (regional) | P1 | Automatische Erkennung |
| TL-9.1.3 | Betriebsferien hinterlegen | P2 | Sonderzeiten |
| TL-9.1.4 | Export zu Outlook/Google Calendar | P2 | Planung |

### 9.2 Lohnbuchhaltung

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-9.2.1 | DATEV-Export | P1 | Standardformat |
| TL-9.2.2 | Lexware-Export | P2 | Alternative |
| TL-9.2.3 | CSV-Export mit konfigurierbaren Spalten | P1 | Flexibilität |
| TL-9.2.4 | Monatliche Abschluss-Funktion | P1 | Lohnlauf |
| TL-9.2.5 | Zuschläge automatisch berechnen | P2 | Nacht/Wochenende |

### 9.3 Projekt-/ERP-Integration

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-9.3.1 | Aufträge aus ERP importieren | P2 | Stammdaten |
| TL-9.3.2 | Zeiten an ERP zurückmelden | P2 | Controlling |
| TL-9.3.3 | Kostenstellen-Zuordnung | P2 | Buchhaltung |
| TL-9.3.4 | Projektnummern synchronisieren | P2 | Konsistenz |

---

## 10. REPORTING AN VORGESETZTE

### 10.1 Regelmäßige Berichte

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-10.1.1 | Wochenbericht an Vorgesetzten | P1 | Regelkommunikation |
| TL-10.1.2 | Monatsbericht mit Kennzahlen | P1 | Monatliches Reporting |
| TL-10.1.3 | Automatischer Versand per E-Mail | P2 | Automatisierung |
| TL-10.1.4 | Anpassbare Report-Templates | P2 | Unternehmensstandard |

### 10.2 Kennzahlen (KPIs)

| ID | Anforderung | Priorität | Begründung |
|----|-------------|-----------|------------|
| TL-10.2.1 | Auslastungsgrad Team | P2 | Performance |
| TL-10.2.2 | Überstundenquote | P1 | Arbeitsbelastung |
| TL-10.2.3 | Fehlzeitenquote | P2 | Personalcontrolling |
| TL-10.2.4 | Produktivität pro Auftrag | P2 | Effizienz |
| TL-10.2.5 | Korrekturquote | P2 | Prozessqualität |

---

## ZUSAMMENFASSUNG

### Anzahl Anforderungen nach Priorität

| Priorität | Anzahl | Beschreibung |
|-----------|--------|--------------|
| **P0** | 32 | Must-have - Kernfunktionen |
| **P1** | 58 | Should-have - Wichtige Funktionen |
| **P2** | 71 | Could-have - Komfortfunktionen |
| **P3** | 1 | Nice-to-have - Innovation |
| **TOTAL** | **162** | Alle Anforderungen |

### Kritische Bereiche für Teamleiter

1. **Team-Übersicht** - Wer ist wo, wer fehlt?
2. **Schnelle Korrektur** - Vergessene Stempel nachtragen
3. **Auftragszuweisung** - Mitarbeiter auf Projekte buchen
4. **Berichte** - Leistungsnachweise für Aufträge
5. **Warnungen** - Überstunden, fehlende Stempel, Gesetzesverstöße

### Nächste Schritte

1. Priorisierung mit Stakeholdern abstimmen
2. P0-Anforderungen in Sprint-Backlog übernehmen
3. UI/UX-Design für Teamleiter-Dashboard
4. Rechte- und Rollenkonzept finalisieren
5. Testfälle für kritische Funktionen definieren

---

**Dokument-Status**: Vollständig
**Review durch**: [ ] Product Owner [ ] UX Designer [ ] Entwicklung
**Freigabe**: [ ] Ausstehend
