# Bautagebuch & SOKA-BAU/Winterbau — Fachspezifikation & Grenzen (Wave 8B)

Diese Module liefern **reine Domain- und Rechenkern-Services ohne Datenbank-DDL** als belastbare Vorbereitung fuer Bauhaupt- und Ausbaubetriebe.

## 1. Bautagebuch (`app/services/bautagebuch_service.py`)

- **Erfasste Elemente:** Wetter-Snapshot (`open-meteo` oder `manuell` mit Plausibilitätsprüfung `max >= min`), Gerätestunden & Kosten, Subunternehmer-Manntage nach Gewerk, Materialpositionen inkl. Lieferscheinnummer sowie VOB/B-Behinderungshinweise (Mindesttext >= 10 Zeichen bei aktivem Flag).
- **Ehrliche Abgrenzung:** Es handelt sich um ein technisches Struktur- und Aggregationsmodell. Eine gemeldete VOB-Behinderung ersetzt **keine** rechtsverbindliche Behinderungsanzeige gemaess § 6 VOB/B gegenueber dem Auftraggeber.

## 2. SOKA-BAU & Winterbeschäftigung (`app/services/soka_bau_service.py`)

- **Belegbare Rechengrundlagen (SGB III):**
  - Schlechtwetterzeit: 01.12. bis 31.03. (§ 101 Abs. 2 SGB III)
  - Mehraufwands-Wintergeld (MWG): 1,00 EUR/h vom 15.12. bis Monatsende Februar mit Monatsdeckeln (Dezember 90 h, Januar 180 h, Februar 180 h, § 102 Abs. 3 SGB III)
  - Zuschuss-Wintergeld (ZWG): bis zu 2,50 EUR/h bei Vorwegausgleich / Auflösung von Arbeitszeitguthaben (§ 102 Abs. 2 SGB III)
  - Winterbeschäftigungsumlage: Befristet abgesenkt auf **1,0 %** (0,6 % AG + 0,4 % AN) für **2026 und 2027**; regulärer Basissatz **2,0 %** (1,2 % AG + 0,8 % AN) sowie optionales Mandanten-Override.
- **Konfigurierbarkeit statt Scheinwahrheit:** Die Urlaubskassenquote (z. B. BRTV Bauhauptgewerbe Ost/West/Berlin) wird bewusst **nicht hart codiert**, sondern pro Mandant/Abruf uebergeben.
- **Offene Zertifizierung (`rechenkern_lokal_nicht_soka_zertifiziert`):** Offizielle elektronische Meldungen an SOKA-BAU oder DATEV-Baulohn sind nicht zertifiziert und erfordern vor Produktivnutzung eine baulohnfachliche Pruefung.
