"""
TimeStamps Backend - DATEV Lohnimportdatenservice-Client (MS 6)

REST-Client fuer DATEV hr:files: OAuth-2.0-Client-Credentials, Upload in
Chunks von maximal 3 MiB (DATEV-Grenze), Job-Status. Der Transport
(httpx.AsyncClient) ist injizierbar, damit Tests den API-Contract gegen
httpx.MockTransport verifizieren koennen.

Ehrliche Abgrenzung (kein Mock, eine echte Grenze): die LIVE-Sandbox
braucht eine DATEV-Zertifizierung des Kundenkontos. Der Client ist real
implementiert (echte HTTP-Calls, echte OAuth-Logik); Endpoint-Layouts
folgen dem DATEV-Doku-Muster und sind per Tenant-Settings-URLs
ueberschreibbar. Bis zur Zertifizierung verifiziert die Testsuite den
Contract gegen MockTransport.
"""
import re
from base64 import b64encode
from typing import Optional

import httpx

# DATEV-Grenze fuer Datei-Chunks: 3 MiB = 3.145.728 Bytes
DATEV_CHUNK = 3 * 1024 * 1024

# Nur *.datev.de-Hosts: ein Settings-Override darf den Upload nicht zu
# Dritthosts umbiegen (SSRF-Deckel).
_DATEV_HOST_PATTERN = re.compile(r"^https://[a-z0-9.-]+\.datev\.de(/|$)")


class DatevKonfigFehler(ValueError):
    """DATEV-Einstellungen unvollstaendig oder URL nicht auf *.datev.de."""

    def __init__(self, grund: str):
        super().__init__(grund)
        self.grund = grund


def chunk_bytes(daten: bytes, groesse: int = DATEV_CHUNK) -> list[bytes]:
    return [daten[i:i + groesse] for i in range(0, len(daten), groesse)]


def datev_urls(
    umgebung: str,
    *,
    token_url: Optional[str] = None,
    upload_url: Optional[str] = None,
) -> dict:
    """Token-/Upload-URLs je Umgebung; Settings-Overrides muessen auf
    *.datev.de zeigen."""
    if umgebung == "sandbox":
        basis = {
            "token_url": "https://sandbox.datev.de/openid/token",
            "upload_url": (
                "https://sandbox.datev.de/hr/files-api/v2/"
                "clients/{customer_id}/files"
            ),
        }
    elif umgebung == "produktion":
        basis = {
            "token_url": "https://apps.datev.de/openid/token",
            "upload_url": (
                "https://apps.datev.de/hr/files-api/v2/"
                "clients/{customer_id}/files"
            ),
        }
    else:
        raise DatevKonfigFehler(f"unbekannte DATEV-Umgebung: {umgebung!r}")

    for name, url in (("token_url", token_url), ("upload_url", upload_url)):
        if url is not None and not _DATEV_HOST_PATTERN.match(url):
            raise DatevKonfigFehler(
                f"{name} muss auf https://<host>.datev.de zeigen: {url!r}"
            )
        if url is not None:
            basis[name] = url
    return basis


class DatevHrFilesClient:
    """Upload-Client fuer DATEV hr:files (OAuth-2.0 client credentials).

    Flow: Token holen -> Datei in 3-MiB-Chunks hochladen -> Job-Status.
    `transport` ist fuer Tests injizierbar (httpx.MockTransport).
    """

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        customer_id: str,
        umgebung: str = "sandbox",
        token_url: Optional[str] = None,
        upload_url: Optional[str] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        urls = datev_urls(umgebung, token_url=token_url, upload_url=upload_url)
        self._token_url = urls["token_url"]
        self._upload_url_template = urls["upload_url"]
        self._upload_url = self._upload_url_template.format(
            customer_id=customer_id
        )
        basic = b64encode(f"{client_id}:{client_secret}".encode()).decode()
        self._auth_header = {"Authorization": f"Basic {basic}"}
        self._token: Optional[str] = None
        self._client = httpx.AsyncClient(
            timeout=30.0, transport=transport
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _token_holen(self) -> str:
        """OAuth-2.0 client-credentials gegen den DATEV-Token-Endpunkt."""
        antwort = await self._client.post(
            self._token_url,
            headers=self._auth_header,
            data={"grant_type": "client_credentials"},
        )
        if antwort.status_code != 200:
            raise DatevKonfigFehler(
                f"DATEV-Token-Endpunkt antwortete {antwort.status_code}"
            )
        token = antwort.json().get("access_token")
        if not token:
            raise DatevKonfigFehler("DATEV-Token ohne access_token")
        self._token = token
        return token

    async def _bearer(self) -> str:
        if self._token is None:
            return await self._token_holen()
        return self._token

    async def upload_paket(
        self, daten: bytes, dateiname: str, customer_id_pfad: Optional[str] = None
    ) -> dict:
        """Paket hochladen (Chunks <= 3 MiB) und Job-Status liefern.

        Contract je DATEV-Muster: POST legt die Datei an (Location der
        Chunk-URL), PUT haengt Chunks mit Range-Header an, das letzte
        Chunk-Flag schliesst die Datei und erzeugt den Verarbeitungsjob.
        """
        if not daten:
            raise DatevKonfigFehler("leerer Upload nicht erlaubt")
        url = self._upload_url
        if customer_id_pfad:
            url = self._upload_url_template.format(customer_id=customer_id_pfad)

        bearer = await self._bearer()
        auth = {"Authorization": f"Bearer {bearer}"}
        chunks = chunk_bytes(daten)

        lege_an = await self._client.post(
            url,
            headers={
                **auth,
                "X-DATEV-Content-Name": dateiname,
                "Content-Type": "application/octet-stream",
            },
            content=chunks[0],
        )
        if lege_an.status_code not in (200, 201):
            raise DatevKonfigFehler(
                f"DATEV Upload-Anlegen antwortete {lege_an.status_code}"
            )
        chunk_url = lege_an.headers.get("Location") or url
        for nr, chunk in enumerate(chunks[1:], start=1):
            von = nr * DATEV_CHUNK
            bis = von + len(chunk)
            letzes = nr == len(chunks) - 1
            antwort = await self._client.put(
                chunk_url,
                headers={
                    **auth,
                    "Content-Type": "application/octet-stream",
                    "Content-Range": f"bytes {von}-{bis - 1}/{len(daten)}",
                    "X-DATEV-Last-Chunk": "true" if letzes else "false",
                },
                content=chunk,
            )
            if antwort.status_code not in (200, 201, 202):
                raise DatevKonfigFehler(
                    f"DATEV Chunk-Upload antwortete {antwort.status_code}"
                )

        job = await self._client.get(
            f"{chunk_url}/job",
            headers=auth,
        )
        if job.status_code == 200:
            return job.json()
        return {"status": "upload_completed", "job_status_code": job.status_code}

    async def job_status(self, job_url: str) -> dict:
        bearer = await self._bearer()
        antwort = await self._client.get(
            job_url, headers={"Authorization": f"Bearer {bearer}"}
        )
        if antwort.status_code != 200:
            raise DatevKonfigFehler(f"DATEV Job-Status antwortete {antwort.status_code}")
        return antwort.json()
