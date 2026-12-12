"""3-2-1-1-0 Offsite-Backup-Skripte (TimeStamps v2 MS 1).

Statische Pruefung ohne Ausfuehrung der Backups: Syntax (sh -n),
restic-Targets (sftp append-only + S3 Object-Lock), Encrypt-First-Gate,
Dry-Run-Zweig sowie im Restore-Test der Full-Chain-Aufruf
verify_audit_log_integrity (Migration b2c1d0e5f4a3) und der
Chain-Anchor-Vergleich. Kein Docker, kein restic, kein Netz noetig.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

_ZEITRALLE_ROOT = Path(__file__).resolve().parents[3]
_BACKUP = _ZEITRALLE_ROOT / "scripts" / "offsite_backup.sh"
_RESTORE = _ZEITRALLE_ROOT / "scripts" / "offsite_restore_test.sh"


@pytest.mark.skipif(shutil.which("sh") is None, reason="sh not available")
@pytest.mark.parametrize("script", [_BACKUP, _RESTORE], ids=lambda p: p.name)
def test_sh_syntax(script):
    assert script.is_file(), f"missing script {script}"
    result = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_backup_uses_restic_with_both_targets():
    src = _BACKUP.read_text(encoding="utf-8")
    assert "sftp:" in src  # SSH append-only target (<BACKUP-HOST>)
    assert "s3:" in src  # S3/Hetzner adapter target
    assert "rest-server --append-only" in src  # server-side enforcement doc
    assert "--keep-daily" in src and "--keep-weekly" in src and "--keep-monthly" in src
    assert "--dry-run" in src  # OFFSITE_BACKUP_DRY_RUN branch
    assert "zeiterfassung-dump" in src and "chain-anchor" in src  # tags


def test_backup_refuses_unencrypted_push():
    src = _BACKUP.read_text(encoding="utf-8")
    # Encrypt-first gate: ohne RESTIC_PASSWORD(_FILE|_COMMAND) wird abgebrochen
    assert "RESTIC_PASSWORD" in src
    assert "refusing unencrypted offsite push" in src


def test_backup_never_hardcodes_secrets():
    for path in (_BACKUP, _RESTORE):
        src = path.read_text(encoding="utf-8")
        # Nur Env-Referenzen (${RESTIC_PASSWORD:-}, _FILE, _COMMAND) erlaubt;
        # eine Literal-Zuweisung RESTIC_PASSWORD=<wert> waere ein Secret im Repo.
        stripped = src.replace("RESTIC_PASSWORD_FILE", "").replace("RESTIC_PASSWORD_COMMAND", "")
        stripped = stripped.replace("${RESTIC_PASSWORD:-}", "")
        assert "RESTIC_PASSWORD=" not in stripped


def test_restore_runs_full_chain_verification():
    src = _RESTORE.read_text(encoding="utf-8")
    assert "verify_audit_log_integrity" in src  # b2c1d0e5f4a3
    assert "b2c1d0e5f4a3" in src  # Herkunft dokumentiert
    assert "CHAIN-FAIL" in src and "CHAIN-OK" in src
    # Ganze Kette je Mandant, nicht nur die zwei neuesten Eintraege
    assert "LATERAL verify_audit_log_integrity" in src


def test_restore_checks_chain_anchor_and_disposable_pg():
    src = _RESTORE.read_text(encoding="utf-8")
    assert "chain_anchor_*.json" in src
    assert "TRUNCATED" in src and "TAMPERED" in src
    assert "postgres:16-alpine" in src
    assert "--disable-triggers" in src  # byte-exakte gespeicherte Hashes
    assert "trap cleanup" in src  # Container/Volume/Tempdir immer wegraeumen
