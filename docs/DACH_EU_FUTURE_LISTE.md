# DACH & EU Markt-Benchmark und Future-Liste (Produkt-Backlog)

Diese Future-Liste fasst Funktionswünsche und branchenspezifische Vertiefungen im DACH-/EU-Umfeld zusammen, die im Rahmen der Marktanalyse und Konzepterweiterung identifiziert wurden. Sie dient der transparenten Roadmap-Planung (keine ungeprüften Ad-hoc-Zusagen außerhalb des aktuellen Produktstands).

---

## 1. DACH- & EU-Compliance & Lohn-Vertiefung (Backlog)
- **Automatisierter BMF-Auslandspauschalen-Sync (VMA / R 9.11 LStR):**
  - Jährlich aktualisierte Verpflegungsmehraufwendungen & Übernachtungspauschalen für Deutschland, Österreich, Schweiz und EU/Drittländer (amtliche BMF-Schreiben zum 01.01. jeden Jahres).
  - Pre-Export-/Vor-Auswertungs-Prüfung („Sind aktuelle BMF-Tabellen geladen?“) mit Stichtagsversionierung, damit keine veralteten Pauschalen abgerechnet werden.
- **Soka-Bau / BRTV-Tiefbau-Erweiterung:**
  - Automatische Schlechtwettergeld-/Saison-KUG-Berechnung (Dezember–März) inkl. Meldungsexport.
- **AT & CH Spezifika:**
  - BUAK-Meldungen (Österreich Bauarbeiter-Urlaubs- und Abfertigungskasse) sowie GAV-Überzeit-/Spätschichtregeln (Schweiz).
- **GAEB X84 / X86 Rückfluss:**
  - Erweiterung des bestehenden GAEB-Imports (X81/X83) um Leistungsverzeichnis-Ist-Rückmeldung pro Auftragsposition.

## 2. Erweiterte Forensik, Zeitzonen & Datenanalyse
- **Anomalie- & Änderungskorrelation nach Zeitstempel:**
  - Gefilterte Forensik-Ansicht („Welche Zeitmodelle, Sätze oder Merkmale wurden rund um ein bestimmtes Buchungsdatum geändert?“), direkt verknüpft mit dem bestehenden `audit_change_history`-Log und den `MitarbeiterHistorie`-Einträgen.
- **Erweiterte KI-gestützte Wunschberichte (Lokale Small-LLM / Gemma Feasibility):**
  - *Architekturbewertung:* Auf einem typischen Cloud-VPS (4–8 vCPU, 8–16 GB RAM ohne dedizierte GPU) sind nur quantisierte 1B–4B-Modelle (z. B. **Gemma 3 1B/4B Q4_K_M** oder **Qwen 3 4B**) per `llama.cpp` mit ca. `8–20 Tokens/s` lauffähig.
  - *Sicherheits- & GoBD-Prinzip:* Ein LLM darf niemals direkt SQL auf Mandantentabellen ausführen (Tenant-Isolation & Halluzinationsrisiko). Stattdessen übersetzt das Modell natürliche Kundenfragen ausschließlich in **signierte Report-Parameter** (`zeitraum`, `abteilung`, `gruppierung`, `quadranten`) gegen die bestehende typisierte Analytics-API (`/api/v1/analytics/*`).

## 3. Produkt-Integration & Self-Service
- **Mandanten-Selbstregistrierung & geführtes Onboarding:** Interaktiver Ersteinrichtungs-Assistent analog zu *Stufe 1* (`/hilfe`) beim allerersten Admin-Login.
- **Webhooks für Push-Events:** Ausgehende HTTP-Webhooks (`auftrag.created`, `monatsabschluss.closed`, `urlaub.approved`) ergänzend zur bestehenden Pull/Push-REST-API (`X-API-Key`).
