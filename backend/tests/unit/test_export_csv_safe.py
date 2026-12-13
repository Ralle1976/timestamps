"""Unit-Tests: CSV-Formula-Injection-Schutz in Exporten (OWASP)."""
from app.services.export_generators import sanitize_csv_value, ExportGenerators


def test_sanitize_gefaehrliche_praefixe():
    for prefix in ("=", "+", "-", "@"):
        assert sanitize_csv_value(prefix + "cmd|'/C calc'!A0") == "'" + prefix + "cmd|'/C calc'!A0"


def test_sanitize_normale_werte_unveraendert():
    assert sanitize_csv_value("Max Mustermann") == "Max Mustermann"
    assert sanitize_csv_value("2026-01-12") == "2026-01-12"
    assert sanitize_csv_value("") == ""


async def test_generate_csv_entschaerft_notiz():
    gen = ExportGenerators(db=None)
    data = [{"name": "Max", "notiz": "=HYPERLINK(\"http://evil\")"}]
    content = (await gen.generate_csv(data, "test")).decode("utf-8")
    assert "'=HYPERLINK" in content
    assert ";=HYPERLINK" not in content


async def test_generate_csv_leere_daten():
    gen = ExportGenerators(db=None)
    assert await gen.generate_csv([], "test") == b""
