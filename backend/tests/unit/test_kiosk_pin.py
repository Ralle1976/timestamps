"""Kiosk PIN/badge logic (MS 13): pure functions, no database."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services import kiosk_pin

TENANT = uuid4()
USER = uuid4()


def test_pin_muss_vier_ziffern_sein():
    for pin in ("123", "12345", "12a4", "", " 123"):
        assert not kiosk_pin.pin_zulaessig(pin), pin


def test_pin_ohne_gleiche_und_ohne_folge():
    assert not kiosk_pin.pin_zulaessig("1111")
    assert not kiosk_pin.pin_zulaessig("1234")
    assert not kiosk_pin.pin_zulaessig("9876")
    assert kiosk_pin.pin_zulaessig("2580")
    assert kiosk_pin.pin_zulaessig("1904")


def test_hash_ist_mandanten_und_mitarbeitergebunden():
    erster = kiosk_pin.pin_hash(TENANT, USER, "2580")
    assert erster == kiosk_pin.pin_hash(TENANT, USER, "2580")
    assert erster != kiosk_pin.pin_hash(uuid4(), USER, "2580")
    assert erster != kiosk_pin.pin_hash(TENANT, uuid4(), "2580")
    assert len(erster) == 64


def test_pruefe_pin_ohne_hinterlegte_pin():
    assert not kiosk_pin.pruefe_pin(None, TENANT, USER, "2580")
    gespeichert = kiosk_pin.pin_hash(TENANT, USER, "2580")
    assert kiosk_pin.pruefe_pin(gespeichert, TENANT, USER, "2580")
    assert not kiosk_pin.pruefe_pin(gespeichert, TENANT, USER, "2581")


def test_badge_token_und_qr():
    token = kiosk_pin.neuer_badge_token()
    assert len(token) >= 32
    assert kiosk_pin.badge_hash(token) == kiosk_pin.badge_hash(token)
    assert kiosk_pin.badge_hash(token) != kiosk_pin.badge_hash(token + "x")
    assert kiosk_pin.badge_token_aus_qr(kiosk_pin.qr_inhalt(token)) == token
    assert kiosk_pin.badge_token_aus_qr(token) == token
    assert kiosk_pin.badge_token_aus_qr("") is None
    assert kiosk_pin.badge_token_aus_qr("ZR1:") is None


def test_sperre_nach_fuenf_fehlversuchen():
    jetzt = datetime(2026, 12, 8, 9, tzinfo=timezone.utc)
    zustand = kiosk_pin.werte_erfolg_aus()
    for _ in range(kiosk_pin.MAX_FEHLVERSUCHE - 1):
        zustand = kiosk_pin.werte_fehlversuch_aus(zustand, jetzt)
        assert zustand.gesperrt_bis is None
    zustand = kiosk_pin.werte_fehlversuch_aus(zustand, jetzt)
    assert zustand.gesperrt_bis == jetzt + kiosk_pin.SPERRDAUER
    assert kiosk_pin.sperre_aktiv(zustand, jetzt)
    assert not kiosk_pin.sperre_aktiv(zustand, jetzt + timedelta(seconds=61))


def test_abgelaufene_sperre_beginnt_wieder_bei_eins():
    jetzt = datetime(2026, 12, 8, 9, tzinfo=timezone.utc)
    alt = kiosk_pin.SperreZustand(5, jetzt - timedelta(seconds=1))
    assert kiosk_pin.werte_fehlversuch_aus(alt, jetzt).fehlversuche == 1
