"""Lohn-Export-Service: Vorschau, Festschreibung, Idempotenz (ohne DB).

Der Service wird mit einem Fake-Repo und einem Fake-Analytics-Bericht
gefahren. Das deckt genau die Naht ab, an der ein Parameter-Dreher zwischen
Plan, Datei und Ledger haengen bliebe - ohne Postgres.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional
from uuid import uuid4

import pytest

from app.core.auth import TokenPayload
from app.services.analytics_auswertung import MitarbeiterKennzahlen, summen
from app.services.analytics_service import AnalyticsBericht
from app.services.export_ledger import BestandZeile, quell_hash
from app.services.lohn_export_profile import Kopfdaten, get_profil
from app.services.lohn_export_service import LohnExportService

TENANT = uuid4()
USER = uuid4()


def _kennzahlen(**overrides) -> MitarbeiterKennzahlen:
    basis = dict(
        user_id=USER,
        name="Max Mustermann",
        personalnummer="0042",
        kolonne_id=None,
        soll_stunden=Decimal("160.00"),
        ist_stunden=Decimal("170.00"),
        saldo_stunden=Decimal("10.00"),
        kumulativ_saldo_stunden=Decimal("10.00"),
        urlaub_stunden=Decimal("0.00"),
        krank_stunden=Decimal("0.00"),
        nacht_stunden=Decimal("4.00"),
        sonntag_stunden=Decimal("0.00"),
        feiertag_stunden=Decimal("0.00"),
        pausen_verstoesse=0,
        tages_verstoesse=0,
        ruhezeit_verstoesse=0,
        tage=20,
        compliance_status="gruen",
        warnungen=(),
    )
    basis.update(overrides)
    return MitarbeiterKennzahlen(**basis)


class _FakeRepo:
    """Minimales Ledger im Speicher - bildet die Repo-Semantik nach."""

    def __init__(self, kennzahlen: MitarbeiterKennzahlen):
        self.kennzahlen = kennzahlen
        self.bestand: Dict[tuple, BestandZeile] = {}
        self.batches: List[SimpleNamespace] = []
        self.items: Dict[Any, List[Any]] = {}
        self.gesperrt = 0
        self.letzter_plan = None

    async def hole_mandant_mappings(self, tenant_id):
        return []

    async def hole_bestand(self, tenant_id, von, bis):
        return dict(self.bestand)

    async def sperre_zeitraum(self, tenant_id, von, bis):
        self.gesperrt += 1

    async def naechste_nummer(self, tenant_id):
        return len(self.batches) + 1

    async def speichere_batch(self, **kwargs):
        self.letzter_plan = kwargs["plan"]
        batch = SimpleNamespace(
            id=uuid4(),
            batch_nummer=kwargs["batch_nummer"],
            profil_code=kwargs["profil_code"],
            format_code=kwargs["format_code"],
            zeitraum_von=kwargs["zeitraum_von"],
            zeitraum_bis=kwargs["zeitraum_bis"],
            lauf_typ=kwargs["lauf_typ"],
            status="FESTGESCHRIEBEN",
            positionen_anzahl=len(kwargs["plan"].zu_exportieren),
            summe_wert=kwargs["plan"].summe_wert,
            datei_name=kwargs["datei_name"],
            datei_pfad=None,
            pruefsumme_sha256=kwargs["pruefsumme_sha256"],
            erstellt_am=None,
        )
        self.batches.append(batch)
        # Wie export_batch_items: die Position mit dem *exportierten* Wert.
        self.items[batch.id] = [
            SimpleNamespace(
                mitarbeiter_id=zeile.position.mitarbeiter_id,
                personalnummer=zeile.position.personalnummer,
                mitarbeiter_name=zeile.position.mitarbeiter_name,
                lohnart=zeile.position.lohnart,
                bezeichnung=zeile.position.bezeichnung,
                wert=zeile.wert,
                einheit=zeile.position.einheit,
                kostenstelle=zeile.position.kostenstelle,
                zeitraum_von=zeile.position.zeitraum_von,
                zeitraum_bis=zeile.position.zeitraum_bis,
                korrektur_typ=zeile.korrektur_typ,
            )
            for zeile in kwargs["plan"].zu_exportieren
        ]
        for zeile in kwargs["plan"].zu_exportieren:
            quelle = zeile.quell_position
            self.bestand[quelle.schluessel] = BestandZeile(
                personalnummer=quelle.personalnummer,
                mitarbeiter_name=quelle.mitarbeiter_name,
                lohnart=quelle.lohnart,
                bezeichnung=quelle.bezeichnung,
                kostenstelle=quelle.kostenstelle,
                einheit=quelle.einheit,
                zeitraum_von=quelle.zeitraum_von,
                zeitraum_bis=quelle.zeitraum_bis,
                voll_wert=zeile.voll_wert,
                quell_hash=quell_hash(quelle),
                item_id=uuid4(),
            )
        return batch

    async def hole_batch(self, tenant_id, batch_id):
        return next((b for b in self.batches if b.id == batch_id), None)

    async def hole_items(self, tenant_id, batch_id):
        return self.items.get(batch_id, [])


class _FakeDb:
    def __init__(self):
        self.flushes = 0

    async def flush(self):
        self.flushes += 1


class _FakeAnalytics:
    def __init__(self, kennzahlen):
        self.kennzahlen = kennzahlen

    async def bericht(self, *, tenant_id, current_user, zeitraum_typ, stichtag=None,
                      user_id=None, kolonne_id=None):
        return AnalyticsBericht(
            zeitraum_typ="monat",
            zeitraum_label="11/2026",
            von=date(2026, 11, 1),
            bis=date(2026, 11, 30),
            kennzahlen=(self.kennzahlen,),
            serie=(),
            summe=summen([self.kennzahlen]),
            hinweise=(),
            gesamt_mitarbeiter=1,
        )


@pytest.fixture
def service(tmp_path, monkeypatch) -> LohnExportService:
    from app.core.config import settings

    monkeypatch.setattr(settings, "EXPORT_DIR", str(tmp_path))
    instanz = LohnExportService(_FakeDb())
    instanz.repo = _FakeRepo(_kennzahlen())
    instanz.analytics = _FakeAnalytics(_kennzahlen())
    return instanz


@pytest.fixture
def payload() -> TokenPayload:
    token = TokenPayload({"sub": str(USER), "tenant_id": str(TENANT)})
    token.mitarbeiter = SimpleNamespace(rolle="admin", tenant_id=TENANT, id=USER)
    return token


async def test_vorschau_zeigt_erstlauf_ohne_zu_buchen(service, payload):
    ergebnis = await service.vorschau(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    assert ergebnis["lauf_typ"] == "ERSTLAUF"
    assert ergebnis["leer"] is False
    assert ergebnis["anzahl"]["neu"] == 3  # Normal, Ueberstunden, Nacht (Rest 0)
    assert ergebnis["format_fehler"] == []
    assert service.repo.batches == []
    assert service.repo.gesperrt == 0


async def test_lauf_schreibt_fest_und_zweiter_lauf_ist_leer(service, payload):
    batch, ergebnis = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    assert batch is not None
    assert ergebnis["batch_nummer"] == 1
    assert Path(batch.datei_pfad).exists()
    assert service.repo.gesperrt == 1

    zweiter, ergebnis2 = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    assert zweiter is None
    assert ergebnis2["leer"] is True
    assert len(service.repo.batches) == 1


async def test_korrektur_nach_geaendertem_wert_ist_eine_differenz(service, payload):
    await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )
    service.analytics = _FakeAnalytics(_kennzahlen(ist_stunden=Decimal("165.00")))

    batch, ergebnis = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    assert ergebnis["anzahl"]["korrekturen"] == 1
    assert ergebnis["summe_wert"] == "-5.00"
    assert batch.lauf_typ == "NACHBERECHNUNG"


async def test_datei_download_prueft_die_pruefsumme(service, payload, tmp_path):
    batch, _ = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    _, inhalt = await service.datei(TENANT, batch.id)
    assert inhalt.decode("cp1252").startswith("100;")

    Path(batch.datei_pfad).write_bytes(b"manipuliert")
    with pytest.raises(ValueError):
        await service.datei(TENANT, batch.id)


async def test_lug_lauf_schreibt_die_standard_ini(service, payload):
    batch, _ = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LUG"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    _, inhalt = await service.standard_ini(TENANT, batch.id)

    assert b"[Allgemein]" in inhalt
    assert b"Bewegungsdaten=Lohnbewegungen.dat" in inhalt


async def test_lodas_lauf_hat_keine_standard_ini(service, payload):
    batch, _ = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    with pytest.raises(LookupError):
        await service.standard_ini(TENANT, batch.id)


async def test_unbekannter_batch_ist_lookup_error(service):
    with pytest.raises(LookupError):
        await service.datei(TENANT, uuid4())


async def test_items_liefert_positionen_zurueck(service, payload):
    batch, _ = await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("LEXWARE"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )

    positionen = await service.items(TENANT, batch.id)

    assert len(positionen) == 3
    assert all(position.lohnart for position in positionen)


async def test_erstlauf_modus_meldet_konflikt_bei_abweichung(service, payload):
    await service.lauf(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15),
    )
    service.analytics = _FakeAnalytics(_kennzahlen(ist_stunden=Decimal("165.00")))

    ergebnis = await service.vorschau(
        tenant_id=TENANT, current_user=payload, profil=get_profil("DATEV_LODAS"),
        zeitraum_typ="monat", stichtag=date(2026, 11, 15), modus="ERSTLAUF",
    )

    assert ergebnis["anzahl"]["korrekturen"] == 0
    assert any("festgeschrieben" in hinweis for hinweis in ergebnis["hinweise"])
