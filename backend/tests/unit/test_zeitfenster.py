"""Datums-Filter als inklusiver Kalendertag in Ortszeit.

'2026-01-31' parst Pydantic zu datetime(2026,1,31,0,0). Ein Filter
'timestamp <= date_to' schneidet damit alles nach 00:00 des letzten Tages
ab - der komplette letzte Tag fehlte im Art.-15-Export (DSGVO).
"""
from datetime import date, datetime, timezone

from app.utils.zeitfenster import kalendertag_filter, lokale_mitternacht, tageszeitraum


def test_letzter_tag_ist_inklusive():
    """'bis=2026-01-31' muss den ganzen 31.01. einschliessen."""
    _, ende = kalendertag_filter(None, datetime(2026, 1, 31))
    assert ende is not None
    assert ende > datetime(2026, 1, 31, 0, 0, tzinfo=timezone.utc)


def test_letzter_tag_endet_nach_mitternacht_des_tages():
    """Das Fenster endet am Ende des lokalen Tages (23:59:59.999999 MEZ)."""
    from app.utils.schichtpaarung import LOKALE_ZEITZONE

    _, ende = kalendertag_filter(None, datetime(2026, 1, 31))
    lokal = ende.astimezone(LOKALE_ZEITZONE)
    assert lokal.date() == date(2026, 1, 31)
    assert (lokal.hour, lokal.minute, lokal.second) == (23, 59, 59)


def test_start_ist_lokale_mitternacht():
    start, _ = kalendertag_filter(datetime(2026, 1, 31), None)
    assert start == lokale_mitternacht(date(2026, 1, 31))


def test_zeitstempel_bleibt_unveraendert():
    """Ein Filter MIT Uhrzeit bleibt ein exakter Zeitstempel."""
    von = datetime(2026, 1, 31, 8, 30, tzinfo=timezone.utc)
    bis = datetime(2026, 1, 31, 17, 15, tzinfo=timezone.utc)
    start, ende = kalendertag_filter(von, bis)
    assert start == von
    assert ende == bis


def test_tageszeitraum_ist_inklusive():
    start, ende = tageszeitraum(date(2026, 1, 31), date(2026, 1, 31))
    assert start is not None and ende is not None
    assert start < ende
    assert ende - start < __import__("datetime").timedelta(days=1)
