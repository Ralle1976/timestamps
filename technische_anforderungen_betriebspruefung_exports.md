# Technische Anforderungen für Betriebsprüfungs-Exports

## 1. SV-PRÜFUNG (DRV, Sozialversicherung)

BP-001 MUSS: Vollständige Exportmöglichkeit aller versicherungsrechtlich relevanten Arbeitszeitdaten einschließlich täglicher Arbeitsbeginn, -ende und Pausenzeiten nach § 28 Abs. 1 SGB IV | Rechtsgrundlage: § 28 Abs. 1 SGB IV, § 2 Abs. 2 ArbZG

BP-002 MUSS: Nachweisbare und unveränderbare Speicherung aller Zeiterfassungsdaten mit Zeitstempel und Ersteller-Information für Prüfungsnachweise | Rechtsgrundlage: § 147 AO, GoBD

BP-003 SOLL: Automatisierte Exportfunktion für monatliche Zusammenfassungen der geleisteten Arbeitsstunden pro Mitarbeiter für DRV-Prüfungen | Rechtsgrundlage: § 28 Abs. 2 SGB IV

BP-004 MUSS: Exportmöglichkeit für Überstundenkonten und Ausgleichszeiten mit Nachweis der Einwilligung des Arbeitnehmers | Rechtsgrundlage: § 5 ArbZG, § 94 BetrVG

BP-005 SOLL: Detaillierte Nachverfolgung von Schichtarbeit und Nachtarbeitszeiten mit automatisierter Klassifizierung für SV-Träger | Rechtsgrundlage: § 6 ArbZG, § 2 ArbSchG

BP-006 MUSS: Vollständige Dokumentation von Fehlzeiten, Urlaub und Krankheitszeiten mit Begründung und Nachweis für SV-Prüfungen | Rechtsgrundlage: § 28 Abs. 1 SGB IV, BUrlG

## 2. LOHNSTEUERPRÜFUNG (Finanzamt, AO)

BP-007 MUSS: Export aller lohnrelevanten Zeitdaten für Lohn- und Gehaltsabrechnungen mit eindeutiger Zuordnung zum Abrechnungsmonat | Rechtsgrundlage: § 41 EStG, § 108 AO

BP-008 MUSS: Nachvollziehbare Berechnungsgrundlagen für geldwerte Vorteile und Sachbezüge basierend auf erfassten Arbeitszeiten | Rechtsgrundlage: § 8 EStG, LStR 2011

BP-009 SOLL: Automatisierte Zuordnung von Reisezeiten, Bereitschaftszeiten und Überstunden zu steuerlichen Kategorien mit Exportfunktion | Rechtsgrundlage: § 9 EStG, H 9.6 LStH

BP-010 MUSS: Vollständige Dokumentation von Homeoffice-Zeiten mit Nachweis der steuerlichen Voraussetzungen für jeden Arbeitstag | Rechtsgrundlage: § 9 EStG, § 4 Abs. 5 Satz 1 Nr. 6 EStG

BP-011 SOLL: Exportfunktion für Dienstwagen-Nutzungszeiten mit Fahrtenbuchmethode und automatischer Privatfahrt-Erfassung | Rechtsgrundlage: § 8 EStG, R 8.1 Abs. 9 LStR

BP-012 MUSS: Unveränderbare Archivierung aller zeitbezogenen Lohnunterlagen mit Zugriffsberechtigung für Finanzamtprüfer | Rechtsgrundlage: § 147 AO, § 14 EStG

## 3. FKS-PRÜFUNG (Zoll, Schwarzarbeit)

BP-013 MUSS: Lückenlose Dokumentation aller Beschäftigungszeiten mit Identifikation der beschäftigten Personen für FKS-Kontrollen | Rechtsgrundlage: § 2 SchwarzArbG, § 8 AEntG

BP-014 MUSS: Exportmöglichkeit für Mindestlohnnachweise mit stündlicher Aufschlüsselung der Arbeitszeiten und Vergütungen | Rechtsgrundlage: § 16 MiLoG, § 2 SchwarzArbG

BP-015 SOLL: Automatisierte Prüfung und Kennzeichnung von Zeiten mit Mindestlohn-Unterschreitung mit Warnfunktion | Rechtsgrundlage: § 17 MiLoG, § 2 Abs. 1 MiLoG

BP-016 MUSS: Vollständige Nachverfolgung von Leiharbeitszeiten mit Zuordnung zum Entleihbetrieb und Verleihbetrieb | Rechtsgrundlage: § 3 AÜG, § 8 AEntG

BP-017 SOLL: Exportfunktion für grenzüberschreitende Dienstleistungen mit Arbeitszeitnachweis für ausländische Mitarbeiter | Rechtsgrundlage: § 2 SchwarzArbG, § 1 AEntG

BP-018 MUSS: Unveränderbare Speicherung von Ausweis- und Beschäftigungsnachweisen mit zeitlicher Zuordnung zum Arbeitsbeginn | Rechtsgrundlage: § 2 SchwarzArbG, § 8a AÜG

## 4. EXPORT-FORMATE (CSV, XML, GoBD)

BP-019 MUSS: Standardisierter CSV-Export mit definiertem Feldschema und Kodierung (UTF-8) für alle Betriebsprüfungsdaten | Rechtsgrundlage: GoBD, § 147 AO

BP-020 SOLL: XML-Export nach XRechnung-Standard mit validierbarem Schema für automatisierte Prüfung durch Behörden | Rechtsgrundlage: GoBD, E-Government-Gesetz

BP-021 MUSS: Automatisierte Datenintegritätsprüfung mit Prüfsummenbildung vor jedem Export zur Manipulationssicherheit | Rechtsgrundlage: GoBD, § 147 AO

BP-022 SOLL: Export mit digitaler Signatur und Zeitstempel zur rechtsverbindlichen Dokumentation der Datenherkunft | Rechtsgrundlage: GoBD, eIDAS-Verordnung

BP-023 MUSS: Vollständige maschinelle Lesbarkeit aller Exportformate ohne proprietäre Software für Behördenzugang | Rechtsgrundlage: GoBD, § 147 AO

BP-024 SOLL: Automatisierte Versionsverwaltung aller Exportdateien mit Änderungshistorie und Zugriffsprotokollierung | Rechtsgrundlage: GoBD, DS-GVO