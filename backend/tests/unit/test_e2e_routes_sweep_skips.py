"""The smoke's list of deliberately skipped routes against the OpenAPI description.

SWEEP_SKIPS in scripts/e2e_routes.py is kept by hand. Routes with an optional
body were registered after the fact twice (1ced5c5c, cbdb64a9) and four never
were, so the release smoke (RELEASE.md step 9) fails on "only the deliberate
routes are left out". The list the smoke compares against is derived here with
the sweep's own rule, so a new route cannot drift silently.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import e2e_routes  # noqa: E402
import openapi_sweep  # noqa: E402

from app.main import app  # noqa: E402


def test_sweep_skips_stimmen_mit_openapi_ueberein():
    def call(*args, **kwargs):
        return 422, {}, {}

    result = openapi_sweep.run(call, app.openapi(), token="x", today="2026-01-01")

    assert set(result["skipped"]) == e2e_routes.SWEEP_SKIPS, e2e_routes._difference(
        result["skipped"], e2e_routes.SWEEP_SKIPS
    )
