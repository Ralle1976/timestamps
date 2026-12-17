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
