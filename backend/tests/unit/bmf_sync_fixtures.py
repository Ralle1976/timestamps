"""Session-Stub und Beispieldaten der BMF-Sync-Tests.

Die Session ist nachgestellt: Sie reiht Lesefolgen und merkt sich Schreibvorgaenge.
"""
from datetime import date, datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.services.bmf_registry import pruefsumme_berechnen, standard_version

TENANT, USER = uuid4(), uuid4()
QUELLE = "https://quelle.example.com/bmf-pauschalen.json"


class Savepoint:
    fehler = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, typ, wert, traceback):
        self.fehler = wert
        return False


def leseergebnis(scalar=None, zeilen=()):
    # `zeilen` wird erst beim Lesen kopiert: ein waehrend des Aufrufs hinzugefuegter
    # Eintrag muss in der Abfrage danach sichtbar sein
    return SimpleNamespace(
        scalar_one_or_none=lambda: scalar,
        scalars=lambda: SimpleNamespace(all=lambda: list(zeilen)),
    )


class Db:
    """Reiht Lesefolgen; `fehler` trifft jedes Lesen (Registry nicht lesbar)."""

    def __init__(self, folgen=(), fehler=None):
        self.folgen = list(folgen)
        self.fehler = fehler
        self.added = []
        self.savepoints = []

    def begin_nested(self):
        self.savepoints.append(Savepoint())
        return self.savepoints[-1]

    async def execute(self, stmt, params=None):
        if self.fehler is not None:
            raise self.fehler
        return self.folgen.pop(0) if self.folgen else leseergebnis()

    def add(self, zeile):
        self.added.append(zeile)

    async def flush(self):
        pass


def registry_zeile(**werte):
    """Eine Zeile der Registry: ein importierter Stand, gueltig ab 2027."""
    standard = standard_version()
    felder = {
        "id": uuid4(),
        "tenant_id": TENANT,
        "kennung": "bmf-ausland-2027",
        "gueltig_ab": date(2027, 1, 1),
        "stand_datum": date(2026, 12, 4),
        "quelle_typ": "upload",
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "quelle_url": None,
        "pauschalen": [dict(satz) for satz in standard.pauschalen[:3]],
        "pruefsumme": pruefsumme_berechnen(standard.pauschalen[:3]),
        "importiert_am": datetime(2026, 12, 10, 9, 30, tzinfo=timezone.utc),
        "importiert_von": USER,
    }
    felder.update(werte)
    return SimpleNamespace(**felder)


def bestaetigungs_zeile(**werte):
    """Eine Zeile der Jahres-Bestaetigung fuer den Stand aus `registry_zeile`."""
    felder = {
        "jahr": 2027,
        "kennung": "bmf-ausland-2027",
        "pruefsumme": registry_zeile().pruefsumme,
        "bestaetigt_am": datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc),
        "bestaetigt_von": USER,
    }
    felder.update(werte)
    return SimpleNamespace(**felder)


def dokument(**aenderungen):
    """Ein gueltiges Import-Dokument mit einer Auslandszeile."""
    import_dokument = {
        "kennung": "bmf-ausland-2027",
        "gueltig_ab": "2027-01-01",
        "stand_datum": "2026-12-04",
        "quelle_hinweis": "BMF-Schreiben vom 04.12.2026",
        "pauschalen": [
            {
                "code": "AT",
                "land": "Österreich",
                "vma_24h_eur": "52.00",
                "vma_8h_eur": "34.00",
                "uebernachtung_eur": "120.00",
            },
        ],
    }
    import_dokument.update(aenderungen)
    return import_dokument
