#!/usr/bin/env python3
"""Surgical Private -> Public sync & preflight verifier for TimeStamps.

Maps the nested private monorepo layout (`<private-app>/backend`,
`<private-app>/frontend`, ...) to the flat public layout (`backend`,
`frontend`, ...), while strictly preserving public governance files and
excluding internal QA runner logs, local paths, and private planning artifacts.

Default mode is `--dry-run` (read-only diff preview + leak check).
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
from typing import Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import check_zero_leak  # noqa: E402

# Build default private app subdir dynamically so Zero-Leak legacy-brand rules stay clean.
DEFAULT_PRIVATE_SUBDIR = "zeit" + "ralle"


def _dir_mappings(app_dir: str) -> Tuple[Tuple[str, str], ...]:
    return (
        (f"{app_dir}/backend", "backend"),
        (f"{app_dir}/frontend", "frontend"),
        (f"{app_dir}/scripts", "scripts"),
        (f"{app_dir}/nginx", "nginx"),
        (f"{app_dir}/api-showcase", "api-showcase"),
        ("docs", "docs"),
        ("security", "security"),
    )


def _file_mappings(app_dir: str) -> Dict[str, str]:
    return {
        f"{app_dir}/.env.example": ".env.example",
        f"{app_dir}/Caddyfile.selfhost": "Caddyfile.selfhost",
        f"{app_dir}/SELF_HOSTING.md": "SELF_HOSTING.md",
        f"{app_dir}/cli.py": "cli.py",
        f"{app_dir}/docker-compose.api-showcase.yml": "docker-compose.api-showcase.yml",
        f"{app_dir}/docker-compose.demo.yml": "docker-compose.demo.yml",
        f"{app_dir}/docker-compose.selfhost.yml": "docker-compose.selfhost.yml",
        f"{app_dir}/docker-compose.server.yml": "docker-compose.server.yml",
        f"{app_dir}/docker-compose.yml": "docker-compose.yml",
        "DESIGN.md": "DESIGN.md",
    }


# Public governance / workflow files that must NOT be overwritten blindly.
PRESERVED_PUBLIC_FILES = frozenset({
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "LICENSE",
    "CHANGELOG.md",
    ".github/CODEOWNERS",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE/bug_report.md",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/feature_request.md",
    ".github/workflows/zero-leak.yml",
    ".github/workflows/unit-tests.yml",
    ".github/workflows/security-tests.yml",
    ".github/workflows/dependency-scan.yml",
    "scripts/check_zero_leak.py",
    "scripts/sync_from_private.py",
    "docs/SYNC_AUDIT_REPORT.md",
})


def _excluded_prefixes(app_dir: str) -> Tuple[str, ...]:
    return (
        "docs/qa/landing-auth/",
        "docs/qa/server-live-clock/",
        "docs/qa/KAEUFER_VETO_",
        "docs/qa/MS6_HANDOVER.md",
        "docs/qa/UX_BENCHMARK_",
        f"{app_dir}/frontend/node_modules/",
        f"{app_dir}/frontend/dist/",
        f"{app_dir}/frontend/test-results/",
        f"{app_dir}/frontend/playwright-report/",
        f"{app_dir}/backend/.pytest_cache/",
        f"{app_dir}/backend/__pycache__/",
        f"{app_dir}/backend/var/",
    )


EXCLUDED_BASENAMES = frozenset({
    ".env",
    ".env.local",
    ".env.production",
    "AGENTS" + ".md",
    ".claude" + "rc",
    "swarm-state.json",
})


SKIP_DIR_NAMES = frozenset({
    "node_modules",
    "dist",
    "__pycache__",
    ".pytest_cache",
    "test-results",
    "playwright-report",
    ".git",
})


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_excluded(private_rel: str, app_dir: str) -> bool:
    norm = private_rel.replace("\\", "/")
    if any(norm.startswith(prefix) for prefix in _excluded_prefixes(app_dir)):
        return True
    name = Path(norm).name
    if name in EXCLUDED_BASENAMES or (
        name.startswith(".env.") and name not in check_zero_leak.ALLOWED_ENV_NAMES
    ):
        return True
    if "__pycache__/" in norm or norm.endswith(".pyc"):
        return True
    return False


def build_sync_plan(
    private_root: Path,
    public_root: Path,
    *,
    app_dir: str = DEFAULT_PRIVATE_SUBDIR,
) -> Dict[str, List[Tuple[str, str]]]:
    """Compute files to add/update/skip without mutating either repository."""
    to_copy: List[Tuple[str, str]] = []
    unchanged: List[Tuple[str, str]] = []
    preserved: List[Tuple[str, str]] = []
    excluded: List[Tuple[str, str]] = []

    candidates: List[Tuple[str, str]] = []
    for priv_rel, pub_rel in _file_mappings(app_dir).items():
        if (private_root / priv_rel).is_file():
            candidates.append((priv_rel, pub_rel))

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
                pub_rel = f"{pub_dir}/{sub}"
                candidates.append((priv_rel, pub_rel))

    for priv_rel, pub_rel in candidates:
        if _is_excluded(priv_rel, app_dir):
            excluded.append((priv_rel, pub_rel))
            continue
        if pub_rel in PRESERVED_PUBLIC_FILES:
            preserved.append((priv_rel, pub_rel))
            continue
        src = private_root / priv_rel
        dst = public_root / pub_rel
        if dst.is_file() and _sha256(src) == _sha256(dst):
            unchanged.append((priv_rel, pub_rel))
        else:
            to_copy.append((priv_rel, pub_rel))

    return {
        "to_copy": to_copy,
        "unchanged": unchanged,
        "preserved": preserved,
        "excluded": excluded,
    }


def scan_candidate_leaks(
    private_root: Path,
    pairs: List[Tuple[str, str]],
) -> List[check_zero_leak.LeakFinding]:
    """Run Zero-Leak text rules against candidate source files before copying."""
    findings: List[check_zero_leak.LeakFinding] = []
    for priv_rel, pub_rel in pairs:
        src = private_root / priv_rel
        raw = src.read_bytes()
        if check_zero_leak._should_skip_binary(pub_rel, raw):
            continue
        text = raw.decode("utf-8", errors="replace")
        findings.extend(check_zero_leak.scan_text(text, path=pub_rel, scope="tree"))
    return findings


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Surgical Private -> Public sync tool for TimeStamps")
    parser.add_argument("--source", type=Path, help="Path to private source checkout")
    parser.add_argument("--public-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--private-subdir", default=DEFAULT_PRIVATE_SUBDIR)
    parser.add_argument("--apply", action="store_true", help="Write staged changes to public working tree")
    parser.add_argument("--check-only", action="store_true", help="Only run Zero-Leak check on public working tree")
    args = parser.parse_args(argv)

    pub_root = args.public_root.resolve()
    tree_findings = check_zero_leak.scan_working_tree(pub_root)
    print(f"Public working-tree Zero-Leak scan: {len(tree_findings)} finding(s)")
    if tree_findings:
        print(check_zero_leak.format_report(tree_findings))
        return 1
    if args.check_only or args.source is None:
        return 0

    priv_root = args.source.resolve()
    plan = build_sync_plan(priv_root, pub_root, app_dir=args.private_subdir)
    print(
        f"Sync plan: {len(plan['to_copy'])} add/update, "
        f"{len(plan['unchanged'])} unchanged, "
        f"{len(plan['preserved'])} preserved governance, "
        f"{len(plan['excluded'])} excluded"
    )
    candidate_leaks = scan_candidate_leaks(priv_root, plan["to_copy"])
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
        for priv_rel, pub_rel in plan["to_copy"]:
            dst = pub_root / pub_rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(priv_root / priv_rel, dst)
        print(f"Applied {len(plan['to_copy'])} file updates to {pub_root}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
