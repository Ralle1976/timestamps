"""Certificate service (MS 13): status, validation and deactivation instead of
deletion - with faked repositories."""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.schemas.hinweise import ZertifikatCreateRequest, ZertifikatPatchRequest
from app.services.zertifikat_service import ZertifikatFehler, ZertifikatService

TENANT = uuid4()
USER = uuid4()
ADMIN = uuid4()
HEUTE = date(2026, 12, 8)


def mitarbeiter():
    return SimpleNamespace(id=USER, vorname="Erika", nachname="Muster", name="Erika Muster")


def zertifikat(**abweichungen):
    basis = dict(
        id=uuid4(), tenant_id=TENANT, mitarbeiter_id=USER, typ="tuev",
        bezeichnung="Kran TÜV", ausgestellt_am=date(2025, 12, 1),
        gueltig_bis=date(2027, 1, 7), notiz=None, is_active=True,
    )
    basis.update(abweichungen)
    return SimpleNamespace(**basis)


_NICHT_GESETZT = object()


def service_mit(*, person=_NICHT_GESETZT, eintrag=None, zeilen=None):
    service = ZertifikatService(SimpleNamespace(flush=AsyncMock()))
    service.repo = SimpleNamespace(
        mitarbeiter=AsyncMock(
            return_value=mitarbeiter() if person is _NICHT_GESETZT else person
        ),
        get=AsyncMock(return_value=eintrag),
        neu=lambda **kwargs: zertifikat(**kwargs),
        liste=AsyncMock(return_value=zeilen or []),
    )
    service.audit = SimpleNamespace(log=AsyncMock())
    return service


async def test_liste_setzt_status_und_tage():
    zeilen = [
        (zertifikat(gueltig_bis=date(2027, 1, 7)), mitarbeiter()),
        (zertifikat(gueltig_bis=date(2026, 12, 1)), mitarbeiter()),
        (zertifikat(gueltig_bis=None), mitarbeiter()),
    ]
    service = service_mit(zeilen=zeilen)
    ergebnis = await service.liste(tenant_id=TENANT, heute=HEUTE)
    assert [z.status for z in ergebnis] == ["laeuft_ab", "abgelaufen", "gueltig"]
    assert ergebnis[0].tage_bis_ablauf == 30
    assert ergebnis[2].tage_bis_ablauf is None


async def test_anlegen_lehnt_unbekannten_typ_ab():
    service = service_mit()
    with pytest.raises(ZertifikatFehler) as fehler:
        await service.anlegen(
            tenant_id=TENANT, user_id=ADMIN, heute=HEUTE,
            data=ZertifikatCreateRequest(
                mitarbeiter_id=USER, typ="hubbel", bezeichnung="X"
            ),
        )
    assert fehler.value.status_code == 422


async def test_anlegen_lehnt_fremden_mitarbeiter_ab():
    service = service_mit(person=None)
    with pytest.raises(ZertifikatFehler) as fehler:
        await service.anlegen(
            tenant_id=TENANT, user_id=ADMIN, heute=HEUTE,
            data=ZertifikatCreateRequest(
                mitarbeiter_id=uuid4(), typ="uvv", bezeichnung="Leiter"
            ),
        )
    assert fehler.value.status_code == 404


async def test_anlegen_lehnt_datum_vor_ausstellung_ab():
    service = service_mit()
    with pytest.raises(ZertifikatFehler):
        await service.anlegen(
            tenant_id=TENANT, user_id=ADMIN, heute=HEUTE,
            data=ZertifikatCreateRequest(
                mitarbeiter_id=USER, typ="uvv", bezeichnung="Leiter",
                ausgestellt_am=date(2026, 5, 1), gueltig_bis=date(2026, 4, 1),
            ),
        )


async def test_anlegen_auditiert_ohne_loeschen():
    service = service_mit()
    ergebnis = await service.anlegen(
        tenant_id=TENANT, user_id=ADMIN, heute=HEUTE,
        data=ZertifikatCreateRequest(
            mitarbeiter_id=USER, typ="uvv", bezeichnung="Leiterprüfung"
        ),
    )
    assert ergebnis.bezeichnung == "Leiterprüfung"
    assert service.audit.log.await_args.kwargs["aktion"] == "zertifikat_anlegen"


async def test_patch_aendert_nur_gesendete_felder():
    eintrag = zertifikat()
    service = service_mit(eintrag=eintrag)
    ergebnis = await service.aendern(
        tenant_id=TENANT, user_id=ADMIN, zertifikat_id=eintrag.id, heute=HEUTE,
        data=ZertifikatPatchRequest(gueltig_bis=date(2028, 1, 1)),
    )
    assert ergebnis.gueltig_bis == date(2028, 1, 1)
    assert ergebnis.bezeichnung == "Kran TÜV"
    assert service.audit.log.await_args.kwargs["aktion"] == "zertifikat_aendern"


async def test_deaktivieren_setzt_is_active_false():
    eintrag = zertifikat()
    service = service_mit(eintrag=eintrag)
    await service.deaktivieren(
        tenant_id=TENANT, user_id=ADMIN, zertifikat_id=eintrag.id
    )
    assert eintrag.is_active is False
    assert service.audit.log.await_args.kwargs["aktion"] == "zertifikat_deaktivieren"


async def test_unbekanntes_zertifikat_ist_404():
    service = service_mit(eintrag=None)
    with pytest.raises(ZertifikatFehler) as fehler:
        await service.deaktivieren(
            tenant_id=TENANT, user_id=ADMIN, zertifikat_id=uuid4()
        )
    assert fehler.value.status_code == 404
