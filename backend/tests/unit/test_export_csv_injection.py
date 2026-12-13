"""CSV/Excel formula-injection protection in the export paths.

Every value that ends up in a CSV cell and can be influenced by a user
(name, note, contract name) must be neutralised before it reaches Excel:
a leading =, +, -, @, tab or CR would otherwise be executed as a formula
or DDE payload when the tax auditor opens the file.
"""
from decimal import Decimal

import pytest

from app.services.export_generators import (
    ExportGenerators,
    csv_zelle,
    sanitize_csv_value,
)


@pytest.mark.parametrize(
    "payload",
    ["=cmd|' /C calc'!A0", "+SUM(A1)", "-2+3", "@SUM(A1)", "\t=1+1", "\r=1+1"],
)
def test_sanitize_prefixes_the_dangerous_leading_character(payload):
    assert sanitize_csv_value(payload) == "'" + payload


@pytest.mark.parametrize("harmless", ["Müller", "0.5", "", "Notiz mit = in der Mitte"])
def test_sanitize_leaves_harmless_values_untouched(harmless):
    assert sanitize_csv_value(harmless) == harmless


def test_numeric_cells_stay_numeric():
    """A negative number is a number, not a formula; prefixing it would turn
    it into text and break every SUM in the auditor's spreadsheet."""
    assert csv_zelle(-5) == -5
    assert csv_zelle(Decimal("-2.50")) == Decimal("-2.50")
    assert csv_zelle(3.5) == 3.5
    assert csv_zelle(None) == ""


@pytest.mark.asyncio
async def test_csv_export_neutralises_formula_payloads():
    generators = ExportGenerators(db=None)
    rows = [
        {
            "mitarbeiter_name": "=cmd|' /C calc'!A0",
            "notiz": "@SUM(1+1)",
            "stunden": -3,
        }
    ]

    content = (await generators.generate_csv(rows, "template")).decode("utf-8")

    assert "'=cmd|' /C calc'!A0" in content
    assert "'@SUM(1+1)" in content
    # negative hours must survive as a number, without the quote prefix
    assert ";-3" in content
    assert "';-3" not in content


@pytest.mark.asyncio
async def test_empty_export_stays_empty():
    generators = ExportGenerators(db=None)
    assert await generators.generate_csv([], "template") == b""
