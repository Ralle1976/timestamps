# Rechtliche Grundlagen, Validierbarkeit & offene Grenzen (EU / DACH)

**Stand:** 2026-12-14 · **Projekt:** TimeStamps (Open Source, Self-Hosted)  
**Wichtiger Hinweis:** Dieses Dokument ist eine technische System- und Quellenübersicht. **Es ist keine Rechts-, Steuer- oder Arbeitsrechtsberatung.** Betriebliche Einsatzregeln, Tarifverträge, Betriebsvereinbarungen (§ 87 Abs. 1 Nr. 6 BetrVG) und länderspezifische Besonderheiten müssen stets durch fachkundige Stellen (Arbeitsrecht, Steuerberatung, Betriebsrat, Datenschutzbeauftragte) für den konkreten Betrieb geprüft werden.

---

## 1. Grundsatz der Ehrlichkeit & Validierbarkeit

TimeStamps behauptet **nichts**, was im Quellcode nicht konkret prüfbar, getestet und nachvollziehbar ist:
- Jede implementierte Prüfregel verweist unten auf ihre **konkrete Implementierung und automatisierten Tests**.
- Wo Gesetzgebung noch im Entwurfsstadium ist, Gerichte strenge Nachweispflichten verlangen oder länderspezifische/tarifliche Ausnahmen bestehen, wird dies **offen als Klärungspunkt oder Ausbaustufe benannt**.
- **Open-Source-Einladung:** Da sich Rechtsprechung, Tarifverträge (z. B. BRTV / SOKA-BAU), Lohnstandards (DATEV / eAU) und gesetzliche Entwürfe laufend entwickeln, sind fachliche Hinweise, Korrekturen und Pull Requests von Juristen, Steuerberatern, Betriebsräten, Personalverantwortlichen und Entwicklern ausdrücklich willkommen: **<https://github.com/Ralle1976/timestamps>**

---

## 2. Drei-Stufen-Matrix: Was belegt ist — und was offen bleibt

### Stufe A: Im Code belegbar & durch automatisierte Tests validiert

| Thema / Norm | Konkrete gesetzliche/gerichtliche Vorgabe | Validierbare Umsetzung in TimeStamps | Nachweis im Code |
| :--- | :--- | :--- | :--- |
| **Grundpflicht Arbeitszeiterfassung** *(EuGH C-55/18, 14.05.2019; BAG 1 ABR 22/21, 13.09.2022; § 3 Abs. 2 Nr. 1 ArbSchG)* | Objektives, verlässliches und zugängliches System zur Aufzeichnung von Beginn, Ende, Dauer und Pausen der täglichen Arbeitszeit für alle Arbeitnehmer. | Zwangsläufige Kommen/Pause/Gehen-Erfassung (Web, Offline-PWA mit FIFO-IndexedDB-Outbox, stationärer Kiosk, Kolonne), serverseitige Zeitstempel & Clock-Drift-Policy (`drift_policy.py`). | `backend/app/routers/zeiterfassung_secure.py`, `backend/app/services/drift_policy.py`, `frontend/src/utils/outbox.ts` |
| **Arbeitszeitgesetz — Pausen & Höchstarbeitszeit** *(§§ 3, 4, 5, 6, 9, 11 ArbZG)* | Max. 8h/Tag (10h mit Ausgleich), 30 Min. Pause > 6h, 45 Min. > 9h (nur in Blöcken ≥ 15 Min. anrechenbar), min. 11h ununterbrochene Ruhezeit, Nachtarbeit (23–06h), Ersatzruhetage (14/56 Tage). | Zustandslose 10-Stufen-Rechenpipeline (`calc_engine.py`), Pausenblöcke strikt `>= 15 Min.`, 11h-Ruhezeit-Hardblock (HTTP 422 bei Arbeitsbeginn), konfigurierbare Auswertungszeitzone (`Europe/Berlin` / Auslandsauftrag). | `backend/app/domain/calc_engine.py`, `backend/app/services/pausen_automatik.py`, `backend/app/services/arbzg_erweitert.py`, `tests/test_golden_vectors_g01_g10.py` |
| **Automatischer Pausenabzug — Grenzen & Schutz** *(§ 4 ArbZG; BAG Urt. v. 12.02.2025 – 5 AZR 51/24)* | Das BAG entschied: Ein automatischer Software-Pausenabzug ist nicht pauschal verboten, **beweist vor Gericht aber nicht**, dass die Pause tatsächlich gewährt und genommen wurde. Bei schlüssigem Vortrag des Arbeitnehmers muss der Arbeitgeber konkret darlegen, wann und wie die Arbeitsunterbrechung möglich war. | Pausenautomatik ist strikt **Opt-in** (`pause_automatisch`, Default AUS), prüft auf 15-Min.-Blöcke, markiert Auto-Pausen in der **D1-Konflikt-Inbox** mit **30-Tage-Wiederholungszähler** und bietet 3 Entscheidungen (*Echte Pause nachtragen*, *Erinnern*, *Durchgearbeitet-Override* mit Pflichtcode + Begründung). | `backend/app/services/pausen_automatik.py`, `backend/app/routers/inbox.py`, `backend/tests/unit/test_wave2a_*.py` |
| **Jugendarbeitsschutz** *(§§ 8, 11, 14, 17 JArbSchG)* | Max. 8h/Tag, 40h/Woche, Arbeitszeitfenster 06:00–20:00, Pausen 30 Min. (> 4,5h) / 60 Min. (> 6h), Sonn- und Feiertagsverbot. | Eigene JArbSchG-Engine getrennt von ArbZG-Erwachsenenwerten; prüft seit Wave 8A auch Mandanten-Feiertage (`Feiertag`-Tabelle, Fallback bundeseinheitliche DE-Feiertage). *(Hinweis: Bundeslandspezifische Sonderregeln oder Ausnahmen nach § 17 Abs. 2 müssen vom Mandanten im Feiertagskalender gepflegt werden.)* | `backend/app/services/jarbschg_regeln.py`, `backend/app/services/jarbschg_compliance.py`, `backend/tests/unit/test_wave8_compliance.py` |
| **Mutterschutz** *(§§ 3–7 MuSchG)* | Beschäftigungsverbote, 8,5h/Tag bzw. 90h/Doppelwoche, Stillzeiten. | Dedizierte Profile, Verbotszeiträume, Stillzeiten und Gefährdungsbeurteilungs-Nachweise. *(Die fachliche Bewertung am Arbeitsplatz obliegt weiterhin Betriebsärztin/Arbeitgeber.)* | `backend/app/services/muschutz_service.py`, `backend/app/routers/muschutz.py` |
| **Mindestlohn & Aufzeichnungsfrist** *(§ 2, § 17 MiLoG; 5. MiLoV)* | Stundenlohnkontrolle gegen den gesetzlichen Mindestlohn (`13,90 €/h` ab 01.01.2026; `14,60 €/h` ab 01.01.2027) sowie Aufzeichnung binnen 7 Kalendertagen in betroffenen Branchen. | Prüfung je Mitarbeiter/Zeitraum inkl. 7-Tage-Lückenwarnung, FKS/Zoll-Export sowie automatischer Aktualitätswarnung (`GET /milog/aktualitaet`), falls der Mandantenwert unter 13,90 € (2026) bzw. 14,60 € (2027) liegt oder Jahre > 2027 ausgewertet werden. | `backend/app/services/milog_service.py`, `backend/app/routers/milog.py`, `backend/tests/unit/test_milog.py` |
| **Steuerfreie Verpflegungspauschalen & 3-Monats-Frist** *(BMF-Schreiben 05.12.2025; § 9 Abs. 4a Satz 6 EStG)* | Inland `14,00 €` (> 8h) / `28,00 €` (24h), Mahlzeitenkürzung 20/40/40 %, Auslandspauschalen, 3-Monats-Frist je Einsatzstelle mit Neubeginn erst nach ≥ 28 Tagen Unterbrechung. | BMF-2026-Tabellen + Kürzungslogik (`vma.py`), Aktualitätswarnung ab 2027 sowie `GET /aussendienst/dreimonatsfrist` inkl. 28-Tage-Unterbrechungsreset. | `backend/app/services/vma.py`, `backend/app/services/aussendienst_service.py`, `backend/tests/unit/test_wave8_compliance.py` |
| **GoBD-Unveränderbarkeit & Datenzugriff** *(HGB § 257, AO §§ 146, 147)* | Keine spurlosen Löschungen, chronologische Protokollierung, Z1/Z2/Z3-Prüferzugriff, Verfahrensdokumentation. | SHA-256 Hash-Chain (`audit_log`), append-only `audit_change_history` (DB-Trigger), Storno statt Delete, `MonatsRetroDelta`, `pruefer_readonly`, Z1/Z2/Z3-ZIP (`index.xml`), dynamischer Verfahrensdokumentations-Export (`GET /audit/verfahrensdokumentation`). | `backend/app/routers/audit.py`, `backend/app/services/gobd_verfahrensdoku_service.py`, `backend/app/services/gobd_z_export.py` |
| **DSGVO-Grundsätze** *(Art. 5, 6, 9, 17, 32 DSGVO)* | Verbot nicht-erforderlicher Biometrie (Art. 9), Datensparsamkeit beim GPS (kein Dauertracking), Löschkonzept (Art. 17). | Kiosk nutzt PIN/QR (keine Biometrie); GPS nur punktuell beim Stempeln mit Aufbewahrungsfrist; optionale Profilfotos nur mit Art.-6-Einwilligung + EXIF-Strip; Art.-17-Löschworkflow unter GoBD-Aufbewahrungscheck. | `backend/app/routers/kiosk.py`, `backend/app/services/gps_service.py`, `backend/app/routers/gdpr_deletion.py` |

### Stufe B: Teilweise umgesetzt / In aktiver Wave-8-Entwicklung

1. **DATEV-Schnittstelle (`hr:files`) & DACH-CSV-Profile:** Technische Generatoren für LODAS, Lohn & Gehalt, Lexware, ADDISON, Sage, Agenda und BRZ sind implementiert und gegen ein `MockTransport`-Testnetz geprüft, **aber noch nicht durch DATEV / Hersteller offiziell produktiv zertifiziert**.
2. **eAU-Abruf (Elektronische Arbeitsunfähigkeitsbescheinigung):** Krankmeldungen (`§ 5 EFZG`) werden direkt erfasst; ein vollautomatisierter Krankenkassen-/DATEV-eAU-Statusrückkanal fehlt noch.
3. **SOKA-BAU, Winterbeschäftigung & Bautagebuch:** Reine Rechen- und Datenmodelle entstehen in Wave 8B (`soka_bau_service.py`, `bautagebuch_service.py`); eine zertifizierte SOKA-BAU-/BRTV-Direktmeldung existiert noch nicht.
4. **Native Mobile-App (`Capacitor`) & Kiosk-NFC:** Aktuell als Offline-PWA (IndexedDB) + Web-Kiosk realisiert; `SQLCipher` / Hardware-Keystore / NFC-Reader sind auf der Wave-8-Roadmap.

### Stufe C: Rechtlich offen, schwebende Gesetzgebung oder betriebsspezifisch

| Offener Punkt | Warum hier keine pauschale Automatik greift | Was der Betrieb selbst klären muss |
| :--- | :--- | :--- |
| **BMAS-Arbeitszeitgesetz-Reform (§ 16 ArbZG Entwurf)** | Die geplante gesetzliche Kodifizierung (elektronische Formpflicht, Übergangsfristen nach Betriebsgröße, Ausnahmen für leitende Angestellte sowie Diskussion über wöchentliche statt täglicher Höchstarbeitszeit über Tarifverträge) ist politisch noch nicht als in Kraft getretenes Bundesgesetz abgeschlossen. | Aktuelle Verlautbarungen des BMAS verfolgen; Systemregeln nicht auf bloße Gesetzesentwürfe stützen. |
| **Betriebsverfassung (§ 87 Abs. 1 Nr. 6 BetrVG)** | Technische Zeiterfassungssysteme unterliegen bei bestehendem Betriebsrat der Mitbestimmung (z. B. Pausenautomatik, GPS-Zonen, Kiosk, Zweitmonitor). | Exportierte **GoBD- & System-Verfahrensdokumentation** als Grundlage für eine Betriebsvereinbarung nutzen. |
| **Tarifverträge, Branchenmindestlöhne & AT/CH-Kantone** | Neben dem gesetzlichen DE-Mindestlohn gelten je nach Gewerk (Bau, Elektro, Pflege, Gastro) höhere tarifliche Mindestlöhne/Zuschlagsregeln; in der Schweiz variieren Feiertage und GAV kantonal. | Mandantenspezifische Sätze, Feiertage und Zeitmodelle in TimeStamps aktiv prüfen und pflegen. |
| **Self-Hosted Datensicherung & 10-Jahres-Archiv** | GoBD/HGB verlangen sichere Unveränderbarkeit über gesetzliche Aufbewahrungsfristen. Bei Self-Hosting trägt der Betreiber die Verantwortung für Backups, Offsite-Kopien und Restore-Tests. | Regelmäßiges `pg_dump` + Volume-Backup (`scripts/offsite_backup.sh`) und dokumentierte Wiederherstellungsproben einrichten. |

---

## 3. Verifizierte öffentliche Primärquellen (Orientierung ohne Gewähr)

- **EU-Arbeitszeitrichtlinie 2003/88/EG (EUR-Lex):** <https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32003L0088>
- **EuGH Urteil C-55/18 („CCOO“, 14.05.2019 — InfoCuria):** <https://curia.europa.eu/juris/liste.jsf?num=C-55/18>
- **BMAS — Fragen und Antworten zur Arbeitszeiterfassung:** <https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Arbeitnehmerrechte/Arbeitszeitschutz/Fragen-und-Antworten/faq-arbeitszeiterfassung.html>
- **BMAS — Gesetzlicher Mindestlohn (inkl. 2026: 13,90 € / 2027: 14,60 €):** <https://www.bmas.de/DE/Arbeit/Arbeitsrecht/Mindestlohn/mindestlohn.html>
- **Bundesarbeitsgericht (BAG) Entscheidungsdatenbank** *(u. a. `1 ABR 22/21` Erfassungspflicht & `5 AZR 51/24` vom 12.02.2025 zum automatischen Pausenabzug)*: <https://www.bundesarbeitsgericht.de/entscheidungen/>
- **Gesetze im Internet (BMJ — ArbZG, JArbSchG, MuSchG, MiLoG, BetrVG, HGB, AO):** <https://www.gesetze-im-internet.de/>
- **BMF — Reisekosten / Verpflegungsmehraufwand Ausland & Inland:** <https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Steuerarten/Lohnsteuer/BMF_Schreiben_Allgemeines/bmf_schreiben_allgemeines.html>
- **GoBD (BMF-Schreiben zur ordnungsmäßigen Führung und Aufbewahrung von Büchern/Aufzeichnungen):** <https://www.bundesfinanzministerium.de/Web/DE/Themen/Steuern/Weitere_Steuerthemen/Betriebspruefung/GoBD/gobd.html>

---

## 4. Mitmachen im Open-Source-Projekt

Sie haben eine Abweichung entdeckt, kennen eine neue BAG-/EuGH-Entscheidung, ein tarifliches Detail oder möchten einen Lohn-/Schnittstellen-Abgleich beisteuern?
- **Issue oder Pull Request öffnen:** <https://github.com/Ralle1976/timestamps>
- Bitte möglichst mit **konkreter Fundstelle (Norm, Aktenzeichen, BMF-/BMAS-Quelle)** einreichen, damit jede Änderung sauber belegbar und testbar bleibt.
