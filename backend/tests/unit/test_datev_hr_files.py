"""
Unit-Tests DATEV Lohnimportdatenservice (MS 6): Chunking-Guard, URL-
Deckel (*.datev.de), OAuth-Flow, Upload-Flow und Format-Pruefung — der
ganze API-Contract laeuft gegen httpx.MockTransport (LIVE-Sandbox braucht
DATEV-Zertifizierung, siehe Router-Doku).
"""
import zipfile
from datetime import date
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest

from app.services.datev_hr_files import (
    DATEV_CHUNK,
    DatevKonfigFehler,
    DatevHrFilesClient,
    chunk_bytes,
    datev_urls,
)
from app.services.datev_paket import baue_paket, pruefe_format

MANDANT = "Musterhof"
SAETZE = [
    {
        "satzart": "ZE", "personalnummer": "K0001", "nachname": "Mueller",
        "vorname": "Anna", "datum": "2026-11-03", "stunden": "8.5",
        "stundensatz_eur": "38.00", "betrag_eur": "323.00",
        "kostenstelle": "BAU1",
    },
]


def _paket() -> bytes:
    return baue_paket(
        mandant=MANDANT,
        zeitraum_von=date(2026, 11, 1),
        zeitraum_bis=date(2026, 11, 30),
        saetze=SAETZE,
    )


# =============================================================================
# Chunking (3-MiB-Guard)
# =============================================================================


class TestChunking:
    def test_kleines_file_ein_chunk(self):
        chunks = chunk_bytes(b"x" * 100)
        assert chunks == [b"x" * 100]

    def test_exakt_die_grenze(self):
        chunks = chunk_bytes(b"x" * DATEV_CHUNK)
        assert len(chunks) == 1
        assert len(chunks[0]) == 3_145_728

    def test_ueber_die_grenze(self):
        chunks = chunk_bytes(b"x" * (DATEV_CHUNK + 1))
        assert len(chunks) == 2
        assert len(chunks[1]) == 1

    def test_leer_ist_kein_chunk(self):
        assert chunk_bytes(b"") == []


# =============================================================================
# URLs (SSRF-Deckel)
# =============================================================================


class TestDatevUrls:
    def test_sandbox_defaults(self):
        urls = datev_urls("sandbox")
        assert urls["token_url"] == "https://sandbox.datev.de/openid/token"
        assert "{customer_id}" in urls["upload_url"]

    def test_produktion_defaults(self):
        urls = datev_urls("produktion")
        assert "apps.datev.de" in urls["token_url"]

    def test_override_auf_datev_host_erlaubt(self):
        urls = datev_urls(
            "sandbox", upload_url="https://api.datev.de/hr/files-api/v2/clients/{customer_id}/files"
        )
        assert urls["upload_url"].startswith("https://api.datev.de")

    def test_fremdhost_abgelehnt(self):
        with pytest.raises(DatevKonfigFehler) as excinfo:
            datev_urls("sandbox", upload_url="https://boese.example.com/files")
        assert "datev.de" in str(excinfo.value)

    def test_unbekannte_umgebung(self):
        with pytest.raises(DatevKonfigFehler):
            datev_urls("staging")


# =============================================================================
# Client-Flow gegen MockTransport
# =============================================================================


def _mock_transport(job_json: dict | None = None):
    calls: list[httpx.Request] = []
    token_calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path.endswith("/openid/token"):
            token_calls["n"] += 1
            assert request.headers["Authorization"].startswith("Basic ")
            return httpx.Response(200, json={"access_token": "tok-1"})
        if request.method == "POST" and "/files" in request.url.path:
            return httpx.Response(
                201, headers={"Location": "https://sandbox.datev.de/chunk-url"}
            )
        if request.method == "PUT":
            return httpx.Response(200)
        if request.url.path.endswith("/job"):
            return httpx.Response(
                200, json=job_json or {"status": "IN_PROGRESS"}
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler), calls, token_calls


@pytest.mark.asyncio
async def test_upload_kleine_datei_ein_chunk_plus_job():
    transport, calls, token_calls = _mock_transport()
    client = DatevHrFilesClient(
        client_id="cid", client_secret="sec", customer_id="C123",
        umgebung="sandbox", transport=transport,
    )
    # Ein ZIP trägt die Erstellungszeit im Header: zweimal gebaute Pakete sind
    # an einer Zeitgrenze nicht byteweise gleich
    paket = _paket()
    job = await client.upload_paket(paket, "lohn.csv")
    await client.aclose()

    post = [c for c in calls if c.method == "POST" and "/files" in c.url.path]
    assert len(post) == 1
    assert post[0].url.path == "/hr/files-api/v2/clients/C123/files"
    assert post[0].read() == paket  # klein -> ganzes Paket im ersten Chunk
    assert len([c for c in calls if c.method == "PUT"]) == 0
    assert job == {"status": "IN_PROGRESS"}
    assert token_calls["n"] == 1  # Token genau einmal geholt


@pytest.mark.asyncio
async def test_upload_grosse_datei_mehrere_chunks():
    transport, calls, _ = _mock_transport()
    client = DatevHrFilesClient(
        client_id="cid", client_secret="sec", customer_id="C123",
        umgebung="sandbox", transport=transport,
    )
    gross = b"x" * (DATEV_CHUNK * 2 + 100)
    await client.upload_paket(gross, "gross.csv")
    await client.aclose()

    puts = [c for c in calls if c.method == "PUT"]
    assert len(puts) == 2  # erster Chunk ging in den POST, Rest als PUTs
    erste_range = puts[0].headers["Content-Range"]
    assert erste_range == f"bytes {DATEV_CHUNK}-{DATEV_CHUNK * 2 - 1}/{len(gross)}"
    assert puts[-1].headers["X-DATEV-Last-Chunk"] == "true"


@pytest.mark.asyncio
async def test_token_fehler_wird_klar_gemeldet():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_client"})

    client = DatevHrFilesClient(
        client_id="cid", client_secret="falsch", customer_id="C123",
        umgebung="sandbox", transport=httpx.MockTransport(handler),
    )
    with pytest.raises(DatevKonfigFehler) as excinfo:
        await client.upload_paket(_paket(), "lohn.csv")
    await client.aclose()
    assert "401" in excinfo.value.grund


@pytest.mark.asyncio
async def test_leerer_upload_abgelehnt():
    client = DatevHrFilesClient(
        client_id="cid", client_secret="sec", customer_id="C123",
        umgebung="sandbox",
        transport=httpx.MockTransport(lambda r: httpx.Response(200)),
    )
    with pytest.raises(DatevKonfigFehler):
        await client.upload_paket(b"", "lohn.csv")
    await client.aclose()


# =============================================================================
# Paket-Builder + Formatpruefung
# =============================================================================


class TestPaketFormat:
    def test_paket_bauen_und_pruefen_ok(self):
        findings = pruefe_format(_paket())
        assert findings == []

    def test_fixtures_validieren_gg_fixtures(self):
        """Das abgelegte Validierungs-Fixture besteht die Pruefung."""
        paket = open("tests/fixtures/datev/lohn_paket_ok.zip", "rb").read()
        assert pruefe_format(paket) == []

    def test_nicht_ascii_wird_schon_beim_bauen_abgelehnt(self):
        # fail-closed: der Builder weist Umlaute ab, statt sie durch-
        # zustreichen - DATEV wuerde das Paket sowieso zurueckweisen.
        with pytest.raises(UnicodeEncodeError):
            baue_paket(
                mandant=MANDANT,
                zeitraum_von=date(2026, 11, 1),
                zeitraum_bis=date(2026, 11, 30),
                saetze=[{**SAETZE[0], "nachname": "Müller"}],
            )

    def test_validator_findet_nicht_ascii_csv(self):
        import io as _io
        puffer = BytesIO()
        with zipfile.ZipFile(puffer, "w") as zf:
            zf.writestr("metadaten.xml", "<DatevMetadaten><Mandant>M</Mandant><ZeitraumVon>2026-11-01</ZeitraumVon><ZeitraumBis>2026-11-30</ZeitraumBis><AnzahlSaetze>1</AnzahlSaetze></DatevMetadaten>")
            zf.writestr("lohn.csv", "satzart;personalnummer;nachname;vorname;datum;stunden;stundensatz_eur;betrag_eur;kostenstelle\nZE;K1;M\xfc;ller;;;;;;\n")
        findings = pruefe_format(puffer.getvalue())
        assert any("ASCII" in f for f in findings)

    def test_mandant_umlaut_wird_stripped(self):
        paket = baue_paket(
            mandant="Müller-Hof",
            zeitraum_von=date(2026, 11, 1),
            zeitraum_bis=date(2026, 11, 30),
            saetze=SAETZE,
        )
        with zipfile.ZipFile(BytesIO(paket)) as zf:
            xml_text = zf.read("metadaten.xml").decode("utf-8")
        assert "Müller" not in xml_text
        assert "Mller-Hof" in xml_text

    def test_kaputtes_zip_gemeldet(self):
        findings = pruefe_format(b"kein zip")
        assert findings == ["Paket ist kein gueltiges ZIP."]

    def test_falscher_header_gemeldet(self):
        import io as _io
        puffer = BytesIO()
        with zipfile.ZipFile(puffer, "w") as zf:
            zf.writestr("metadaten.xml", "<DatevMetadaten><Mandant>M</Mandant><ZeitraumVon>2026-11-01</ZeitraumVon><ZeitraumBis>2026-11-30</ZeitraumBis><AnzahlSaetze>1</AnzahlSaetze></DatevMetadaten>")
            zf.writestr("lohn.csv", "falscher;kopf\n1;2\n")
        findings = pruefe_format(puffer.getvalue())
        assert any("Header" in f for f in findings)

    def test_falsche_spaltenzahl_gemeldet(self):
        import io as _io
        puffer = BytesIO()
        with zipfile.ZipFile(puffer, "w") as zf:
            zf.writestr("metadaten.xml", "<DatevMetadaten><Mandant>M</Mandant><ZeitraumVon>2026-11-01</ZeitraumVon><ZeitraumBis>2026-11-30</ZeitraumBis><AnzahlSaetze>1</AnzahlSaetze></DatevMetadaten>")
            zf.writestr("lohn.csv", "satzart;personalnummer;nachname;vorname;datum;stunden;stundensatz_eur;betrag_eur;kostenstelle\nZE;K1\n")
        findings = pruefe_format(puffer.getvalue())
        assert any("Spaltenzahl" in f for f in findings)
