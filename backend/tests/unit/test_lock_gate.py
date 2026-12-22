"""Comparison and exit rules of the requirements.lock gate (scripts/check_lock.py)."""

from scripts import check_lock

LOCK = """# REQUIREMENTS.LOCK
fastapi==0.168.1
PyJWT==2.15.1   # trailing comment
typing-extensions==4.16.0
"""
WITH_AIOHTTP = LOCK + "aiohttp==3.14.4\n"
REQUIREMENTS = "fastapi==0.168.1\nreportlab==4.0.7\n"


def gate_args(tmp_path, lock, requirements):
    """argv for the gate, with both files written next to each other."""
    lock_file = tmp_path / "requirements.lock"
    lock_file.write_text(lock, encoding="utf-8")
    (tmp_path / "requirements.txt").write_text(requirements, encoding="utf-8")
    return ["check_lock.py", str(lock_file)]


def test_parse_pins():
    assert check_lock.parse_pins(LOCK) == {
        "fastapi": "0.168.1",
        "pyjwt": "2.15.1",
        "typing-extensions": "4.16.0",
    }


def test_extras_and_markers_keep_the_pin():
    # requirements.txt declares extras, the lock carries a platform marker
    text = 'uvicorn[standard]==0.32.0\nuvloop==0.24.0; sys_platform != "win32"\n'

    assert check_lock.parse_pins(text) == {"uvicorn": "0.32.0", "uvloop": "0.24.0"}


def test_floor_requirements_have_no_version():
    requirements = "# fastapi comment\nuvicorn[standard]==0.32.0\n  fastapi>=0.115.7\nPyJWT[crypto]>=2.15.1\n"

    assert check_lock.parse_requirements(requirements) == {
        "fastapi": None,
        "pyjwt": None,
        "uvicorn": "0.32.0",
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


def test_drift_names_what_pip_sees():
    # #257: reportlab is declared in requirements.txt, aiohttp was removed from it
    from_requirements = {"fastapi": "0.168.1", "pyjwt": "2.15.1", "reportlab": "4.0.7"}

    pins = check_lock.parse_pins(WITH_AIOHTTP)

    drift = check_lock.drift(pins, from_requirements, dict(pins), {"fastapi"})

    assert drift == [
        "reportlab==4.0.7 is required by requirements.txt but not pinned",
        "aiohttp==3.14.4 is pinned but not reachable from requirements.txt",
        "typing-extensions==4.16.0 is pinned but not reachable from requirements.txt",
    ]


def test_missing_root_is_named_once():
    # static_problems says it; drift leaves the declared roots to it
    from_requirements = {"fastapi": "0.168.1", "pyjwt": "2.15.1", "typing-extensions": "4.16.0"}

    drift = check_lock.drift(check_lock.parse_pins(LOCK), from_requirements, dict(from_requirements), {"fastapi", "reportlab"})

    assert drift == []


def test_transitive_of_missing_root():
    # the lock alone does not install dnspython: only the second dry run sees it
    from_requirements = {"fastapi": "0.168.1", "email-validator": "2.4.0", "dnspython": "2.9.2"}
    from_lock = {"fastapi": "0.168.1", "email-validator": "2.4.0"}

    drift = check_lock.drift(check_lock.parse_pins(LOCK), from_requirements, from_lock, {"fastapi", "email-validator"})

    assert drift == ["dnspython==2.9.2 is required by requirements.txt but not pinned"]


def test_pin_of_other_platform_is_not_called_unreachable():
    # colorama is installed from the lock only under Windows
    pins = {"fastapi": "0.168.1", "colorama": "0.4.6"}

    assert check_lock.drift(pins, {"fastapi": "0.168.1"}, {"fastapi": "0.168.1"}, {"fastapi"}) == []


def test_static_problems():
    # #257: eight declared packages were missing, uvicorn sat at another version
    requirements = "uvicorn[standard]==0.32.0\nemail-validator>=2.0.0\nfastapi>=0.115.7\n"
    lock = "uvicorn==0.38.0\nfastapi==0.168.1\n"

    assert check_lock.static_problems(requirements, lock) == [
        "requirements.txt declares email-validator, requirements.lock has no pin",
        "requirements.txt pins uvicorn==0.32.0, requirements.lock has uvicorn==0.38.0",
    ]
    assert check_lock.static_problems("fastapi>=0.115.7\n", "fastapi==0.168.1\n") == []


def test_committed_lock_agrees_with_requirements_txt():
    # the half of #257 that needs no network: this runs with the unit tests
    backend_dir = check_lock.LOCK.parent
    requirements = (backend_dir / "requirements.txt").read_text(encoding="utf-8")
    lock = (backend_dir / "requirements.lock").read_text(encoding="utf-8")

    assert check_lock.static_problems(requirements, lock) == []


def test_unresolvable_lock_exits_1(monkeypatch, capsys, tmp_path):
    # pip's answer to the lock file as committed with the Dependabot sync
    monkeypatch.setattr(
        check_lock,
        "resolve",
        lambda lock: (1, {}, "ERROR: ResolutionImpossible: for help visit ..."),
    )

    assert check_lock.main(gate_args(tmp_path, LOCK, "fastapi==0.168.1\n")) == 1
    assert "ResolutionImpossible" in capsys.readouterr().out


def test_drift_against_requirements_exits_1(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(check_lock, "resolve", lambda lock: (0, check_lock.parse_pins(WITH_AIOHTTP), ""))
    monkeypatch.setattr(
        check_lock,
        "resolve_requirements",
        lambda lock, requirements: (0, {"fastapi": "0.168.1", "pyjwt": "2.15.1", "reportlab": "4.0.7"}, ""),
    )

    assert check_lock.main(gate_args(tmp_path, WITH_AIOHTTP, REQUIREMENTS)) == 1
    out = capsys.readouterr().out
    assert "requirements.txt declares reportlab, requirements.lock has no pin" in out
    assert "aiohttp==3.14.4 is pinned but not reachable from requirements.txt" in out


def test_contradicting_pin_is_reported_through_pip(monkeypatch, capsys, tmp_path):
    # a `>=` floor the lock undercuts: no static finding, pip names the conflict
    monkeypatch.setattr(check_lock, "resolve", lambda lock: (0, check_lock.parse_pins(LOCK), ""))
    monkeypatch.setattr(
        check_lock,
        "resolve_requirements",
        lambda lock, requirements: (1, {}, "ERROR: ResolutionImpossible: fastapi>=0.115.7 vs fastapi==0.100.0"),
    )

    assert check_lock.main(gate_args(tmp_path, LOCK, "fastapi>=0.115.7\nPyJWT==2.15.1\n")) == 1
    assert "ResolutionImpossible" in capsys.readouterr().out


def test_exact_lock_exits_0(monkeypatch, capsys, tmp_path):
    resolved = check_lock.parse_pins(LOCK)
    monkeypatch.setattr(check_lock, "resolve", lambda lock: (0, resolved, ""))
    monkeypatch.setattr(check_lock, "resolve_requirements", lambda lock, requirements: (0, resolved, ""))

    assert check_lock.main(gate_args(tmp_path, LOCK, "fastapi==0.168.1\n")) == 0
    assert "OK" in capsys.readouterr().out


def test_wrong_python_is_named(monkeypatch, capsys, tmp_path):
    # deprecated==3.0.1 has no distribution below 3.12 - say why this will fail
    monkeypatch.setattr(check_lock.sys, "version_info", (3, 11, 15))
    monkeypatch.setattr(
        check_lock, "resolve", lambda lock: (1, {}, "No matching distribution found")
    )

    assert check_lock.main(gate_args(tmp_path, LOCK, "fastapi==0.168.1\n")) == 1
    assert "targets Python 3.12" in capsys.readouterr().out


def test_pyyaml_is_declared_in_all_backend_requirement_files():
    # #287: test_microvm_sandbox_policy.py requires PyYAML; it must be explicitly
    # declared in requirements.txt, requirements.lock, and requirements_updated.txt
    # rather than relying on uvicorn[standard] extras.
    backend_dir = check_lock.LOCK.parent
    for filename in ("requirements.txt", "requirements.lock", "requirements_updated.txt"):
        pins = check_lock.parse_pins((backend_dir / filename).read_text(encoding="utf-8"))
        assert "pyyaml" in pins, f"PyYAML missing from {filename}"


def test_requirement_without_version():
    # a bare name is a requirement too; an included file and a URL are not
    requirements = "# prose\npyyaml\n-r base.txt\ngit+https://example.com/x.git#egg=x\n  fastapi>=0.115.7  # web\n"

    assert check_lock.parse_requirements(requirements) == {"pyyaml": None, "fastapi": None}


def test_pin_left_out_of_the_lock_here():
    # a marker on a pin this platform needs: every install from the lock lacks the package
    pins = check_lock.parse_pins(LOCK + 'httptools==0.9.0; sys_platform == "win32"\n')
    from_lock = check_lock.parse_pins(LOCK)

    drift = check_lock.drift(pins, {**from_lock, "httptools": "0.9.0"}, from_lock, {"fastapi"})

    assert drift == ["httptools==0.9.0 is installed for requirements.txt but not from the lock alone"]


def test_lock_is_what_pip_resolved():
    # The offline half of the gate, for a repo whose CI does not run. Whatever was
    # done to requirements.lock by hand shows here: a pin struck, added,
    # re-versioned or given a marker.
    backend_dir = check_lock.LOCK.parent
    lock = (backend_dir / "requirements.lock").read_text(encoding="utf-8")
    resolved = check_lock.LOCK_PINS.read_text(encoding="utf-8")

    assert check_lock.pins_block(lock) == check_lock.pins_block(resolved), (
        "requirements.lock differs from what --write resolved: "
        "python scripts/check_lock.py --write in python:3.12-slim, then the gate"
    )
