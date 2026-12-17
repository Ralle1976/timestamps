"""Unit-Tests fuer den Forensik-Service: Budget, Filter, Validierung."""
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.services import forensik_aenderungen, forensik_helfer, forensik_historie, forensik_stempel
from app.services.forensik_regeln import Ereignis
from app.services.forensik_service import lade_forensik

TENANT, MITARBEITER = uuid4(), uuid4()
VON, BIS = date(2026, 3, 1), date(2026, 3, 31)
_BASIS = datetime(2026, 3, 31, 12, 0, tzinfo=timezone.utc)


def _ereignis(typ, minute=0, **kwargs):
    felder = dict(
        id=f"{typ}:{uuid4()}",
        typ=typ,
        zeitpunkt=_BASIS - timedelta(minutes=minute),
        titel=typ,
        mitarbeiter_id=MITARBEITER,
    )
    felder.update(kwargs)
    return Ereignis(**felder)


class _Lader:
    """Liefert vordefinierte Ereignisse und zeichnet die Argumente auf."""

    def __init__(self, ereignisse):
        self.ereignisse = list(ereignisse)
        self.aufrufe = None

    async def __call__(self, db, *, tenant_id, start, ende, limit, mitarbeiter_id=None, **kwargs):
        self.aufrufe = {**kwargs, "limit": limit, "mitarbeiter_id": mitarbeiter_id}
        return self.ereignisse


class _ChangeLader(_Lader):
    """Die Aenderungshistorie hat drei Typen ueber denselben Lader."""

    def __init__(self, je_typ):
        super().__init__([])
        self.je_typ = je_typ
        self.typen = []

    async def __call__(self, db, *, typ, **kwargs):
        self.typen.append(typ)
        await super().__call__(db, typ=typ, **kwargs)
        return list(self.je_typ.get(typ, ()))


def _install(monkeypatch, drift_schwelle=300, namen=None, **listen):
    """Ersetzt alle Lader und Helfer; liefert das Protokoll der Aufrufe."""
    protokoll = {}
    ziele = {
        "stempel": (forensik_stempel, "lade_stempel"),
        "stornos": (forensik_stempel, "lade_stornos"),
        "korrekturen": (forensik_stempel, "lade_korrekturen"),
        "stammdaten": (forensik_historie, "lade_stammdaten"),
        "konto": (forensik_historie, "lade_kontobewegungen"),
        "vier_augen": (forensik_historie, "lade_vier_augen"),
        "abschluesse": (forensik_historie, "lade_abschluesse"),
    }
    for name, (modul, attr) in ziele.items():
        protokoll[name] = _Lader(listen.get(name, ()))
        monkeypatch.setattr(modul, attr, protokoll[name])
    protokoll["change"] = _ChangeLader(
        {typ: listen.get(typ, ()) for typ in ("satz", "zeitmodell", "aenderung")}
    )
    monkeypatch.setattr(forensik_aenderungen, "lade_change_history", protokoll["change"])

    async def _drift(db, tenant_id):
        return drift_schwelle

    async def _namen(db, tenant_id, ids):
        return dict(namen or {})

    async def _sperren(db, tenant_id, ab_jahr):
        protokoll["ab_jahr"] = ab_jahr
        return {}

    monkeypatch.setattr(forensik_helfer, "drift_schwelle_laden", _drift)
    monkeypatch.setattr(forensik_helfer, "namen_laden", _namen)
    monkeypatch.setattr(forensik_helfer, "festschreibungen_laden", _sperren)
    return protokoll


async def _laden(**kwargs):
    kwargs.setdefault("von", VON)
    kwargs.setdefault("bis", BIS)
    return await lade_forensik(None, tenant_id=TENANT, **kwargs)


async def test_aenderungen_belegen_das_budget_vor_stempeln(monkeypatch):
    stempel = [_ereignis("stempel", minute=m) for m in range(250)]
    satz = _ereignis("satz", minute=500, wirksam_ab=date(2026, 3, 1))
    protokoll = _install(monkeypatch, stempel=stempel, satz=[satz])

    antwort = await _laden(limit=200)

    assert antwort.limit_erreicht is True
    assert antwort.gesamt == 200
    assert antwort.anzahl_nach_typ == {"satz": 1, "stempel": 199}
    assert antwort.ereignisse[-1].id == satz.id
    zeiten = [e.zeitpunkt for e in antwort.ereignisse]
    assert zeiten == sorted(zeiten, reverse=True)
    assert protokoll["stempel"].aufrufe["limit"] == 200
    assert protokoll["stempel"].aufrufe["mitarbeiter_id"] is None


async def test_typen_rufen_nur_die_gefragten_lader(monkeypatch):
    protokoll = _install(monkeypatch, satz=[_ereignis("satz")], stempel=[_ereignis("stempel")])

    antwort = await _laden(typen=("satz",), mitarbeiter_id=MITARBEITER)

    assert [e.typ for e in antwort.ereignisse] == ["satz"]
    assert protokoll["change"].typen == ["satz"]
    assert protokoll["stempel"].aufrufe is None
    assert protokoll["stornos"].aufrufe is None


async def test_unbekannter_typ_und_ungueltiger_zeitraum(monkeypatch):
    _install(monkeypatch)

    with pytest.raises(ValueError, match="unbekannt"):
        await _laden(typen=("satz", "unbekannt"))
    with pytest.raises(ValueError, match="Von-Datum"):
        await _laden(von=date(2026, 3, 5), bis=date(2026, 3, 1))
    with pytest.raises(ValueError, match="366 Tage"):
        await _laden(von=date(2025, 3, 1), bis=date(2026, 3, 2))

    antwort = await _laden(von=date(2025, 3, 1), bis=date(2026, 3, 1))
    assert antwort.gesamt == 0
    assert antwort.limit_erreicht is False
    assert antwort.ereignisse == []


async def test_nur_anomalien_filtert_und_vorselektiert_in_sql(monkeypatch):
    nachts = _ereignis("stempel", stempelzeit=datetime(2026, 3, 20, 23, 30, tzinfo=timezone.utc))
    tagsueber = _ereignis(
        "stempel", minute=1, stempelzeit=datetime(2026, 3, 20, 10, 0, tzinfo=timezone.utc)
    )
    satz = _ereignis("satz", minute=2)
    protokoll = _install(
        monkeypatch, stempel=[nachts, tagsueber], satz=[satz], drift_schwelle=120
    )

    antwort = await _laden(nur_anomalien=True)

    assert [e.id for e in antwort.ereignisse] == [nachts.id]
    assert antwort.anzahl_nach_anomalie == {"NACHTSTEMPEL": 1}
    assert protokoll["stempel"].aufrufe["nur_anomalien"] is True
    assert protokoll["stempel"].aufrufe["drift_schwelle"] == 120
    assert antwort.schwellen["drift_sec"] == 120


async def test_namen_und_sperren_ab_fruehester_wirksamkeit(monkeypatch):
    akteur = uuid4()
    satz = _ereignis("satz", akteur_id=akteur, wirksam_ab=date(2024, 6, 1))
    protokoll = _install(
        monkeypatch, satz=[satz], namen={MITARBEITER: "Ana Archer", akteur: "Bo Bauer"}
    )

    antwort = await _laden()

    assert protokoll["ab_jahr"] == 2024
    assert protokoll["change"].typen == ["satz", "zeitmodell", "aenderung"]
    ereignis = antwort.ereignisse[0]
    assert (ereignis.mitarbeiter_name, ereignis.akteur_name) == ("Ana Archer", "Bo Bauer")
    assert antwort.anzahl_nach_anomalie == {"RUECKWIRKEND": 1}


async def test_limit_erreicht_wenn_eine_quelle_mehr_liefert(monkeypatch):
    _install(monkeypatch, stempel=[_ereignis("stempel", minute=m) for m in range(6)])

    antwort = await _laden(limit=5)

    assert antwort.limit_erreicht is True
    assert antwort.gesamt == 5


async def test_nur_der_gewaehlte_typ_eines_laders_erscheint(monkeypatch):
    """Antrag und Entscheidung kommen aus einem Lader; nur der gewaehlte Typ zaehlt."""
    antrag = _ereignis("korrektur", minute=2)
    entscheidung = _ereignis("entscheidung", minute=1)
    storno = _ereignis("storno", minute=3)
    _install(monkeypatch, korrekturen=[antrag, entscheidung], stornos=[storno])

    antwort = await _laden(typen=("storno", "entscheidung"))

    assert [e.id for e in antwort.ereignisse] == [entscheidung.id, storno.id]
    assert antwort.anzahl_nach_typ == {"entscheidung": 1, "storno": 1}


def test_kuerzen_liefert_strich_fuer_fehlende_werte():
    """Fehlende Werte (etwa alter_wert) duerfen im Audit-Text nicht als 'None' stehen."""
    assert forensik_helfer.kuerzen(None) == "–"
    assert forensik_helfer.kuerzen(None, 60) == "–"
