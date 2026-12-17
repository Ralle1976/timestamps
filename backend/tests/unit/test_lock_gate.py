"""Comparison and exit rules of the requirements.lock gate (scripts/check_lock.py)."""

from scripts import check_lock

LOCK = """# REQUIREMENTS.LOCK
fastapi==0.168.1
PyJWT==2.15.1   # trailing comment
typing-extensions==4.15.0
"""


def test_parse_pins():
    assert check_lock.parse_pins(LOCK) == {
        "fastapi": "0.168.1",
        "pyjwt": "2.15.1",
        "typing-extensions": "4.15.0",
    }


def test_unpinned_transitive_is_reported():
    # #98: eleven packages came along unpinned and floated with the index
    resolved = {"fastapi": "0.168.1", "pyjwt": "2.15.1", "typing-inspection": "0.4.5"}

    assert check_lock.problems(check_lock.parse_pins(LOCK), resolved) == [
        "typing-inspection==0.4.5 is installed but not pinned"
    ]


def test_pins_of_other_platforms_are_fine():
    # markers: async-timeout only below 3.11, colorama only on Windows
    resolved = {"fastapi": "0.168.1", "pyjwt": "2.15.1"}

    assert check_lock.problems(check_lock.parse_pins(LOCK), resolved) == []


def test_unresolvable_lock_exits_1(monkeypatch, capsys, tmp_path):
    # pip's answer to the lock file as committed with the Dependabot sync
    monkeypatch.setattr(
        check_lock,
        "resolve",
        lambda lock: (1, {}, "ERROR: ResolutionImpossible: for help visit ..."),
    )
    lock = tmp_path / "requirements.lock"
    lock.write_text(LOCK, encoding="utf-8")

    assert check_lock.main(["check_lock.py", str(lock)]) == 1
    assert "ResolutionImpossible" in capsys.readouterr().out


def test_exact_lock_exits_0(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(
        check_lock,
        "resolve",
        lambda lock: (0, {"fastapi": "0.168.1", "pyjwt": "2.15.1"}, ""),
    )
    lock = tmp_path / "requirements.lock"
    lock.write_text(LOCK, encoding="utf-8")

    assert check_lock.main(["check_lock.py", str(lock)]) == 0
    assert "OK" in capsys.readouterr().out


def test_wrong_python_is_named(monkeypatch, capsys, tmp_path):
    # deprecated==3.0.1 has no distribution below 3.12 - say why this will fail
    monkeypatch.setattr(check_lock.sys, "version_info", (3, 11, 15))
    monkeypatch.setattr(
        check_lock, "resolve", lambda lock: (1, {}, "No matching distribution found")
    )
    lock = tmp_path / "requirements.lock"
    lock.write_text(LOCK, encoding="utf-8")

    assert check_lock.main(["check_lock.py", str(lock)]) == 1
    assert "targets Python 3.12" in capsys.readouterr().out
