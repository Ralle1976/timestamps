# DACH-Benchmark & Auswertung: Crewmeister, clockin, TimeTac, Clockodo vs. TimeStamps

Stand: 2026-12-14 · Quelle: Live-Analyse `crewmeister.com/de/zeiterfassung` (inkl. `/schichtplaner`, `/urlaubsplaner`, `/zeiterfassungssystem`) sowie Vergleich mit `clockin`, `TimeTac` und `Clockodo`.

---

## 1. Extrahierte Rechts-, Urteils- & Compliance-Schlagworte der Wettbewerber

| Schlagwort / Norm | Bedeutung im DACH-Markt (Benchmark) | Technische Umsetzung in TimeStamps (Ist + Ausbau) |
| :--- | :--- | :--- |
| **EuGH C-55/18 (Mai 2019)** | „Objektives, verlässliches und zugängliches System“ zur Messung täglicher Arbeitszeiten (Beginn, Ende, Dauer, Pausen) | Unveränderliche Server-Zeitstempel, Offline-PWA-Outbox (FIFO), vollständige Korrektur-/Änderungshistorie (`audit_change_history`), Zeitzonen- & Clock-Drift-Policy (Wave 6) |
| **BAG 1 ABR 22/21 (Sept 2022)** | Pflicht zur Arbeitszeiterfassung gilt direkt aus **§ 3 Abs. 2 Nr. 1 ArbSchG** für alle Betriebsgrößen | Zwangsläufige Kommen/Pause/Gehen-Logik über Web, App/PWA, Kiosk-Terminal und Kolonne |
| **ArbZG (§ 4, § 5, § 6, § 16 Abs. 2)** | Höchstarbeitszeit (8h/10h), gesetzliche Ruhepausen (30/45 Min.), 11h Ruhezeit, Nachweispflicht | Live-ArbZG-Wächter, konfigurierbare Pausenautomatik (`pausen_automatik.py`), Nachtschicht-Schutz, konfigurierbare ArbZG-Auswertungszeitzone (`settings_arbzg.py`) |
| **§ 17 MiLoG & § 2a SchwarzArbG** | Sofort-/Zeitdokumentation für Minijobs, Bau, Gebäudereinigung, Gastronomie (Zoll/FKS-Kontrollen) | `milog.py` + `mindestlohn_eur`-Prüfung, Zoll-/Stundenzettel-Exporte, Personalnummer/SV-/Steuer-ID-Verwaltung (admin/Lohn-beschränkt) |
| **DSGVO (Art. 5, 6, 9, 13, 17, 28, 32) & § 26 BDSG** | Datensparsamkeit, Einwilligung bei optionalen Profildaten, **Verbot nicht-erforderlicher Biometrie (Art. 9)**, Lösch-/Pseudonymisierungskonzept | Self-Hosted-Datenhoheit ohne fremden Cloud-Zwang; Art.-17-Pseudonymisierung mit HGB-§257-Erhalt; **Wave 7:** optionales Mitarbeiterfoto mit Einwilligungsnachweis, EXIF-Strip & Löschautomatik |
| **GoBD & HGB § 257** | Unveränderlichkeit, Storno statt Löschen, 10-Jahres-Aufbewahrung, Prüfer-Export | Kryptografische SHA-256 Audit-Hash-Chain, Read-Only Prüfer-Rolle (`pruefer_readonly`), Z1/Z2/Z3-Export, GoBD-Storno bei Konten |

---

## 2. Was Wettbewerber zeigen vs. Was wir konkret lernen & verbessern

| Thema | Benchmark-Befund (Crewmeister & DACH-Tools) | Aktueller Stand TimeStamps | Entscheidung & Präsenz-Zuordnung |
| :--- | :--- | :--- | :--- |
| **Mitarbeiterfoto / Profilbild** | Crewmeister Terminal-Mockup & clockin zeigen Mitarbeiter-Kacheln mit Foto; rechtlich sauber nur **freiwillig ohne Biometrie** (Art. 6 Abs. 1 lit. a DSGVO) | Bisher nur Fotos in der Bauakte (`bauakte.py`), noch kein Profilbild bei Mitarbeitern | **Umsetzen (Wave 7 · Haupt-App + Public Repo):** Optionaler Foto-Upload direkt bei Mitarbeiteranlage & im Detail-Drawer (Magic-Byte-Check, EXIF-Strip, 320×320 WebP, Einwilligungshinweis, Art.-17-Löschung). Anzeige über sicheres Auth-Blob in Mitarbeiterliste/-tabelle/-drawer sowie *nach PIN/Badge-Login* im `KioskTerminal` (datenschutzfreundlicher als offener Flur-Aushang). |
| **Optische Design-Varianten** | Klassische Anbieter bieten meist nur 1 starres UI (z. B. Orange-Grau bei Crewmeister oder festes Clean-UI bei Clockodo) | Bisher 5 Farbschemata (`bau_orange`..`alpin_graphit`) + Hell/Dunkel, aber nur 1 Form-/Dichte-Layout | **Umsetzen (Wave 7 · Haupt-App + Landingpage + Public Repo):** 4 echte strukturelle UI-Stilvarianten (`werkbank_klar`, `saas_modern`, `leitstand_kompakt`, `kontrast_barrierefrei`) kombinierbar mit den 5 Farbwelten + Hell/Dunkel + Wunsch-Hex. Präsentation per Mini-Vorschaukarten in Einstellungen & interaktiver Live-Testleiste auf der Demo-Landingpage. |
| **Offline-Fähigkeit & GPS** | Crewmeister App bewirbt Offline + GPS-Standort; clockin punktet mit Baustellendoku (Fotos/Skizzen) | IndexedDB-Outbox (FIFO + Quota Guard Wave 6), OSM GPS-Zonen & Bauakte mit Foto-Schwärzung bereits stärker umgesetzt | **Beibehalten & stärker zeigen:** Auf Landingpage & Vergleichstabelle sichtbar machen, da TimeStamps hier technisch tiefer ist. |
| **Rechtssicherheit & Vergleich auf Startseite** | „EuGH-Urteil, BAG-Urteil, §17 MiLoG, Zollkontrolle“ stehen prominent im Hero & FAQ | Bisher Fokus auf Tech-Stack & Sandbox-Rolleneinstieg | **Umsetzen (Demo-Landingpage + `/hilfe`):** Rechtssicherheits- & Normenblock (EuGH C-55/18, BAG 1 ABR 22/21, ArbZG, MiLoG, DSGVO, GoBD) + ehrlicher Mehrwert-Vergleich Cloud vs. Self-Hosted direkt in `DemoLandingGuide.tsx` und `helpContent.ts`. |
| **Freiwillige Urlaubs-/Schichtplanung** | Überschneidungswarnung bei Urlaub, Wochenplan-Vorlagen, Autom. Pausenabzug | `urlaub/AbwesenheitsMatrix`, `planungstafel`, `schichtplan`, `pausen_automatik` bereits vorhanden | **Kein Neubau nötig:** Bestehende Module in Schulung & Landingpage sauber verlinken. |
| **Unkluge / Überladene Ideen (abgelehnt)** | Biometrische Gesichtserkennung am Kiosk, aggressive Sales-Chatbots, Fake-Preiskalkulator | — | **Bewusst verworfen:** Art.-9-Biometrie im Kiosk wäre rechtlich hoch riskant; keine Verkaufsspielereien in Self-Hosted-App. |

---

## 3. Pflicht-Abgleich Hilfe, Checkliste & Video-Synchronität

- Jede wesentliche funktionale Erweiterung (Optische Stil-Varianten, Mitarbeiterfoto mit DSGVO-Pfad, Rechtssicherheits-Übersicht) wird:
  1. in `docs/SYSTEM_CHECKLIST_UND_ABDECKUNG.md` (Wave 6 + Wave 7) nachgeführt,
  2. in `/hilfe` (`helpContent.ts`, `ZweiStufenHilfeBlock.tsx`) und auf der Demo-Landingpage (`DemoLandingGuide.tsx`) dokumentiert,
  3. durch **Video 13 (`13-design-varianten-mitarbeiterfoto-rechtssicherheit.webm`)** im einheitlichen Studio-Orus-Standard (`48 kHz`) samt `videoGuides.ts` ergänzt, sodass Hilfe, Checkliste und Videos bruchfrei zusammenpassen.
