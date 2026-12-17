"""Wave 3B Unit-Tests: Per-Session Demo-Sandbox, D4 R4/Ruhezeit/Abwesenheit, Offline Drift & Self-Hosting Zero-Leak."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

import app.services.planungstafel_service as ps_mod
from app.core.config import settings
from app.models.planungstafel_schemas import EinsatzRequest
from app.models.schemas import ClockInRequest, ZeitTyp
from app.services.demo_sandbox_service import (
    clone_sandbox_from_template,
    delete_sandbox_tenant,
    sign_sandbox_cookie,
    verify_sandbox_cookie,
)
from app.services.planungstafel_service import (
    BoardFilter,
    PlanungstafelFehler,
    PlanungstafelService,
)


def test_sandbox_cookie_sign_verify_and_tamper_protection():
    tid = uuid4()
    exp = datetime.now(timezone.utc) + timedelta(minutes=30)
    signed = sign_sandbox_cookie(tid, exp)
    verified = verify_sandbox_cookie(signed)
    assert verified is not None
    assert verified[0] == tid

    # Tampered tenant UUID -> rejected
    parts = signed.split(".")
    tampered = f"{uuid4()}.{parts[1]}.{parts[2]}"
    assert verify_sandbox_cookie(tampered) is None

    # Expired cookie -> rejected
    expired = sign_sandbox_cookie(tid, datetime.now(timezone.utc) - timedelta(seconds=5))
    assert verify_sandbox_cookie(expired) is None


@pytest.mark.asyncio
async def test_demo_sandbox_blocked_in_production(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with pytest.raises(RuntimeError):
        await clone_sandbox_from_template(AsyncMock())
    with pytest.raises(RuntimeError):
        await delete_sandbox_tenant(AsyncMock(), uuid4())


def test_clock_in_request_accepts_offline_occurred_at_and_timezone():
    occ = datetime(2026, 12, 12, 6, 30, tzinfo=timezone.utc)
    sent = datetime(2026, 12, 12, 8, 45, tzinfo=timezone.utc)
    req = ClockInRequest(
        typ=ZeitTyp.KOMMEN,
        occurred_at_utc=occ,
        client_sent_at_utc=sent,
        event_timezone="Europe/Berlin",
    )
    assert req.occurred_at_utc == occ
    assert req.client_sent_at_utc == sent
    assert req.event_timezone == "Europe/Berlin"


@pytest.mark.asyncio
async def test_planungstafel_d4_ruhezeit_and_r4_soll_stunden(monkeypatch):
    tid = uuid4()
    emp_id = uuid4()
    ma = SimpleNamespace(
        id=emp_id,
        name="Max Bau",
        abteilung="Rohbau",
        kolonne_id=None,
        qualifikation_id=None,
        is_active=True,
    )
    e_night = SimpleNamespace(
        id=uuid4(),
        mitarbeiter_id=emp_id,
        datum=date(2026, 12, 7),
        slot="nacht",
        start_zeit=None,
        end_zeit=None,
        status="geplant",
        notiz=None,
        auftrag_id=None,
        kolonne_id=None,
        maschine_id=None,
        is_storniert=False,
    )
    e_early = SimpleNamespace(
        id=uuid4(),
        mitarbeiter_id=emp_id,
        datum=date(2026, 12, 8),
        slot="frueh",
        start_zeit=None,
        end_zeit=None,
        status="geplant",
        notiz=None,
        auftrag_id=None,
        kolonne_id=None,
        maschine_id=None,
        is_storniert=False,
    )

    repo = SimpleNamespace(
        list_mitarbeiter=AsyncMock(return_value=[ma]),
        list_einsaetze=AsyncMock(return_value=[e_night, e_early]),
        list_abwesenheiten=AsyncMock(return_value=[]),
        list_auftraege=AsyncMock(return_value=[]),
        list_maschinen=AsyncMock(return_value=[]),
        list_kolonnen=AsyncMock(return_value=[]),
        list_qualifikationen=AsyncMock(return_value=[]),
        list_planbare_ressourcen=AsyncMock(return_value=[]),
        soll_stunden_und_feiertage=AsyncMock(
            return_value=({emp_id: 40.0}, {"2026-12-08": "Regionaler Testtag"}, {emp_id: {}})
        ),
        get_mitarbeiter=AsyncMock(return_value=ma),
        has_approved_absence=AsyncMock(
            return_value=SimpleNamespace(typ="urlaub", id=uuid4(), status="genehmigt")
        ),
        list_primare_standorte=AsyncMock(return_value={}),
    )
    monkeypatch.setattr(ps_mod, "PlanungstafelRepo", lambda session: repo)

    svc = PlanungstafelService(AsyncMock())
    board = await svc.board(
        tenant_id=tid,
        von=date(2026, 12, 7),
        bis=date(2026, 12, 11),
        filter=BoardFilter(),
    )
    assert board.feiertage == {"2026-12-08": "Regionaler Testtag"}
    assert board.zeilen[0].soll_stunden == 40.0
    assert board.zeilen[0].plan_stunden == 16.0
    assert any(k.typ == "ruhezeit" for k in board.zeilen[0].konflikte)

    # Hard block when assigning onto an approved absence
    with pytest.raises(PlanungstafelFehler) as exc:
        await svc.create_einsatz(
            tenant_id=tid,
            user_id=uuid4(),
            data=EinsatzRequest(
                mitarbeiter_id=emp_id,
                datum=date(2026, 12, 9),
                slot="tag",
                status="geplant",
            ),
        )
    assert exc.value.status_code == 422
    assert "genehmigte Abwesenheit" in exc.value.text


def test_self_hosting_kit_files_are_present_and_zero_leak():
    timestamps_dir = Path(__file__).resolve().parents[3]
    expected_files = [
        timestamps_dir / "SELF_HOSTING.md",
        timestamps_dir / "docker-compose.selfhost.yml",
        timestamps_dir / "Caddyfile.selfhost",
        timestamps_dir / "scripts" / "init-env.sh",
        timestamps_dir / "scripts" / "test-backup-restore.sh",
    ]
    forbidden_substrings = [
        "ralle" + "1976",
        "ionos-" + "srv",
        "C:" + "\\",
        "G:" + "\\",
        "/opt/zeiterfassung",
        "/" + "home" + "/tango",
    ]
    for path in expected_files:
        assert path.is_file(), f"Self-hosting file missing: {path}"
        content = path.read_text(encoding="utf-8")
        assert len(content) > 80
        for bad in forbidden_substrings:
            assert bad not in content, f"Zero-leak violation '{bad}' in {path.name}"


@pytest.mark.asyncio
async def test_wave3b_rbac_planer_and_pruefer_read_guards():
    from app.core.auth import (
        ADMIN_ROLES,
        PRUEFER_WRITE_ALLOWLIST,
        require_admin_oder_pruefer,
        require_planer,
        require_planer_oder_backoffice,
    )
    from app.routers.arbeitsunfaelle import ist_backoffice

    assert ADMIN_ROLES == ("admin",)
    assert f"{settings.API_V1_PREFIX}/regeln/simulate" in PRUEFER_WRITE_ALLOWLIST

    def _u(rolle: str):
        return SimpleNamespace(
            user_id=uuid4(),
            tenant_id=uuid4(),
            mitarbeiter=SimpleNamespace(id=uuid4(), rolle=rolle, is_active=True),
        )

    for allowed_planer in ("admin", "disponent", "projektleiter", "kolonnenführer"):
        assert (await require_planer(_u(allowed_planer))).mitarbeiter.rolle == allowed_planer
        assert (
            await require_planer_oder_backoffice(_u(allowed_planer))
        ).mitarbeiter.rolle == allowed_planer
        assert ist_backoffice(_u(allowed_planer)) is True

    for blocked_planer in ("mitarbeiter", "pruefer_readonly", "sachbearbeiter_lohn"):
        with pytest.raises(HTTPException) as exc:
            await require_planer(_u(blocked_planer))
        assert exc.value.status_code == 403

    assert (await require_admin_oder_pruefer(_u("admin"))).mitarbeiter.rolle == "admin"
    assert (
        await require_admin_oder_pruefer(_u("pruefer_readonly"))
    ).mitarbeiter.rolle == "pruefer_readonly"
    for blocked_aud in ("disponent", "kolonnenführer", "mitarbeiter", "sachbearbeiter_lohn"):
        with pytest.raises(HTTPException) as exc:
            await require_admin_oder_pruefer(_u(blocked_aud))
        assert exc.value.status_code == 403

    with pytest.raises(HTTPException) as exc:
        await require_planer_oder_backoffice(_u("mitarbeiter"))
    assert exc.value.status_code == 403
    assert ist_backoffice(_u("mitarbeiter")) is False
    assert ist_backoffice(_u("pruefer_readonly")) is True


def test_zeiteintrag_detail_response_includes_offline_drift_fields():
    from app.schemas.zeiterfassung_ms3 import ZeitEintragDetailResponse

    now = datetime.now(timezone.utc)
    occ = now - timedelta(seconds=12)
    resp = ZeitEintragDetailResponse(
        id=uuid4(),
        user_id=uuid4(),
        typ=ZeitTyp.KOMMEN,
        timestamp=now,
        timestamp_gerundet=now,
        notiz=None,
        auftrag_id=None,
        kolonne_id=None,
        is_manual=False,
        created_at=now,
        occurred_at_utc=occ,
        server_received_at_utc=now,
        event_timezone="Europe/Berlin",
        client_clock_drift_sec=12,
    )
    assert resp.occurred_at_utc == occ
    assert resp.server_received_at_utc == now
    assert resp.event_timezone == "Europe/Berlin"
    assert resp.client_clock_drift_sec == 12
