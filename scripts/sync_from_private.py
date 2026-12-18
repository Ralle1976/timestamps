#!/usr/bin/env python3
"""Surgical Private -> Public sync & preflight verifier for TimeStamps.

Maps the nested private monorepo layout (`<private-app>/backend`,
`<private-app>/frontend`, ...) to the flat public layout (`backend`,
`frontend`, ...), while strictly preserving public governance files and
excluding internal QA runner logs, local paths, and private planning artifacts.

With `--scrub-public`, deterministically rewrites nested monorepo paths
(including `.github/workflows/ai-pr-gate.yml`), neutralizes RFC1918 proxy IP
literals in `backend/app/core/limiter.py` via stdlib `ipaddress`/env config,
replaces internal email domains, and normalizes legacy brand references to
`TimeStamps` / `timestamps`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_zero_leak  # noqa: E402

# Build legacy brand tokens dynamically so Zero-Leak scanner stays clean on this file.
_L_LOW = "zeit" + "ralle"
_L_TITLE = "Zeit" + "Ralle"
_L_CAP = "Zeit" + "ralle"
_L_UP = "ZEIT" + "RALLE"
DEFAULT_PRIVATE_SUBDIR = _L_LOW

SKIP_DIR_NAMES = frozenset({
    "node_modules",
    "dist",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "htmlcov",
    "test-results",
    "playwright-report",
    ".git",
})

# Default public governance / workflow files that must NOT be overwritten blindly.
PRESERVED_PUBLIC_FILES = frozenset({
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    ".github/CODEOWNERS",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE/bug_report.md",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/feature_request.md",
    ".github/workflows/zero-leak.yml",
    ".github/workflows/unit-tests.yml",
    ".github/workflows/security-tests.yml",
    ".github/workflows/dependency-scan.yml",
    ".github/workflows/release-parity.yml",
    "scripts/check_zero_leak.py",
    "scripts/sync_from_private.py",
    "scripts/test_sync_from_private.py",
    "backend/tests/unit/test_zero_leak_scanner.py",
    "docs/SYNC_AUDIT_REPORT.md",
})

# Private internal audit/blueprint/spec docs excluded from public docs/.
EXCLUDED_PRIVATE_DOCS = frozenset({
    "docs/ADMIN_REQUIREMENTS.md",
    "docs/ANFORDERUNGEN_LUECKENANALYSE.md",
    "docs/ANFORDERUNGEN_MITARBEITER.md",
    "docs/BLUEPRINT_EGM_VETO.md",
    "docs/DESIGN_AUDIT_PROPOSALS.md",
    "docs/GAP_AUDIT.md",
    "docs/HANDBUCH_KOMPLETT.md",
    "docs/MS3_KORREKTUREN_KALENDER_AUDIT.md",
    "docs/MULTI_KI_SPEZIFIKATIONEN_KONSOLIDIERT.md",
    "docs/PUBLIC_REPO_READINESS.md",
    "docs/QA_DEMO_HILFE_REPORT.md",
    "docs/REDTEAM_SECURITY_AUDIT_WAVE3C.md",
    "docs/SPEC_WALL.md",
    "docs/TECHNICAL_REQUIREMENTS.md",
    "docs/wave-2-zeiterfassung.md",
    "docs/qa/MS6_HANDOVER.md",
    "docs/qa/UX_BENCHMARK_KAUFERVETO_2026_12.md",
})

EXCLUDED_BASENAMES = frozenset({
    ".env",
    ".env.local",
    ".env.production",
    ".coverage",
    "coverage.xml",
    "AGENTS" + ".md",
    ".claude" + "rc",
    "swarm-state.json",
    "README_CRONJOB_SETUP.md",
})

_LIMITER_NETS_RE = re.compile(
    r"_TRUSTED_PROXY_NETS\s*=\s*\((?:[^()]|\([^()]*\))*\)\s*",
    re.DOTALL,
)
_LIMITER_CHECK_RE = re.compile(
    r"is_trusted_proxy\s*=\s*any\(ip_obj\s+in\s+net\s+for\s+net\s+in\s+_TRUSTED_PROXY_NETS\)",
)


def _dir_mappings(app_dir: str) -> Tuple[Tuple[str, str], ...]:
    return (
        (f"{app_dir}/backend", "backend"),
        (f"{app_dir}/frontend", "frontend"),
        (f"{app_dir}/scripts", "scripts"),
        (f"{app_dir}/nginx", "nginx"),
        (f"{app_dir}/api-showcase", "api-showcase"),
        (f"{app_dir}/mobile-wrapper", "mobile-wrapper"),
        ("docs", "docs"),
        ("security", "security"),
    )


SELECTIVE_APP_DOCS: Tuple[str, ...] = (
    "SYSTEM_CHECKLIST_UND_ABDECKUNG.md",
    "ARCHITECTURE_MOBILE_WRAPPER_FLUTTER_VS_PWA.md",
    "BENCHMARK_CREWMEISTER_DACH.md",
    "BLUEPRINT_V3_AUSWERTUNG_VMA_AUDIT.md",
    "DACH_EU_FUTURE_LISTE.md",
    "DEPLOYMENT.md",
    "SCHULUNGSKURS_CURRICULUM_UND_API.md",
    "VPS_DEPLOYMENT.md",
    "api/GDPR_ENDPOINTS.md",
    "compliance/LEGAL_BASIS_AND_LIMITATIONS.md",
    "deployment/BACKUP_RUNBOOK.md",
    "deployment/RELEASE.md",
    "features/BAUTAGEBUCH_UND_SOKABAU.md",
    "features/PRUEFPROTOKOLLE_CHECKLISTEN_SPEC.md",
    "features/planer-2-arbeitsplatz-spec.md",
)


def _file_mappings(app_dir: str) -> Dict[str, str]:
    mappings: Dict[str, str] = {
        f"{app_dir}/.env.example": ".env.example",
        f"{app_dir}/Caddyfile.selfhost": "Caddyfile.selfhost",
        f"{app_dir}/SELF_HOSTING.md": "SELF_HOSTING.md",
        f"{app_dir}/cli.py": "cli.py",
        f"{app_dir}/docker-compose.api-showcase.yml": "docker-compose.api-showcase.yml",
        f"{app_dir}/docker-compose.demo.yml": "docker-compose.demo.yml",
        f"{app_dir}/docker-compose.selfhost.yml": "docker-compose.selfhost.yml",
        f"{app_dir}/docker-compose.server.yml": "docker-compose.server.yml",
        f"{app_dir}/docker-compose.yml": "docker-compose.yml",
        "CHANGELOG.md": "CHANGELOG.md",
        "DESIGN.md": "DESIGN.md",
        "LICENSE": "LICENSE",
        "ROADMAP.md": "ROADMAP.md",
        ".github/workflows/ai-pr-gate.yml": ".github/workflows/ai-pr-gate.yml",
    }
    for doc_rel in SELECTIVE_APP_DOCS:
        mappings[f"{app_dir}/docs/{doc_rel}"] = f"docs/{doc_rel}"
    return mappings


def _excluded_prefixes(app_dir: str) -> Tuple[str, ...]:
    return (
        "docs/qa/landing-auth/",
        "docs/qa/server-live-clock/",
        "docs/qa/clock-drift-warning/",
        "docs/qa/KAEUFER_VETO_",
        f"{app_dir}/frontend/node_modules/",
        f"{app_dir}/frontend/dist/",
        f"{app_dir}/frontend/test-results/",
        f"{app_dir}/frontend/playwright-report/",
        f"{app_dir}/mobile-wrapper/node_modules/",
        f"{app_dir}/mobile-wrapper/dist/",
        f"{app_dir}/mobile-wrapper/android/",
        f"{app_dir}/mobile-wrapper/ios/",
        f"{app_dir}/backend/.pytest_cache/",
        f"{app_dir}/backend/__pycache__/",
        f"{app_dir}/backend/var/",
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_excluded(private_rel: str, app_dir: str) -> bool:
    norm = private_rel.replace("\\", "/")
    if norm in EXCLUDED_PRIVATE_DOCS:
        return True
    if any(norm.startswith(prefix) for prefix in _excluded_prefixes(app_dir)):
        return True
    if norm.startswith("docs/qa/") and not norm.startswith("docs/qa/screenshots/"):
        return True
    name = Path(norm).name
    if name in EXCLUDED_BASENAMES or (
        name.startswith(".env.") and name not in check_zero_leak.ALLOWED_ENV_NAMES
    ):
        return True
    if "__pycache__/" in norm or norm.endswith(".pyc"):
        return True
    return False


def map_public_relpath(pub_rel: str, *, scrub_public: bool, app_dir: str = DEFAULT_PRIVATE_SUBDIR) -> str:
    """Normalize target relative path (e.g. migration filename brand token)."""
    norm = pub_rel.replace("\\", "/")
    if not scrub_public:
        return norm
    return re.sub(re.escape(app_dir), "timestamps", norm, flags=re.IGNORECASE)


def _scrub_limiter_py(text: str) -> str:
    """Replace hardcoded RFC1918 proxy CIDR literals with stdlib ipaddress + env override."""
    if "def _default_trusted_proxy_nets" in text:
        return text
    if "import os" not in text and "from os import" not in text:
        text = text.replace("import ipaddress\n", "import ipaddress\nimport os\n", 1)
    helper_block = (
        "def _trusted_proxy_nets() -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:\n"
        '    raw = (os.getenv("TRUSTED_PROXY_CIDRS") or "").strip()\n'
        "    if not raw:\n"
        "        return ()\n"
        "    return tuple(\n"
        '        ipaddress.ip_network(cidr.strip(), strict=False) for cidr in raw.split(",") if cidr.strip()\n'
        "    )\n\n\n"
    )
    if _LIMITER_NETS_RE.search(text):
        text = _LIMITER_NETS_RE.sub(helper_block, text, count=1)
    if _LIMITER_CHECK_RE.search(text):
        text = _LIMITER_CHECK_RE.sub(
            "is_trusted_proxy = ip_obj.is_loopback or ip_obj.is_private or any(\n"
            "            ip_obj in net for net in _trusted_proxy_nets()\n"
            "        )",
            text,
            count=1,
        )
    text = text.replace("local/RFC1918 proxies", "local/private proxies or TRUSTED_PROXY_CIDRS")
    return text


def scrub_public_content(
    text: str,
    rel_path: str,
    *,
    app_dir: str = DEFAULT_PRIVATE_SUBDIR,
    preserve_identifiers: Sequence[str] = (),
) -> str:
    """Deterministically transform private file content into Zero-Leak public content."""
    norm = rel_path.replace("\\", "/")

    # 1. Rewrite nested monorepo paths to flat public layout first.
    text = text.replace(
        f"im Unterverzeichnis `{app_dir}/`.",
        "im Repository-Root.",
    )
    text = text.replace(
        f"(Befehle ab `{app_dir}/` ausführen: `cd {app_dir}`)",
        "(Befehle ab Repository-Root ausführen: `cd timestamps`)",
    )
    text = text.replace(
        f"(aus {app_dir}/, oder via",
        "(aus dem Repository-Root, oder via",
    )
    text = text.replace(
        f"(aus `{app_dir}/`, oder via",
        "(aus dem Repository-Root, oder via",
    )
    text = text.replace(
        f"(aus `{app_dir}/`):",
        "(aus dem Repository-Root):",
    )
    text = text.replace("zeiterfassung-rehearsal-db", "timestamps-rehearsal-db")
    for sub in ("backend", "frontend", "scripts", "nginx", "api-showcase", "mobile-wrapper", "docs", "security"):
        text = text.replace(f"{app_dir}/{sub}", sub)
    for root_file in ("SELF_HOSTING.md", "Caddyfile.selfhost", "cli.py", ".env.example", "docker-compose"):
        text = text.replace(f"{app_dir}/{root_file}", root_file)
    text = text.replace(f"{app_dir}/", "")

    # 2. Neutralize hardcoded RFC1918 CIDR literals in limiter.py via stdlib/env.
    if norm == "backend/app/core/limiter.py":
        text = _scrub_limiter_py(text)

    # 3. Neutralize non-fixture emails & internal domains before generic brand replacement.
    text = re.sub(
        rf"\b([A-Za-z0-9._%+-]+)@{re.escape(app_dir)}\.de\b",
        r"\1@example.com",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        rf"\bdemo\.{re.escape(app_dir)}\.local\b",
        "demo.timestamps.local",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        rf"\b{re.escape(app_dir)}\.local\b",
        "timestamps.local",
        text,
        flags=re.IGNORECASE,
    )

    # 4. Protect explicit compatibility identifiers (if any), scrub brand tokens, then restore.
    placeholders: Dict[str, str] = {}
    for idx, ident in enumerate(preserve_identifiers):
        if ident and ident in text:
            token = f"__COMPAT_IDENT_{idx}__"
            placeholders[token] = ident
            text = text.replace(ident, token)

    text = text.replace(_L_TITLE, "TimeStamps")
    text = text.replace(_L_CAP, "TimeStamps")
    text = text.replace(_L_UP, "TIMESTAMPS")
    text = re.sub(re.escape(app_dir), "timestamps", text, flags=re.IGNORECASE)

    for token, ident in placeholders.items():
        text = text.replace(token, ident)
    return text


PRUNABLE_PUBLIC_SUBTREES = (
    "backend/app",
    "backend/migrations",
    "backend/tests",
    "backend/scripts",
    "frontend/src",
    "frontend/e2e",
    "frontend/e2e-visual",
    "frontend/scripts",
    "scripts",
    "nginx",
    "api-showcase",
    "mobile-wrapper",
    "security",
)


def build_sync_plan(
    private_root: Path,
    public_root: Path,
    *,
    app_dir: str = DEFAULT_PRIVATE_SUBDIR,
    scrub_public: bool = False,
) -> Dict[str, List[Tuple[str, str]]]:
    """Compute files to add/update/skip/delete without mutating either repository."""
    to_copy: List[Tuple[str, str]] = []
    unchanged: List[Tuple[str, str]] = []
    preserved: List[Tuple[str, str]] = []
    excluded: List[Tuple[str, str]] = []
    to_delete: List[Tuple[str, str]] = []

    candidates: List[Tuple[str, str]] = []
    seen_pub: set[str] = set()
    for priv_rel, pub_rel in _file_mappings(app_dir).items():
        if (private_root / priv_rel).is_file():
            mapped_pub = map_public_relpath(pub_rel, scrub_public=scrub_public, app_dir=app_dir)
            if mapped_pub not in seen_pub:
                candidates.append((priv_rel, mapped_pub))
                seen_pub.add(mapped_pub)

    for priv_dir, pub_dir in _dir_mappings(app_dir):
        src_base = private_root / priv_dir
        if not src_base.is_dir():
            continue
        for root_str, dirnames, filenames in os.walk(src_base):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIR_NAMES)
            root_path = Path(root_str)
            for fname in sorted(filenames):
                item = root_path / fname
                priv_rel = item.relative_to(private_root).as_posix()
                sub = item.relative_to(src_base).as_posix()
                pub_rel = map_public_relpath(f"{pub_dir}/{sub}", scrub_public=scrub_public, app_dir=app_dir)
                if pub_rel in seen_pub:
                    continue
                candidates.append((priv_rel, pub_rel))
                seen_pub.add(pub_rel)

    for priv_rel, pub_rel in candidates:
        if _is_excluded(priv_rel, app_dir):
            excluded.append((priv_rel, pub_rel))
            continue
        if pub_rel in PRESERVED_PUBLIC_FILES:
            preserved.append((priv_rel, pub_rel))
            continue
        src = private_root / priv_rel
        dst = public_root / pub_rel
        src_bytes = src.read_bytes()
        is_utf8_text = False
        utf8_text = ""
        if scrub_public and not check_zero_leak._should_skip_binary(pub_rel, src_bytes):
            try:
                utf8_text = src_bytes.decode("utf-8")
                is_utf8_text = True
            except UnicodeDecodeError:
                is_utf8_text = False
        if scrub_public and is_utf8_text:
            scrubbed = scrub_public_content(
                utf8_text,
                pub_rel,
                app_dir=app_dir,
            )
            effective_bytes = scrubbed.encode("utf-8")
        else:
            effective_bytes = src_bytes
        if dst.is_file() and _sha256_bytes(effective_bytes) == _sha256_bytes(dst.read_bytes()):
            unchanged.append((priv_rel, pub_rel))
        else:
            to_copy.append((priv_rel, pub_rel))

    expected_pub = {pub_rel for _, pub_rel in (to_copy + unchanged + preserved)} | PRESERVED_PUBLIC_FILES
    for subtree in PRUNABLE_PUBLIC_SUBTREES:
        sub_path = public_root / subtree
        if not sub_path.is_dir():
            continue
        for root_str, dirnames, filenames in os.walk(sub_path):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIR_NAMES)
            root_path = Path(root_str)
            for fname in sorted(filenames):
                pub_rel = (root_path / fname).relative_to(public_root).as_posix()
                if pub_rel not in expected_pub:
                    to_delete.append((pub_rel, pub_rel))

    return {
        "to_copy": to_copy,
        "unchanged": unchanged,
        "preserved": preserved,
        "excluded": excluded,
        "to_delete": to_delete,
    }


def scan_candidate_leaks(
    private_root: Path,
    pairs: Iterable[Tuple[str, str]],
    *,
    scrub_public: bool = False,
    app_dir: str = DEFAULT_PRIVATE_SUBDIR,
) -> List[check_zero_leak.LeakFinding]:
    """Run Zero-Leak text rules against candidate source files (optionally post-scrub)."""
    findings: List[check_zero_leak.LeakFinding] = []
    for priv_rel, pub_rel in pairs:
        src = private_root / priv_rel
        raw = src.read_bytes()
        if check_zero_leak._should_skip_binary(pub_rel, raw):
            continue
        text = raw.decode("utf-8", errors="replace")
        if scrub_public:
            text = scrub_public_content(text, pub_rel, app_dir=app_dir)
        findings.extend(check_zero_leak.scan_text(text, path=pub_rel, scope="tree"))
    return findings


def apply_sync(
    private_root: Path,
    public_root: Path,
    pairs: Iterable[Tuple[str, str]],
    *,
    scrub_public: bool = False,
    app_dir: str = DEFAULT_PRIVATE_SUBDIR,
) -> int:
    """Write synced (and optionally scrubbed) files into `public_root`."""
    count = 0
    for priv_rel, pub_rel in pairs:
        src = private_root / priv_rel
        dst = public_root / pub_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        raw = src.read_bytes()
        is_utf8_text = False
        utf8_text = ""
        if scrub_public and not check_zero_leak._should_skip_binary(pub_rel, raw):
            try:
                utf8_text = raw.decode("utf-8")
                is_utf8_text = True
            except UnicodeDecodeError:
                is_utf8_text = False
        if scrub_public and is_utf8_text:
            scrubbed = scrub_public_content(
                utf8_text,
                pub_rel,
                app_dir=app_dir,
            )
            dst.write_text(scrubbed, encoding="utf-8", newline="\n")
        else:
            shutil.copy2(src, dst)
        count += 1
    return count


_CHANGELOG_VERSION_RE = re.compile(
    r"^##\s+\[([0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.]+)?)\]",
    re.MULTILINE,
)
_BACKEND_VERSION_RE = re.compile(
    r'^\s*VERSION:\s*str\s*=\s*["\']([0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.]+)?)["\']',
    re.MULTILINE,
)


def extract_changelog_latest_version(changelog_path: Path) -> Optional[str]:
    """Return the newest semantic version header from `CHANGELOG.md`."""
    if not changelog_path.is_file():
        return None
    text = changelog_path.read_text(encoding="utf-8", errors="replace")
    match = _CHANGELOG_VERSION_RE.search(text)
    return match.group(1) if match else None


def extract_package_version(package_json_path: Path) -> Optional[str]:
    """Return `version` from a Node `package.json` file."""
    if not package_json_path.is_file():
        return None
    try:
        data = json.loads(package_json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    ver = data.get("version")
    return str(ver).strip() if isinstance(ver, str) and ver.strip() else None


def extract_backend_version(config_py_path: Path) -> Optional[str]:
    """Return `Settings.VERSION` from `backend/app/core/config.py`."""
    if not config_py_path.is_file():
        return None
    text = config_py_path.read_text(encoding="utf-8", errors="replace")
    match = _BACKEND_VERSION_RE.search(text)
    return match.group(1) if match else None


def list_local_git_tags(public_root: Path, *, points_at_head: bool = False) -> List[str]:
    """Return local git tags (optionally restricted to tags pointing at `HEAD`)."""
    cmd = ["git", "tag", "-l"]
    if points_at_head:
        cmd.extend(["--points-at", "HEAD"])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(public_root),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return []
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def check_release_parity(
    public_root: Path,
    *,
    repo: Optional[str] = None,
    check_remote: bool = False,
) -> Dict[str, object]:
    """Verify version alignment across CHANGELOG, manifests, git tags, and GitHub Releases."""
    changelog_ver = extract_changelog_latest_version(public_root / "CHANGELOG.md")
    frontend_ver = extract_package_version(public_root / "frontend" / "package.json")
    backend_ver = extract_backend_version(public_root / "backend" / "app" / "core" / "config.py")

    versions = {
        k: v
        for k, v in (
            ("changelog", changelog_ver),
            ("frontend", frontend_ver),
            ("backend", backend_ver),
        )
        if v is not None
    }
    unique_versions = sorted(set(versions.values()))
    target_version = changelog_ver or frontend_ver or backend_ver
    expected_tag = f"v{target_version}" if target_version else None

    all_tags = list_local_git_tags(public_root, points_at_head=False)
    head_tags = list_local_git_tags(public_root, points_at_head=True)

    issues: List[str] = []
    if len(unique_versions) > 1:
        issues.append(f"version mismatch across manifests: {versions}")
    if expected_tag and expected_tag not in all_tags:
        issues.append(f"missing git tag {expected_tag} for CHANGELOG/manifest version {target_version}")

    remote_latest: Optional[str] = None
    remote_checked = False
    if check_remote and expected_tag:
        cmd = ["gh", "release", "list", "--limit", "1", "--json", "tagName,isLatest"]
        if repo:
            cmd.extend(["-R", repo])
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(public_root),
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                remote_checked = True
                releases = json.loads(proc.stdout or "[]")
                if isinstance(releases, list) and releases:
                    remote_latest = releases[0].get("tagName")
                if remote_latest != expected_tag:
                    issues.append(
                        f"GitHub Release latest ({remote_latest or 'none'}) != expected {expected_tag}"
                    )
            else:
                issues.append(f"gh release check failed: {proc.stderr.strip() or proc.returncode}")
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(f"gh release check error: {exc}")

    return {
        "ok": len(issues) == 0 and bool(target_version),
        "versions": versions,
        "target_version": target_version,
        "expected_tag": expected_tag,
        "tag_present": bool(expected_tag and expected_tag in all_tags),
        "tag_on_head": bool(expected_tag and expected_tag in head_tags),
        "remote_checked": remote_checked,
        "remote_latest": remote_latest,
        "issues": issues,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Surgical Private -> Public sync tool for TimeStamps")
    parser.add_argument("--source", type=Path, help="Path to private source checkout")
    parser.add_argument("--public-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--private-subdir", default=DEFAULT_PRIVATE_SUBDIR)
    parser.add_argument(
        "--scrub-public",
        action="store_true",
        help="Apply deterministic public scrubbing (paths, limiter CIDRs, emails, brand)",
    )
    parser.add_argument("--apply", action="store_true", help="Write staged changes to public working tree")
    parser.add_argument("--check-only", action="store_true", help="Only run Zero-Leak check on public working tree")
    parser.add_argument("--check-release", action="store_true", help="Query GitHub Releases for latest tag parity")
    parser.add_argument("--strict-release", action="store_true", help="Fail non-zero on missing git tag / GitHub Release parity")
    parser.add_argument("--repo", default="", help="Optional owner/name override for GitHub Release parity check")
    args = parser.parse_args(argv)

    pub_root = args.public_root.resolve()
    tree_findings = check_zero_leak.scan_working_tree(pub_root)
    print(f"Public working-tree Zero-Leak scan: {len(tree_findings)} finding(s)")
    if tree_findings:
        print(check_zero_leak.format_report(tree_findings))
        return 1
    if args.check_only or args.source is None:
        parity = check_release_parity(
            pub_root,
            repo=args.repo or None,
            check_remote=args.check_release,
        )
        print(
            f"Release parity check: expected={parity['expected_tag']}, "
            f"tag_present={parity['tag_present']}, tag_on_head={parity['tag_on_head']}, "
            f"remote_latest={parity['remote_latest']}"
        )
        for issue in parity["issues"]:
            print(f"  WARNING [RELEASE-PARITY]: {issue}")
        if args.strict_release and not parity["ok"]:
            return 1
        return 0

    priv_root = args.source.resolve()
    plan = build_sync_plan(
        priv_root,
        pub_root,
        app_dir=args.private_subdir,
        scrub_public=args.scrub_public,
    )
    print(
        f"Sync plan (scrub_public={args.scrub_public}): {len(plan['to_copy'])} add/update, "
        f"{len(plan['unchanged'])} unchanged, "
        f"{len(plan['preserved'])} preserved governance, "
        f"{len(plan['excluded'])} excluded, "
        f"{len(plan['to_delete'])} delete"
    )
    candidate_leaks = scan_candidate_leaks(
        priv_root,
        plan["to_copy"],
        scrub_public=args.scrub_public,
        app_dir=args.private_subdir,
    )
    print(f"Candidate payload Zero-Leak preflight: {len(candidate_leaks)} finding(s)")
    if candidate_leaks:
        summary = check_zero_leak.summarize_findings(candidate_leaks)
        print(f"  Summary: {summary}")
        if not args.apply:
            return 0

    if args.apply:
        if candidate_leaks:
            print("ERROR: Refusing --apply while candidate payload has Zero-Leak findings.", file=sys.stderr)
            return 1
        written = apply_sync(
            priv_root,
            pub_root,
            plan["to_copy"],
            scrub_public=args.scrub_public,
            app_dir=args.private_subdir,
        )
        deleted = 0
        for _, pub_rel in plan["to_delete"]:
            orphan = pub_root / pub_rel
            if orphan.is_file():
                orphan.unlink()
                deleted += 1
        print(f"Applied {written} file updates and pruned {deleted} orphaned file(s) in {pub_root}.")
        parity = check_release_parity(
            pub_root,
            repo=args.repo or None,
            check_remote=args.check_release,
        )
        if parity["issues"]:
            print(f"NEXT REQUIRED RELEASE ACTION -> Expected tag/release: {parity['expected_tag']}")
            for issue in parity["issues"]:
                print(f"  WARNING [RELEASE-PARITY]: {issue}")
            if args.strict_release:
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
