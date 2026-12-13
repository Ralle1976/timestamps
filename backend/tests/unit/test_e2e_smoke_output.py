"""The smoke test echoes response bodies into its check details - a token
must never end up in its protocol."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import e2e_smoke  # noqa: E402


def test_details_never_show_a_token(capsys):
    jwt_sample = "eyJ" + "hbGciOiJ9.abc"
    body = f"{{'access_token': '{jwt_sample}', 'refresh_token': 'secret-refresh', 'user': {{'role': 'admin'}}}}"

    e2e_smoke.check("login", True, f"status=200 {body}")

    printed = capsys.readouterr().out
    assert jwt_sample not in printed
    assert "secret-refresh" not in printed
    assert "'access_token': '<redacted>'" in printed
