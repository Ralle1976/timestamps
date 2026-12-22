"""Wächter für harden_db_role.sh: der Trigger-Schutz darf keinen starren Namen prüfen.

`audit_log_hash_trigger` ist die Funktion; der Trigger heisst seit dem Basissql
`audit_log_hash_before_insert`. Mit dem starren Namen lief das Release-Gate
(RELEASE.md Schritt 8, "13/13") auf jeder DB aus diesem Repo gegen 12/13.
"""
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "harden_db_role.sh"


def test_audit_trigger_check_uses_catalog():
    script = SCRIPT.read_text(encoding="utf-8")

    assert "DROP TRIGGER audit_log_hash_trigger " not in script
    assert "FROM pg_trigger WHERE tgrelid = 'audit_log'::regclass" in script
    assert 'check_denied "cannot drop the audit trigger" "DROP TRIGGER $AUDIT_TRIGGER"' in script
    # no trigger, no green: the hash chain would not be enforced
    assert '[ -n "$AUDIT_TRIGGER" ] || fail "audit_log has no trigger' in script
