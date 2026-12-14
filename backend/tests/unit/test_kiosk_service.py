"""Kiosk terminal (MS 13): PIN/badge session, login lock, state and stamping.
Repositories, ArbZG check and pause automation are faked; the service logic is
real."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.services import kiosk_pin
from app.services import kiosk_terminal_service as terminal_module
from app.services.kiosk_service import KioskFehler, KioskService
from app.services.kiosk_terminal_service import KioskTerminalService, schritte
from app.utils.rundung import RundungsTyp

TENANT = uuid4()
USER = uuid4()
AUFTRAG = uuid4()
JETZT = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)
PIN = "2580"


def mitarbeiter(**abweichungen):
    basis = dict(
        id=USER, tenant_id=TENANT, is_active=True, erfasst_eigene_zeit=True,
        vorname="Erika", nachname="Muster", name="Erika Muster",
    )
    basis.update(abweichungen)
    return SimpleNamespace(**basis)


def zugang(**abweichungen):
    basis = dict(
        id=uuid4(), mitarbeiter_id=USER, tenant_id=TENANT,
        pin_hash=kiosk_pin.pin_hash(TENANT, USER, PIN),
        badge_hash=None, is_gesperrt=False, letzte_anmeldung=None,
    )
    basis.update(abweichungen)
    return SimpleNamespace(**basis)


def repo_fake(*, sperre=None, zugaenge=None, fehlversuch=(1, None), auftrag="Neubau"):
    return SimpleNamespace(
        login_sperre=AsyncMock(return_value=sperre),
        zaehle_fehlversuch=AsyncMock(return_value=fehlversuch),
        setze_erfolg=AsyncMock(),
        zugaenge_mit_pin=AsyncMock(return_value=zugaenge or []),
        finde_badge=AsyncMock(return_value=None),
        auftrag_name=AsyncMock(return_value=auftrag),
        aktive_auftraege=AsyncMock(return_value=[]),
    )


def kiosk_service(*, repo=None, jetzt=JETZT):
    service = KioskService(SimpleNamespace(commit=AsyncMock()))
    service.repo = repo or repo_fake()
    service.audit = SimpleNamespace(log=AsyncMock())
    return service


class FakeArbZG:
    def __init__(self, *args, **kwargs):
        pass

    async def validate_clock_in(self, **kwargs):
        return []


class FakePausen:
    def __init__(self, *args, **kwargs):
        pass

    async def ergaenze_fuer_zeitraum(self, **kwargs):
        return SimpleNamespace(ergaenzt=[])


def terminal_service(*, repo=None, eintraege=None, monkeypatch=None):
    service = KioskTerminalService(SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock()))
    service.repo = repo or repo_fake()
    service.zeit_repo = SimpleNamespace(
        list_for_user=AsyncMock(return_value=eintraege or []),
        create=AsyncMock(return_value=SimpleNamespace(id=uuid4())),
    )
    service.audit = SimpleNamespace(log=AsyncMock())
    if monkeypatch is not None:
        monkeypatch.setattr(terminal_module, "ArbZGService", FakeArbZG)
        monkeypatch.setattr(terminal_module, "PausenAutomatikService", FakePausen)
        monkeypatch.setattr(
            terminal_module, "lade_mandanten_rundung",
            AsyncMock(return_value=RundungsTyp.KEINE),
        )
        monkeypatch.setattr(terminal_module, "lade_arbzg_zeitzone", AsyncMock(return_value="Europe/Berlin"))
    return service


def stempel(typ, stunde, minute=0, **abweichungen):
    basis = dict(
        id=uuid4(), typ=typ, user_id=USER, auftrag_id=None,
        timestamp=datetime(2026, 12, 8, stunde, minute, tzinfo=timezone.utc),
    )
    basis.update(abweichungen)
    return SimpleNamespace(**basis)


# --- session ---------------------------------------------------------------

async def test_pin_und_badge_zusammen_ist_422():
    with pytest.raises(KioskFehler) as fehler:
        await kiosk_service().oeffne_session(TENANT, pin=PIN, badge="ZR1:abc")
    assert fehler.value.status_code == 422


async def test_aktive_sperre_antwortet_429_ohne_zu_pruefen():
    repo = repo_fake(sperre=SimpleNamespace(fehlversuche=5, gesperrt_bis=JETZT + timedelta(seconds=30)))
    with pytest.raises(KioskFehler) as fehler:
        await kiosk_service(repo=repo).oeffne_session(TENANT, pin=PIN, jetzt=JETZT)
    assert fehler.value.status_code == 429
    repo.zaehle_fehlversuch.assert_not_awaited()


async def test_falscher_pin_zaehlt_und_antwortet_gleichlautend():
    repo = repo_fake(zugaenge=[(zugang(), mitarbeiter())], fehlversuch=(1, None))
    with pytest.raises(KioskFehler) as fehler:
        await kiosk_service(repo=repo).oeffne_session(TENANT, pin="1904", jetzt=JETZT)
    assert fehler.value.status_code == 401
    assert fehler.value.message == "PIN oder Badge nicht erkannt."
    repo.zaehle_fehlversuch.assert_awaited_once()
    repo.setze_erfolg.assert_not_awaited()


async def test_richtiger_pin_liefert_token_und_loescht_zaehler():
    repo = repo_fake(zugaenge=[(zugang(), mitarbeiter())])
    person, token = await kiosk_service(repo=repo).oeffne_session(
        TENANT, pin=PIN, jetzt=JETZT
    )
    assert person.id == USER
    assert isinstance(token, str) and token.count(".") == 2
    repo.setze_erfolg.assert_awaited_once()


async def test_gesperrter_zugang_ist_403():
    repo = repo_fake(zugaenge=[(zugang(is_gesperrt=True), mitarbeiter())])
    with pytest.raises(KioskFehler) as fehler:
        await kiosk_service(repo=repo).oeffne_session(TENANT, pin=PIN, jetzt=JETZT)
    assert fehler.value.status_code == 403


async def test_mitarbeiter_ohne_stempelrecht_ist_403():
    repo = repo_fake(zugaenge=[(zugang(), mitarbeiter(erfasst_eigene_zeit=False))])
    with pytest.raises(KioskFehler) as fehler:
        await kiosk_service(repo=repo).oeffne_session(TENANT, pin=PIN, jetzt=JETZT)
    assert fehler.value.status_code == 403


# --- state -----------------------------------------------------------------

def test_erlaubte_schritte():
    offen = [(JETZT, None)]
    assert schritte([], []) == ["kommen"]
    assert schritte(offen, []) == ["pause_start", "gehen"]
    assert schritte(offen, [(JETZT, None)]) == ["pause_ende"]
    assert schritte([(JETZT, JETZT)], []) == ["kommen"]


async def test_status_ohne_stempel_erwartet_kommen():
    status = await terminal_service().status(mitarbeiter(), jetzt=JETZT)
    assert status["naechster_schritt"] == "kommen"
    assert status["erlaubte_schritte"] == ["kommen"]
    assert status["offene_schicht"] is None
    assert status["letzter_stempel"] is None


async def test_status_offene_schicht_und_letzter_stempel():
    eintraege = [stempel("kommen", 7), stempel("pause_start", 10), stempel("pause_ende", 10, 30)]
    service = terminal_service(eintraege=eintraege)
    status = await service.status(mitarbeiter(), jetzt=JETZT)
    assert status["offene_schicht"]["kommen_am"] == eintraege[0].timestamp
    assert status["naechster_schritt"] == "pause_start"
    assert status["letzter_stempel"]["typ"] == "pause_ende"


# --- stamping --------------------------------------------------------------

async def test_falscher_schritt_ist_409_mit_naechstem_schritt(monkeypatch):
    service = terminal_service(monkeypatch=monkeypatch)
    with pytest.raises(KioskFehler) as fehler:
        await service.stempeln(mitarbeiter(), typ="gehen", jetzt=JETZT)
    assert fehler.value.status_code == 409
    assert fehler.value.details["naechster_schritt"] == "kommen"


async def test_unbekannter_typ_ist_422(monkeypatch):
    service = terminal_service(monkeypatch=monkeypatch)
    with pytest.raises(KioskFehler) as fehler:
        await service.stempeln(mitarbeiter(), typ="quatsch", jetzt=JETZT)
    assert fehler.value.status_code == 422


async def test_fremder_auftrag_ist_422(monkeypatch):
    repo = repo_fake(auftrag=None)
    service = terminal_service(repo=repo, monkeypatch=monkeypatch)
    with pytest.raises(KioskFehler) as fehler:
        await service.stempeln(mitarbeiter(), typ="kommen", auftrag_id=AUFTRAG, jetzt=JETZT)
    assert fehler.value.status_code == 422


async def test_kommen_schreibt_stempel_mit_serverzeit(monkeypatch):
    service = terminal_service(monkeypatch=monkeypatch)
    ergebnis = await service.stempeln(mitarbeiter(), typ="kommen", jetzt=JETZT)
    assert ergebnis["typ"] == "kommen"
    assert ergebnis["timestamp"] == JETZT
    kwargs = service.zeit_repo.create.await_args.kwargs
    assert kwargs["device_info"] == "kiosk"
    assert kwargs["timestamp"] == JETZT
    assert service.audit.log.await_args.kwargs["aktion"] == "kiosk_clockin"
    service.session.commit.assert_awaited()


async def test_gehen_laesst_die_pause_automatik_laufen(monkeypatch):
    service = terminal_service(eintraege=[stempel("kommen", 7)], monkeypatch=monkeypatch)
    ergebnis = await service.stempeln(mitarbeiter(), typ="gehen", jetzt=JETZT)
    assert ergebnis["typ"] == "gehen"
    assert ergebnis["pausen_ergaenzt"] == []
    assert ergebnis["warnungen"] == []
