# Mitwirken an TimeStamps (Contributing)

Vielen Dank für Ihr Interesse an Beiträgen zu TimeStamps!

## Grundregeln für Pull Requests

1. **1 Issue = 1 fokussierter Pull Request:** Halten Sie Änderungen klein, nachvollziehbar und klar auf ein Problem oder Feature begrenzt. Eröffnen Sie vor größeren Umbauten zunächst ein Issue zur Abstimmung.
2. **Developer Certificate of Origin (DCO — Pflicht):** Alle Commits müssen signiert sein (`Signed-off-by:` via `git commit -s`). Damit bestätigen Sie, dass Sie berechtigt sind, den Beitrag unter der Projektlizenz einzureichen.
3. **Zero-Leak-Disziplin:** Committen Sie niemals `.env`-Dateien (außer `*.example`), Secrets, API-Keys, private IP-Adressen, interne Hostnamen oder lokale Rechnerpfade.

## Verbindliche Prüfungen vor jedem PR

Führen Sie vor dem Eröffnen eines Pull Requests alle lokalen Prüfungen aus:

### 1. Zero-Leak-Scanner
```sh
python scripts/check_zero_leak.py --mode tree --fail-on-findings
```

### 2. Backend-Prüfungen (`backend/`)
```sh
cd backend
python -m tests.contract_check
pytest tests/unit/ tests/compatibility/ tests/security/ -o addopts= -p no:cacheprovider -q
```

### 3. Frontend-Prüfungen (`frontend/`)
```sh
cd frontend
npm ci
npm run lint
npx tsc --noEmit
npm run test:run
npm run build
```

## Code- & Dokumentationsstil

- **Backend:** Python 3.12, klare Typannotationen, SQLAlchemy 2.0 async, strikte `tenant_id`-Isolation bei jeder Query, GoBD-Prinzip (Storno + Audit-Log statt physischem `DELETE`).
- **Frontend:** TypeScript strict, Tailwind CSS, semantische `--zr-*` Theme-Tokens (`DESIGN.md`), keine ungetesteten UI-Änderungen.
- **Sicherheit:** Gefundene Sicherheitslücken niemals als öffentliches Issue melden — siehe [`SECURITY.md`](SECURITY.md).

## AI-PR-Gate & Review-Schutz (`.github/workflows/ai-pr-gate.yml`)

Jeder eingehende Pull Request durchläuft automatisch den Workflow **`.github/workflows/ai-pr-gate.yml`**, damit weder externe noch interne Beiträge ungeprüft übernommen werden:

1. **`zero-leak`:** Führt `python scripts/check_zero_leak.py --mode tree --fail-on-findings`, die Scanner-Unit-Tests (`test_zero_leak_scanner.py`) und den statischen Router/Service/Repo-Vertragscheck (`python -m tests.contract_check`) aus.
2. **`unit-tests`:** Führt die Backend Unit- & Compatibility-Suite (`pytest tests/unit/ tests/compatibility/`) sowie den Frontend-Check (`lint`, `tsc`, `vitest`, `build`) als hartes Gate aus.
3. **`security-tests`:** Führt `pytest tests/security/` gegen PostgreSQL 15 aus, dokumentiert das Ergebnis transparent im Job-Summary und blockiert bei Regressionen gegenüber der Baseline.
4. **`ai-diff-audit` (Label-Gate `needs-ai-audit`):**
   - Analysiert jeden PR-Diff auf sicherheitskritische Pfade (`auth`, `alembic/versions`, `.github/workflows`, `security`, `export`, `gdpr`), Diff-Größe und Herkunft (externer Fork / Community-PR vs. Maintainer).
   - Markiert externe bzw. sicherheitsrelevante PRs automatisch mit dem Label **`needs-ai-audit`** (bzw. meldet die Prüfpflicht im Step-Summary, sofern ein Fork-Token keine Label-Schreibrechte besitzt) und erfordert vor dem Merge sowohl ein explizites Audit-Sign-off (`ai-audit-approved` bzw. Maintainer-Review durch `@Ralle1976`) als auch (falls im Repository konfiguriert) den optionalen AI-Diff-Reviewer-Hook (`vars.AI_PR_REVIEW_WEBHOOK_URL`).
   - Fremde Public-PRs werden **niemals** ohne bestandenes CI-Gate und abgeschlossenes Diff-Audit gemergt.

## Fachliche & rechtliche Mitwirkung (EU / DACH-Rechtskompass)

TimeStamps versteht sich als ehrliches Open-Source-Projekt ohne juristische Scheinversprechen. Besonders willkommen sind belegbare Pull Requests und Hinweise zu:

- Arbeitszeit- & Pausenrecht (z. B. Umsetzung `§ 16 Abs. 2 ArbZG-RefE`, Einordnung zu **BAG 5 AZR 51/24** vom 12.02.2025 bei automatischen Pausenabzügen, **BetrVG § 87 Abs. 1 Nr. 6** Mitbestimmung),
- Baulohn-, SOKA-BAU-, VMA- und Branchen-Tarifregeln sowie aktuellen gesetzlichen Schwellwerten (z. B. MiLoG, JArbSchG-Landesfeiertage),
- Barrierefreiheit (WCAG) und GoBD-Verfahrensdokumentation (`docs/compliance/LEGAL_BASIS_AND_LIMITATIONS.md`).

Bitte legen Sie jeder rechtlichen oder fachlichen Änderung verifizierbare Primärquellen (Gesetzestext, Urteils-Aktenzeichen, offizielle Behörden-Doku) sowie Unit-Tests bei.
