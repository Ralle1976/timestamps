"""State machine of the project time sheet (MS 13): draft, submit, approve,
return, storno - with faked repositories, a real service and the real rules.
The recalc of the Ist-Abgleich is asserted, not executed (no DB)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.models.stundenzettel import Stundenzettel
from app.services.stundenzettel_regeln import StundenzettelFehler
from app.services.stundenzettel_service import StundenzettelService
from app.services.stundenzettel_workflow import StundenzettelWorkflow

TENANT = uuid4()
USER = uuid4()
ADMIN = uuid4()
AUFTRAG = uuid4()
KW = date(2026, 12, 7)
BOGEN_ID = uuid4()


def bogen(status="entwurf", *, user_id=USER):
    return Stundenzettel(
        id=BOGEN_ID, tenant_id=TENANT, user_id=user_id, kw_start=KW,
        status=status, gesamt_stunden=Decimal("0.00"),
        created_at=datetime(2026, 12, 7, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 7, tzinfo=timezone.utc),
    )


def position(wochentag=0, stunden="8.00"):
    return SimpleNamespace(
        id=uuid4(), auftrag_id=AUFTRAG, wochentag=wochentag,
        stunden=Decimal(stunden), notiz=None,
    )


def repo_fake(*, vorhandener=None, positionen=None):
    return SimpleNamespace(
        find_lebenden=AsyncMock(return_value=vorhandener),
        create=AsyncMock(return_value=bogen()),
        get=AsyncMock(return_value=vorhandener),
        list_positionen=AsyncMock(return_value=positionen or []),
        ersetze_positionen=AsyncMock(),
        auftrag_kopf=AsyncMock(return_value={AUFTRAG: SimpleNamespace(
            name="Neubau", nummer="A-1", kunde="Muster GmbH")}),
        mitarbeiter_namen=AsyncMock(return_value={USER: "Erika Muster"}),
        list_jahr=AsyncMock(return_value=[]),
        list_inbox=AsyncMock(return_value=[]),
        kundennachweis_zeilen=AsyncMock(return_value=[]),
        mandant_name=AsyncMock(return_value="Muster GmbH"),
    )


def dienste(repo, *, zeit_repo=None, settings=None):
    """(service, workflow) on the same fakes - both are stateless per call."""
    session = SimpleNamespace(flush=AsyncMock())
    service = StundenzettelService(session)
    workflow = StundenzettelWorkflow(session)
    for svc in (service, workflow):
        svc.repo = repo
        svc.zeit_repo = zeit_repo or SimpleNamespace(
            list_for_user=AsyncMock(return_value=[])
        )
        svc.settings = settings or SimpleNamespace(get=AsyncMock(return_value=None))
        svc.audit = SimpleNamespace(log=AsyncMock())
    workflow.recalc = AsyncMock()
    return service, workflow


async def test_anlegen_lehnt_nicht_montag_ab():
    service, _ = dienste(repo_fake())
    with pytest.raises(StundenzettelFehler) as fehler:
        await service.anlegen(
            tenant_id=TENANT, user_id=USER, kw_start=date(2026, 12, 8),
            heute=date(2026, 12, 8),
        )
    assert fehler.value.status_code == 422


async def test_anlegen_meldet_lebenden_bogen_409():
    service, _ = dienste(repo_fake(vorhandener=bogen()))
    with pytest.raises(StundenzettelFehler) as fehler:
        await service.anlegen(
            tenant_id=TENANT, user_id=USER, kw_start=KW, heute=date(2026, 12, 8)
        )
    assert fehler.value.status_code == 409


async def test_anlegen_legt_entwurf_an_und_auditiert():
    repo = repo_fake()
    service, _ = dienste(repo)
    await service.anlegen(
        tenant_id=TENANT, user_id=USER, kw_start=KW, heute=date(2026, 12, 8)
    )
    repo.create.assert_awaited_once()
    assert service.audit.log.await_args.kwargs["aktion"] == "stundenzettel_angelegt"


async def test_positionen_verwerfen_nullstunden_und_setzen_summe():
    b = bogen()
    repo = repo_fake(vorhandener=b)
    service, _ = dienste(repo)
    eingaben = [
        SimpleNamespace(auftrag_id=AUFTRAG, wochentag=0, stunden=Decimal("8"), notiz=None),
        SimpleNamespace(auftrag_id=AUFTRAG, wochentag=1, stunden=Decimal("0"), notiz=None),
    ]
    await service.setze_positionen(
        tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER, positionen=eingaben
    )
    gesetzt = repo.ersetze_positionen.await_args.args[1]
    assert [str(p.stunden) for p in gesetzt] == ["8"]
    assert b.gesamt_stunden == Decimal("8.00")


async def test_positionen_nur_im_entwurf():
    service, _ = dienste(repo_fake(vorhandener=bogen("abgegeben")))
    with pytest.raises(StundenzettelFehler) as fehler:
        await service.setze_positionen(
            tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER, positionen=[]
        )
    assert fehler.value.status_code == 409


async def test_abgeben_ohne_positionen_ist_409():
    _, workflow = dienste(repo_fake(vorhandener=bogen(), positionen=[]))
    with pytest.raises(StundenzettelFehler) as fehler:
        await workflow.abgeben(tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER)
    assert "keine Positionen" in fehler.value.message


async def test_abgeben_meldet_stempelkonflikt_mit_tagen():
    stempel = [SimpleNamespace(timestamp=datetime(2026, 12, 7, 8, tzinfo=timezone.utc))]
    _, workflow = dienste(
        repo_fake(vorhandener=bogen(), positionen=[position(0, "8")]),
        zeit_repo=SimpleNamespace(list_for_user=AsyncMock(return_value=stempel)),
    )
    with pytest.raises(StundenzettelFehler) as fehler:
        await workflow.abgeben(tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER)
    assert fehler.value.status_code == 409
    assert fehler.value.zusatz["stempel_tage"] == ["2026-12-07"]


async def test_abgeben_friert_summe_und_status_ein():
    b = bogen()
    _, workflow = dienste(
        repo_fake(vorhandener=b, positionen=[position(0, "8"), position(1, "4")])
    )
    detail = await workflow.abgeben(tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER)
    assert b.status == "abgegeben"
    assert b.gesamt_stunden == Decimal("12.00")
    assert b.abgegeben_von == USER
    assert detail.tages_summen[:2] == ["8.00", "4.00"]
    assert workflow.audit.log.await_args.kwargs["aktion"] == "stundenzettel_abgegeben"


async def test_freigabe_ohne_selbstfreigabe_ist_403():
    _, workflow = dienste(
        repo_fake(vorhandener=bogen("abgegeben"), positionen=[position()])
    )
    with pytest.raises(StundenzettelFehler) as fehler:
        await workflow.freigeben(tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER)
    assert fehler.value.status_code == 403
    workflow.recalc.assert_not_awaited()


async def test_freigabe_mit_selbstfreigabe_rechnet_die_woche():
    b = bogen("abgegeben")
    settings = SimpleNamespace(get=AsyncMock(return_value=SimpleNamespace(
        stundenzettel_selbstfreigabe=True)))
    _, workflow = dienste(
        repo_fake(vorhandener=b, positionen=[position()]), settings=settings
    )
    await workflow.freigeben(tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=USER)
    assert b.status == "freigegeben"
    workflow.recalc.assert_awaited_once()
    assert workflow.recalc.await_args.args[2] == "stundenzettel_freigegeben"


async def test_fremde_freigabe_ist_erlaubt():
    _, workflow = dienste(
        repo_fake(vorhandener=bogen("abgegeben"), positionen=[position()])
    )
    await workflow.freigeben(tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=ADMIN)
    workflow.recalc.assert_awaited_once()


async def test_zurueckgeben_braucht_grund():
    _, workflow = dienste(repo_fake(vorhandener=bogen("abgegeben")))
    with pytest.raises(StundenzettelFehler):
        await workflow.zurueckgeben(
            tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=ADMIN, grund="ab"
        )


async def test_zurueckgeben_setzt_entwurf():
    b = bogen("abgegeben")
    _, workflow = dienste(repo_fake(vorhandener=b))
    await workflow.zurueckgeben(
        tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=ADMIN,
        grund="Bitte Auftrag 2 ergänzen",
    )
    assert b.status == "entwurf"
    assert b.zurueckgabe_grund == "Bitte Auftrag 2 ergänzen"


async def test_storno_nur_freigegeben_und_rechnet_zurueck():
    _, workflow = dienste(repo_fake(vorhandener=bogen("abgegeben")))
    with pytest.raises(StundenzettelFehler):
        await workflow.stornieren(
            tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=ADMIN, grund="falsche Woche"
        )
    b = bogen("freigegeben")
    _, workflow = dienste(repo_fake(vorhandener=b))
    await workflow.stornieren(
        tenant_id=TENANT, bogen_id=BOGEN_ID, user_id=ADMIN, grund="falsche Woche"
    )
    assert b.status == "storniert"
    assert workflow.recalc.await_args.args[2] == "stundenzettel_storno"


async def test_kundennachweis_ohne_stunden_ist_404():
    service, _ = dienste(repo_fake())
    with pytest.raises(StundenzettelFehler) as fehler:
        await service.kundennachweis(
            tenant_id=TENANT, auftrag_id=AUFTRAG, von=KW, bis=KW + timedelta(days=6)
        )
    assert fehler.value.status_code == 404
