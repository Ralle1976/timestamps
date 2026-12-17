"""
TimeStamps REST-API-Sandbox (Standalone Docker Container)

Eigenstaendige interaktive Developer-Workbench fuer Push (Auftraege sync),
Pull (Auftraege, Zeitbuchungen, Abwesenheiten, Mitarbeiter als JSON/CSV),
Idempotenz-Pruefung, PII-Schutz und DSGVO-Sofortloeschung.
Kommuniziert ausschliesslich per HTTP gegen das konfigurierte Backend.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import re
import secrets
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

SHOWCASE_COOKIE_NAME = "ts_api_showcase_sid"
UPSTREAM_SANDBOX_COOKIE = "timestamps_demo_sandbox"
STATIC_DIR = Path(__file__).resolve().parent / "static"

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_IBAN_RE = re.compile(r"\bDE\d{2}[0-9\s]{16,24}\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?:\+49|0049|\+\d{1,3})[\s\-/()]*\d[\d\s\-/()]{6,}")

HttpClientFactory = Callable[[], httpx.AsyncClient]


def _forward_ip_headers(request: Request) -> Dict[str, str]:
    """Leitet die reale Besucher-IP ueber interne Docker-Netze an das Demo-Backend weiter."""
    headers: Dict[str, str] = {}
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    x_real = (request.headers.get("x-real-ip") or "").strip()
    peer = request.client.host if request.client else ""
    if xff:
        headers["X-Forwarded-For"] = xff
    elif x_real:
        headers["X-Forwarded-For"] = x_real
    elif peer:
        headers["X-Forwarded-For"] = peer
    if x_real:
        headers["X-Real-IP"] = x_real
    elif headers.get("X-Forwarded-For"):
        headers["X-Real-IP"] = headers["X-Forwarded-For"].split(",", 1)[0].strip()
    return headers


class SessionStartRequest(BaseModel):
    force_new: bool = False


class MockOrderItem(BaseModel):
    extern_id: str = Field(..., min_length=1, max_length=120)
    name: str = Field(..., min_length=1, max_length=300)
    nummer: Optional[str] = Field(None, max_length=80)
    kunde: Optional[str] = Field(None, max_length=250)
    beschreibung: Optional[str] = Field(None, max_length=1000)
    status: Literal["aktiv", "pausiert", "abgeschlossen"] = "aktiv"


class PushOrdersRequest(BaseModel):
    extern_quelle: str = Field("api-showcase-erp", min_length=1, max_length=50)
    auftraege: List[MockOrderItem] = Field(..., min_length=1, max_length=25)


def _check_no_pii(payload: PushOrdersRequest) -> None:
    """Blockiert erkennbare E-Mails, IBANs oder Telefonnummern in Mockdaten."""
    for item in payload.auftraege:
        fields = [item.extern_id, item.name, item.nummer, item.kunde, item.beschreibung]
        for val in fields:
            if not val:
                continue
            if _EMAIL_RE.search(val):
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="PII-Schutz: Keine E-Mail-Adressen in Demo-Mockdaten eingeben.",
                )
            if _IBAN_RE.search(val):
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="PII-Schutz: Keine IBAN-Nummern in Demo-Mockdaten eingeben.",
                )
            if _PHONE_RE.search(val):
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="PII-Schutz: Keine Telefonnummern in Demo-Mockdaten eingeben.",
                )


def _mask_api_key(key: str) -> str:
    if len(key) <= 10:
        return "zr_****"
    return f"{key[:8]}…{key[-4:]}"


def _cookie_headers(cookies: Dict[str, str]) -> Dict[str, str]:
    if not cookies:
        return {}
    return {"Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items())}


def _build_curl_example(method: str, upstream_path: str, body: Optional[Dict[str, Any]] = None) -> str:
    parts = [
        f"curl -X {method}",
        f"  \"${{TIMESTAMPS_API_BASE}}{upstream_path}\"",
        "  -H \"X-API-Key: $TIMESTAMPS_API_KEY\"",
    ]
    if body is not None:
        parts.append("  -H \"Content-Type: application/json\"")
        compact = json.dumps(body, ensure_ascii=False)
        parts.append(f"  -d '{compact}'")
    return " \\\n".join(parts)


def create_app(
    api_base_url: Optional[str] = None,
    http_client_factory: Optional[HttpClientFactory] = None,
) -> FastAPI:
    base_url = (
        api_base_url
        or os.getenv("TIMESTAMPS_API_BASE_URL")
        or "http://demo-backend:8000/api/v1"
    ).rstrip("/")

    def _make_client() -> httpx.AsyncClient:
        if http_client_factory is not None:
            return http_client_factory()
        return httpx.AsyncClient(timeout=30.0)

    sessions: Dict[str, Dict[str, Any]] = {}
    lock = asyncio.Lock()

    app = FastAPI(
        title="TimeStamps REST-API-Sandbox",
        description="Eigenstaendiger API-Sandbox-Container gegen die isolierte Demo-Instanz.",
        version="1.0.0",
    )

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    def _evict_expired_locked() -> None:
        now = datetime.now(timezone.utc)
        expired = [k for k, v in sessions.items() if v["expires_at"] <= now]
        for k in expired:
            sessions.pop(k, None)

    async def _require_session(request: Request) -> tuple[str, Dict[str, Any]]:
        sid = request.cookies.get(SHOWCASE_COOKIE_NAME)
        if not sid:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="Keine aktive API-Sandbox-Sitzung — bitte zuerst Schritt 1 starten.",
            )
        async with lock:
            _evict_expired_locked()
            sess = sessions.get(sid)
        if sess is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="API-Sandbox-Sitzung abgelaufen oder geloescht — bitte neu starten.",
            )
        return sid, sess

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        parsed = urlsplit(base_url)
        return {
            "status": "ok",
            "service": "timestamps-api-showcase",
            "upstream_scheme": parsed.scheme,
            "upstream_prefix": parsed.path,
        }

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/styles.css")
    async def styles_css() -> FileResponse:
        return FileResponse(STATIC_DIR / "styles.css", media_type="text/css")

    @app.get("/theme.css")
    async def theme_css() -> FileResponse:
        return FileResponse(STATIC_DIR / "theme.css", media_type="text/css")

    @app.get("/controls.css")
    async def controls_css() -> FileResponse:
        return FileResponse(STATIC_DIR / "controls.css", media_type="text/css")

    @app.get("/theme.js")
    async def theme_js() -> FileResponse:
        return FileResponse(STATIC_DIR / "theme.js", media_type="application/javascript")

    @app.get("/app.js")
    async def app_js() -> FileResponse:
        return FileResponse(STATIC_DIR / "app.js", media_type="application/javascript")

    @app.get("/api/session/status")
    async def session_status(request: Request) -> Dict[str, Any]:
        sid = request.cookies.get(SHOWCASE_COOKIE_NAME)
        async with lock:
            _evict_expired_locked()
            sess = sessions.get(sid) if sid else None
        if not sess:
            return {"active": False, "privacy_notice": "Bitte keine echten Personendaten verwenden."}
        ttl_sec = max(0, int((sess["expires_at"] - datetime.now(timezone.utc)).total_seconds()))
        return {
            "active": True,
            "sandbox_id": sess["sandbox_id"],
            "sandbox_slug": sess["sandbox_slug"],
            "sandbox_name": sess.get("sandbox_name"),
            "ttl_sec": ttl_sec,
            "api_key_prefix": sess["api_key_prefix"],
            "api_key_masked": _mask_api_key(sess["api_key"]),
            "scope": sess["scope"],
            "privacy_notice": sess["privacy_notice"],
        }

    @app.post("/api/session/start")
    async def session_start(
        request: Request,
        response: Response,
        body: Optional[SessionStartRequest] = None,
    ) -> Dict[str, Any]:
        force_new = bool(body.force_new) if body is not None else False
        existing_sid = request.cookies.get(SHOWCASE_COOKIE_NAME)
        if not force_new and existing_sid:
            async with lock:
                _evict_expired_locked()
                existing_sess = sessions.get(existing_sid)
                if existing_sess is not None:
                    ttl_sec = max(
                        0,
                        int((existing_sess["expires_at"] - datetime.now(timezone.utc)).total_seconds()),
                    )
                    return {
                        "active": True,
                        "reused": True,
                        "sandbox_id": existing_sess["sandbox_id"],
                        "sandbox_slug": existing_sess["sandbox_slug"],
                        "sandbox_name": existing_sess.get("sandbox_name"),
                        "ttl_sec": ttl_sec,
                        "api_key_prefix": existing_sess["api_key_prefix"],
                        "api_key_masked": _mask_api_key(existing_sess["api_key"]),
                        "scope": existing_sess["scope"],
                        "privacy_notice": existing_sess["privacy_notice"],
                        "traces": [
                            {
                                "step": "1. Aktive 60-Min.-Sandbox wiederverwendet",
                                "method": "POST",
                                "path": "/api/session/start",
                                "status": 200,
                                "duration_ms": 0.1,
                            }
                        ],
                    }

        ip_headers = _forward_ip_headers(request)
        traces: List[Dict[str, Any]] = []
        async with _make_client() as client:
            t0 = time.perf_counter()
            r_sb = await client.post(
                f"{base_url}/auth/demo-sandbox",
                json={"rolle": "admin"},
                headers=ip_headers,
            )
            ms_sb = round((time.perf_counter() - t0) * 1000, 1)
            if r_sb.status_code >= 400:
                raise HTTPException(r_sb.status_code, detail=r_sb.text)

            sb_data = r_sb.json()
            cookies = dict(r_sb.cookies)
            tokens = sb_data.get("tokens") or {}
            access_token = tokens.get("access_token")
            if not access_token:
                raise HTTPException(
                    status.HTTP_502_BAD_GATEWAY,
                    detail="Demo-Backend lieferte kein Admin-Token fuer die Key-Erzeugung.",
                )

            traces.append(
                {
                    "step": "1a. Isolierte 60-Min.-Sandbox anlegen",
                    "method": "POST",
                    "path": "/api/v1/auth/demo-sandbox",
                    "status": r_sb.status_code,
                    "duration_ms": ms_sb,
                    "response_excerpt": {
                        "sandbox_id": sb_data.get("sandbox_id"),
                        "sandbox_slug": sb_data.get("sandbox_slug"),
                        "sandbox_name": sb_data.get("sandbox_name"),
                        "sandbox_ttl_sec": sb_data.get("sandbox_ttl_sec"),
                    },
                }
            )

            key_req = {"name": "API-Sandbox Showcase Key", "scope": "read_write"}
            t1 = time.perf_counter()
            r_key = await client.post(
                f"{base_url}/integrations/api-keys",
                json=key_req,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    **ip_headers,
                    **_cookie_headers(cookies),
                },
            )
            ms_key = round((time.perf_counter() - t1) * 1000, 1)
            if r_key.status_code >= 400:
                raise HTTPException(r_key.status_code, detail=r_key.text)
            key_data = r_key.json()

            raw_key = key_data["api_key"]
            traces.append(
                {
                    "step": "1b. Scoped REST API-Key erzeugen (read_write)",
                    "method": "POST",
                    "path": "/api/v1/integrations/api-keys",
                    "status": r_key.status_code,
                    "duration_ms": ms_key,
                    "request_body": key_req,
                    "response_excerpt": {
                        "id": key_data.get("id"),
                        "prefix": key_data.get("prefix"),
                        "scope": key_data.get("scope"),
                        "api_key": _mask_api_key(raw_key),
                    },
                }
            )

        ttl_sec = int(sb_data.get("sandbox_ttl_sec") or 3600)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_sec)
        sid = secrets.token_urlsafe(24)

        async with lock:
            _evict_expired_locked()
            sessions[sid] = {
                "sandbox_id": str(sb_data.get("sandbox_id")),
                "sandbox_slug": str(sb_data.get("sandbox_slug")),
                "sandbox_name": sb_data.get("sandbox_name"),
                "expires_at": expires_at,
                "privacy_notice": sb_data.get("privacy_notice")
                or "Automatische Loeschung nach 60 Min. — keine echten Personendaten eingeben.",
                "sandbox_cookies": cookies,
                "api_key": raw_key,
                "api_key_prefix": key_data.get("prefix") or raw_key[:12],
                "scope": key_data.get("scope") or "read_write",
            }

        response.set_cookie(
            key=SHOWCASE_COOKIE_NAME,
            value=sid,
            max_age=ttl_sec,
            httponly=True,
            samesite="lax",
            path="/",
        )
        return {
            "active": True,
            "sandbox_id": str(sb_data.get("sandbox_id")),
            "sandbox_slug": str(sb_data.get("sandbox_slug")),
            "sandbox_name": sb_data.get("sandbox_name"),
            "ttl_sec": ttl_sec,
            "api_key_prefix": key_data.get("prefix") or raw_key[:12],
            "api_key_masked": _mask_api_key(raw_key),
            "scope": key_data.get("scope") or "read_write",
            "privacy_notice": sessions[sid]["privacy_notice"],
            "traces": traces,
        }

    @app.post("/api/actions/push-orders")
    async def push_orders(request: Request, payload: PushOrdersRequest) -> Dict[str, Any]:
        _check_no_pii(payload)
        _, sess = await _require_session(request)

        body = payload.model_dump(exclude_none=True)
        ip_headers = _forward_ip_headers(request)
        async with _make_client() as client:
            t0 = time.perf_counter()
            res = await client.post(
                f"{base_url}/integrations/orders/sync",
                json=body,
                headers={
                    "X-API-Key": sess["api_key"],
                    **ip_headers,
                    **_cookie_headers(sess["sandbox_cookies"]),
                },
            )
            ms = round((time.perf_counter() - t0) * 1000, 1)

        try:
            resp_data = res.json()
        except Exception:
            resp_data = {"raw": res.text}

        if res.status_code >= 400:
            raise HTTPException(res.status_code, detail=resp_data)

        return {
            "result": resp_data,
            "trace": {
                "method": "POST",
                "path": "/api/v1/integrations/orders/sync",
                "status": res.status_code,
                "duration_ms": ms,
                "request_headers": {"X-API-Key": _mask_api_key(sess["api_key"])},
                "request_body": body,
                "response_body": resp_data,
                "curl": _build_curl_example("POST", "/integrations/orders/sync", body),
            },
        }

    @app.get("/api/actions/pull/{resource}")
    async def pull_resource(
        resource: Literal["auftraege", "zeitbuchungen", "abwesenheiten", "mitarbeiter"],
        request: Request,
        format: Literal["json", "csv"] = Query("json"),
        days: int = Query(180, ge=1, le=732),
        limit: Optional[int] = Query(None, ge=1, le=50000),
        von_datum: Optional[date] = Query(None),
        bis_datum: Optional[date] = Query(None),
    ) -> Dict[str, Any]:
        _, sess = await _require_session(request)
        today = date.today()
        d_from = von_datum or (today - timedelta(days=days))
        d_to = bis_datum or today

        if resource == "auftraege":
            upstream_rel = "/auftraege"
            params: Dict[str, str] = {}
        elif resource == "zeitbuchungen":
            upstream_rel = "/integrations/zeitbuchungen/export"
            params = {
                "von_datum": d_from.isoformat(),
                "bis_datum": d_to.isoformat(),
                "format": format,
            }
            if limit is not None:
                params["limit"] = str(limit)
        elif resource == "abwesenheiten":
            upstream_rel = "/integrations/abwesenheiten/export"
            params = {
                "von_datum": d_from.isoformat(),
                "bis_datum": d_to.isoformat(),
            }
            if limit is not None:
                params["limit"] = str(limit)
        else:
            upstream_rel = "/integrations/mitarbeiter/export"
            params = {}

        ip_headers = _forward_ip_headers(request)
        async with _make_client() as client:
            t0 = time.perf_counter()
            res = await client.get(
                f"{base_url}{upstream_rel}",
                params=params,
                headers={
                    "X-API-Key": sess["api_key"],
                    **ip_headers,
                    **_cookie_headers(sess["sandbox_cookies"]),
                },
            )
            ms = round((time.perf_counter() - t0) * 1000, 1)

        if res.status_code >= 400:
            raise HTTPException(res.status_code, detail=res.text)

        if resource == "auftraege":
            items = res.json()
            if format == "csv":
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow(["id", "nummer", "name", "kunde", "status", "extern_quelle", "extern_id"])
                for row in items:
                    writer.writerow([
                        row.get("id", ""),
                        row.get("nummer", ""),
                        row.get("name", ""),
                        row.get("kunde", ""),
                        row.get("status", ""),
                        row.get("extern_quelle", ""),
                        row.get("extern_id", ""),
                    ])
                payload_out: Any = buf.getvalue()
            else:
                payload_out = items
        elif resource == "abwesenheiten" and format == "csv":
            data_json = res.json()
            items = data_json.get("abwesenheiten", []) if isinstance(data_json, dict) else []
            buf = io.StringIO()
            writer = csv.writer(buf, delimiter=";")
            writer.writerow([
                "id", "mitarbeiter_id", "personalnummer", "mitarbeiter_name",
                "abteilung", "typ", "status", "von_datum", "bis_datum", "dauer_stunden",
            ])
            for row in items:
                writer.writerow([
                    row.get("id", ""),
                    row.get("mitarbeiter_id", ""),
                    row.get("personalnummer", ""),
                    row.get("mitarbeiter_name", ""),
                    row.get("abteilung", ""),
                    row.get("typ", ""),
                    row.get("status", ""),
                    row.get("von_datum", ""),
                    row.get("bis_datum", ""),
                    row.get("dauer_stunden", ""),
                ])
            payload_out = buf.getvalue()
        elif resource == "mitarbeiter" and format == "csv":
            data_json = res.json()
            items = data_json.get("mitarbeiter", []) if isinstance(data_json, dict) else []
            buf = io.StringIO()
            writer = csv.writer(buf, delimiter=";")
            writer.writerow([
                "id", "personalnummer", "name", "email", "rolle",
                "abteilung", "employment_type", "is_active",
            ])
            for row in items:
                writer.writerow([
                    row.get("id", ""),
                    row.get("personalnummer", ""),
                    row.get("name", ""),
                    row.get("email", ""),
                    row.get("rolle", ""),
                    row.get("abteilung", ""),
                    row.get("employment_type", ""),
                    row.get("is_active", ""),
                ])
            payload_out = buf.getvalue()
        else:
            payload_out = res.text if format == "csv" else res.json()

        query_str = "&".join(f"{k}={v}" for k, v in params.items())
        full_rel = f"/api/v1{upstream_rel}" + (f"?{query_str}" if query_str else "")
        return {
            "resource": resource,
            "format": format,
            "data": payload_out,
            "trace": {
                "method": "GET",
                "path": full_rel,
                "status": res.status_code,
                "duration_ms": ms,
                "request_headers": {"X-API-Key": _mask_api_key(sess["api_key"])},
                "curl": _build_curl_example("GET", upstream_rel + (f"?{query_str}" if query_str else "")),
            },
        }

    @app.delete("/api/session/delete")
    async def session_delete(request: Request, response: Response) -> Dict[str, Any]:
        sid = request.cookies.get(SHOWCASE_COOKIE_NAME)
        async with lock:
            sess = sessions.pop(sid, None) if sid else None

        response.delete_cookie(key=SHOWCASE_COOKIE_NAME, path="/")
        if sess is None:
            return {
                "deleted": False,
                "message": "Keine aktive Sandbox-Sitzung vorhanden — Cookie bereinigt.",
            }

        ip_headers = _forward_ip_headers(request)
        async with _make_client() as client:
            t0 = time.perf_counter()
            res = await client.delete(
                f"{base_url}/auth/demo-sandbox",
                headers={**ip_headers, **_cookie_headers(sess["sandbox_cookies"])},
            )
            ms = round((time.perf_counter() - t0) * 1000, 1)

        try:
            upstream_body = res.json()
        except Exception:
            upstream_body = {"raw": res.text}

        if res.status_code >= 400:
            raise HTTPException(res.status_code, detail=upstream_body)

        return {
            "deleted": bool(upstream_body.get("deleted", True)),
            "sandbox_id": upstream_body.get("sandbox_id") or sess["sandbox_id"],
            "message": upstream_body.get("message")
            or "Demo-Sandbox und alle zugehoerigen Testdaten wurden sofort geloescht.",
            "trace": {
                "method": "DELETE",
                "path": "/api/v1/auth/demo-sandbox",
                "status": res.status_code,
                "duration_ms": ms,
                "response_body": upstream_body,
            },
        }

    return app


app = create_app()
