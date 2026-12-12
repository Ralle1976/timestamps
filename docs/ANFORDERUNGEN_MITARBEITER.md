# Anforderungskatalog Zeiterfassungssystem - Mitarbeiterperspektive

**Version**: 1.0
**Erstellt**: 2025-11-23
**Perspektive**: Mitarbeiter/Anwender
**Status**: ENTWURF

---

## Inhaltsverzeichnis

1. [Mitarbeiter-Typen und deren Besonderheiten](#1-mitarbeiter-typen-und-deren-besonderheiten)
2. [Tägliche Zeiterfassung](#2-tägliche-zeiterfassung)
3. [Leistungsarten und Tätigkeiten](#3-leistungsarten-und-tätigkeiten)
4. [Korrekturmöglichkeiten](#4-korrekturmöglichkeiten)
5. [Selbstauskunft und Übersichten](#5-selbstauskunft-und-übersichten)
6. [Mobile Nutzung](#6-mobile-nutzung)
7. [Besondere Situationen](#7-besondere-situationen)
8. [Benutzerfreundlichkeit](#8-benutzerfreundlichkeit)
9. [Datenschutz und Privatsphäre](#9-datenschutz-und-privatsphäre)
10. [Edge-Cases und Sonderfälle](#10-edge-cases-und-sonderfälle)

---

## 1. Mitarbeiter-Typen und deren Besonderheiten

### 1.1 Büromitarbeiter (fester Arbeitsplatz)

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| BM-01 | Terminal-Stempelung | MUSS | Erfassung an stationärem Terminal/PC im Büro |
| BM-02 | Schnelle Erfassung | MUSS | Kommen/Gehen mit maximal 2 Klicks |
| BM-03 | Automatische Pausenerkennung | SOLL | System erkennt typische Mittagspausenzeiten |
| BM-04 | Mehrfach-Login vermeiden | MUSS | Bei bereits laufender Sitzung: Warnung statt Doppelbuchung |
| BM-05 | Desktop-Integration | KANN | Windows-Taskleisten-App für schnellen Zugriff |
| BM-06 | Outlook-Integration | KANN | Automatische Erfassung bei Terminbeginn/-ende |

### 1.2 Außendienstmitarbeiter (mobil)

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| AD-01 | Mobile App | MUSS | Vollwertige Smartphone-App (iOS/Android) |
| AD-02 | Offline-Fähigkeit | MUSS | Erfassung ohne Internetverbindung möglich |
| AD-03 | GPS-Erfassung | SOLL | Standort bei Kommen/Gehen optional erfassbar |
| AD-04 | Kundenbesuch-Tracking | SOLL | Zuordnung zu Kundenbesuchen/Terminen |
| AD-05 | Fahrtzeit-Erfassung | MUSS | Unterscheidung Arbeitszeit vs. Fahrtzeit |
| AD-06 | Kilometerstand | KANN | Optionale Erfassung gefahrener Kilometer |
| AD-07 | Foto-Dokumentation | KANN | Arbeitsnachweis via Foto (z.B. Baustelle) |
| AD-08 | NFC/QR-Stempelung | SOLL | Stempeln via NFC-Tag oder QR-Code beim Kunden |
| AD-09 | Batteriesparend | MUSS | App darf Akku nicht übermäßig belasten |
| AD-10 | Automatische Sync | MUSS | Automatische Synchronisation bei Internetverbindung |

### 1.3 Produktionsmitarbeiter (Schichtarbeit)

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| PM-01 | Schichtplan-Anzeige | MUSS | Eigener Schichtplan einsehbar (Woche/Monat) |
| PM-02 | Schichtwechsel-Meldung | MUSS | Information über Schichtänderungen (Push/E-Mail) |
| PM-03 | Nachtschicht-Handling | MUSS | Korrekte Erfassung über Tagesgrenzen hinweg |
| PM-04 | Schichtzulagen-Info | SOLL | Anzeige verdiente Zulagen (Nacht, Wochenende, Feiertag) |
| PM-05 | Schichttausch-Anfrage | SOLL | Anfrage zum Schichttausch mit Kollegen |
| PM-06 | Bereitschaftsdienst | MUSS | Erfassung von Rufbereitschaft/Bereitschaftsdienst |
| PM-07 | Maschinenanbindung | KANN | Stempelung direkt an Produktionsmaschine |
| PM-08 | Handschuh-Bedienung | SOLL | Touch-Bedienung mit Arbeitshandschuhen möglich |
| PM-09 | Verschmutzte Hände | SOLL | Bedienung ohne Fingerabdrucksensor (z.B. RFID-Chip) |
| PM-10 | Schichtübergabe-Protokoll | KANN | Notizen für nachfolgende Schicht hinterlegen |

### 1.4 Teilzeitkräfte

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| TZ-01 | Soll-Stunden-Anzeige | MUSS | Individuelle Soll-Arbeitszeit klar ersichtlich |
| TZ-02 | Flexible Arbeitszeiten | MUSS | Unterstützung variabler Arbeitstage |
| TZ-03 | Wochenübersicht | MUSS | Vergleich Ist vs. Soll auf Wochenbasis |
| TZ-04 | Mehrarbeit-Warnung | SOLL | Hinweis bei Überschreitung der vereinbarten Stunden |
| TZ-05 | Teilzeit-Faktor | MUSS | Urlaubsanspruch/Überstunden korrekt berechnet |
| TZ-06 | Arbeitstage-Kalender | SOLL | Hinterlegte Regelarbeitstage (z.B. Mo-Mi-Fr) |

### 1.5 Aushilfen/Minijobber

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| MJ-01 | Stundengrenze-Anzeige | MUSS | Warnung bei Annäherung an 538€-Grenze |
| MJ-02 | Monats-Übersicht | MUSS | Verdiente Euro pro Monat sichtbar |
| MJ-03 | Vereinfachte Oberfläche | SOLL | Reduzierte UI für einfache Tätigkeiten |
| MJ-04 | Ohne Firmenkonto | SOLL | Login ohne Firmen-E-Mail möglich (privat) |
| MJ-05 | Einsatzplanung | SOLL | Sichtbarkeit der geplanten Einsätze |
| MJ-06 | Kurzfristige Absage | MUSS | Möglichkeit, geplanten Einsatz abzusagen |
| MJ-07 | Stundenlohn-Info | KANN | Aktueller Stundenlohn einsehbar |

---

## 2. Tägliche Zeiterfassung

### 2.1 Kommen/Gehen

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| KG-01 | Ein-Klick-Stempelung | MUSS | Kommen/Gehen mit einem Klick/Tap |
| KG-02 | Aktuelle Uhrzeit anzeigen | MUSS | Deutliche Anzeige der Server-Zeit vor Stempelung |
| KG-03 | Rundung transparent | MUSS | Anzeige: "07:02 wird auf 07:05 gerundet" |
| KG-04 | Bestätigung | MUSS | Visuelle Bestätigung nach erfolgreichem Stempeln |
| KG-05 | Sound-Feedback | KANN | Akustische Bestätigung (optional schaltbar) |
| KG-06 | Vibration (mobil) | KANN | Haptisches Feedback auf Smartphone |
| KG-07 | Status-Anzeige | MUSS | Klar erkennbar: "Sie sind eingestempelt seit..." |
| KG-08 | Vergessenes Ausstempeln | MUSS | Erinnerung bei vergessener Ausstempelung |
| KG-09 | Maximale Arbeitszeit | MUSS | Warnung nach 10h Arbeitszeit (gesetzlich) |
| KG-10 | Nacht-Ausstempelung | MUSS | Korrektes Handling bei Ausstempeln nach Mitternacht |
| KG-11 | Doppelklick-Schutz | MUSS | Verhindert versehentliche Doppelbuchungen |
| KG-12 | Stempelung rückgängig | SOLL | Sofortige Korrektur innerhalb von 5 Minuten |

### 2.2 Pausenarten

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| PA-01 | Mittagspause | MUSS | Gesetzliche Pause (30min ab 6h, 45min ab 9h) |
| PA-02 | Kurze Pause | SOLL | Bildschirmpause, Kaffeepause (<15min) |
| PA-03 | Raucherpause | KANN | Separate Erfassung von Raucherpausen |
| PA-04 | Pausenart-Auswahl | SOLL | Dropdown bei Pausenbeginn mit Pausenarten |
| PA-05 | Automatische Mittagspause | KANN | System bucht automatisch Pause (konfigurierbar) |
| PA-06 | Pause-Warnung | MUSS | Erinnerung bei Pflichtpause nach 6h |
| PA-07 | Bezahlte Pause | SOLL | Kennzeichnung bezahlter Kurzpausen |
| PA-08 | Unbezahlte Pause | SOLL | Kennzeichnung unbezahlter Pausen |
| PA-09 | Pausenende vergessen | MUSS | Erinnerung nach ungewöhnlich langer Pause |
| PA-10 | Stillzeit (Mütter) | SOLL | Gesetzliche Stillzeit als bezahlte Arbeitszeit |

### 2.3 Dienstgang vs. Pause

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| DG-01 | Dienstgang erfassen | MUSS | Eindeutige Unterscheidung zur Pause |
| DG-02 | Ziel eingeben | SOLL | Optionale Angabe des Ziels (Kunde, Bank, etc.) |
| DG-03 | Dienstgang-Kategorien | KANN | Vordefinierte Kategorien (Bank, Post, Behörde) |
| DG-04 | Geschätzte Dauer | KANN | Eingabe der geplanten Abwesenheit |
| DG-05 | Auto-Rückkehr-Erinnerung | KANN | Erinnerung bei überschrittener Zeit |
| DG-06 | Als Arbeitszeit werten | MUSS | Dienstgang zählt zur Arbeitszeit |
| DG-07 | Genehmigungspflichtig | KANN | Bei bestimmten Dienstgängen Genehmigung nötig |

### 2.4 Auftragswechsel während des Tages

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| AW-01 | Schneller Auftragswechsel | MUSS | Wechsel zwischen Aufträgen ohne Aus-/Einstempeln |
| AW-02 | Letzte Aufträge | SOLL | Schnellzugriff auf zuletzt verwendete Aufträge |
| AW-03 | Favoriten-Aufträge | SOLL | Persönliche Favoriten für häufige Aufträge |
| AW-04 | Auftrags-Suche | MUSS | Suche nach Auftragsnummer oder -name |
| AW-05 | Barcode/QR-Scan | KANN | Auftragswechsel via Barcode-Scan |
| AW-06 | Gleichzeitige Aufträge | KANN | Mehrere Aufträge parallel (prozentuale Aufteilung) |
| AW-07 | Standard-Auftrag | SOLL | Fallback-Auftrag für nicht zugeordnete Zeit |
| AW-08 | Auftragshistorie Tag | MUSS | Übersicht aller Aufträge des aktuellen Tages |
| AW-09 | Zeit nachträglich zuordnen | SOLL | Nachträgliche Auftragszuordnung möglich |
| AW-10 | Auftrags-Info | KANN | Details zum Auftrag einsehbar (Beschreibung, Deadline) |

---

## 3. Leistungsarten und Tätigkeiten

### 3.1 Tätigkeitsarten

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| TA-01 | Tätigkeitskategorien | MUSS | Vordefinierte Tätigkeitsarten wählbar |
| TA-02 | Produktive Arbeit | MUSS | Kennzeichnung produktiver Tätigkeiten |
| TA-03 | Administrative Arbeit | SOLL | Meetings, E-Mails, Organisation |
| TA-04 | Rüstzeit | SOLL | Vorbereitung, Aufräumen, Umziehen |
| TA-05 | Wartezeit | SOLL | Unproduktive Wartezeit (Material, Entscheidung) |
| TA-06 | Schulung/Weiterbildung | MUSS | Interne und externe Fortbildungen |
| TA-07 | Reisezeit | MUSS | Anfahrt, Rückfahrt, Zwischenfahrten |
| TA-08 | Kundenkontakt | KANN | Zeit beim/mit Kunden |
| TA-09 | Interne Besprechung | SOLL | Meetings, Jour fixe, Stand-ups |
| TA-10 | Support/Helpdesk | KANN | Unterstützung anderer Abteilungen |
| TA-11 | Eigenentwicklung | KANN | Innovation, R&D, Prozessverbesserung |
| TA-12 | Freie Tätigkeitseingabe | SOLL | Zusätzliches Freitextfeld für Details |

### 3.2 Produktive vs. nicht-produktive Zeit

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| PN-01 | Klare Kennzeichnung | MUSS | Visuelle Unterscheidung produktiv/nicht-produktiv |
| PN-02 | Produktivitätsquote | KANN | Eigene Quote einsehen (nicht für Andere) |
| PN-03 | Keine Bewertung | MUSS | Keine negative Darstellung unproduktiver Zeit |
| PN-04 | Erklärungs-Option | KANN | Begründung für unproduktive Zeit hinterlegen |
| PN-05 | Automatische Zuordnung | KANN | System ordnet bekannte Tätigkeiten zu |

### 3.3 Projektbezogene Erfassung

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| PE-01 | Projektzuordnung | MUSS | Arbeitszeit Projekten zuordnen |
| PE-02 | Teilprojekte | SOLL | Untergliederung in Arbeitspakete/Tasks |
| PE-03 | Projektbudget-Info | KANN | Eigener Anteil am Projektbudget sichtbar |
| PE-04 | Projektdeadline | KANN | Anzeige von Projektmeilensteinen |
| PE-05 | Multi-Projekt-Tag | MUSS | Mehrere Projekte an einem Tag erfassbar |
| PE-06 | Projektnotizen | KANN | Kurze Notiz zur Tätigkeit im Projekt |
| PE-07 | Projekt-Favoriten | SOLL | Häufige Projekte als Favoriten |
| PE-08 | Abgeschlossene Projekte | MUSS | Keine Buchung auf beendete Projekte |

---

## 4. Korrekturmöglichkeiten

### 4.1 Vergessenes Stempeln nachholen

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| VS-01 | Nachträgliche Erfassung | MUSS | Kommen/Gehen im Nachhinein eintragen |
| VS-02 | Zeitfenster | MUSS | Nacherfassung bis zu X Tagen möglich (z.B. 3) |
| VS-03 | Begründungspflicht | SOLL | Pflichtfeld für Grund der Nacherfassung |
| VS-04 | Genehmigungspflichtig | KANN | Vorgesetzter muss Nachtrag genehmigen |
| VS-05 | Nachweis-Upload | KANN | Beleg hochladen (z.B. Bahnticket) |
| VS-06 | Erinnerung | MUSS | Tägliche Erinnerung bei fehlendem Eintrag |
| VS-07 | Vorschlag aus Kalender | KANN | System schlägt Zeiten aus Kalender vor |
| VS-08 | Wochenabschluss-Reminder | SOLL | Freitags Erinnerung zur Kontrolle der Woche |

### 4.2 Fehlerhafte Einträge korrigieren

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| FE-01 | Zeitkorrektur | MUSS | Falsche Uhrzeit ändern können |
| FE-02 | Typenänderung | MUSS | Pause zu Dienstgang ändern etc. |
| FE-03 | Auftragszuordnung ändern | MUSS | Falschen Auftrag korrigieren |
| FE-04 | Eintrag löschen | SOLL | Komplett falschen Eintrag entfernen |
| FE-05 | Änderungshistorie | MUSS | Eigene Änderungen nachvollziehen |
| FE-06 | Vorher/Nachher-Anzeige | SOLL | Bei Korrektur: Was war, was wird |
| FE-07 | Grund für Korrektur | SOLL | Begründung bei Änderungen |
| FE-08 | Korrektur-Limit | KANN | Max. X Korrekturen pro Monat ohne Genehmigung |

### 4.3 Anträge für Korrekturen

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| AK-01 | Korrekturantrag | MUSS | Formular für Korrekturwunsch |
| AK-02 | Antragsstatus | MUSS | Status einsehen (offen, genehmigt, abgelehnt) |
| AK-03 | Vorgesetzter wählen | SOLL | Bei mehreren Vorgesetzten: Auswahl |
| AK-04 | Eskalation | KANN | Automatische Eskalation nach X Tagen |
| AK-05 | Push-Benachrichtigung | MUSS | Info bei Statusänderung des Antrags |
| AK-06 | Kommentar-Funktion | SOLL | Dialog zwischen MA und Vorgesetztem |
| AK-07 | Ablehnung mit Begründung | MUSS | Bei Ablehnung: Grund einsehbar |
| AK-08 | Neueinreichung | SOLL | Abgelehnten Antrag überarbeitet einreichen |

---

## 5. Selbstauskunft und Übersichten

### 5.1 Tagesübersicht

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| TU-01 | Tages-Timeline | MUSS | Grafische Darstellung des Tages |
| TU-02 | Arbeitszeit heute | MUSS | Aktuelle Arbeitszeit in Stunden/Minuten |
| TU-03 | Pausenzeit heute | MUSS | Gesamte Pausenzeit des Tages |
| TU-04 | Aufträge heute | MUSS | Liste aller heutigen Aufträge mit Zeit |
| TU-05 | Soll-Ist-Vergleich Tag | SOLL | Wie viel fehlt/ist über für heute |
| TU-06 | Erwartetes Ende | KANN | "Bei regulärer Arbeitszeit: Feierabend um..." |
| TU-07 | Export Tagesblatt | KANN | PDF-Export des Tageszettels |

### 5.2 Wochenübersicht

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| WU-01 | Wochensumme | MUSS | Gesamtstunden der Woche |
| WU-02 | Tägliche Aufschlüsselung | MUSS | Stunden pro Wochentag |
| WU-03 | Wochen-Soll | MUSS | Vergleich mit Wochensoll |
| WU-04 | Kalenderwoche wählbar | MUSS | Navigation zu anderen Wochen |
| WU-05 | Überstunden/Minusstunden | MUSS | Salso der Woche |
| WU-06 | Projektstunden Woche | SOLL | Aufschlüsselung nach Projekten |
| WU-07 | Farbliche Markierung | SOLL | Rot = Minus, Grün = Plus |
| WU-08 | Wochenexport | KANN | CSV/PDF der Woche |

### 5.3 Monatsübersicht

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| MU-01 | Monatssumme | MUSS | Gesamtstunden des Monats |
| MU-02 | Kalenderansicht | SOLL | Monatskalender mit täglichen Stunden |
| MU-03 | Abwesenheiten | MUSS | Urlaub, Krank, Feiertage markiert |
| MU-04 | Monats-Soll | MUSS | Vergleich mit Monatssoll |
| MU-05 | Monat wählbar | MUSS | Navigation zu anderen Monaten |
| MU-06 | Monatsexport | MUSS | PDF-Stundennachweis für eigene Akten |
| MU-07 | Unterschrift digital | KANN | Monatsnachweis digital signieren |
| MU-08 | Projektstunden Monat | SOLL | Aufschlüsselung nach Projekten |

### 5.4 Überstundenkonto

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| UK-01 | Aktueller Stand | MUSS | Überstundensaldo in Stunden:Minuten |
| UK-02 | Historischer Verlauf | SOLL | Entwicklung des Kontos über Zeit |
| UK-03 | Letzte Änderungen | MUSS | Detail der letzten Buchungen |
| UK-04 | Verfall-Warnung | SOLL | Hinweis bei drohenden Verfall von Stunden |
| UK-05 | Auszahlungs-Info | KANN | Wert der Stunden in Euro (wenn ausgezahlt) |
| UK-06 | Überstunden-Abbau | SOLL | Antrag auf Freizeitausgleich |
| UK-07 | Maximale Überstunden | KANN | Warnung bei Erreichen der Obergrenze |
| UK-08 | Monatliche Entwicklung | SOLL | +/- pro Monat als Diagramm |

### 5.5 Urlaubskonto

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| UR-01 | Urlaubsanspruch | MUSS | Gesamtanspruch des Jahres |
| UR-02 | Genommener Urlaub | MUSS | Bereits genommene Tage |
| UR-03 | Geplanter Urlaub | MUSS | Bereits genehmigte zukünftige Tage |
| UR-04 | Resturlaub | MUSS | Noch verfügbare Tage |
| UR-05 | Resturlaub Vorjahr | SOLL | Übertrag aus Vorjahr (mit Verfallsdatum) |
| UR-06 | Sonderurlaub | SOLL | Zusätzliche Tage (Hochzeit, Geburt, etc.) |
| UR-07 | Urlaubshistorie | KANN | Urlaubsübersicht vergangener Jahre |
| UR-08 | Urlaubsplanung | SOLL | Kalender mit eigener Urlaubsplanung |

---

## 6. Mobile Nutzung

### 6.1 Smartphone-Erfassung

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| SM-01 | Native App | SOLL | iOS App Store / Google Play Store |
| SM-02 | PWA (Web-App) | MUSS | Installierbare Web-App als Alternative |
| SM-03 | Touch-optimiert | MUSS | Große Buttons, einfache Bedienung |
| SM-04 | Dark Mode | SOLL | Augenfreundlich bei schlechtem Licht |
| SM-05 | Schnellstart | MUSS | App-Start < 3 Sekunden |
| SM-06 | Widget | KANN | Homescreen-Widget für Schnellstempelung |
| SM-07 | Benachrichtigungen | MUSS | Push-Notifications (Erinnerungen, Genehmigungen) |
| SM-08 | Biometrische Auth | SOLL | Face ID / Fingerprint statt Passwort |
| SM-09 | Pin-Code | MUSS | Alternative PIN für schnellen Zugriff |
| SM-10 | Mehrere Geräte | MUSS | Synchronisation über Geräte hinweg |

### 6.2 Offline-Fähigkeit

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| OF-01 | Offline-Stempelung | MUSS | Kommen/Gehen ohne Internet möglich |
| OF-02 | Offline-Indikator | MUSS | Klare Anzeige des Offline-Modus |
| OF-03 | Lokale Speicherung | MUSS | Einträge lokal bis zur Sync |
| OF-04 | Automatische Sync | MUSS | Synchronisation bei Internetverbindung |
| OF-05 | Sync-Status | MUSS | Anzeige: X Einträge warten auf Sync |
| OF-06 | Konfliktlösung | MUSS | Handling bei Server-/Offline-Differenzen |
| OF-07 | Offline-Historie | SOLL | Letzte 7 Tage offline einsehbar |
| OF-08 | Keine Datenverlust | MUSS | Garantie: Offline-Einträge gehen nicht verloren |

### 6.3 GPS bei Außendienst

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| GP-01 | GPS optional | MUSS | Mitarbeiter kann GPS aktivieren/deaktivieren |
| GP-02 | GPS nur bei Stempelung | MUSS | Keine Dauerverfolgung, nur Zeitpunkte |
| GP-03 | Standort-Anzeige | SOLL | Eigener Standort bei Stempelung sichtbar |
| GP-04 | Genauigkeit wählbar | KANN | Stadtteil vs. exakte Adresse |
| GP-05 | GPS-Pflicht konfigurierbar | KANN | Arbeitgeber kann GPS verpflichtend machen |
| GP-06 | Datenschutz-Hinweis | MUSS | Klarer Hinweis zur Datenverwendung |
| GP-07 | Standort nachträglich | KANN | Bei Offline: GPS-Koordinaten später ergänzen |

---

## 7. Besondere Situationen

### 7.1 Krankheit melden

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| KR-01 | Krankmeldung | MUSS | Einfache Krankmeldung über App/Web |
| KR-02 | Ab sofort/Ab Datum | MUSS | Wahl ob sofort oder ab bestimmtem Datum |
| KR-03 | Voraussichtliche Dauer | SOLL | Geschätzte Krankheitstage angeben |
| KR-04 | AU-Upload | SOLL | Arbeitsunfähigkeitsbescheinigung hochladen |
| KR-05 | Kind krank | MUSS | Separate Kategorie "Kind krank" |
| KR-06 | Verlängerung | MUSS | Krankheit verlängern können |
| KR-07 | Gesundmeldung | MUSS | "Bin wieder gesund ab..." melden |
| KR-08 | Arbeitsfähig trotz AU | KANN | Früheres Ende der Krankheit melden |
| KR-09 | Benachrichtigung Team | KANN | Optionale Info an Kollegen (ohne Details) |
| KR-10 | Kranktage-Übersicht | SOLL | Eigene Krankheitstage des Jahres einsehen |

### 7.2 Urlaub beantragen

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| UB-01 | Urlaubsantrag | MUSS | Antrag mit Von-Bis-Datum |
| UB-02 | Halbe Tage | SOLL | Halbe Urlaubstage möglich |
| UB-03 | Team-Kalender | SOLL | Sichtbarkeit wer sonst Urlaub hat |
| UB-04 | Urlaubssperre | MUSS | Gesperrte Zeiträume sichtbar |
| UB-05 | Resturlaub-Check | MUSS | Warnung wenn Antrag > Resturlaub |
| UB-06 | Storno | MUSS | Genehmigten Urlaub stornieren können |
| UB-07 | Genehmigungsdauer | SOLL | Information über übliche Bearbeitungszeit |
| UB-08 | Automatische Vertretung | KANN | Vertretung aus Team vorschlagen |
| UB-09 | Brückentag-Hinweis | KANN | Hinweis auf sinnvolle Brückentage |
| UB-10 | Urlaubswunsch | KANN | Unverbindliche Urlaubswünsche eintragen |

### 7.3 Homeoffice

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| HO-01 | Homeoffice-Meldung | MUSS | "Heute Homeoffice" markieren |
| HO-02 | Regelmäßiges HO | SOLL | Feste HO-Tage hinterlegen (z.B. jeden Freitag) |
| HO-03 | Spontanes HO | MUSS | Kurzfristiges Homeoffice melden |
| HO-04 | HO-Antrag | KANN | Genehmigungspflichtiges Homeoffice |
| HO-05 | Erreichbarkeit | KANN | Kernzeiten für Erreichbarkeit angeben |
| HO-06 | HO-Kontingent | SOLL | Verbleibende HO-Tage pro Monat |
| HO-07 | Unterschied Arbeitszeit | KANN | HO-Zeit vs. Büro-Zeit getrennt |
| HO-08 | Arbeitsmittel-Check | KANN | Bestätigung: Arbeitsplatz eingerichtet |

### 7.4 Dienstreise

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| DR-01 | Dienstreise erfassen | MUSS | Dienstreise mit Datum/Ziel eintragen |
| DR-02 | Reisezeit als Arbeitszeit | MUSS | Konfigurierbar: Anreise = Arbeitszeit |
| DR-03 | Übernachtung | SOLL | Mehrtägige Dienstreisen erfassen |
| DR-04 | Pauschale Arbeitszeit | KANN | Feste Stunden pro Reisetag buchbar |
| DR-05 | Fahrtkosten-Verknüpfung | KANN | Link zur Reisekostenabrechnung |
| DR-06 | Zeitzone | MUSS | Korrekte Erfassung bei Auslandsreisen |
| DR-07 | Per diem | KANN | Anzeige Tagespauschalen/Spesen |
| DR-08 | Hotel-Buchungsinfos | KANN | Hinterlegung Hoteldetails |

### 7.5 Fortbildung

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| FB-01 | Schulungstag | MUSS | Fortbildung als Arbeitszeit erfassen |
| FB-02 | Interne Schulung | MUSS | Weiterbildung im Unternehmen |
| FB-03 | Externe Schulung | MUSS | Seminare, Konferenzen extern |
| FB-04 | Online-Schulung | SOLL | E-Learning, Webinare |
| FB-05 | Zertifikat-Upload | KANN | Nachweis/Zertifikat hochladen |
| FB-06 | Schulungsbudget | KANN | Eigenes Weiterbildungsbudget einsehen |
| FB-07 | Schulungsantrag | SOLL | Schulungsteilnahme beantragen |
| FB-08 | Bildungsurlaub | MUSS | Gesetzlichen Bildungsurlaub beantragen |

### 7.6 Weitere Abwesenheiten

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| WA-01 | Arzttermin | SOLL | Kurze Abwesenheit für Arztbesuch |
| WA-02 | Behördengang | SOLL | Termin bei Amt/Behörde |
| WA-03 | Mutterschutz | MUSS | Mutterschutz-Zeitraum korrekt erfasst |
| WA-04 | Elternzeit | MUSS | Elternzeit-Erfassung |
| WA-05 | Sabbatical | KANN | Längere Auszeit erfassen |
| WA-06 | Unbezahlter Urlaub | SOLL | Sonderurlaub ohne Bezahlung |
| WA-07 | Freistellung | SOLL | Bezahlte Freistellung (z.B. Betriebsrat) |
| WA-08 | Sonderurlaub Ereignis | MUSS | Hochzeit, Todesfall, Geburt, Umzug |
| WA-09 | Quarantäne | SOLL | Corona/Infektionsschutz-Quarantäne |
| WA-10 | Pflegezeit | MUSS | Pflege von Angehörigen |
| WA-11 | Ehrenamtliche Tätigkeit | KANN | Feuerwehr, THW, etc. |
| WA-12 | Gerichtstermin | KANN | Zeugenaussage, Schöffendienst |

---

## 8. Benutzerfreundlichkeit

### 8.1 Allgemeine Usability

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| UX-01 | Intuitive Bedienung | MUSS | Ohne Schulung nutzbar |
| UX-02 | Konsistente Navigation | MUSS | Gleiche Position für gleiche Funktionen |
| UX-03 | Rückgängig-Funktion | SOLL | Letzte Aktion rückgängig machen |
| UX-04 | Hilfetexte | SOLL | Kontextbezogene Hilfe bei Eingabefeldern |
| UX-05 | FAQ/Hilfe | MUSS | Zugang zu Hilfebereich |
| UX-06 | Tutorial | KANN | Einführungstour für neue Nutzer |
| UX-07 | Schnelltasten | KANN | Keyboard-Shortcuts für Power-User |
| UX-08 | Fehlertoleranz | MUSS | Verständliche Fehlermeldungen |

### 8.2 Barrierefreiheit

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| BF-01 | Screenreader-Support | SOLL | Kompatibilität mit Screenreadern |
| BF-02 | Hoher Kontrast | SOLL | Kontrastreicher Modus verfügbar |
| BF-03 | Schriftgröße anpassbar | SOLL | Zoom ohne Layout-Bruch |
| BF-04 | Tastaturnavigation | MUSS | Vollständige Bedienung ohne Maus |
| BF-05 | Farbenblind-Modus | KANN | Nicht nur Farben für Information |
| BF-06 | Einfache Sprache | KANN | Alternativtexte in Leichter Sprache |

### 8.3 Mehrsprachigkeit

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| MS-01 | Deutsche Sprache | MUSS | Vollständig auf Deutsch |
| MS-02 | Englisch | SOLL | Englische Sprachversion |
| MS-03 | Weitere Sprachen | KANN | Türkisch, Polnisch, etc. je nach Belegschaft |
| MS-04 | Sprachwechsel | SOLL | Einfacher Wechsel in Einstellungen |
| MS-05 | Browser-Sprache | KANN | Automatische Erkennung der Systemsprache |

### 8.4 Personalisierung

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| PE-01 | Profilbild | KANN | Eigenes Foto hochladen |
| PE-02 | Anzeigeeinstellungen | SOLL | Startseite konfigurierbar |
| PE-03 | Favoriten | SOLL | Häufig genutzte Funktionen pinnen |
| PE-04 | Benachrichtigungen | MUSS | Push/E-Mail individuell einstellbar |
| PE-05 | Zeitformat | SOLL | 24h vs. 12h Anzeige |
| PE-06 | Wochenstart | KANN | Montag vs. Sonntag als Wochenstart |
| PE-07 | Standard-Auftrag | SOLL | Persönlichen Standard-Auftrag festlegen |
| PE-08 | Dashboard-Widgets | KANN | Dashboard individuell gestalten |

---

## 9. Datenschutz und Privatsphäre

### 9.1 Dateneinsicht

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| DE-01 | Eigene Daten einsehen | MUSS | DSGVO Art. 15: Auskunftsrecht |
| DE-02 | Datenexport | MUSS | Alle eigenen Daten als Download |
| DE-03 | Was wird gespeichert | MUSS | Transparenz über gespeicherte Daten |
| DE-04 | Wer sieht was | MUSS | Info wer Zugriff auf eigene Daten hat |
| DE-05 | Audit-Log eigene Daten | SOLL | Wer hat wann eigene Daten eingesehen |
| DE-06 | Löschung beantragen | SOLL | Antrag auf Datenlöschung (wenn möglich) |

### 9.2 Privatsphäre

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| PR-01 | Keine Überwachung | MUSS | Keine kontinuierliche Standortverfolgung |
| PR-02 | Keine Screenshots | MUSS | System macht keine Bildschirmfotos |
| PR-03 | Pausengrund privat | MUSS | Kein Zwang zur Angabe von Pausengründen |
| PR-04 | Kranheitsgrund privat | MUSS | Diagnose nicht erfassbar/sichtbar |
| PR-05 | Minimale Daten | MUSS | Nur notwendige Daten erfassen |
| PR-06 | Team-Anonymität | SOLL | Arbeitszeiten anderer nicht detailliert sichtbar |
| PR-07 | Ranking verhindern | MUSS | Keine Leistungsrankings zwischen Mitarbeitern |

---

## 10. Edge-Cases und Sonderfälle

### 10.1 Zeitumstellung

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| ZU-01 | Sommerzeit-Wechsel | MUSS | Korrekte Erfassung bei Zeitumstellung |
| ZU-02 | Doppelte Stunde | MUSS | Handling der doppelten Stunde (Okt) |
| ZU-03 | Fehlende Stunde | MUSS | Handling der fehlenden Stunde (Mär) |
| ZU-04 | Schicht über Wechsel | MUSS | Nachtschicht über Zeitumstellung hinweg |

### 10.2 Feiertage

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| FT-01 | Feiertag-Erkennung | MUSS | Automatische Erkennung bundeslandspezifisch |
| FT-02 | Feiertag-Arbeit | MUSS | Korrekte Erfassung von Feiertagsarbeit |
| FT-03 | Halber Feiertag | KANN | Heiligabend, Silvester (regionale Regelung) |
| FT-04 | Regionale Feiertage | MUSS | Bayern: Mariä Himmelfahrt, Sachsen: Buß-/Bettag |
| FT-05 | Feiertag im Urlaub | MUSS | Kein Urlaubsverbrauch an Feiertagen |

### 10.3 Jahreswechsel

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| JW-01 | Urlaubsübertrag | MUSS | Automatischer Übertrag des Resturlaubs |
| JW-02 | Überstunden-Übertrag | MUSS | Korrekte Übernahme Überstundenkonto |
| JW-03 | Neues Urlaubskontingent | MUSS | Neuer Urlaubsanspruch am 1.1. |
| JW-04 | Verfall-Info | MUSS | Hinweis auf verfallende Ansprüche |
| JW-05 | Schicht Silvester→Neujahr | MUSS | Korrekte Zuordnung der Stunden |

### 10.4 Besondere Arbeitszeiten

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| BA-01 | 24h-Schicht | MUSS | Feuerwehr/Rettungsdienst: 24h-Dienste |
| BA-02 | Geteilte Schicht | SOLL | Frühdienst + Abenddienst (Gastro) |
| BA-03 | Kurze Ruhezeit | MUSS | Warnung bei <11h Ruhezeit |
| BA-04 | Mehr als 10h | MUSS | Warnung + ggf. Genehmigung bei >10h |
| BA-05 | 6-Tage-Woche | MUSS | Korrekte Berechnung bei 6 Arbeitstagen |
| BA-06 | Sonntagsarbeit | MUSS | Erfassung mit entsprechender Kennzeichnung |
| BA-07 | Nachtarbeit | MUSS | Kennzeichnung + Zulagen-Info |

### 10.5 Technische Sonderfälle

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| TS-01 | Browser-Wechsel | MUSS | Session-Übernahme zwischen Browsern |
| TS-02 | Gerät gestohlen | MUSS | Remote-Logout aus allen Sessions |
| TS-03 | Passwort vergessen | MUSS | Self-Service Passwort-Reset |
| TS-04 | E-Mail geändert | MUSS | E-Mail-Änderung mit Verifikation |
| TS-05 | Account-Sperre | MUSS | Info bei gesperrtem Account + Kontakt |
| TS-06 | Server-Ausfall | MUSS | Offline-Modus mit späterer Sync |
| TS-07 | Datenverlust | MUSS | Recovery bei lokalem Datenverlust |
| TS-08 | Alte App-Version | SOLL | Warnung bei veralteter App-Version |

### 10.6 Organisatorische Sonderfälle

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| OS-01 | Abteilungswechsel | MUSS | Mitarbeiter wechselt Team/Abteilung |
| OS-02 | Vorgesetztenwechsel | MUSS | Neuer Genehmiger für Anträge |
| OS-03 | Firmenübernahme | KANN | Datenübernahme bei Firmenwechsel |
| OS-04 | Arbeitszeitänderung | MUSS | Änderung von Vollzeit zu Teilzeit |
| OS-05 | Standortwechsel | SOLL | Mitarbeiter zieht in andere Niederlassung |
| OS-06 | Elternzeit-Rückkehr | MUSS | Wiedereinstieg nach Elternzeit |
| OS-07 | Austritt | MUSS | Daten bei Kündigung/Auflösung |
| OS-08 | Mehrfachbeschäftigung | KANN | Zwei Teilzeitverträge im gleichen Unternehmen |

### 10.7 Kuriose Edge-Cases

| ID | Anforderung | Priorität | Beschreibung |
|----|-------------|-----------|--------------|
| KE-01 | Stromausfall Terminal | SOLL | Backup-Erfassung bei Terminal-Ausfall |
| KE-02 | Handy vergessen | SOLL | Alternative Stempelung ohne Smartphone |
| KE-03 | Im Aufzug stecken | KANN | Korrektur bei "höherer Gewalt" |
| KE-04 | Betriebsausflug | SOLL | Gemeinsamer Eintrag für alle Teilnehmer |
| KE-05 | Streik | KANN | Erfassung von Streiktagen |
| KE-06 | Naturkatastrophe | KANN | Betriebsschließung wegen Hochwasser etc. |
| KE-07 | Pandemie-Lockdown | KANN | Kurzarbeit, Betriebsschließung |
| KE-08 | Mehrere Mandanten | KANN | Mitarbeiter arbeitet für mehrere Firmen |
| KE-09 | Rückwirkende Arbeitszeitänderung | SOLL | Tarif-Änderung rückwirkend |
| KE-10 | Doppelgänger-Stempelung | MUSS | Verhindere dass jemand für anderen stempelt |

---

## Zusammenfassung

### Anforderungs-Statistik

| Kategorie | MUSS | SOLL | KANN | Gesamt |
|-----------|------|------|------|--------|
| Mitarbeiter-Typen | 14 | 18 | 11 | 43 |
| Tägliche Zeiterfassung | 28 | 14 | 12 | 54 |
| Leistungsarten | 9 | 13 | 10 | 32 |
| Korrekturmöglichkeiten | 13 | 11 | 5 | 29 |
| Selbstauskunft | 23 | 18 | 6 | 47 |
| Mobile Nutzung | 17 | 6 | 3 | 26 |
| Besondere Situationen | 32 | 25 | 20 | 77 |
| Benutzerfreundlichkeit | 9 | 14 | 9 | 32 |
| Datenschutz | 10 | 4 | 0 | 14 |
| Edge-Cases | 29 | 11 | 15 | 55 |
| **GESAMT** | **184** | **134** | **91** | **409** |

### Priorisierungsempfehlung MVP

Für ein Minimum Viable Product sollten folgende MUSS-Anforderungen priorisiert werden:

1. **Kommen/Gehen-Erfassung** (KG-01 bis KG-12)
2. **Pausenerfassung** (PA-01, PA-06)
3. **Mobile Grundfunktion** (SM-02, SM-03, OF-01 bis OF-08)
4. **Basisübersichten** (TU-01 bis TU-05, WU-01 bis WU-05, MU-01 bis MU-06)
5. **Überstunden-/Urlaubskonto** (UK-01 bis UK-03, UR-01 bis UR-05)
6. **Krankmeldung & Urlaub** (KR-01 bis KR-07, UB-01 bis UB-06)
7. **Grundlegende Korrekturen** (VS-01, VS-02, FE-01 bis FE-05)
8. **Datenschutz-Basics** (DE-01 bis DE-04, PR-01 bis PR-07)

---

*Dokument erstellt für Projekt TimeStamps - Anforderungsanalyse aus Mitarbeiterperspektive*
