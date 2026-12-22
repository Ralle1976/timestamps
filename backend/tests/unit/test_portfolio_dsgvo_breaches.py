"""_eval_breaches zaehlt nur zugestellte Betroffenen-Infos als erledigt.

Seit notify-users wirklich versendet, steht eine gescheiterte E-Mail als
FAILED im Register. Das Portfolio durfte sie nicht als Information der
Betroffenen werten - sonst meldete es einen Vorfall als versorgt, von dem
niemand bescheid wusste.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.services.portfolio_dsgvo import _eval_breaches

JETZT = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def _panne(risiko="HIGH", *, notifications=(), behoerde=False):
    """Eine vor 80 Stunden gemeldete, eingestufte Panne - die Frist ist um."""
    return SimpleNamespace(
        id=uuid4(),
        status="NOTIFICATION_PENDING" if not behoerde else "NOTIFICATION_DONE",
        risk_level=risiko,
        reported_at=JETZT - timedelta(hours=80),
        notification_deadline=JETZT - timedelta(hours=8),
        authority_notified_at=JETZT if behoerde else None,
        notifications=list(notifications),
    )


def _info(status):
    return {"notified_entity": "user", "recipient_id": str(uuid4()), "status": status}


def test_gescheiterte_info_zaehlt_nicht():
    ergebnis = _eval_breaches([_panne(behoerde=True, notifications=[_info("FAILED")])], JETZT)

    assert ergebnis["data"]["hohes_risiko_ohne_betroffenen_info"] == 1
    assert ergebnis["kat"]["status"] == "rot"


def test_zugestellte_info_zaehlt_als_erledigt():
    ergebnis = _eval_breaches([_panne(behoerde=True, notifications=[_info("SUCCESS")])], JETZT)

    assert ergebnis["data"]["hohes_risiko_ohne_betroffenen_info"] == 0
    assert ergebnis["kat"]["status"] == "gelb"


def test_eine_zugestellte_info_genuegt():
    panne = _panne(behoerde=True, notifications=[_info("FAILED"), _info("SUCCESS")])

    ergebnis = _eval_breaches([panne], JETZT)

    assert ergebnis["data"]["hohes_risiko_ohne_betroffenen_info"] == 0


def test_behoerdenmeldung_bleibt_eigene_frist():
    """Die Betroffenen sind informiert, die Behoerde noch nicht: Frist ueberschritten."""
    ergebnis = _eval_breaches([_panne(notifications=[_info("SUCCESS")])], JETZT)

    assert ergebnis["data"]["frist_72h_ueberschritten"] == 1
    assert ergebnis["kat"]["status"] == "rot"
