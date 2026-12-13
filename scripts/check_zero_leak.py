#!/usr/bin/env python3
"""Zero-Leak Scanner for TimeStamps (working tree + git history).

Detects secrets/tokens, tracked .env files, absolute local paths, private IPs,
internal hostnames/domains, non-fixture emails, and AI/agent artifacts before
creating or syncing a clean-room public repository.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

BINARY_EXTENSIONS = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svgz",
    ".pdf", ".zip", ".gz", ".tar", ".whl", ".pyc", ".pyo",
    ".woff", ".woff2", ".ttf", ".eot", ".mp3", ".mp4", ".webm",
    ".db", ".sqlite", ".sqlite3", ".dump", ".enc",
})

ALLOWED_ENV_NAMES = frozenset({".env.example", ".env.template", ".env.test.example"})

ALLOWED_EMAIL_DOMAINS = frozenset({
    "example.com",
    "example.org",
    "example.net",
    "example.de",
    "example.invalid",
    "example.test",
    "demo.timestamps.local",
    "timestamps.local",
    "test.local",
    "test.example",
    "test.de",
    "testbetrieb.de",
    "localhost",
    "users.noreply.github.com",
    "ihre-firma.de",
    "firma.de",
    "musterbau.de",
    "mustermann.de",
    "mustermann-bau.de",
    "bfdi.bund.de",
    "lda.bayern.de",
})

ALLOWED_EMAIL_LOCAL_PREFIXES = ("noreply@", "test@", "demo@", "admin@demo", "info@example")

# Build sensitive prefixes dynamically so this scanner file never self-triggers.
_PAT_OPENAI = "sk" + r"-[A-Za-z0-9_-]{20,}"
_PAT_GH_P = "ghp" + r"_[A-Za-z0-9]{20,}"
_PAT_GH_O = "gho" + r"_[A-Za-z0-9]{20,}"
_PAT_GH_PAT = "github_pat" + r"_[A-Za-z0-9_]{20,}"
_PAT_GL = "glpat" + r"-[A-Za-z0-9_-]{16,}"
_PAT_AWS = "AKIA" + r"[0-9A-Z]{16}"
_PAT_SLACK = "xox[baprs]" + r"-[A-Za-z0-9-]{10,}"
_PAT_PEM = "-----BEGIN " + r"(?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
_PAT_COAUTHOR = "Co-Authored" + "-By:"
_PAT_CLAUDE_RC = ".claude" + "rc"
_PAT_AGENTS_MD = "AGENTS" + ".md"
_PAT_WIN_PATH = (
    r"(?:[A-Za-z]:\\(?:"
    + "Users"
    + "|dev|AGY-Work|zeiterfassung-work|"
    + "Andere Computer"
    + r""")\\[^\s"'`<>|]+|[A-Za-z]:/(?:"""
    + "Users"
    + r"""|dev|AGY-Work|zeiterfassung-work)/[^\s"'`<>|]+)"""
)
_PAT_POSIX_HOME = r"(?:/" + "home" + r"/[a-zA-Z0-9._-]+/|/" + "Users" + r"/[a-zA-Z0-9._-]+/)"
_PAT_PRIV_IP = r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
_PAT_VPS_IP = (
    r"\b(?:"
    + "87\\.106" + r"\.9\.85"
    + "|" + "76\\.13" + r"\.151\.205"
    + "|" + "212\\.227" + r"\.54\.229"
    + r")\b"
)
_PAT_BAAS_WORD = "supa" + "base"
_PAT_BAAS_CLOUD = (
    r"\b(?:"
    + "jbvj" + r"fstor[a-z0-9]*"
    + r"|[a-z0-9-]+\." + _PAT_BAAS_WORD + r"\.co"
    + r"|(?:VITE_)?" + "SUPA" + r"BASE_(?:URL|ANON_KEY|SERVICE_ROLE_KEY|DB_URL|KEY)"
    + r")\b"
)
_PAT_LEGACY_BRAND = "zeit" + "ralle"
_PAT_JWT_EYJ = (
    r"\b"
    + "eyJ"
    + r"(?:hbGci[A-Za-z0-9_-]*[A-Za-z0-9_.-]*|[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}(?:\.[A-Za-z0-9_-]*)?)"
)
_PAT_JWT_HEX = r"\bJWT_SECRET\s*[:=]\s*[\"']?[0-9a-fA-F]{24,}[\"']?"
_PAT_INTERNAL_HOST = (
    r"\b(?:"
    + "ionos" + r"-srv\d*"
    + "|" + "openclaw" + "-vps"
    + "|" + "ralle" + "1976" + r"\.cloud"
    + "|" + "killer" + "maschine"
    + "|" + "ralle" + "mobile"
    + "|" + "ubuntu" + "opencode"
    + r")\b"
)

TEXT_RULES: Tuple[Tuple[str, str, re.Pattern[str]], ...] = (
    ("secret_token", "critical", re.compile(rf"(?:{_PAT_OPENAI}|{_PAT_GH_P}|{_PAT_GH_O}|{_PAT_GH_PAT}|{_PAT_GL}|{_PAT_AWS}|{_PAT_SLACK})")),
    ("private_key", "critical", re.compile(_PAT_PEM)),
    ("jwt_token", "critical", re.compile(_PAT_JWT_EYJ)),
    ("hardcoded_secret", "critical", re.compile(_PAT_JWT_HEX)),
    ("leaked_vps_ip", "critical", re.compile(_PAT_VPS_IP)),
    ("baas_cloud_leak", "high", re.compile(_PAT_BAAS_CLOUD, re.IGNORECASE)),
    ("legacy_brand_leak", "high", re.compile(_PAT_LEGACY_BRAND, re.IGNORECASE)),
    ("local_path_windows", "high", re.compile(_PAT_WIN_PATH)),
    ("local_path_posix", "high", re.compile(_PAT_POSIX_HOME)),
    ("private_ip", "medium", re.compile(_PAT_PRIV_IP)),
    ("internal_host", "high", re.compile(_PAT_INTERNAL_HOST, re.IGNORECASE)),
    ("ai_trailer", "medium", re.compile(re.escape(_PAT_COAUTHOR), re.IGNORECASE)),
)

EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,}))\b")

AI_ARTIFACT_FILENAMES = frozenset({
    _PAT_AGENTS_MD.lower(),
    _PAT_CLAUDE_RC.lower(),
    "swarm-state.json",
    "mcp_korrektur.md",
})

AI_ARTIFACT_PATH_PARTS = (".claude/", ".gemini/", ".agent/", ".z" + "code/")

PLACEHOLDER_HINTS = (
    "placeholder",
    "example",
    "dummy",
    "unit-test-only",
    "<your",
    "<ihre",
    "xxx",
    "0123456789",
)


@dataclass(frozen=True)
class LeakFinding:
    scope: str  # "tree" | "history"
    category: str
    severity: str  # "critical" | "high" | "medium"
    path: str
    line: int
    match: str
    commit: Optional[str] = None


def _is_placeholder(line_text: str, matched: str) -> bool:
    low_line = line_text.lower()
    low_match = matched.lower()
    if any(hint in low_match for hint in PLACEHOLDER_HINTS):
        return True
    if "unit-test-only-placeholder" in low_line or "example" in low_match:
        return True
    return False


def _is_allowed_email(full_email: str, domain: str) -> bool:
    dom_low = domain.lower()
    email_low = full_email.lower()
    if dom_low in ALLOWED_EMAIL_DOMAINS:
        return True
    if dom_low.endswith((".local", ".example", ".invalid", ".test", ".example.com", ".example.org", ".example.net")):
        return True
    if email_low.startswith(ALLOWED_EMAIL_LOCAL_PREFIXES):
        return True
    return False


def _is_test_fixture_path(path: str) -> bool:
    norm = "/" + path.replace("\\", "/").lstrip("/").lower()
    return "/tests/" in norm or "/__tests__/" in norm or "/e2e-visual/" in norm


def scan_text(
    text: str,
    *,
    path: str,
    scope: str = "tree",
    commit: Optional[str] = None,
) -> List[LeakFinding]:
    """Scan a text payload line-by-line for leakage patterns."""
    findings: List[LeakFinding] = []
    is_lockfile = Path(path).name.lower() == "package-lock.json"
    is_test_fixture = _is_test_fixture_path(path)
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        for category, severity, regex in TEXT_RULES:
            for m in regex.finditer(raw_line):
                matched = m.group(0)
                if category == "secret_token" and _is_placeholder(raw_line, matched):
                    continue
                if category == "private_ip" and (is_test_fixture or ("127.0.0." in raw_line and matched not in raw_line)):
                    continue
                findings.append(
                    LeakFinding(
                        scope=scope,
                        category=category,
                        severity=severity,
                        path=path,
                        line=lineno,
                        match=matched[:120],
                        commit=commit,
                    )
                )
        if not is_lockfile:
            for em in EMAIL_RE.finditer(raw_line):
                full_email, domain = em.group(1), em.group(2)
                if not _is_allowed_email(full_email, domain):
                    findings.append(
                        LeakFinding(
                            scope=scope,
                            category="email_leak",
                            severity="medium",
                            path=path,
                            line=lineno,
                            match=full_email[:120],
                            commit=commit,
                        )
                    )
    return findings


def check_path_artifact(rel_path: str, *, scope: str = "tree", commit: Optional[str] = None) -> Optional[LeakFinding]:
    """Check whether a tracked file path itself is an .env secret or AI artifact."""
    norm = rel_path.replace("\\", "/")
    name = Path(norm).name.lower()
    if name == ".env" or (name.startswith(".env.") and name not in ALLOWED_ENV_NAMES):
        return LeakFinding(
            scope=scope,
            category="env_file",
            severity="critical",
            path=norm,
            line=0,
            match=name,
            commit=commit,
        )
    if name in AI_ARTIFACT_FILENAMES or any(part in norm.lower() for part in AI_ARTIFACT_PATH_PARTS):
        return LeakFinding(
            scope=scope,
            category="ai_artifact_file",
            severity="high",
            path=norm,
            line=0,
            match=name,
            commit=commit,
        )
    return None


def _run_git(repo_root: Path, args: Sequence[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def _git_tracked_files(repo_root: Path) -> List[str]:
    out = _run_git(repo_root, ["ls-files", "-z"])
    return [p for p in out.split("\x00") if p]


def _should_skip_binary(rel_path: str, raw: bytes) -> bool:
    if Path(rel_path).suffix.lower() in BINARY_EXTENSIONS:
        return True
    if b"\x00" in raw[:4096]:
        return True
    return False


def scan_working_tree(
    repo_root: Path,
    *,
    exclude_paths: Iterable[str] = (),
) -> List[LeakFinding]:
    """Scan all git-tracked files in the working tree."""
    excludes = {p.replace("\\", "/") for p in exclude_paths}
    findings: List[LeakFinding] = []
    for rel_path in _git_tracked_files(repo_root):
        norm = rel_path.replace("\\", "/")
        if norm in excludes:
            continue
        artifact = check_path_artifact(norm, scope="tree")
        if artifact is not None:
            findings.append(artifact)
        full = repo_root / rel_path
        if not full.is_file():
            continue
        try:
            raw = full.read_bytes()
        except OSError:
            continue
        if _should_skip_binary(norm, raw):
            continue
        text = raw.decode("utf-8", errors="replace")
        findings.extend(scan_text(text, path=norm, scope="tree"))
    return findings


def scan_git_history(
    repo_root: Path,
    *,
    max_commits: Optional[int] = None,
) -> List[LeakFinding]:
    """Scan git commit messages and added lines across history."""
    findings: List[LeakFinding] = []
    rev_args = ["log", "--all", "--format=%H%x1f%s%n%b%x1e"]
    if max_commits is not None and max_commits > 0:
        rev_args.extend(["-n", str(max_commits)])
    msg_out = _run_git(repo_root, rev_args)
    for block in msg_out.split("\x1e"):
        block = block.strip("\r\n")
        if not block or "\x1f" not in block:
            continue
        sha, body = block.split("\x1f", 1)
        sha_short = sha.strip()[:12]
        findings.extend(scan_text(body, path="<commit-message>", scope="history", commit=sha_short))

    diff_args = ["log", "--all", "-p", "--no-color", "--unified=0"]
    if max_commits is not None and max_commits > 0:
        diff_args.extend(["-n", str(max_commits)])
    with subprocess.Popen(
        ["git", *diff_args],
        cwd=str(repo_root),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
    ) as proc:
        current_commit = ""
        current_file = ""
        current_line = 0
        seen_artifacts: set[Tuple[str, str]] = set()
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line = raw_line.rstrip("\r\n")
            if line.startswith("commit "):
                current_commit = line[7:19].strip()
                continue
            if line.startswith("+++ b/"):
                current_file = line[6:].strip()
                key = (current_commit, current_file)
                if key not in seen_artifacts:
                    seen_artifacts.add(key)
                    art = check_path_artifact(current_file, scope="history", commit=current_commit)
                    if art is not None:
                        findings.append(art)
                continue
            if line.startswith("@@ "):
                m = re.search(r"\+(\d+)", line)
                current_line = int(m.group(1)) if m else 0
                continue
            if line.startswith("+") and not line.startswith("+++"):
                if Path(current_file).suffix.lower() not in BINARY_EXTENSIONS:
                    for f in scan_text(line[1:], path=current_file, scope="history", commit=current_commit):
                        findings.append(
                            LeakFinding(
                                scope="history",
                                category=f.category,
                                severity=f.severity,
                                path=current_file,
                                line=current_line,
                                match=f.match,
                                commit=current_commit,
                            )
                        )
                current_line += 1
    return findings


def summarize_findings(findings: Sequence[LeakFinding]) -> dict:
    by_cat: dict[str, int] = {}
    by_sev: dict[str, int] = {}
    for f in findings:
        by_cat[f.category] = by_cat.get(f.category, 0) + 1
        by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
    return {
        "total": len(findings),
        "by_severity": dict(sorted(by_sev.items())),
        "by_category": dict(sorted(by_cat.items())),
    }


def format_report(findings: Sequence[LeakFinding], *, output_format: str = "text") -> str:
    summary = summarize_findings(findings)
    if output_format == "json":
        return json.dumps(
            {"summary": summary, "findings": [asdict(f) for f in findings]},
            indent=2,
            ensure_ascii=False,
        )
    lines = [
        f"Zero-Leak Scan: {summary['total']} finding(s)",
        f"  Severity: {summary['by_severity']}",
        f"  Category: {summary['by_category']}",
    ]
    for f in findings[:200]:
        loc = f"{f.path}:{f.line}" if f.line else f.path
        c = f" [{f.commit}]" if f.commit else ""
        lines.append(f"  - [{f.severity.upper()}] ({f.scope}{c}) {f.category} @ {loc}: {f.match}")
    if len(findings) > 200:
        lines.append(f"  ... and {len(findings) - 200} more findings")
    return "\n".join(lines)


def _find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for parent in (cur, *cur.parents):
        if (parent / ".git").exists():
            return parent
    return Path.cwd().resolve()


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="TimeStamps Zero-Leak Scanner")
    parser.add_argument("--root", type=Path, default=None, help="Git repository root")
    parser.add_argument("--mode", choices=("tree", "history", "all"), default="tree")
    parser.add_argument("--max-commits", type=int, default=None, help="Limit history commits")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    parser.add_argument("--fail-on-findings", action="store_true", help="Exit 1 when findings > 0")
    args = parser.parse_args(argv)

    root = args.root.resolve() if args.root else _find_repo_root(Path(__file__))
    findings: List[LeakFinding] = []
    if args.mode in ("tree", "all"):
        findings.extend(scan_working_tree(root))
    if args.mode in ("history", "all"):
        findings.extend(scan_git_history(root, max_commits=args.max_commits))

    print(format_report(findings, output_format="json" if args.json else "text"))
    if args.fail_on_findings and findings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
