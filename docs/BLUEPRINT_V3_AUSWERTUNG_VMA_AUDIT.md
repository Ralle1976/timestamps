# Blueprint v3 — Exklusiver Erfassungsmodus, Reporting-Portfolio, BMF-Auslands-VMA & GoBD-Suche

Stand: 2026-12-13

## 1. Exklusiver Erfassungsmodus je Mitarbeiter (`erfassungsmodus`)

Jeder Mitarbeiter besitzt genau **einen** im Admin-Bereich (`/mitarbeiter`) zugewiesenen Erfassungsmodus:

| Wert | Zielgruppe (Demo) | Sichtbare Oberfläche |
| :--- | :--- | :--- |
| `kommen_gehen` | Mitarbeiter (`Lukas Becker`) | Ausschließlich Kommen / Pause / Gehen + Schnellwahl-Stern (`QuickStampDial`) |
| `auftragsbezogen` | Monteur / Außendienst (`Anna Schmidt`) | Ausschließlich Einzel-Auftragsbuchung (inkl. Bautagesbericht & VMA) |
| `kolonne` | Kolonnenführer (`Markus Weber`) | Ausschließlich eigene Kolonne (Auswahl einzelner oder aller Kolonnenmitglieder) |
| `multikolonne` | Bauleiter (`Jan Hoffmann`) | Ausschließlich mehrere Kolonnen parallel (`Kolonne` & `Multikolonne`) |

**Technische Umsetzung:**
- Migration `z2b3c4d5e6f7_mitarbeiter_erfassungsmodus.py` ergänzt `mitarbeiter.erfassungsmodus` inkl. CheckConstraint.
- Dashboard, `/zeiterfassung` (`TimeTrackingPage.tsx`), `AuftragBuchungPanel.tsx` und `QuickStampDial.tsx` blenden artfremde Modi konsequent aus — ein gleichzeitiges Nebeneinander von `Kommen/Gehen` und `Auftragsbezogen` gibt es nicht.
- `DemoBanner.tsx` übergibt auf `/login` korrekt `scope: 'login'`, sodass der Banner-Tour-Button jederzeit funktioniert.

---

## 2. Auswertungs- & Nachweis-Portfolio

### 2.1 Endpunkte (`backend/app/routers/analytics.py` & `auswertung_portfolio_service.py`)
- `GET /analytics/arbeitsnachweis` (`format=json|csv|xlsx|pdf`): Freier Zeitraum (`von_datum`, `bis_datum`), optional 1 Mitarbeiter oder alle, Soll/Ist/Saldo, Pause, Zuschläge, ArbZG-Status.
- `GET /analytics/leistungsnachweis` (`format=json|csv|xlsx|pdf`): Laufende, abgeschlossene oder alle Aufträge (`bereich=laufend|abgeschlossen|alle`), Budget vs. Produktiv/Unproduktiv, Bautagesberichte, VMA & Übernachtung. Zusätzlich direkt auf `/auftraege` abrufbar.
- `GET /analytics/fehlzeiten` (`format=json|csv|xlsx|pdf`): Freier Zeitraum, Mitarbeiter-Auswahl, Kategoriefilter (`urlaub`, `krank_lfz`, `krank_ohne_lfz`, `ueberstundenabbau`, `sonstige`), Krankenquote %, Ausfallquote %, Bradford-Faktor, Monats- & Mitarbeiter-Diagramme.

### 2.2 Zielgruppen-Mehrwert & KI-/API-Schnittstelle
- **Personal & Lohn:** DATEV/LEXWARE-Exporte, Zuschläge, Abwesenheiten, VMA-Quittung.
- **Planung & Bauleitung:** Auftrags-Auslastung, Produktiv vs. Unproduktiv, Kolonnenkosten.
- **Controlling & GF:** Budget-Ampeln, Realkosten vs. Umsatz, ROI-Übersicht.
- **Betriebsrat & Prüfung:** ArbZG-Verstöße, GoBD-Unveränderbarkeit, Rollen-Datenschutz.
- **Offene API & lokale KI (z. B. Gemma 3 über Ollama):** Strukturierte JSON-Schnittstellen (`/analytics/*`, `/audit/suche`, `/aussendienst/vma-pauschalen`); für read-only KI-Zusammenfassungen empfiehlt sich ein dedizierter lokaler Modell-Host getrennt vom DB-/Produktions-Container (`>= 8 GB` RAM/VRAM bei quantisiertem Gemma 3 4B/12B).

---

## 3. Verpflegungsmehraufwand (VMA) & BMF-Auslandspauschalen

- Verankert in `backend/app/services/vma.py` nach **BMF-Schreiben vom 05.12.2025** (`BMF_STAND_JAHR = 2026`, `BMF_GUELTIG_AB = "2026-01-01"`).
- Enthält DE (14/28 EUR), AT (50/33 EUR, Hotel 117 EUR), CH/Bern/Genf, FR/Paris, IT/Rom/Mailand, NL, BE, LU, DK, PL, CZ, ES, GB/London, US.
- Mahlzeitenkürzung (`kuerze_verpflegung`): 20 % Frühstück, 40 % Mittag, 40 % Abend auf den 24h-Satz.
- `pruefe_bmf_aktualitaet()` liefert vor Abrechnungen/Auswertungen einen sichtbaren Aktualitäts- & Gewährleistungshinweis.

---

## 4. Forensische Audit-Suche & GoBD-Z1/Z2/Z3-Export

- `GET /audit/suche` kombiniert `audit_log` (Hash-Chain) und `audit_change_history` (Zeitpunkt, Zeitbereich `von`/`bis`, `entitaet_typ` z. B. `zeitmodell`/`zeiteintrag`/`mitarbeiter`, Bearbeiter & Volltext `q`).
- UI auf `/audit` (`AuditSuchePanel.tsx`) inkl. Direkt-Download `GoBD Z1/Z2/Z3 (.zip)`.
