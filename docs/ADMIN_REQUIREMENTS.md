# Anforderungskatalog: Zeiterfassungssystem aus Verwaltungs-/HR-/Admin-Perspektive

**Erstellt**: 2025-11-23
**Version**: 1.0
**Autor**: Requirements-Analyse
**Zielgruppe**: Verwaltung, HR, Administration, System-Administratoren

---

## Inhaltsverzeichnis

1. [Stammdatenverwaltung](#1-stammdatenverwaltung)
2. [Organisationsstruktur](#2-organisationsstruktur)
3. [Auftragsverwaltung](#3-auftragsverwaltung)
4. [Leistungsarten-Verwaltung](#4-leistungsarten-verwaltung)
5. [Zeitmodelle und Arbeitszeitregelungen](#5-zeitmodelle-und-arbeitszeitregelungen)
6. [Berechtigungs- und Rollenverwaltung](#6-berechtigungs--und-rollenverwaltung)
7. [Genehmigungsworkflows](#7-genehmigungsworkflows)
8. [Systemkonfiguration](#8-systemkonfiguration)
9. [Reporting und Auswertungen](#9-reporting-und-auswertungen)
10. [Schnittstellen und Integration](#10-schnittstellen-und-integration)
11. [Compliance und Rechtliches](#11-compliance-und-rechtliches)
12. [Benutzerverwaltung und Support](#12-benutzerverwaltung-und-support)
13. [Archivierung und Datenhaltung](#13-archivierung-und-datenhaltung)
14. [Benachrichtigungen und Kommunikation](#14-benachrichtigungen-und-kommunikation)
15. [Edge-Cases und Sonderfaelle](#15-edge-cases-und-sonderfaelle)

---

## 1. Stammdatenverwaltung

### 1.1 Mitarbeiterverwaltung

#### Grundlegende Mitarbeiterdaten
- [ ] **MA-001**: Mitarbeiter anlegen mit Pflichtfeldern (Name, Vorname, Email, Personalnummer)
- [ ] **MA-002**: Optionale Felder (Titel, Geburtsdatum, Geschlecht, Foto, Nationalitaet)
- [ ] **MA-003**: Kontaktdaten (Telefon, Mobil, Notfallkontakt, private Adresse)
- [ ] **MA-004**: Bankverbindung fuer Auszahlungen (IBAN, BIC, Kontoinhaber)
- [ ] **MA-005**: Steuerliche Daten (Steuer-ID, Steuerklasse, Kirchensteuer, Kinderfreibetraege)
- [ ] **MA-006**: Sozialversicherungsdaten (SV-Nummer, Krankenkasse, Rentenversicherung)
- [ ] **MA-007**: Arbeitsvertragsdaten (Eintrittsdatum, Vertragsart, Probezeit-Ende, Befristung)
- [ ] **MA-008**: Kuendigungsdaten (Kuendigungsdatum, letzter Arbeitstag, Grund)

#### Mitarbeiter-Lebenszyklus
- [ ] **MA-009**: Mitarbeiter im Status "geplant" anlegen (vor Eintrittsdatum)
- [ ] **MA-010**: Automatische Aktivierung am Eintrittsdatum
- [ ] **MA-011**: Mitarbeiter deaktivieren (temporaer, z.B. Elternzeit)
- [ ] **MA-012**: Mitarbeiter sperren (sofort, z.B. fristlose Kuendigung)
- [ ] **MA-013**: Mitarbeiter archivieren (nach Austrittsdatum)
- [ ] **MA-014**: Mitarbeiter anonymisieren (DSGVO-Loeschantrag)
- [ ] **MA-015**: Wiedereintritt desselben Mitarbeiters abbilden (neue Personalnummer oder Historie?)
- [ ] **MA-016**: Historisierung aller Aenderungen mit Zeitstempel und Aenderer

#### Mehrfachbeschaeftigung
- [ ] **MA-017**: Mitarbeiter mit mehreren Arbeitsvertraegen (z.B. Teilzeit + Minijob)
- [ ] **MA-018**: Unterschiedliche Stundenkontingente pro Vertrag
- [ ] **MA-019**: Getrenntes Stundenkonten pro Beschaeftigungsverhaeltnis
- [ ] **MA-020**: Konsolidierte Ansicht ueber alle Vertraege

#### Massenoperationen
- [ ] **MA-021**: Mehrere Mitarbeiter gleichzeitig anlegen (Excel-Import)
- [ ] **MA-022**: Massenupdate von Stammdaten (z.B. neue Kostenstelle fuer Abteilung)
- [ ] **MA-023**: Sammeldeaktivierung bei Betriebsschliessung
- [ ] **MA-024**: Importvalidierung mit detaillierter Fehlerliste

### 1.2 Standortverwaltung

#### Standort-Stammdaten
- [ ] **ST-001**: Standorte/Filialen anlegen (Name, Adresse, GPS-Koordinaten)
- [ ] **ST-002**: Standort-Typ (Hauptsitz, Filiale, Aussendienst-Gebiet, Home-Office-Bereich)
- [ ] **ST-003**: Standort-spezifische Kontaktdaten und Ansprechpartner
- [ ] **ST-004**: Zeitzone pro Standort (fuer internationale Unternehmen)
- [ ] **ST-005**: Oeffnungszeiten pro Standort
- [ ] **ST-006**: Kapazitaet (max. Mitarbeiter gleichzeitig)
- [ ] **ST-007**: Geo-Fence-Radius fuer GPS-basierte Stempelung
- [ ] **ST-008**: Standort-spezifische Feiertage (Bundesland/Kanton)

#### Standort-Hierarchie
- [ ] **ST-009**: Region > Land > Standort > Gebaeude > Etage > Raum
- [ ] **ST-010**: Standort-Cluster fuer regionales Reporting
- [ ] **ST-011**: Zuordnung mehrerer Standorte zu einem Mitarbeiter (Pendler)
- [ ] **ST-012**: Home-Office als virtueller Standort

### 1.3 Kostenstellen- und Kostentraegerverwaltung

- [ ] **KS-001**: Kostenstellen anlegen mit Nummer und Bezeichnung
- [ ] **KS-002**: Kostentraeger (Projekte) anlegen
- [ ] **KS-003**: Hierarchische Kostenstellenstruktur
- [ ] **KS-004**: Gueltigkeitszeitraum pro Kostenstelle (von/bis)
- [ ] **KS-005**: Automatische Sperrung abgelaufener Kostenstellen
- [ ] **KS-006**: Budget pro Kostenstelle (Stunden und/oder Euro)
- [ ] **KS-007**: Warnungen bei Budget-Ueberschreitung
- [ ] **KS-008**: Kostenstellen-Verantwortlicher
- [ ] **KS-009**: Standard-Kostenstelle pro Mitarbeiter/Abteilung
- [ ] **KS-010**: Aufteilung einer Buchung auf mehrere Kostenstellen (%)

---

## 2. Organisationsstruktur

### 2.1 Hierarchische Strukturen

#### Abteilungsverwaltung
- [ ] **ORG-001**: Abteilungen anlegen (Name, Kuerzel, Beschreibung)
- [ ] **ORG-002**: Unterabteilungen bis zu N Ebenen (konfigurierbar)
- [ ] **ORG-003**: Abteilungsleiter zuweisen
- [ ] **ORG-004**: Stellvertretender Abteilungsleiter
- [ ] **ORG-005**: Abteilung verschieben (unter andere Hauptabteilung)
- [ ] **ORG-006**: Abteilung umbenennen mit Historie
- [ ] **ORG-007**: Abteilung zusammenlegen (Fusion)
- [ ] **ORG-008**: Abteilung aufteilen
- [ ] **ORG-009**: Abteilung schliessen mit Mitarbeiter-Umzug

#### Teams/Kolonnen/Arbeitsgruppen
- [ ] **ORG-010**: Teams innerhalb von Abteilungen anlegen
- [ ] **ORG-011**: Abteilunguebergreifende Teams (virtuelle Teams, Projekte)
- [ ] **ORG-012**: Teamleiter/Kolonnenfuehrer zuweisen
- [ ] **ORG-013**: Temporaere Teams mit Start-/Enddatum
- [ ] **ORG-014**: Mitarbeiter mehreren Teams zuweisen
- [ ] **ORG-015**: Haupt-Team vs. Neben-Teams unterscheiden
- [ ] **ORG-016**: Team-Kapazitaet und Besetzungsziel

### 2.2 Berichtslinien und Vorgesetztenstruktur

- [ ] **ORG-017**: Disziplinarischer Vorgesetzter pro Mitarbeiter
- [ ] **ORG-018**: Fachlicher Vorgesetzter (kann abweichen)
- [ ] **ORG-019**: Dotted-Line-Beziehungen (Matrix-Organisation)
- [ ] **ORG-020**: Vorgesetzten-Kette fuer mehrstufige Genehmigungen
- [ ] **ORG-021**: Automatische Aktualisierung bei Vorgesetzten-Wechsel
- [ ] **ORG-022**: Vertretungsregelung bei Abwesenheit des Vorgesetzten
- [ ] **ORG-023**: Eskalationspfade definieren
- [ ] **ORG-024**: Organigramm-Visualisierung

### 2.3 Einstellungsvererbung

- [ ] **ORG-025**: Mandant > Standort > Abteilung > Team > Mitarbeiter
- [ ] **ORG-026**: Vererbbare Einstellungen definieren (Rundung, Pausenregeln, etc.)
- [ ] **ORG-027**: Ueberschreibung auf jeder Ebene moeglich
- [ ] **ORG-028**: Anzeige woher eine Einstellung stammt (vererbt von...)
- [ ] **ORG-029**: Sperren von Einstellungen auf hoeherer Ebene (keine Ueberschreibung erlaubt)
- [ ] **ORG-030**: Massenupdate bei Aenderung auf hoeherer Ebene

---

## 3. Auftragsverwaltung

### 3.1 Auftrags-Stammdaten

- [ ] **AUF-001**: Auftraege manuell anlegen (Nummer, Name, Beschreibung)
- [ ] **AUF-002**: Auftragsnummer automatisch generieren (konfigurierbar)
- [ ] **AUF-003**: Auftragstyp (Projekt, Baustelle, Service, Wartung, intern)
- [ ] **AUF-004**: Kundenzuordnung (aus CRM oder manuell)
- [ ] **AUF-005**: Adresse/Einsatzort des Auftrags
- [ ] **AUF-006**: GPS-Koordinaten fuer Geo-Fence-Pruefung
- [ ] **AUF-007**: Ansprechpartner beim Kunden
- [ ] **AUF-008**: Start- und geplantes Enddatum
- [ ] **AUF-009**: Tatsaechliches Enddatum
- [ ] **AUF-010**: Prioritaet (hoch, mittel, niedrig)
- [ ] **AUF-011**: Tags/Labels fuer Kategorisierung

### 3.2 Auftrags-Budgetierung

- [ ] **AUF-012**: Soll-Stunden gesamt
- [ ] **AUF-013**: Soll-Stunden pro Leistungsart
- [ ] **AUF-014**: Soll-Stunden pro Zeitraum (Woche/Monat)
- [ ] **AUF-015**: Budget in Euro
- [ ] **AUF-016**: Stundensaetze pro Mitarbeiter-Kategorie
- [ ] **AUF-017**: Ist-Stunden automatisch aktualisieren
- [ ] **AUF-018**: Budget-Warnstufen (50%, 80%, 100%, 120%)
- [ ] **AUF-019**: Automatische Sperrung bei Budget-Ueberschreitung (optional)
- [ ] **AUF-020**: Budgetnachtraege dokumentieren

### 3.3 Auftragszuordnung

- [ ] **AUF-021**: Auftrag einer Abteilung zuweisen
- [ ] **AUF-022**: Auftrag mehreren Abteilungen zuweisen (Prozent-Anteil)
- [ ] **AUF-023**: Auftrag einem Team/einer Kolonne zuweisen
- [ ] **AUF-024**: Auftrag einzelnen Mitarbeitern zuweisen
- [ ] **AUF-025**: Zeitraum der Zuordnung (von/bis)
- [ ] **AUF-026**: Rollen im Auftrag (Projektleiter, Mitarbeiter, Berater)
- [ ] **AUF-027**: Nur zugewiesene Mitarbeiter koennen buchen (optional)
- [ ] **AUF-028**: Favoriten-Auftraege pro Mitarbeiter

### 3.4 Auftrags-Import/Export

- [ ] **AUF-029**: CSV-Import von Auftraegen
- [ ] **AUF-030**: Excel-Import mit Vorlagen
- [ ] **AUF-031**: API-Import aus ERP-System (SAP, Navision, etc.)
- [ ] **AUF-032**: Webhook bei neuem Auftrag im Quellsystem
- [ ] **AUF-033**: Feld-Mapping bei Import konfigurieren
- [ ] **AUF-034**: Duplikatpruefung bei Import
- [ ] **AUF-035**: Auftraege exportieren (CSV, Excel, PDF)
- [ ] **AUF-036**: Auftrags-Synchronisation mit ERP

### 3.5 Auftragsstatus und Lifecycle

- [ ] **AUF-037**: Status: Geplant > Aktiv > Pausiert > Abgeschlossen > Archiviert
- [ ] **AUF-038**: Automatischer Status-Wechsel bei Start-/Enddatum
- [ ] **AUF-039**: Manuelle Status-Aenderung mit Begruendung
- [ ] **AUF-040**: Nachbuchung auf abgeschlossene Auftraege (mit Berechtigung)
- [ ] **AUF-041**: Auftrag reaktivieren
- [ ] **AUF-042**: Auftrags-Historie (alle Status-Aenderungen)

---

## 4. Leistungsarten-Verwaltung

### 4.1 Leistungsarten-Stammdaten

- [ ] **LA-001**: Leistungsarten anlegen (Kuerzel, Name, Beschreibung)
- [ ] **LA-002**: Kategorie (Arbeitszeit, Pause, Abwesenheit, Sonderzeit)
- [ ] **LA-003**: Farbe fuer UI-Darstellung
- [ ] **LA-004**: Icon/Symbol zuweisen
- [ ] **LA-005**: Sortierreihenfolge in Auswahllisten
- [ ] **LA-006**: Aktiv/Inaktiv-Status

### 4.2 Leistungsarten-Eigenschaften

#### Zeitliche Eigenschaften
- [ ] **LA-007**: Produktiv vs. nicht-produktiv markieren
- [ ] **LA-008**: Bezahlt vs. unbezahlt
- [ ] **LA-009**: Ueberstundenrelevant (ja/nein)
- [ ] **LA-010**: Zuschlagsfaehig (ja/nein)
- [ ] **LA-011**: Nachtarbeit-relevant
- [ ] **LA-012**: Sonn-/Feiertagsarbeit-relevant
- [ ] **LA-013**: Arbeitszeit im Sinne des ArbZG

#### Buchungseigenschaften
- [ ] **LA-014**: Auftragspflicht (muss Auftrag gewaehlt werden?)
- [ ] **LA-015**: Notizpflicht (muss Kommentar eingegeben werden?)
- [ ] **LA-016**: GPS-Pflicht (muss Standort erfasst werden?)
- [ ] **LA-017**: Mindestdauer (z.B. Pause min. 15 Minuten)
- [ ] **LA-018**: Maximaldauer (z.B. Dienstgang max. 2 Stunden)
- [ ] **LA-019**: Tages-Kontingent (max. X Stunden dieser Art pro Tag)

#### Genehmigungseigenschaften
- [ ] **LA-020**: Genehmigungspflichtig (ja/nein)
- [ ] **LA-021**: Voraus-Genehmigung erforderlich
- [ ] **LA-022**: Nachtraegliche Genehmigung erlaubt
- [ ] **LA-023**: Auto-Genehmigung bis X Stunden

### 4.3 Leistungsarten-Zuordnung

- [ ] **LA-024**: Globale Leistungsarten (fuer alle verfuegbar)
- [ ] **LA-025**: Leistungsarten pro Mandant einschraenken
- [ ] **LA-026**: Leistungsarten pro Abteilung einschraenken
- [ ] **LA-027**: Leistungsarten pro Team einschraenken
- [ ] **LA-028**: Leistungsarten pro Mitarbeiter ueberschreiben
- [ ] **LA-029**: Standard-Leistungsart bei Kommen/Gehen
- [ ] **LA-030**: Erlaubte Leistungsarten pro Auftrag einschraenken

### 4.4 Leistungsarten-Kombinationen

- [ ] **LA-031**: Leistungsart erfordert andere (z.B. Rueckweg erfordert Dienstgang)
- [ ] **LA-032**: Leistungsart schliesst andere aus (z.B. kein Dienstgang waehrend Pause)
- [ ] **LA-033**: Automatische Umwandlung (z.B. Arbeit > 10h wird zu Ueberstunden)
- [ ] **LA-034**: Reihenfolge-Regeln (z.B. Pause nur nach Kommen)

---

## 5. Zeitmodelle und Arbeitszeitregelungen

### 5.1 Arbeitszeitmodelle

#### Grundmodelle
- [ ] **ZM-001**: Vollzeit mit festen Zeiten (z.B. 8-17 Uhr)
- [ ] **ZM-002**: Teilzeit mit festen Zeiten
- [ ] **ZM-003**: Teilzeit mit flexiblen Zeiten
- [ ] **ZM-004**: Gleitzeit mit Kernarbeitszeit
- [ ] **ZM-005**: Gleitzeit ohne Kernarbeitszeit (Vertrauensarbeitszeit)
- [ ] **ZM-006**: Schichtarbeit (2-Schicht, 3-Schicht, 4-Schicht)
- [ ] **ZM-007**: Wechselschicht mit rotierendem Plan
- [ ] **ZM-008**: Rufbereitschaft / Bereitschaftsdienst
- [ ] **ZM-009**: Minijob (450 Euro / 520 Euro)
- [ ] **ZM-010**: Werkstudent (20h-Regel waehrend Vorlesungszeit)
- [ ] **ZM-011**: Aushilfe / kurzfristige Beschaeftigung
- [ ] **ZM-012**: Freie Mitarbeiter / Honorarkraefte

#### Modell-Konfiguration
- [ ] **ZM-013**: Wochenstunden-Soll definieren
- [ ] **ZM-014**: Tagesstunden-Soll pro Wochentag (z.B. Mo-Do 8h, Fr 6h)
- [ ] **ZM-015**: Jahresarbeitszeit-Modell (Soll-Stunden/Jahr)
- [ ] **ZM-016**: Ampelkonto-Grenzen (gruen/gelb/rot)
- [ ] **ZM-017**: Zeitmodell-Wechsel mit Datum

### 5.2 Kernarbeitszeiten

- [ ] **ZM-018**: Kernzeit Beginn und Ende pro Wochentag
- [ ] **ZM-019**: Unterschiedliche Kernzeiten pro Standort
- [ ] **ZM-020**: Kernzeit-Ausnahmen (bestimmte Tage)
- [ ] **ZM-021**: Kernzeit-Verletzung protokollieren
- [ ] **ZM-022**: Toleranzzeit bei Kernzeit-Verletzung
- [ ] **ZM-023**: Automatische Benachrichtigung bei Verletzung
- [ ] **ZM-024**: Kernzeit-freie Tage (z.B. Brueckentage)

### 5.3 Gleitzeitregelungen

- [ ] **ZM-025**: Gleitzeitrahmen (fruehestens ab / spaetestens bis)
- [ ] **ZM-026**: Gleitzeitkonto-Grenzen (max. Plus/Minus)
- [ ] **ZM-027**: Kappungsgrenze pro Monat/Quartal/Jahr
- [ ] **ZM-028**: Automatischer Verfall von Ueberstunden
- [ ] **ZM-029**: Gleittag-Anspruch ab X Plus-Stunden
- [ ] **ZM-030**: Max. Gleittage pro Monat/Jahr
- [ ] **ZM-031**: Gleittag-Antragsprozess
- [ ] **ZM-032**: Gleittag vs. Ueberstundenabbau unterscheiden

### 5.4 Pausenregelungen

- [ ] **ZM-033**: Gesetzliche Mindestpausen (ArbZG: >6h=30min, >9h=45min)
- [ ] **ZM-034**: Betriebliche Pausenzeiten (z.B. 12:00-13:00 Uhr)
- [ ] **ZM-035**: Flexible Pausenzeiten innerhalb Rahmen
- [ ] **ZM-036**: Mindestpausendauer pro Pause
- [ ] **ZM-037**: Maximale Arbeitszeit ohne Pause
- [ ] **ZM-038**: Automatischer Pausenabzug wenn nicht gestempelt
- [ ] **ZM-039**: Automatischer Pausenabzug konfigurierbar (Dauer, nach X Stunden)
- [ ] **ZM-040**: Pausenwarnung wenn Mitarbeiter nicht stempelt
- [ ] **ZM-041**: Raucherpausen separat erfassen (optional)
- [ ] **ZM-042**: Bezahlte vs. unbezahlte Pausen

### 5.5 Ueberstundenregelungen

- [ ] **ZM-043**: Ueberstunden-Definition (ab wann?)
- [ ] **ZM-044**: Ueberstunden-Anordnung erforderlich (Genehmigung vorab)
- [ ] **ZM-045**: Spontane Ueberstunden mit nachtraeglicher Genehmigung
- [ ] **ZM-046**: Ueberstunden-Zuschlaege konfigurieren (25%, 50%, etc.)
- [ ] **ZM-047**: Zeitausgleich vs. Auszahlung definieren
- [ ] **ZM-048**: Ueberstundenkonto separat fuehren
- [ ] **ZM-049**: Max. Ueberstunden pro Tag/Woche/Monat
- [ ] **ZM-050**: Ueberstunden-Deckelung (Kappung)
- [ ] **ZM-051**: Verfall von Ueberstunden nach X Monaten

### 5.6 Schichtplanung

- [ ] **ZM-052**: Schichtmodelle anlegen (Frueh, Spaet, Nacht)
- [ ] **ZM-053**: Schichtzeiten definieren (von/bis)
- [ ] **ZM-054**: Schichtzuschlaege konfigurieren
- [ ] **ZM-055**: Schichtplan erstellen (Woche/Monat)
- [ ] **ZM-056**: Schichtplan veroeffentlichen
- [ ] **ZM-057**: Schichttausch zwischen Mitarbeitern
- [ ] **ZM-058**: Schichttausch-Genehmigung
- [ ] **ZM-059**: Mindest-Ruhezeit zwischen Schichten (11h)
- [ ] **ZM-060**: Schichtfolge-Regeln (nicht Nacht>Frueh)
- [ ] **ZM-061**: Schicht-Besetzungsanforderungen
- [ ] **ZM-062**: Schicht-Unterbesetzung warnen
- [ ] **ZM-063**: Freiwilligen-Abfrage bei Unterbesetzung

---

## 6. Berechtigungs- und Rollenverwaltung

### 6.1 Rollen-Definition

#### Standard-Rollen
- [ ] **BER-001**: System-Administrator (alle Rechte)
- [ ] **BER-002**: Mandanten-Administrator
- [ ] **BER-003**: HR-Sachbearbeiter
- [ ] **BER-004**: Abteilungsleiter
- [ ] **BER-005**: Teamleiter / Kolonnenfuehrer
- [ ] **BER-006**: Mitarbeiter (Standard)
- [ ] **BER-007**: Externer Mitarbeiter (eingeschraenkt)
- [ ] **BER-008**: Nur-Lesen-Rolle (Revision, Betriebsrat)
- [ ] **BER-009**: Zeitbeauftragter (Korrekturen, aber keine Stammdaten)

#### Rollen-Konfiguration
- [ ] **BER-010**: Eigene Rollen anlegen
- [ ] **BER-011**: Rollen kopieren und anpassen
- [ ] **BER-012**: Rollen deaktivieren
- [ ] **BER-013**: Rollen-Hierarchie (Rolle A beinhaltet Rolle B)
- [ ] **BER-014**: Rollen-Beschreibung und Dokumentation

### 6.2 Berechtigungen (Permissions)

#### Leseberechtigung
- [ ] **BER-015**: Eigene Zeitdaten sehen
- [ ] **BER-016**: Team-Zeitdaten sehen
- [ ] **BER-017**: Abteilungs-Zeitdaten sehen
- [ ] **BER-018**: Alle Zeitdaten sehen
- [ ] **BER-019**: Auswertungen/Reports sehen
- [ ] **BER-020**: Stammdaten sehen
- [ ] **BER-021**: Audit-Log sehen

#### Schreibberechtigung
- [ ] **BER-022**: Eigene Zeit erfassen (Stempeln)
- [ ] **BER-023**: Eigene Zeit korrigieren
- [ ] **BER-024**: Team-Zeit korrigieren
- [ ] **BER-025**: Zeit fuer beliebige Mitarbeiter erfassen
- [ ] **BER-026**: Zeit loeschen/stornieren
- [ ] **BER-027**: Antraege stellen
- [ ] **BER-028**: Antraege genehmigen
- [ ] **BER-029**: Stammdaten aendern
- [ ] **BER-030**: Systemkonfiguration aendern

#### Spezielle Berechtigungen
- [ ] **BER-031**: Zeitraum-Sperre aufheben
- [ ] **BER-032**: Rueckwirkende Buchungen (wie weit zurueck?)
- [ ] **BER-033**: Export durchfuehren
- [ ] **BER-034**: Import durchfuehren
- [ ] **BER-035**: Monatsabschluss durchfuehren
- [ ] **BER-036**: Abgeschlossene Monate bearbeiten
- [ ] **BER-037**: Loeschrecht (DSGVO-relevant!)

### 6.3 Berechtigungskontext

- [ ] **BER-038**: Berechtigung nur fuer eigene Abteilung
- [ ] **BER-039**: Berechtigung nur fuer eigenes Team
- [ ] **BER-040**: Berechtigung nur fuer direkt unterstellte Mitarbeiter
- [ ] **BER-041**: Berechtigung fuer gesamte Berichtslinie
- [ ] **BER-042**: Standort-basierte Berechtigung
- [ ] **BER-043**: Projekt-basierte Berechtigung

### 6.4 Vertretungsregelungen

- [ ] **BER-044**: Vertretung aktivieren/deaktivieren
- [ ] **BER-045**: Vertreter definieren (wer vertritt wen?)
- [ ] **BER-046**: Zeitraum der Vertretung
- [ ] **BER-047**: Automatische Aktivierung bei Abwesenheit
- [ ] **BER-048**: Vertretung auf bestimmte Aufgaben beschraenken
- [ ] **BER-049**: Kaskaden-Vertretung (wenn Vertreter auch abwesend)
- [ ] **BER-050**: Vertretung protokollieren (wer hat was in Vertretung getan)

### 6.5 Funktionstrennung und Sicherheit

- [ ] **BER-051**: Vier-Augen-Prinzip fuer kritische Aktionen
- [ ] **BER-052**: Selbst-Genehmigung verhindern
- [ ] **BER-053**: Eigene Zeitkorrekturen durch anderen genehmigen lassen
- [ ] **BER-054**: Admin darf eigene Berechtigungen nicht erhoehen
- [ ] **BER-055**: Mindestens zwei System-Administratoren
- [ ] **BER-056**: Berechtigungsaenderungen protokollieren

---

## 7. Genehmigungsworkflows

### 7.1 Antragsarten

#### Abwesenheitsantraege
- [ ] **GEN-001**: Urlaubsantrag
- [ ] **GEN-002**: Sonderurlaubsantrag (Hochzeit, Umzug, Todesfall)
- [ ] **GEN-003**: Unbezahlter Urlaub
- [ ] **GEN-004**: Bildungsurlaub
- [ ] **GEN-005**: Elternzeit-Antrag
- [ ] **GEN-006**: Pflegezeit-Antrag
- [ ] **GEN-007**: Sabbatical-Antrag
- [ ] **GEN-008**: Krankmeldung (zur Info, nicht Genehmigung)
- [ ] **GEN-009**: Arzttermin waehrend Arbeitszeit
- [ ] **GEN-010**: Behoerdengang

#### Arbeitszeitantraege
- [ ] **GEN-011**: Ueberstunden-Antrag (vorab)
- [ ] **GEN-012**: Ueberstunden-Genehmigung (nachtraeglich)
- [ ] **GEN-013**: Gleittag-Antrag
- [ ] **GEN-014**: Zeitausgleich-Antrag
- [ ] **GEN-015**: Ueberstundenauszahlung-Antrag
- [ ] **GEN-016**: Schichttausch-Antrag
- [ ] **GEN-017**: Home-Office-Antrag
- [ ] **GEN-018**: Dienstreise-Antrag

#### Korrekturantraege
- [ ] **GEN-019**: Stempelkorrektur (Zeit vergessen/falsch)
- [ ] **GEN-020**: Auftragszuordnung aendern
- [ ] **GEN-021**: Leistungsart aendern
- [ ] **GEN-022**: Nachtrag fuer vergangene Tage
- [ ] **GEN-023**: Stornierung einer Buchung

### 7.2 Workflow-Konfiguration

#### Genehmigungsstufen
- [ ] **GEN-024**: Einstufige Genehmigung (Vorgesetzter)
- [ ] **GEN-025**: Zweistufige Genehmigung (Vorgesetzter + HR)
- [ ] **GEN-026**: Dreistufige Genehmigung (Team > Abteilung > HR)
- [ ] **GEN-027**: Parallele Genehmigung (Vorgesetzter UND Projektleiter)
- [ ] **GEN-028**: Bedingte Eskalation (ab X Tagen an naechste Stufe)
- [ ] **GEN-029**: Auto-Eskalation bei Timeout

#### Workflow-Regeln
- [ ] **GEN-030**: Workflow pro Antragsart definieren
- [ ] **GEN-031**: Workflow pro Mitarbeitergruppe unterscheiden
- [ ] **GEN-032**: Schwellwert-basierte Workflows (ab 3 Tagen andere Regel)
- [ ] **GEN-033**: Genehmiger dynamisch ermitteln (aktueller Vorgesetzter)
- [ ] **GEN-034**: Genehmiger explizit definieren
- [ ] **GEN-035**: Genehmiger-Pool (einer aus Gruppe)
- [ ] **GEN-036**: Reihenfolge der Genehmiger

### 7.3 Antrags-Bearbeitung

#### Antragsstellung
- [ ] **GEN-037**: Antrag als Entwurf speichern
- [ ] **GEN-038**: Antrag einreichen
- [ ] **GEN-039**: Antrag mit Anhaengen (z.B. Arztbescheinigung)
- [ ] **GEN-040**: Antrag fuer anderen Mitarbeiter stellen (durch HR)
- [ ] **GEN-041**: Sammelantrag (mehrere Tage auf einmal)
- [ ] **GEN-042**: Wiederkehrender Antrag (z.B. regelmaessiges Home-Office)

#### Genehmigung
- [ ] **GEN-043**: Genehmigen mit einem Klick
- [ ] **GEN-044**: Ablehnen mit Begruendungspflicht
- [ ] **GEN-045**: Zurueckstellen (mehr Info anfordern)
- [ ] **GEN-046**: Teilweise genehmigen (z.B. 3 von 5 Tagen)
- [ ] **GEN-047**: Antrag aendern und genehmigen
- [ ] **GEN-048**: Delegation an anderen Genehmiger
- [ ] **GEN-049**: Massen-Genehmigung (mehrere auf einmal)
- [ ] **GEN-050**: Genehmigung mit Vorbehalt/Kommentar

#### Antrag nach Einreichung
- [ ] **GEN-051**: Antrag zurueckziehen (vor Genehmigung)
- [ ] **GEN-052**: Antrag aendern (Rueckversetzung in Entwurf)
- [ ] **GEN-053**: Genehmigte Antraege stornieren
- [ ] **GEN-054**: Stornierung von Urlaubsantrag mit Urlaubstage-Rueckbuchung

### 7.4 Kalender-Integration

- [ ] **GEN-055**: Team-Kalender mit allen Abwesenheiten
- [ ] **GEN-056**: Ueberschneidungswarnung bei Antragstellung
- [ ] **GEN-057**: Mindestbesetzung pruefen
- [ ] **GEN-058**: Urlaubssperre fuer Zeitraeume (z.B. Inventur)
- [ ] **GEN-059**: Feiertage-Beruecksichtigung
- [ ] **GEN-060**: Brueckentage-Ansicht

---

## 8. Systemkonfiguration

### 8.1 Zeiterfassungsregeln

#### Rundungsregeln
- [ ] **SYS-001**: Keine Rundung (Sekundengenau)
- [ ] **SYS-002**: Rundung auf 1 Minute
- [ ] **SYS-003**: Rundung auf 5 Minuten
- [ ] **SYS-004**: Rundung auf 15 Minuten
- [ ] **SYS-005**: Rundung auf 30 Minuten
- [ ] **SYS-006**: Rundung auf 1 Stunde
- [ ] **SYS-007**: Rundungsmodus: mathematisch (ab ,5 aufrunden)
- [ ] **SYS-008**: Rundungsmodus: kaufmaennisch
- [ ] **SYS-009**: Rundungsmodus: immer abrunden (arbeitgeberfreundlich)
- [ ] **SYS-010**: Rundungsmodus: immer aufrunden (arbeitnehmerfreundlich)
- [ ] **SYS-011**: Unterschiedliche Rundung fuer Kommen/Gehen
- [ ] **SYS-012**: Rundung pro Buchung vs. Rundung der Tagessumme

#### Toleranzen
- [ ] **SYS-013**: Toleranzzeit bei Kommen (z.B. 5 Minuten zu spaet = ok)
- [ ] **SYS-014**: Toleranzzeit bei Gehen (z.B. 5 Minuten zu frueh = ok)
- [ ] **SYS-015**: Max. Abweichung vom Soll ohne Warnung
- [ ] **SYS-016**: Max. Arbeitszeit pro Tag (ArbZG: 10 Stunden)
- [ ] **SYS-017**: Min. Ruhezeit zwischen Tagen (ArbZG: 11 Stunden)

### 8.2 Automatische Aktionen

- [ ] **SYS-018**: Auto-Ausstempelung nach X Stunden
- [ ] **SYS-019**: Auto-Ausstempelung um Uhrzeit X
- [ ] **SYS-020**: Auto-Ausstempelung wenn PC heruntergefahren
- [ ] **SYS-021**: Automatischer Pausenabzug (Dauer, nach X Stunden)
- [ ] **SYS-022**: Automatische Kernzeit-Pruefung
- [ ] **SYS-023**: Automatische ArbZG-Pruefung (max. Arbeitszeit)
- [ ] **SYS-024**: Automatische Benachrichtigung bei Anomalien
- [ ] **SYS-025**: Automatische Erinnerung bei fehlendem Kommen
- [ ] **SYS-026**: Automatische Erinnerung bei fehlendem Gehen

### 8.3 Feiertags- und Kalenderverwaltung

- [ ] **SYS-027**: Gesetzliche Feiertage pro Bundesland/Region
- [ ] **SYS-028**: Automatische Feiertags-Updates (jaehrlich)
- [ ] **SYS-029**: Halbe Feiertage (z.B. Heiligabend, Silvester)
- [ ] **SYS-030**: Betriebliche Feiertage (z.B. Betriebsfest)
- [ ] **SYS-031**: Betriebsferien (kollektiver Urlaub)
- [ ] **SYS-032**: Brueckentage als Betriebsferien
- [ ] **SYS-033**: Feiertags-Zuordnung zu Standorten
- [ ] **SYS-034**: Feiertags-Zuordnung zu Religionsgruppen
- [ ] **SYS-035**: Schulferien (fuer Info-Anzeige)

### 8.4 Urlaubsverwaltung

- [ ] **SYS-036**: Urlaubsanspruch pro Jahr (gesetzlich + vertraglich)
- [ ] **SYS-037**: Urlaubsanspruch bei Eintritt/Austritt (pro rata)
- [ ] **SYS-038**: Urlaubsanspruch bei Teilzeit
- [ ] **SYS-039**: Urlaubsanspruch bei Arbeitszeitwechsel
- [ ] **SYS-040**: Zusatzurlaub (Schwerbehinderung, Alter, Betriebszugehoerigkeit)
- [ ] **SYS-041**: Resturlaub-Uebertragung (bis 31.03.)
- [ ] **SYS-042**: Urlaubsverfall konfigurieren
- [ ] **SYS-043**: Urlaubsrueckstellung bilden (Monatsende)
- [ ] **SYS-044**: Urlaubsgeld-Berechnung

### 8.5 Abschluss- und Sperrmechanismen

- [ ] **SYS-045**: Tagesabschluss (keine Aenderungen mehr)
- [ ] **SYS-046**: Wochenabschluss
- [ ] **SYS-047**: Monatsabschluss
- [ ] **SYS-048**: Abschluss pro Abteilung separat
- [ ] **SYS-049**: Abschluss rueckgaengig machen (mit Berechtigung)
- [ ] **SYS-050**: Automatischer Abschluss nach X Tagen
- [ ] **SYS-051**: Erinnerung vor Abschluss an Mitarbeiter
- [ ] **SYS-052**: Warnung bei offenen Korrekturen vor Abschluss
- [ ] **SYS-053**: Rueckwirkendes Editieren bis X Tage erlauben

---

## 9. Reporting und Auswertungen

### 9.1 Standard-Reports

#### Mitarbeiter-Reports
- [ ] **REP-001**: Tagesnachweis (einzelner Mitarbeiter, ein Tag)
- [ ] **REP-002**: Wochennachweis
- [ ] **REP-003**: Monatsnachweis
- [ ] **REP-004**: Jahresuebersicht
- [ ] **REP-005**: Stundenkontoauszug
- [ ] **REP-006**: Urlaubsuebersicht
- [ ] **REP-007**: Ueberstundenuebersicht
- [ ] **REP-008**: Anwesenheitshistorie

#### Team-/Abteilungs-Reports
- [ ] **REP-009**: Team-Anwesenheitsliste (wer ist heute da?)
- [ ] **REP-010**: Team-Kapazitaetsuebersicht
- [ ] **REP-011**: Abteilungs-Stundensummen
- [ ] **REP-012**: Fehlzeiten-Report (Krank, Urlaub, etc.)
- [ ] **REP-013**: Ueberstunden-Ranking
- [ ] **REP-014**: Fluktuations-Report (Ein-/Austritte)

#### Auftrags-Reports
- [ ] **REP-015**: Auftragsstunden-Uebersicht
- [ ] **REP-016**: Soll-Ist-Vergleich pro Auftrag
- [ ] **REP-017**: Mitarbeitereinsatz pro Auftrag
- [ ] **REP-018**: Auftragsfortschritt (Gantt)
- [ ] **REP-019**: Kostenstellen-Report

#### Compliance-Reports
- [ ] **REP-020**: ArbZG-Verstoesse
- [ ] **REP-021**: Kernzeit-Verstoesse
- [ ] **REP-022**: Pausenverstoesse
- [ ] **REP-023**: Nachtraeglich geaenderte Buchungen
- [ ] **REP-024**: Audit-Trail-Report
- [ ] **REP-025**: Loeschprotokoll (DSGVO)

### 9.2 Report-Konfiguration

- [ ] **REP-026**: Report-Zeitraum frei waehlbar
- [ ] **REP-027**: Filter nach Abteilung/Team/Mitarbeiter
- [ ] **REP-028**: Filter nach Leistungsart
- [ ] **REP-029**: Filter nach Auftrag/Kostenstelle
- [ ] **REP-030**: Sortierung konfigurierbar
- [ ] **REP-031**: Spalten ein-/ausblenden
- [ ] **REP-032**: Summen und Zwischensummen
- [ ] **REP-033**: Vergleichszeitraum (Vormonat, Vorjahr)
- [ ] **REP-034**: Report speichern als Vorlage
- [ ] **REP-035**: Report teilen mit anderen Nutzern

### 9.3 Export-Formate

- [ ] **REP-036**: Export als PDF
- [ ] **REP-037**: Export als Excel
- [ ] **REP-038**: Export als CSV
- [ ] **REP-039**: Export fuer DATEV (Lohnprogramm)
- [ ] **REP-040**: Export fuer Lexware
- [ ] **REP-041**: Export fuer SAP HR
- [ ] **REP-042**: Export fuer SAGE
- [ ] **REP-043**: Konfigurierbares Export-Mapping
- [ ] **REP-044**: Geplanter Export (automatisch monatlich)
- [ ] **REP-045**: Email-Versand von Reports

### 9.4 Dashboards

- [ ] **REP-046**: Admin-Dashboard (Systemstatus)
- [ ] **REP-047**: HR-Dashboard (Abwesenheiten, offene Antraege)
- [ ] **REP-048**: Manager-Dashboard (Team-Uebersicht)
- [ ] **REP-049**: Mitarbeiter-Dashboard (eigene Zeiten)
- [ ] **REP-050**: Dashboard-Widgets konfigurierbar
- [ ] **REP-051**: Dashboard teilen
- [ ] **REP-052**: Dashboard als Startseite

---

## 10. Schnittstellen und Integration

### 10.1 Lohnbuchhaltung

- [ ] **INT-001**: DATEV-Export (Lohn & Gehalt)
- [ ] **INT-002**: DATEV LODAS-Export
- [ ] **INT-003**: Lexware-Export
- [ ] **INT-004**: SAGE-Export
- [ ] **INT-005**: Addison-Export
- [ ] **INT-006**: SAP HR-Export
- [ ] **INT-007**: ADP-Export
- [ ] **INT-008**: Generischer CSV-Export (konfigurierbar)
- [ ] **INT-009**: Lohnarten-Mapping
- [ ] **INT-010**: Automatischer Transfer (SFTP, API)

### 10.2 ERP-Systeme

- [ ] **INT-011**: SAP-Integration (Mitarbeiter, Auftraege)
- [ ] **INT-012**: Microsoft Dynamics-Integration
- [ ] **INT-013**: Navision-Integration
- [ ] **INT-014**: Bexio-Integration
- [ ] **INT-015**: Personio-Integration
- [ ] **INT-016**: Zweiwege-Sync (Daten hin und zurueck)
- [ ] **INT-017**: Konfliktbehandlung bei Sync

### 10.3 Kalender-Integration

- [ ] **INT-018**: Microsoft 365/Outlook-Sync
- [ ] **INT-019**: Google Calendar-Sync
- [ ] **INT-020**: Apple Calendar-Sync
- [ ] **INT-021**: Abwesenheiten automatisch in Kalender
- [ ] **INT-022**: Termine als Arbeitszeit importieren
- [ ] **INT-023**: iCal-Feed fuer Teamkalender

### 10.4 Hardware-Integration

- [ ] **INT-024**: Stempeluhr-Terminals (Hardware)
- [ ] **INT-025**: RFID/NFC-Badge-Leser
- [ ] **INT-026**: Biometrische Erfassung (Fingerprint, Gesicht)
- [ ] **INT-027**: Smartphone-App (GPS)
- [ ] **INT-028**: Desktop-App (Auto-Start/Stop)
- [ ] **INT-029**: Zugangskontroll-Systeme
- [ ] **INT-030**: Dormakaba-Integration
- [ ] **INT-031**: Primion-Integration

### 10.5 API und Webhooks

- [ ] **INT-032**: REST-API fuer Drittanbieter
- [ ] **INT-033**: API-Keys verwalten
- [ ] **INT-034**: API Rate-Limiting
- [ ] **INT-035**: Webhooks bei Ereignissen (Buchung, Antrag, etc.)
- [ ] **INT-036**: Webhook-Retry bei Fehler
- [ ] **INT-037**: Webhook-Log

### 10.6 Single Sign-On (SSO)

- [ ] **INT-038**: SAML 2.0 Integration
- [ ] **INT-039**: OAuth 2.0 / OpenID Connect
- [ ] **INT-040**: Microsoft Azure AD
- [ ] **INT-041**: Google Workspace
- [ ] **INT-042**: Active Directory (LDAP)
- [ ] **INT-043**: Okta
- [ ] **INT-044**: Two-Factor Authentication (2FA)

---

## 11. Compliance und Rechtliches

### 11.1 Arbeitszeitgesetz (ArbZG)

- [ ] **COM-001**: Max. 8h/Tag Regelarbeitszeit pruefen
- [ ] **COM-002**: Max. 10h/Tag Hoechstarbeitszeit pruefen
- [ ] **COM-003**: Min. 11h Ruhezeit pruefen
- [ ] **COM-004**: Max. 48h/Woche (Durchschnitt 6 Monate) pruefen
- [ ] **COM-005**: Pausenregelung pruefen (>6h = 30min, >9h = 45min)
- [ ] **COM-006**: Sonn-/Feiertagsruhe pruefen
- [ ] **COM-007**: Nachtarbeit dokumentieren
- [ ] **COM-008**: Schwangere/Stillende: max 8,5h pruefen
- [ ] **COM-009**: Jugendliche: Sonderregeln pruefen (JArbSchG)
- [ ] **COM-010**: Ausnahmeregelungen dokumentieren

### 11.2 DSGVO / Datenschutz

- [ ] **COM-011**: Einwilligung zur Zeiterfassung einholen
- [ ] **COM-012**: Zweckbindung der Daten dokumentieren
- [ ] **COM-013**: Datenzugriff nur fuer Berechtigte
- [ ] **COM-014**: Auskunftsrecht umsetzen (Export eigener Daten)
- [ ] **COM-015**: Recht auf Loeschung umsetzen
- [ ] **COM-016**: Recht auf Berichtigung umsetzen
- [ ] **COM-017**: Aufbewahrungsfristen einhalten (10 Jahre HGB)
- [ ] **COM-018**: Loeschkonzept nach Aufbewahrungsfrist
- [ ] **COM-019**: Pseudonymisierung statt Loeschung (wenn noetig)
- [ ] **COM-020**: Verarbeitungsverzeichnis fuehren
- [ ] **COM-021**: Auftragsverarbeitung dokumentieren
- [ ] **COM-022**: Datenschutz-Folgenabschaetzung
- [ ] **COM-023**: Datenpanne-Protokoll

### 11.3 Betriebsrat / Mitbestimmung

- [ ] **COM-024**: Betriebsvereinbarung dokumentieren
- [ ] **COM-025**: Betriebsrat-Zugang zu Auswertungen
- [ ] **COM-026**: Keine Leistungsueberwachung (nur Anwesenheit)
- [ ] **COM-027**: Keine verhaltensbasierte Auswertung
- [ ] **COM-028**: Protokollierung fuer Betriebsrat einsehbar
- [ ] **COM-029**: Betriebsrat bei Systemerweiterungen einbeziehen

### 11.4 Branchenspezifische Regeln

- [ ] **COM-030**: Mindestlohngesetz (Aufzeichnungspflicht)
- [ ] **COM-031**: Arbeitnehmerueberlassungsgesetz (Zeitarbeit)
- [ ] **COM-032**: Arbeitszeiterfassungspflicht (EuGH-Urteil 2019)
- [ ] **COM-033**: Baustellendokumentation (schwarzarbeitrelevant)
- [ ] **COM-034**: LKW-Fahrer (Lenk- und Ruhezeiten)
- [ ] **COM-035**: Gastronomie (Sonn-/Feiertagsarbeit)
- [ ] **COM-036**: Gesundheitswesen (Bereitschaftsdienst)

### 11.5 Audit und Revision

- [ ] **COM-037**: Lueckenloses Audit-Log
- [ ] **COM-038**: Manipulationssicherer Audit-Trail
- [ ] **COM-039**: Audit-Log exportieren fuer Wirtschaftspruefer
- [ ] **COM-040**: Revision-Zugang (nur Lesen)
- [ ] **COM-041**: Stichproben-Funktion fuer interne Revision
- [ ] **COM-042**: SOX-Compliance (boersennotierte Unternehmen)

---

## 12. Benutzerverwaltung und Support

### 12.1 Benutzerkonten

- [ ] **USR-001**: Benutzer anlegen (manuell)
- [ ] **USR-002**: Benutzer aus Active Directory importieren
- [ ] **USR-003**: Benutzer einladen (Email-Link)
- [ ] **USR-004**: Initiales Passwort setzen
- [ ] **USR-005**: Passwort-Reset durch Admin
- [ ] **USR-006**: Passwort-Reset durch Benutzer (Self-Service)
- [ ] **USR-007**: Passwort-Richtlinie (Komplexitaet, Alter)
- [ ] **USR-008**: Benutzer sperren (temporaer)
- [ ] **USR-009**: Benutzer deaktivieren (permanent)
- [ ] **USR-010**: Login-Historie pro Benutzer
- [ ] **USR-011**: Gleichzeitige Sessions begrenzen

### 12.2 Self-Service fuer Mitarbeiter

- [ ] **USR-012**: Eigenes Passwort aendern
- [ ] **USR-013**: Eigene Kontaktdaten aendern
- [ ] **USR-014**: Profilbild hochladen
- [ ] **USR-015**: Benachrichtigungseinstellungen
- [ ] **USR-016**: Sprache waehlen
- [ ] **USR-017**: Zeitzone waehlen
- [ ] **USR-018**: Eigene Daten exportieren (DSGVO)
- [ ] **USR-019**: Eigene Login-Historie einsehen
- [ ] **USR-020**: Geraete verwalten (wo eingeloggt)

### 12.3 Support und Hilfe

- [ ] **USR-021**: Kontextbezogene Hilfe (Tooltips)
- [ ] **USR-022**: Hilfe-Center / FAQ
- [ ] **USR-023**: Video-Tutorials
- [ ] **USR-024**: In-App-Chat-Support
- [ ] **USR-025**: Support-Ticket erstellen
- [ ] **USR-026**: Feedback-Funktion
- [ ] **USR-027**: Onboarding-Tour fuer neue Benutzer
- [ ] **USR-028**: Changelog / Was ist neu

### 12.4 System-Administration

- [ ] **USR-029**: System-Status-Seite
- [ ] **USR-030**: Wartungsmodus aktivieren
- [ ] **USR-031**: System-weite Benachrichtigung senden
- [ ] **USR-032**: Cache leeren
- [ ] **USR-033**: Datenbank-Backup ausloesen
- [ ] **USR-034**: System-Logs einsehen
- [ ] **USR-035**: Performance-Monitoring
- [ ] **USR-036**: Speicherplatz-Uebersicht
- [ ] **USR-037**: Lizenz-Verwaltung
- [ ] **USR-038**: Feature-Flags verwalten

---

## 13. Archivierung und Datenhaltung

### 13.1 Archivierungsregeln

- [ ] **ARC-001**: Automatische Archivierung nach X Jahren
- [ ] **ARC-002**: Manuelle Archivierung
- [ ] **ARC-003**: Archivierte Daten nur lesen
- [ ] **ARC-004**: Archiv-Suche
- [ ] **ARC-005**: Archiv-Export
- [ ] **ARC-006**: Archiv-Restore (mit Berechtigung)
- [ ] **ARC-007**: Separates Archiv-System (Cold Storage)

### 13.2 Aufbewahrungsfristen

- [ ] **ARC-008**: 10 Jahre fuer Lohnunterlagen (HGB)
- [ ] **ARC-009**: 6 Jahre fuer steuerrelevante Unterlagen
- [ ] **ARC-010**: 3 Jahre nach Austritt (DSGVO-Empfehlung)
- [ ] **ARC-011**: Konfigurierbare Fristen pro Datentyp
- [ ] **ARC-012**: Automatische Loeschung nach Ablauf
- [ ] **ARC-013**: Loeschprotokoll fuehren

### 13.3 Daten-Lifecycle

- [ ] **ARC-014**: Aktiv > Archiviert > Anonymisiert > Geloescht
- [ ] **ARC-015**: Anonymisierung (Name > "Mitarbeiter 1234")
- [ ] **ARC-016**: Aggregierte Daten behalten (Statistik)
- [ ] **ARC-017**: Einzeldaten loeschen
- [ ] **ARC-018**: Backup-Retention-Policy

---

## 14. Benachrichtigungen und Kommunikation

### 14.1 Email-Benachrichtigungen

#### Fuer Mitarbeiter
- [ ] **NOT-001**: Antrag eingereicht (Bestaetigung)
- [ ] **NOT-002**: Antrag genehmigt
- [ ] **NOT-003**: Antrag abgelehnt
- [ ] **NOT-004**: Erinnerung: Zeitkorrektur erforderlich
- [ ] **NOT-005**: Erinnerung: Monat bitte pruefen
- [ ] **NOT-006**: Warnung: Gleitzeitkonto-Grenze erreicht
- [ ] **NOT-007**: Info: Resturlaub verfaellt bald

#### Fuer Vorgesetzte
- [ ] **NOT-008**: Neuer Antrag zur Genehmigung
- [ ] **NOT-009**: Erinnerung: Offene Antraege
- [ ] **NOT-010**: Team-Mitglied hat eingestempelt/ausgestempelt
- [ ] **NOT-011**: ArbZG-Verstoss bei Team-Mitglied
- [ ] **NOT-012**: Anomalie erkannt (zu viele Korrekturen)

#### Fuer HR/Admin
- [ ] **NOT-013**: Neuer Mitarbeiter angelegt
- [ ] **NOT-014**: Mitarbeiter ausgetreten
- [ ] **NOT-015**: Monatsabschluss erforderlich
- [ ] **NOT-016**: System-Fehler aufgetreten
- [ ] **NOT-017**: Lizenz laeuft ab
- [ ] **NOT-018**: Speicherplatz-Warnung

### 14.2 Push-Benachrichtigungen (App)

- [ ] **NOT-019**: Erinnerung: Einstempeln nicht vergessen
- [ ] **NOT-020**: Erinnerung: Ausstempeln nicht vergessen
- [ ] **NOT-021**: Antragsstatus geaendert
- [ ] **NOT-022**: Schichtplan veroeffentlicht

### 14.3 In-App-Benachrichtigungen

- [ ] **NOT-023**: Notification-Center
- [ ] **NOT-024**: Badge-Counter (ungelesen)
- [ ] **NOT-025**: Benachrichtigung als gelesen markieren
- [ ] **NOT-026**: Alle als gelesen markieren
- [ ] **NOT-027**: Benachrichtigungs-Historie

### 14.4 Benachrichtigungs-Einstellungen

- [ ] **NOT-028**: Kanael pro Benachrichtigungstyp waehlbar
- [ ] **NOT-029**: Email-Digest (taeglich/woechentlich statt sofort)
- [ ] **NOT-030**: Ruhezeiten (keine Push nachts)
- [ ] **NOT-031**: Abwesenheits-Modus (keine Emails im Urlaub)
- [ ] **NOT-032**: Admin-Override (kritische Nachrichten immer)

---

## 15. Edge-Cases und Sonderfaelle

### 15.1 Zeitzonenprobleme

- [ ] **EDG-001**: Mitarbeiter reist in andere Zeitzone
- [ ] **EDG-002**: Buchung um Mitternacht (welcher Tag?)
- [ ] **EDG-003**: Sommer-/Winterzeitumstellung
- [ ] **EDG-004**: Schicht ueber Mitternacht
- [ ] **EDG-005**: Internationales Team mit verschiedenen Zeitzonen
- [ ] **EDG-006**: Dienstreise mit Zeitverschiebung

### 15.2 Sonderfaelle bei Buchungen

- [ ] **EDG-007**: Doppeltes Kommen (ohne Gehen dazwischen)
- [ ] **EDG-008**: Doppeltes Gehen (ohne Kommen dazwischen)
- [ ] **EDG-009**: Gehen ohne Kommen
- [ ] **EDG-010**: Kommen ohne Gehen (vergessen auszustempeln)
- [ ] **EDG-011**: Buchung in der Zukunft
- [ ] **EDG-012**: Buchung weit in der Vergangenheit
- [ ] **EDG-013**: Mehrere Arbeitgeber am selben Tag (geringfuegig Beschaeftigte)
- [ ] **EDG-014**: Split-Shift (zwei Schichten am Tag mit langer Pause)
- [ ] **EDG-015**: Negative Arbeitszeit (Kommen nach Gehen)

### 15.3 Abteilungs- und Teamwechsel

- [ ] **EDG-016**: Mitarbeiter wechselt Abteilung (mitten im Monat)
- [ ] **EDG-017**: Mitarbeiter wechselt Standort
- [ ] **EDG-018**: Mitarbeiter wechselt Arbeitszeitmodell
- [ ] **EDG-019**: Mitarbeiter wechselt Vorgesetzten
- [ ] **EDG-020**: Abteilung wird aufgeloest (alle Mitarbeiter umziehen)
- [ ] **EDG-021**: Fusion zweier Abteilungen
- [ ] **EDG-022**: Firmenuebernahme (neuer Mandant)

### 15.4 Urlaubs-Sonderfaelle

- [ ] **EDG-023**: Urlaub bei Krankmeldung (Krankheit waehrend Urlaub)
- [ ] **EDG-024**: Urlaubsanspruch bei Austritt (Auszahlung vs. Freistellung)
- [ ] **EDG-025**: Urlaubsuebertragung bei Krankheit (15 Monate BUrlG)
- [ ] **EDG-026**: Urlaub bei Kurzarbeit
- [ ] **EDG-027**: Urlaub bei unbezahlter Freistellung
- [ ] **EDG-028**: Urlaubssperre rueckwirkend aufheben
- [ ] **EDG-029**: Halber Urlaubstag
- [ ] **EDG-030**: Urlaubstage in Stunden umrechnen (Teilzeit)

### 15.5 Technische Sonderfaelle

- [ ] **EDG-031**: Offline-Buchung (spaetere Sync)
- [ ] **EDG-032**: Server-Ausfall waehrend Buchung
- [ ] **EDG-033**: Doppelte Buchung durch Sync-Konflikt
- [ ] **EDG-034**: GPS-Fehler (falsche Koordinaten)
- [ ] **EDG-035**: Browser-Zeitabweichung vs. Server
- [ ] **EDG-036**: Manipulation von Client-Zeit (Betrugsversuch)
- [ ] **EDG-037**: Gleichzeitige Bearbeitung durch zwei Admins

### 15.6 Rechtliche Sonderfaelle

- [ ] **EDG-038**: Rueckwirkende Kuendigung (Buchungen rueckgaengig?)
- [ ] **EDG-039**: Arbeitsgericht fordert Zeitnachweise
- [ ] **EDG-040**: Zoll-Pruefung (Mindestlohn-Dokumentation)
- [ ] **EDG-041**: Insolvenz (Daten sichern)
- [ ] **EDG-042**: DSGVO-Auskunftsbegehren (komplette Historie)
- [ ] **EDG-043**: Whistleblower (Zugang zu Beweisen)
- [ ] **EDG-044**: Betriebspruefung (Daten-Export fuer Pruefer)

### 15.7 Krankheits-Sonderfaelle

- [ ] **EDG-045**: Krank am Feiertag
- [ ] **EDG-046**: Krank im Urlaub
- [ ] **EDG-047**: Teilweise arbeitsunfaehig (50%)
- [ ] **EDG-048**: Kind krank (Kindkranktage)
- [ ] **EDG-049**: Arbeitsunfall (andere Dokumentation)
- [ ] **EDG-050**: Wiedereingliederung nach langer Krankheit (BEM)
- [ ] **EDG-051**: Quarantaene (Corona, etc.)

### 15.8 Zuschlag-Sonderfaelle

- [ ] **EDG-052**: Feiertag faellt auf Sonntag
- [ ] **EDG-053**: Nachtschicht ueber Mitternacht in Feiertag
- [ ] **EDG-054**: Mehrere Zuschlaege gleichzeitig (Nacht + Sonntag)
- [ ] **EDG-055**: Zuschlag bei Gleitzeit (freiwillige Sonntagsarbeit)
- [ ] **EDG-056**: Rufbereitschaft wird zu Arbeit

---

## Zusammenfassung

### Anzahl der Anforderungen nach Kategorie

| Kategorie | Anzahl |
|-----------|--------|
| 1. Stammdatenverwaltung | 48 |
| 2. Organisationsstruktur | 30 |
| 3. Auftragsverwaltung | 42 |
| 4. Leistungsarten-Verwaltung | 34 |
| 5. Zeitmodelle | 63 |
| 6. Berechtigungen | 56 |
| 7. Genehmigungsworkflows | 60 |
| 8. Systemkonfiguration | 53 |
| 9. Reporting | 52 |
| 10. Schnittstellen | 44 |
| 11. Compliance | 42 |
| 12. Benutzerverwaltung | 38 |
| 13. Archivierung | 18 |
| 14. Benachrichtigungen | 32 |
| 15. Edge-Cases | 56 |
| **GESAMT** | **~668** |

### Priorisierung (Empfehlung)

#### Must-Have (MVP)
- Grundlegende Mitarbeiterverwaltung (MA-001 bis MA-016)
- Einfache Organisationsstruktur (ORG-001 bis ORG-013)
- Basis-Zeiterfassung mit Rundung (ZM-001 bis ZM-010, SYS-001 bis SYS-012)
- Grundlegende Berechtigungen (BER-001 bis BER-030)
- Einfache Genehmigungsworkflows (GEN-001 bis GEN-025)
- Basis-Reports (REP-001 bis REP-010)
- ArbZG-Compliance (COM-001 bis COM-010)

#### Should-Have (Phase 2)
- Erweiterte Zeitmodelle (Schicht, Gleitzeit)
- Auftragsverwaltung
- DATEV-Export
- Mehrstufige Workflows
- Email-Benachrichtigungen

#### Could-Have (Phase 3)
- Vollstaendige ERP-Integration
- Hardware-Integration
- Erweiterte Analytics
- SSO / LDAP
- Mobile App

#### Won't-Have (vorerst)
- Biometrische Erfassung
- KI-basierte Anomalie-Erkennung
- Multi-Language (ausser DE)

---

**Dokument-Status**: Vollstaendig
**Naechste Schritte**: Priorisierung mit Product Owner, User Stories ableiten
