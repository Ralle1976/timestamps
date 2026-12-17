# TimeStamps Roadmap

Diese Roadmap dokumentiert den aktuellen Produktstand sowie geplante Ausbaustufen (ohne unverbindliche Liefertermin-Garantien). Details zu offenen rechtlichen und technischen Abgrenzungen stehen in [`docs/compliance/LEGAL_BASIS_AND_LIMITATIONS.md`](docs/compliance/LEGAL_BASIS_AND_LIMITATIONS.md) und [`docs/DACH_EU_FUTURE_LISTE.md`](docs/DACH_EU_FUTURE_LISTE.md).

## Umgesetzt (bis `v1.4.0`)
- **Kern & GoBD-Compliance:** Multi-Tenant-Zeiterfassung (PostgreSQL 16 + Redis 7), SHA-256-Audit-Hash-Chain, Storno-Prinzip, 3-Stufen-Monatsabschluss mit Retro-Deltas, Z1/Z2/Z3-Betriebsprüfungsexport, Live-GoBD-Verfahrensdokumentation.
- **Arbeitszeitrecht & Schutz:** ArbZG-10-Stufen-Rechenpipeline, JArbSchG inkl. Feiertage, MuSchG, MiLoG, D1-Auto-Pausen-Inbox (`BAG 5 AZR 51/24`), NTP-Serverzeitabgleich inkl. DNS-SSRF-/SNTP-Härtung.
- **Einsatzplanung & Baustelle:** Planer 2.0 (Woche/2-Wochen/Monat, Auftrags-Dock, Fahrzeug-/Maschinenspuren, Woche-kopieren & Ersatz-Assistent), GPS/OSM-Geofencing, Bauakte, digitale Prüfprotokolle (`TRBS 2121`, Brandschutz, `BGB/VOB`, `DGUV V3`), BMF-Reisepauschalen-Registry.
- **Analytics & Integrationen:** Audit-Forensik, typisierter Wunschbericht-Builder, Enterprise Analytics (`Feldzeit`, `Betriebsstatistik`, `DSGVO-Audit`), `X-API-Key` REST-API + API-Sandbox (`api-showcase/`), 17 Video-Walkthroughs & 13 Hilfe-Wizards.

## Kurzfristig / In Konsolidierung
- Offizielles GitHub-Pages-Publishing der Fokus-Zoom-Videos `16–17` (`planer-wochenplan`, `planer-serien-phasen`).
- Bereinigung der verbleibenden Security-Suite-Skips auf PostgreSQL-CI und Abschluss aller Mobile-Wrapper-End-to-End-Tests.
- Begleiteter Pilot- und Parallelbetrieb in realen Handwerksbetrieben vor Produktivfreigabe.

## Mittelfristig (Backlog aus `DACH_EU_FUTURE_LISTE.md`)
- **Lohn & Bau:** Offizielle DATEV-/SOKA-BAU-/eAU-Zertifizierung, Schlechtwetter-/Saison-KUG-Meldungsexport, AT (BUAK) & CH (GAV), GAEB X84/X86-Ist-Rückfluss.
- **Self-Service & Integrationen:** Ausgehende HTTP-Webhooks (`auftrag.created`, `monatsabschluss.closed`, `urlaub.approved`) und geführter Ersteinrichtungs-Assistent.
- **Lokale KI-Auswertung (Zero-SQL):** Übersetzung natürlicher Berichtsfragen in signierte Parameter gegen den typisierten Wunschbericht-Builder.
