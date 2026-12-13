"""Unit tests for scripts/check_zero_leak.py."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_zero_leak as zl  # noqa: E402


def test_scanner_self_clean() -> None:
    """The scanner script itself must produce zero findings when scanned."""
    scanner_path = SCRIPTS_DIR / "check_zero_leak.py"
    text = scanner_path.read_text(encoding="utf-8")
    findings = zl.scan_text(text, path="scripts/check_zero_leak.py", scope="tree")
    assert findings == []


def test_detects_secret_tokens_and_private_keys() -> None:
    sample = "\n".join([
        "OPENAI=" + "sk" + "-projAbCdEfGhIjKlMnOpQrStUv1234",
        "GH=" + "ghp" + "_1234567890abcdef1234567890abcdef",
        "GL=" + "glpat" + "-AbCdEfGhIjKlMnOpQrSt",
        "AWS=" + "AKIA" + "IOSFODNN799887766",
        "-----BEGIN " + "RSA PRIVATE KEY-----",
    ])
    findings = zl.scan_text(sample, path="app/config.py")
    cats = {f.category for f in findings}
    assert "secret_token" in cats
    assert "private_key" in cats
    assert len([f for f in findings if f.category == "secret_token"]) == 4


def test_ignores_known_placeholders() -> None:
    sample = 'JWT_SECRET="unit-test-only-placeholder-not-a-secret-0123456789"\nAPI_KEY="sk' + '-placeholder_example_1234567890"'
    findings = zl.scan_text(sample, path="tests/conftest.py")
    assert findings == []


def test_detects_local_paths_private_ips_and_internal_hosts() -> None:
    win_path = "C:\\" + "Users" + "\\alice\\secret\\repo"
    posix_path = "/" + "home" + "/bob/project/data"
    priv_ip = "192.168." + "10.42"
    int_host = "https://zeiterfassung." + "ralle" + "1976" + ".cloud"
    srv = "ssh " + "ionos" + "-srv2"
    sample = f"{win_path}\n{posix_path}\n{priv_ip}\n{int_host}\n{srv}\n"
    findings = zl.scan_text(sample, path="deploy.sh")
    cats = [f.category for f in findings]
    assert "local_path_windows" in cats
    assert "local_path_posix" in cats
    assert "private_ip" in cats
    assert cats.count("internal_host") == 2


def test_detects_non_fixture_emails_only() -> None:
    leaked = "personal.leak" + "@" + "private-company.de"
    sample = (
        "demo=admin@demo.timestamps.local\n"
        "doc=user@example.com\n"
        f"real={leaked}\n"
    )
    findings = zl.scan_text(sample, path="docs/contact.md")
    assert len(findings) == 1
    assert findings[0].category == "email_leak"
    assert findings[0].match == leaked


def test_path_artifacts_env_and_ai_files() -> None:
    assert zl.check_path_artifact(".env") is not None
    assert zl.check_path_artifact(".env.production") is not None
    assert zl.check_path_artifact(".env.example") is None
    assert zl.check_path_artifact("AGENTS" + ".md") is not None
    assert zl.check_path_artifact(".claude" + "rc") is not None
    assert zl.check_path_artifact("docs/RBAC_MATRIX.md") is None


def test_ai_trailer_detected() -> None:
    msg = "feat: add endpoint\n\n" + "Co-Authored" + "-By: Helper <noreply@example.com>\n"
    findings = zl.scan_text(msg, path="<commit-message>", scope="history", commit="abc1234")
    assert len(findings) == 1
    assert findings[0].category == "ai_trailer"
    assert findings[0].scope == "history"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )


def test_git_tree_and_deleted_secret_in_history(tmp_path: Path) -> None:
    repo = tmp_path / "clean_room_test"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")

    (repo / ".env.example").write_text("DATABASE_URL=postgresql://localhost/app\n", encoding="utf-8")
    (repo / ".env").write_text("API_KEY=" + "ghp" + "_secretTokenValue1234567890abcd\n", encoding="utf-8")
    _git(repo, "add", ".env.example", ".env")
    _git(repo, "commit", "-m", "initial commit with accidental env")

    # Even after deleting .env in a later commit, history scan must still catch it.
    _git(repo, "rm", ".env")
    (repo / "README.md").write_text("# Clean App\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "remove .env")

    tree_findings = zl.scan_working_tree(repo)
    assert tree_findings == []

    hist_findings = zl.scan_git_history(repo)
    hist_cats = {f.category for f in hist_findings}
    assert "env_file" in hist_cats
    assert "secret_token" in hist_cats

    # CLI exit code test: tree is clean (0), history fails with --fail-on-findings (1).
    assert zl.main(["--root", str(repo), "--mode", "tree", "--fail-on-findings"]) == 0
    assert zl.main(["--root", str(repo), "--mode", "history", "--fail-on-findings"]) == 1


def test_hardened_scanner_catches_vps_ip_baas_jwt_and_hex_secret():
    vps_ip = "87.106" + ".9.85"
    baas_ref = "jbvj" + "fstorpgdropxezrv"
    baas_host = "demo." + "supa" + "base.co"
    baas_env = "SUPA" + "BASE_SERVICE_ROLE_KEY=dummy"
    legacy_brand = "Zeit" + "Ralle"
    jwt_tok = "eyJ" + "hbGciOiJIUzI1NiJ9.payload123.sig456"
    jwt_hex = "JWT_SECRET=" + ("ab" * 24)
    win_ext = "E:\\" + "AGY-Work\\Zeiterfassung"
    blob = "\n".join([vps_ip, baas_ref, baas_host, baas_env, legacy_brand, jwt_tok, jwt_hex, win_ext])

    cats = {f.category for f in zl.scan_text(blob, path="docs/leak.md")}
    assert {
        "leaked_vps_ip",
        "baas_cloud_leak",
        "legacy_brand_leak",
        "jwt_token",
        "hardcoded_secret",
        "local_path_windows",
    } <= cats

    # Even inside tests/, leaked VPS IPs & secrets must still fail while synthetic RFC1918 fixtures pass.
    test_blob = vps_ip + "\n10.0.0.5\n"
    test_cats = {f.category for f in zl.scan_text(test_blob, path="backend/tests/unit/sample.py")}
    assert "leaked_vps_ip" in test_cats
    assert "private_ip" not in test_cats


def test_allowed_env_test_example_and_lockfile_emails():
    assert zl.check_path_artifact("backend/.env.test.example") is None
    assert zl.scan_text('{"email":"maint@' + 'pkg.org"}', path="frontend/package-lock.json") == []
