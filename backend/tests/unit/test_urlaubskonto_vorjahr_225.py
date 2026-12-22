"""
Regression für GitHub #225: Urlaubskonten vergangener Jahre wurden mit dem
heutigen Datum gerechnet. Der Übertrag gilt erst nach seinem Verfallsdatum
als verfallen - das Bezugsdatum eines abgeschlossenen Jahres ist aber sein
Jahresende. Vorher fiel der Übertrag weg, obwohl er in dem Jahr noch galt,
und die Zeile ging nicht auf: Anspruch 20 + Übertrag 5 - Verbrauch 5 = 20,
angezeigt wurden 15.

Das Laufdatum ist eingefroren, sonst hängt der Ausgang davon ab, wann die
Suite einmal läuft.
"""
import uuid
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from starlette.requests import Request
from starlette.responses import Response

from app.models.antrag import Antrag
from app.models.urlaubskonto import Urlaubskonto
from app.routers import urlaubskonten as urlaubskonten_router
from app.routers import urlaubskonten_abfragen as abfragen_router
from app.services import urlaubskonto_batch_service as batch_svc
from app.services import urlaubskonto_service as uks

HEUTE = date(2026, 12, 18)
TENANT = uuid.uuid4()
NAME = "Anna Aktiv"
URLAUB = Decimal("5.0")


class _Kalender(date):
    """date mit festem today()."""

    @classmethod
    def today(cls):
        return HEUTE


@pytest.fixture(autouse=True)
def laufdatum_einfrieren(monkeypatch):
    monkeypatch.setattr(uks, "date", _Kalender)


def _konto(jahr, *, verfallen_am=None) -> Urlaubskonto:
    """Das Konto aus dem Issue: 20 Tage Anspruch, 5 Tage Übertrag."""
    return Urlaubskonto(
        id=uuid.uuid4(),
        tenant_id=TENANT,
        user_id=uuid.uuid4(),
        jahr=jahr,
        jahresanspruch_tage=Decimal("20.0"),
        uebertrag_tage=Decimal("5.0"),
        verfallen_am=verfallen_am or date(jahr + 1, 3, 31),
    )


def _urlaub(konto) -> Antrag:
    """Fünf Arbeitstage im Kontojahr, Mo-Fr."""
    return Antrag(
        tenant_id=TENANT,
        user_id=konto.user_id,
        typ="urlaub",
        von_datum=date(konto.jahr, 2, 3),
        bis_datum=date(konto.jahr, 2, 7),
        status="genehmigt",
    )


@pytest.mark.parametrize("verfallen_am", [date(2026, 3, 31), date(2025, 12, 31)])
def test_vorjahreskonto_zaehlt_den_uebertrag(verfallen_am):
    """Auch ein Übertrag, der genau am Jahresende verfällt, zählt an diesem Tag."""
    stand = uks.stand_berechnen(
        _konto(2025, verfallen_am=verfallen_am), verbraucht=URLAUB, bewegungen=Decimal("0")
    )

    assert stand["uebertrag_verfallen"] is False
    assert stand["gesamtkontingent_tage"] == 25.0
    assert stand["verbleibend_tage"] == 20.0


@pytest.mark.parametrize(
    ("jahr", "verfallen_am", "verfallen"),
    [
        # Im laufenden Jahr entscheidet weiter das heutige Datum - auch für einen
        # Übertrag, der erst später in diesem Jahr verfällt.
        (2026, date(2026, 3, 31), True),
        (2026, date(2026, 12, 25), False),
        (2026, date(2027, 3, 31), False),
        (2027, date(2028, 3, 31), False),
    ],
)
def test_heutiges_jahr_und_zukunft_unveraendert(
    jahr, verfallen_am, verfallen
):
    stand = uks.stand_berechnen(
        _konto(jahr, verfallen_am=verfallen_am), verbraucht=URLAUB, bewegungen=Decimal("0")
    )

    assert stand["uebertrag_verfallen"] is verfallen
    assert stand["verbleibend_tage"] == (15.0 if verfallen else 20.0)


@pytest.mark.parametrize("stichtag", [date(2026, 12, 18), date(2027, 1, 5)])
def test_stichtag_hinter_jahresende_wird_begrenzt(stichtag):
    """Der Prüfkontext eines Antrags reicht heute als Stichtag - auch er
    muss ein abgeschlossenes Jahr zu dessen Jahresende rechnen."""
    stand = uks.stand_berechnen(
        _konto(2025), verbraucht=URLAUB, bewegungen=Decimal("0"), stichtag=stichtag
    )

    assert stand["uebertrag_verfallen"] is False
    assert stand["verbleibend_tage"] == 20.0


def test_stichtag_im_jahr_entscheidet_nach_wie_vor():
    konto = _konto(2025, verfallen_am=date(2025, 6, 30))

    vor_verfall = uks.stand_berechnen(
        konto, verbraucht=URLAUB, bewegungen=Decimal("0"), stichtag=date(2025, 6, 29)
    )
    nach_verfall = uks.stand_berechnen(
        konto, verbraucht=URLAUB, bewegungen=Decimal("0"), stichtag=date(2025, 7, 1)
    )

    assert vor_verfall["uebertrag_verfallen"] is False
    assert nach_verfall["uebertrag_verfallen"] is True


def test_im_kontojahr_verfallen_bleibt_verfallen():
    """Ein Übertrag, der schon im Kontojahr selbst verfiel, wird zum
    Jahresende nicht wieder gültig."""
    stand = uks.stand_berechnen(
        _konto(2025, verfallen_am=date(2025, 6, 30)), verbraucht=URLAUB, bewegungen=Decimal("0")
    )

    assert stand["uebertrag_verfallen"] is True
    assert stand["verbleibend_tage"] == 15.0


# =============================================================================
# Beide Lesepfade (Einzelkonto, Batch) und die Router /me und Liste
# =============================================================================


class _FakeResult:
    def __init__(self, *, scalar=None, scalars_list=None, all_list=None):
        self._scalar = scalar
        self._scalars = scalars_list if scalars_list is not None else []
        self._all = all_list if all_list is not None else []

    def scalar_one(self):
        return self._scalar

    def scalar_one_or_none(self):
        return self._scalar

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._scalars))

    def all(self):
        return list(self._all)


def _execute_fuer(konto, urlaub):
    """Eine Ersatz-Session: das Konto, ein genehmigter Urlaub, sonst nichts.
    Zeitmodelle und Bewegungen bleiben leer - sie lesen nur vom leeren Ergebnis."""

    async def _execute(stmt, *args, **kwargs):
        sql = str(stmt)
        if "count(" in sql.lower():
            return _FakeResult(scalar=1)
        if "FROM antrag" in sql:
            return _FakeResult(scalars_list=[urlaub])
        if "FROM urlaubskonten" in sql:
            return _FakeResult(scalar=konto, all_list=[(konto, NAME, "1001", True)])
        if "FROM mitarbeiter" in sql and "zeitmodell" not in sql:
            return _FakeResult(all_list=[(konto.user_id, NAME, "1001", True)])
        return _FakeResult()

    return _execute


@contextmanager
def _kalender_mo_bis_fr():
    """Mo-Fr ohne Feiertage und Betriebsferien. Einzel- und Batch-Pfad holen
    den Kalender jeweils über ihr eigenes Modul."""
    repo = lambda _db: SimpleNamespace(  # noqa: E731
        get_kalender=AsyncMock(
            return_value=SimpleNamespace(arbeitstage_liste=["mo", "di", "mi", "do", "fr"])
        ),
        list_feiertage=AsyncMock(return_value=[]),
    )
    with patch.object(uks, "ArbeitszeitkalenderRepo", repo), patch.object(
        batch_svc, "ArbeitszeitkalenderRepo", repo
    ), patch.object(uks, "betriebsferien_lesen", AsyncMock(return_value=[])):
        yield


def _request() -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/urlaubskonten",
            "headers": [],
            "query_string": b"",
            "client": ("127.0.0.1", 12345),
        }
    )


def _token(user_id, rolle):
    mitarbeiter = SimpleNamespace(
        id=user_id,
        tenant_id=TENANT,
        rolle=rolle,
        abteilung=None,
        kolonne_id=None,
        is_active=True,
    )
    return SimpleNamespace(
        user_id=user_id, tenant_id=TENANT, role=rolle, mitarbeiter=mitarbeiter
    )


@pytest.mark.asyncio
async def test_batch_rechnet_vorjahr_wie_einzelsicht():
    konto = _konto(2025)
    einzeln = SimpleNamespace(execute=AsyncMock(side_effect=_execute_fuer(konto, _urlaub(konto))))
    batch = SimpleNamespace(execute=AsyncMock(side_effect=_execute_fuer(konto, _urlaub(konto))))

    with _kalender_mo_bis_fr():
        stand = await uks.konto_stand(einzeln, TENANT, konto)
        staende = await batch_svc.konten_staende_batch(batch, TENANT, [konto], jahr=2025)

    assert staende[konto.user_id] == stand
    assert stand["verbraucht_tage"] == 5.0
    assert stand["verbleibend_tage"] == 20.0


@pytest.mark.asyncio
async def test_me_und_liste_geben_vorjahr_voll_aus():
    """GET /urlaubskonten/me und die Admin-Liste reichen ohne Stichtag - die
    Zeile muss in beiden aufgehen."""
    konto = _konto(2025)
    db = SimpleNamespace(
        execute=AsyncMock(side_effect=_execute_fuer(konto, _urlaub(konto))), commit=AsyncMock()
    )

    with _kalender_mo_bis_fr():
        mein = await abfragen_router.get_mein_konto(
            request=_request(), jahr=2025, current_user=_token(konto.user_id, "mitarbeiter"),
            tenant_id=TENANT, db=db,
        )
        liste = await urlaubskonten_router.get_konten(
            request=_request(), response=Response(), jahr=2025, q=None, limit=None, offset=0,
            current_user=_token(uuid.uuid4(), "admin"), tenant_id=TENANT, db=db,
        )

    assert mein.stand.uebertrag_verfallen is False
    assert mein.stand.verbleibend_tage == 20.0
    assert [zeile.stand.verbleibend_tage for zeile in liste] == [20.0]
