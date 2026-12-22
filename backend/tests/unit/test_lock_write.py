"""Rewriting the pins of requirements.lock (`scripts/check_lock.py --write`)."""

from scripts import check_lock, lock_write

UVICORN = "uvicorn[standard]==0.32.0\nPyYAML==6.0.3\n"
# what pip reports for UVICORN: metadata as pip hands it out
RESOLVED = {
    "uvicorn": {
        "version": "0.32.0",
        "requires_dist": [
            "click>=7.0",
            'httptools>=0.5.0; extra == "standard"',
            'pyyaml>=5.1; extra == "standard"',
        ],
    },
    "pyyaml": {"version": "6.0.3", "requires_dist": []},
    "click": {"version": "8.5.1", "requires_dist": []},
    "httptools": {"version": "0.9.0", "requires_dist": []},
}
PLATFORM_PINS = (
    'uvloop==0.24.0; sys_platform != "win32"  # uvicorn\n'
    'colorama==0.4.6; sys_platform == "win32"  # pytest, uvicorn\n'
)
PINS = (
    "# ---- pins ----\n# declared in requirements.txt, in its order\nuvicorn==0.32.0\npyyaml==6.0.3\n"
    "# pulled in by the packages above\nclick==8.5.1  # uvicorn\nhttptools==0.9.0  # uvicorn\n"
)


def write(tmp_path, monkeypatch, lock_text, pip_answer) -> tuple[int, str, str]:
    """(--write's exit code, the lock afterwards, the copy afterwards) for this lock
    text, pip answering pip_answer."""
    lock_file = tmp_path / "requirements.lock"
    lock_file.write_text(lock_text, encoding="utf-8", newline="\n")
    (tmp_path / "requirements.txt").write_text(UVICORN, encoding="utf-8")
    copy = tmp_path / "tests" / "fixtures" / "lock_pins.txt"
    monkeypatch.setattr(lock_write, "LOCK_PINS", copy)
    monkeypatch.setattr(lock_write, "pip_dry_run", lambda *args: pip_answer)
    code = lock_write.write(lock_file)

    def read(path):
        # as bytes: line endings must not be translated away before comparing
        return path.read_bytes().decode("utf-8") if path.exists() else ""

    return code, read(lock_file), read(copy)


def test_extras_of():
    # only requirements.txt asks for extras; pip ignores them in a package's own metadata
    requirements = "uvicorn[standard]==0.32.0\nPyJWT[crypto]>=2.15.1\nfastapi>=0.115.7\n"

    assert check_lock.extras_of(requirements) == {"uvicorn": ["standard"], "pyjwt": ["crypto"]}


def test_pin_lines():
    # #257: the lock mirrors requirements.txt first, then says who pulls in the rest.
    # httptools comes with the extra, so it names uvicorn
    roots, rest = lock_write.pin_lines(RESOLVED, "", UVICORN)

    assert roots == ["uvicorn==0.32.0", "pyyaml==6.0.3"]
    assert rest == ["click==8.5.1  # uvicorn", "httptools==0.9.0  # uvicorn"]


def test_platform_pins_keep_their_marker():
    # uvloop got a new version here; colorama is not installed on this platform
    # and is taken over as it is
    resolved = {**RESOLVED, "uvloop": {"version": "0.25.0", "requires_dist": []}}

    _, rest = lock_write.pin_lines(resolved, PLATFORM_PINS, UVICORN)

    assert rest == [
        "click==8.5.1  # uvicorn",
        'colorama==0.4.6; sys_platform == "win32"  # pytest, uvicorn',
        "httptools==0.9.0  # uvicorn",
        'uvloop==0.25.0; sys_platform != "win32"',
    ]


def test_write_keeps_the_header(tmp_path, monkeypatch):
    code, lock, _ = write(
        tmp_path, monkeypatch, "# header prose\n" + check_lock.PINS_START + "\nold==1.0\n", (0, RESOLVED, "")
    )

    assert code == 0
    # LF whatever platform writes the lock
    assert lock == "# header prose\n" + PINS


def test_write_leaves_a_copy(tmp_path, monkeypatch):
    code, lock, copy = write(tmp_path, monkeypatch, check_lock.PINS_START + "\nold==1.0\n", (0, RESOLVED, ""))

    # from the pins line on, lock and copy are the same text
    assert code == 0
    assert check_lock.pins_block(lock) == check_lock.pins_block(copy) == check_lock.pins_block(PINS)
    assert copy.startswith("# The pins of requirements.lock")


def test_write_needs_the_pins_line(tmp_path, monkeypatch, capsys):
    old = "# a lock from before --write existed\nold==1.0\n"

    code, lock, copy = write(tmp_path, monkeypatch, old, (0, RESOLVED, ""))

    assert (code, lock, copy) == (1, old, "")
    assert "no line '# ---- pins ----'" in capsys.readouterr().out


def test_write_reports_pip_errors(tmp_path, monkeypatch, capsys):
    old = check_lock.PINS_START + "\nold==1.0\n"

    code, lock, copy = write(tmp_path, monkeypatch, old, (1, {}, "ERROR: No matching distribution found for foo==1"))

    assert (code, lock, copy) == (1, old, "")
    assert "No matching distribution" in capsys.readouterr().out
