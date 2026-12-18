"""Unit & Staging-Apply tests for scripts/sync_from_private.py and check_zero_leak.py."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_zero_leak as zl  # noqa: E402
import sync_from_private as sync_mod  # noqa: E402

_BRAND_LOW = "zeit" + "ralle"
_BRAND_TITLE = "Zeit" + "Ralle"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )


def test_scrub_public_content_paths_workflows_limiter_email_and_brand() -> None:
    workflow_in = (
        f"working-directory: {_BRAND_LOW}/backend\n"
        f"cache-dependency-path: {_BRAND_LOW}/frontend/package-lock.json\n"
        f"run: python {_BRAND_LOW}/scripts/check_zero_leak.py --mode tree --fail-on-findings\n"
    )
    workflow_out = sync_mod.scrub_public_content(workflow_in, ".github/workflows/ai-pr-gate.yml")
    assert f"{_BRAND_LOW}/" not in workflow_out
    assert "working-directory: backend" in workflow_out
    assert "cache-dependency-path: frontend/package-lock.json" in workflow_out
    assert "run: python scripts/check_zero_leak.py --mode tree --fail-on-findings" in workflow_out
    assert zl.scan_text(workflow_out, path=".github/workflows/ai-pr-gate.yml") == []

    ip_10 = "10.0." + "0.0/8"
    ip_172 = "172.16." + "0.0/12"
    ip_192 = "192.168." + "0.0/16"
    limiter_in = (
        "import ipaddress\n"
        "_TRUSTED_PROXY_NETS = (\n"
        '    ipaddress.ip_network("127.0.0.0/8"),\n'
        f'    ipaddress.ip_network("{ip_10}"),\n'
        f'    ipaddress.ip_network("{ip_172}"),\n'
        f'    ipaddress.ip_network("{ip_192}"),\n'
        ")\n"
        "def client_ip_key(ip_obj):\n"
        "    is_trusted_proxy = any(ip_obj in net for net in _TRUSTED_PROXY_NETS)\n"
        "    return is_trusted_proxy\n"
    )
    limiter_out = sync_mod.scrub_public_content(limiter_in, "backend/app/core/limiter.py")
    assert "TRUSTED_PROXY_CIDRS" in limiter_out
    assert "ip_obj.is_private" in limiter_out
    assert zl.scan_text(limiter_out, path="backend/app/core/limiter.py") == []

    doc_in = (
        f"Kontakt: alerts@{_BRAND_LOW}.de oder admin@demo.{_BRAND_LOW}.local\n"
        f"Produkt: {_BRAND_TITLE} / compat_ident_keep\n"
    )
    doc_out = sync_mod.scrub_public_content(
        doc_in,
        "docs/INFO.md",
        preserve_identifiers=("compat_ident_keep",),
    )
    assert "alerts@example.com" in doc_out
    assert "admin@demo.timestamps.local" in doc_out
    assert "TimeStamps" in doc_out
    assert "compat_ident_keep" in doc_out
    assert zl.scan_text(doc_out, path="docs/INFO.md") == []


def test_apply_scrub_public_produces_zero_findings_on_target_repo(tmp_path: Path) -> None:
    priv = tmp_path / "private"
    pub = tmp_path / "public"
    (priv / _BRAND_LOW / "backend" / "app" / "core").mkdir(parents=True)
    (priv / _BRAND_LOW / "backend" / "migrations" / "versions").mkdir(parents=True)
    (priv / _BRAND_LOW / "frontend" / "src").mkdir(parents=True)
    (priv / "docs" / "qa" / "landing-auth" / "job-1").mkdir(parents=True)
    (priv / ".github" / "workflows").mkdir(parents=True)

    ip_10 = "10.0." + "0.0/8"
    ip_172 = "172.16." + "0.0/12"
    ip_192 = "192.168." + "0.0/16"
    (priv / _BRAND_LOW / "backend" / "app" / "core" / "limiter.py").write_text(
        "import ipaddress\n"
        "_TRUSTED_PROXY_NETS = (\n"
        f'    ipaddress.ip_network("{ip_10}"),\n'
        f'    ipaddress.ip_network("{ip_172}"),\n'
        f'    ipaddress.ip_network("{ip_192}"),\n'
        ")\n"
        "def f(ip_obj):\n"
        "    is_trusted_proxy = any(ip_obj in net for net in _TRUSTED_PROXY_NETS)\n"
        "    return is_trusted_proxy\n",
        encoding="utf-8",
    )
    (priv / _BRAND_LOW / "backend" / "migrations" / "versions" / f"f9a8_{_BRAND_LOW}_v2.py").write_text(
        f'"""{_BRAND_TITLE} migration"""\n',
        encoding="utf-8",
    )
    (priv / _BRAND_LOW / "frontend" / "src" / "main.ts").write_text(
        f"export const BRAND = '{_BRAND_TITLE}';\n",
        encoding="utf-8",
    )
    (priv / "docs" / "qa" / "landing-auth" / "job-1" / "leak.md").write_text(
        "C:\\" + "Users\\alice\\secret\n",
        encoding="utf-8",
    )
    (priv / "docs" / "PUBLIC_REPO_READINESS.md").write_text(
        f"{_BRAND_TITLE} internal readiness\n",
        encoding="utf-8",
    )
    (priv / ".github" / "workflows" / "ai-pr-gate.yml").write_text(
        f"working-directory: {_BRAND_LOW}/backend\n",
        encoding="utf-8",
    )
    (priv / "README.md").write_text("PRIVATE README DO NOT OVERWRITE", encoding="utf-8")

    # Prepare clean public git repo with preserved README.md
    pub.mkdir(parents=True)
    _git(pub, "init")
    _git(pub, "config", "user.name", "Test User")
    _git(pub, "config", "user.email", "test@example.com")
    (pub / "README.md").write_text("# TimeStamps Public\n", encoding="utf-8")
    _git(pub, "add", "README.md")
    _git(pub, "commit", "-s", "-m", "init public")

    plan = sync_mod.build_sync_plan(priv, pub, scrub_public=True)
    leaks = sync_mod.scan_candidate_leaks(priv, plan["to_copy"], scrub_public=True)
    assert leaks == []

    written = sync_mod.apply_sync(priv, pub, plan["to_copy"], scrub_public=True)
    assert written == 4  # limiter.py, renamed migration, main.ts, ai-pr-gate.yml
    assert (pub / "README.md").read_text(encoding="utf-8") == "# TimeStamps Public\n"
    assert not (pub / "docs" / "qa" / "landing-auth" / "job-1" / "leak.md").exists()
    assert not (pub / "docs" / "PUBLIC_REPO_READINESS.md").exists()
    assert (pub / "backend" / "migrations" / "versions" / "f9a8_timestamps_v2.py").is_file()

    _git(pub, "add", "-A")
    assert zl.main(["--root", str(pub), "--mode", "tree", "--fail-on-findings"]) == 0


def test_scrub_deployment_runbook_phrases() -> None:
    runbook_in = (
        f"Alle Compose-, Nginx- und Betriebs-Skripte liegen im Unterverzeichnis `{_BRAND_LOW}/`.\n"
        f"*(Befehle ab `{_BRAND_LOW}/` ausführen: `cd {_BRAND_LOW}`)*\n"
        f"# Gegen den laufenden Stack (aus {_BRAND_LOW}/, oder via scripts/run_migration.sh)\n"
        f"REHEARSAL_DB=zeiterfassung-rehearsal-db sh scripts/run_migration.sh\n"
        f"Siehe [`../{_BRAND_LOW}/docs/deployment/RELEASE.md`](../{_BRAND_LOW}/docs/deployment/RELEASE.md).\n"
        f"- Wiederherstellungsprüfung in eine temporäre Datenbank (aus `{_BRAND_LOW}/`):\n"
    )
    out = sync_mod.scrub_public_content(runbook_in, "docs/DEPLOYMENT_RUNBOOK.md")
    assert "``" not in out
    assert f"{_BRAND_LOW}/" not in out
    assert "im Repository-Root." in out
    assert "*(Befehle ab Repository-Root ausführen: `cd timestamps`)*" in out
    assert "# Gegen den laufenden Stack (aus dem Repository-Root, oder via scripts/run_migration.sh)" in out
    assert "REHEARSAL_DB=timestamps-rehearsal-db" in out
    assert "(../docs/deployment/RELEASE.md)" in out
    assert "- Wiederherstellungsprüfung in eine temporäre Datenbank (aus dem Repository-Root):" in out
    assert zl.scan_text(out, path="docs/DEPLOYMENT_RUNBOOK.md") == []


def test_selective_app_docs_and_mobile_wrapper_sync(tmp_path: Path) -> None:
    priv = tmp_path / "private"
    pub = tmp_path / "public"
    (priv / _BRAND_LOW / "docs" / "features").mkdir(parents=True)
    (priv / _BRAND_LOW / "docs" / "api").mkdir(parents=True)
    (priv / _BRAND_LOW / "docs" / "deployment").mkdir(parents=True)
    (priv / _BRAND_LOW / "docs" / "planning").mkdir(parents=True)
    (priv / _BRAND_LOW / "mobile-wrapper" / "src").mkdir(parents=True)
    (priv / _BRAND_LOW / "mobile-wrapper" / "android" / "app").mkdir(parents=True)
    (priv / _BRAND_LOW / "mobile-wrapper" / "ios" / "App").mkdir(parents=True)
    (priv / _BRAND_LOW / "mobile-wrapper" / "dist").mkdir(parents=True)
    (priv / _BRAND_LOW / "mobile-wrapper" / "node_modules" / "pkg").mkdir(parents=True)

    (priv / _BRAND_LOW / "docs" / "SYSTEM_CHECKLIST_UND_ABDECKUNG.md").write_text(
        f"# System-Checkliste {_BRAND_TITLE}\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "features" / "planer-2-arbeitsplatz-spec.md").write_text(
        "# Planer 2.0\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "api" / "GDPR_ENDPOINTS.md").write_text(
        "# GDPR Endpoints\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "deployment" / "RELEASE.md").write_text(
        "# Release\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "deployment" / "BACKUP_RUNBOOK.md").write_text(
        "# Backup Runbook\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "planning" / "phase1_tasks.md").write_text(
        "# Old 2025 planning\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "status_aktuell.md").write_text(
        "# Old status\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "docs" / "DEPLOYMENT_STATUS.md").write_text(
        "# Internal status\n", encoding="utf-8"
    )

    (priv / _BRAND_LOW / "mobile-wrapper" / "capacitor.config.ts").write_text(
        f"appId: 'com.example.{_BRAND_LOW}', appName: '{_BRAND_TITLE}'\n",
        encoding="utf-8",
    )
    (priv / _BRAND_LOW / "mobile-wrapper" / "README.md").write_text(
        f"cd {_BRAND_LOW}/mobile-wrapper\n",
        encoding="utf-8",
    )
    (priv / _BRAND_LOW / "mobile-wrapper" / "src" / "index.ts").write_text(
        "export const ok = true;\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "mobile-wrapper" / "android" / "app" / "build.gradle").write_text(
        "ignored\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "mobile-wrapper" / "ios" / "App" / "Info.plist").write_text(
        "ignored\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "mobile-wrapper" / "dist" / "bundle.js").write_text(
        "ignored\n", encoding="utf-8"
    )
    (priv / _BRAND_LOW / "mobile-wrapper" / "node_modules" / "pkg" / "index.js").write_text(
        "ignored\n", encoding="utf-8"
    )

    pub.mkdir(parents=True)
    _git(pub, "init")
    _git(pub, "config", "user.name", "Test User")
    _git(pub, "config", "user.email", "test@example.com")

    plan = sync_mod.build_sync_plan(priv, pub, scrub_public=True)
    assert sync_mod.scan_candidate_leaks(priv, plan["to_copy"], scrub_public=True) == []
    sync_mod.apply_sync(priv, pub, plan["to_copy"], scrub_public=True)

    assert (pub / "docs" / "SYSTEM_CHECKLIST_UND_ABDECKUNG.md").is_file()
    assert (pub / "docs" / "features" / "planer-2-arbeitsplatz-spec.md").is_file()
    assert (pub / "docs" / "api" / "GDPR_ENDPOINTS.md").is_file()
    assert (pub / "docs" / "deployment" / "RELEASE.md").is_file()
    assert (pub / "docs" / "deployment" / "BACKUP_RUNBOOK.md").is_file()
    assert not (pub / "docs" / "planning" / "phase1_tasks.md").exists()
    assert not (pub / "docs" / "status_aktuell.md").exists()
    assert not (pub / "docs" / "DEPLOYMENT_STATUS.md").exists()

    cap_cfg = (pub / "mobile-wrapper" / "capacitor.config.ts").read_text(encoding="utf-8")
    assert "com.example.timestamps" in cap_cfg
    assert "TimeStamps" in cap_cfg
    assert _BRAND_LOW not in cap_cfg.lower()
    mw_readme = (pub / "mobile-wrapper" / "README.md").read_text(encoding="utf-8")
    assert "cd mobile-wrapper" in mw_readme
    assert (pub / "mobile-wrapper" / "src" / "index.ts").is_file()
    assert not (pub / "mobile-wrapper" / "android").exists()
    assert not (pub / "mobile-wrapper" / "ios").exists()
    assert not (pub / "mobile-wrapper" / "dist").exists()
    assert not (pub / "mobile-wrapper" / "node_modules").exists()

    _git(pub, "add", "-A")
    assert zl.main(["--root", str(pub), "--mode", "tree", "--fail-on-findings"]) == 0


def test_release_parity_detects_missing_tag_and_matches_when_tagged(tmp_path: Path) -> None:
    pub = tmp_path / "public-rel"
    (pub / "frontend").mkdir(parents=True)
    (pub / "backend" / "app" / "core").mkdir(parents=True)
    (pub / "CHANGELOG.md").write_text("# Changelog\n\n## [1.4.0] — 2026-12-17\n- Feature\n", encoding="utf-8")
    (pub / "frontend" / "package.json").write_text('{"name": "timestamps-frontend", "version": "1.4.0"}\n', encoding="utf-8")
    (pub / "backend" / "app" / "core" / "config.py").write_text('class Settings:\n    VERSION: str = "1.4.0"\n', encoding="utf-8")

    _git(pub, "init")
    _git(pub, "config", "user.name", "Test User")
    _git(pub, "config", "user.email", "test@example.com")
    _git(pub, "add", "-A")
    _git(pub, "commit", "-m", "chore: release prep")

    drift = sync_mod.check_release_parity(pub)
    assert drift["ok"] is False
    assert drift["expected_tag"] == "v1.4.0"
    assert drift["tag_present"] is False
    assert any("missing git tag v1.4.0" in msg for msg in drift["issues"])

    _git(pub, "tag", "v1.4.0")
    ok_res = sync_mod.check_release_parity(pub)
    assert ok_res["ok"] is True
    assert ok_res["tag_present"] is True
    assert ok_res["tag_on_head"] is True

    (pub / "frontend" / "package.json").write_text('{"name": "timestamps-frontend", "version": "1.3.9"}\n', encoding="utf-8")
    mismatch = sync_mod.check_release_parity(pub)
    assert mismatch["ok"] is False
    assert any("version mismatch" in msg for msg in mismatch["issues"])


