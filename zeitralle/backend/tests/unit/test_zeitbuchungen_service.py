"""
Unit-Tests BuchungService Teil 1 (MS 2, Schicht B): Schema-Validation,
interner Sammelauftrag, Buchbarkeit (Auftrag/Leistung), Start-Einzel- und
Kolonnen-Buchung mit Autorisierung, Offen-/Ueberschneidungs-Schutz.

Repo/DB gemockt (AsyncMock, kein Postgres) — Muster test_auftraege_crud.py.
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

import app.services.buchung_service as bs_mod
from app.models.buchung_schemas import (
    ZeitbuchungNotizUpdate,
    ZeitbuchungStornoRequest,
    ZeitbuchungStartRequest,
)
from app.services.buchung_service import BuchungError, BuchungService

TENANT = uuid4()
USER = uuid4()

MITARBEITER = SimpleNamespace(
    user_id=USER, mitarbeiter=SimpleNamespace(rolle="mitarbeiter")
)
FUEHRER = SimpleNamespace(
    user_id=uuid4(), mitarbeiter=SimpleNamespace(rolle="kolonnenführer")
)


def buchung_obj(**overrides):
    base = dict(
        id=uuid4(), tenant_id=TENANT, user_id=USER,
        auftrag_id=uuid4(), auftrag_leistung_id=None,
        zeiteintrag_id=None, kolonne_id=None, end_zeit=None,
        notiz=None, is_storniert=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def auftrag_obj(**overrides):
    base = dict(
        id=uuid4(), tenant_id=TENANT, name="Baustelle A",
        typ="kunde", status="aktiv", is_active=True,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def kolonne_obj(**overrides):
    base = dict(
        id=uuid4(), tenant_id=TENANT, name="Kolonne A",
        kolonnenfuehrer_id=FUEHRER.user_id,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def patch_repo(monkeypatch, **methods):
    """ZeitbuchungRepo im Service-Modul ersetzen; create() baut per
    Default eine Test-Buchung aus den Kwargs (tenant_id gefiltert)."""
    def default_create(**kw):
        return buchung_obj(**{k: v for k, v in kw.items() if k != "tenant_id"})

    defaults = {
        "offene_buchung_sperrend": AsyncMock(return_value=None),
        "ueberschneidung": AsyncMock(return_value=None),
    }
    inst = SimpleNamespace(**{**defaults, **methods})
    if "create" not in methods:
        inst.create = AsyncMock(side_effect=default_create)
    monkeypatch.setattr(bs_mod, "ZeitbuchungRepo", MagicMock(return_value=inst))
    return inst


def result(scalars=None, scalar=None):
    res = MagicMock()
    res.scalar_one_or_none.return_value = scalar
    res.scalars.return_value.all.return_value = scalars or []
    return res


# === Schema-Validation ==================================================


def test_storno_grund_min_5_zeichen():
    """GoBD: Storno ohne brauchbaren Grund wird abgewiesen."""
    with pytest.raises(ValidationError):
        ZeitbuchungStornoRequest(grund="kurz")


def test_storno_grund_ok():
    req = ZeitbuchungStornoRequest(grund="Falsch gebucht, Korrektur folgt")
    assert len(req.grund) >= 5


def test_modus_pattern_invalid():
    with pytest.raises(ValidationError):
        ZeitbuchungStartRequest(modus="wildbuchung")


def test_modus_default_einzelbuchung():
    assert ZeitbuchungStartRequest().modus == "einzelbuchung"


def test_notiz_update_leer_abgelehnt():
    with pytest.raises(ValidationError):
        ZeitbuchungNotizUpdate(notiz="")


# === interner Sammelauftrag =============================================


async def test_interner_auftrag_existiert():
    intern = auftrag_obj(typ="intern")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=intern))
    svc = BuchungService(db)
    assert await svc.interner_auftrag(TENANT) is intern
    db.add.assert_not_called()


async def test_interner_auftrag_wird_nachgelegt():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=None))
    svc = BuchungService(db)
    neu = await svc.interner_auftrag(TENANT)
    assert neu.typ == "intern"
    db.add.assert_called_once()


# === Buchbarkeit: Auftrag / Leistung ====================================


async def test_auftrag_fremder_tenant_422():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=None))
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.pruefe_auftrag_buchbar(TENANT, uuid4())
    assert exc.value.status_code == 422


async def test_auftrag_inaktiv_409():
    db = AsyncMock()
    db.execute = AsyncMock(
        return_value=result(scalar=auftrag_obj(status="pausiert"))
    )
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.pruefe_auftrag_buchbar(TENANT, uuid4())
    assert exc.value.status_code == 409


async def test_auftrag_intern_immer_buchbar():
    """Interne Zeiten laufen auch bei inaktivem/abgeschlossenem Auftrag."""
    intern = auftrag_obj(typ="intern", status="abgeschlossen", is_active=False)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=intern))
    svc = BuchungService(db)
    assert await svc.pruefe_auftrag_buchbar(TENANT, intern.id) is intern


async def test_leistung_fremder_tenant_422():
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=None))
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.pruefe_leistung(TENANT, uuid4(), uuid4())
    assert exc.value.status_code == 422


async def test_leistung_anderer_auftrag_422():
    leistung = SimpleNamespace(id=uuid4(), auftrag_id=uuid4(), is_active=True)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=leistung))
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.pruefe_leistung(TENANT, leistung.id, uuid4())
    assert exc.value.status_code == 422


async def test_leistung_inaktiv_409():
    auftrag_id = uuid4()
    leistung = SimpleNamespace(id=uuid4(), auftrag_id=auftrag_id, is_active=False)
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=leistung))
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.pruefe_leistung(TENANT, leistung.id, auftrag_id)
    assert exc.value.status_code == 409


# === Start: Einzelbuchung ===============================================


async def test_start_einzel_intern_fallback(monkeypatch):
    """Ohne auftrag_id: intern-Fallback, Ziel = eigener User."""
    intern = auftrag_obj(typ="intern")
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=intern))
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    erzeugt = await svc.start_buchung(
        current_user=MITARBEITER, tenant_id=TENANT,
        auftrag_id=None, auftrag_leistung_id=None,
        modus="einzelbuchung", kolonne_id=None, mitglieder_ids=None,
        start=None, notiz=None,
    )
    assert len(erzeugt) == 1
    kwargs = repo.create.await_args.kwargs
    assert kwargs["user_id"] == USER
    assert kwargs["auftrag_id"] == intern.id


async def test_start_einzel_verbietet_kolonne_felder(monkeypatch):
    db = AsyncMock()
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=MITARBEITER, tenant_id=TENANT,
            auftrag_id=uuid4(), auftrag_leistung_id=None,
            modus="einzelbuchung", kolonne_id=uuid4(), mitglieder_ids=None,
            start=None, notiz=None,
        )
    assert exc.value.status_code == 422
    repo.create.assert_not_awaited()


# === Start: Kolonne =====================================================


async def test_start_kolonne_happy(monkeypatch):
    """Je Mitglied eine Buchungszeile, dedupe, kolonne_id durchgereicht."""
    kolonne = kolonne_obj()
    u1, u2 = uuid4(), uuid4()
    intern = auftrag_obj(typ="intern")
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[
        result(scalar=kolonne), result(scalars=[u1, u2, u1]),
        result(scalar=intern),
    ])
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    erzeugt = await svc.start_buchung(
        current_user=FUEHRER, tenant_id=TENANT,
        auftrag_id=None, auftrag_leistung_id=None,
        modus="kolonne", kolonne_id=kolonne.id, mitglieder_ids=[u1, u2, u1],
        start=None, notiz=None,
    )
    assert len(erzeugt) == 2  # dedupe
    user_ids = [c.kwargs["user_id"] for c in repo.create.await_args_list]
    assert user_ids == [u1, u2]
    assert repo.create.await_args.kwargs["kolonne_id"] == kolonne.id


async def test_start_kolonne_offene_buchung_409(monkeypatch):
    kolonne = kolonne_obj()
    u1 = uuid4()
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[
        result(scalar=kolonne), result(scalars=[u1]),
        result(scalar=auftrag_obj(typ="intern")),
    ])
    repo = patch_repo(
        monkeypatch,
        offene_buchung_sperrend=AsyncMock(return_value=buchung_obj(user_id=u1)),
    )
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=FUEHRER, tenant_id=TENANT,
            auftrag_id=None, auftrag_leistung_id=None,
            modus="kolonne", kolonne_id=kolonne.id, mitglieder_ids=[u1],
            start=None, notiz=None,
        )
    assert exc.value.status_code == 409
    repo.create.assert_not_awaited()


async def test_start_kolonne_ueberschneidung_409(monkeypatch):
    kolonne = kolonne_obj()
    u1 = uuid4()
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[
        result(scalar=kolonne), result(scalars=[u1]),
        result(scalar=auftrag_obj(typ="intern")),
    ])
    repo = patch_repo(
        monkeypatch,
        ueberschneidung=AsyncMock(return_value=buchung_obj(user_id=u1)),
    )
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=FUEHRER, tenant_id=TENANT,
            auftrag_id=None, auftrag_leistung_id=None,
            modus="kolonne", kolonne_id=kolonne.id, mitglieder_ids=[u1],
            start=None, notiz=None,
        )
    assert exc.value.status_code == 409


async def test_start_kolonne_fremde_kolonne_403(monkeypatch):
    """Kolonnenfuehrer darf nur eigene Kolonnen buchen."""
    kolonne = kolonne_obj(kolonnenfuehrer_id=uuid4())  # fremder Fuehrer
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=kolonne))
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=FUEHRER, tenant_id=TENANT,
            auftrag_id=None, auftrag_leistung_id=None,
            modus="kolonne", kolonne_id=kolonne.id, mitglieder_ids=[uuid4()],
            start=None, notiz=None,
        )
    assert exc.value.status_code == 403
    repo.create.assert_not_awaited()


async def test_start_kolonne_ohne_rolle_403(monkeypatch):
    db = AsyncMock()
    db.execute = AsyncMock(return_value=result(scalar=kolonne_obj()))
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=MITARBEITER, tenant_id=TENANT,
            auftrag_id=None, auftrag_leistung_id=None,
            modus="kolonne", kolonne_id=uuid4(), mitglieder_ids=[uuid4()],
            start=None, notiz=None,
        )
    assert exc.value.status_code == 403
    repo.create.assert_not_awaited()


async def test_start_kolonne_fremdes_mitglied_422(monkeypatch):
    """Gewaehltes Mitglied muss aktiv in genau dieser Kolonne sein."""
    kolonne = kolonne_obj()
    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[
        result(scalar=kolonne),
        result(scalars=[uuid4()]),  # andere Mitglieder als gewaehlt
    ])
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=FUEHRER, tenant_id=TENANT,
            auftrag_id=None, auftrag_leistung_id=None,
            modus="kolonne", kolonne_id=kolonne.id, mitglieder_ids=[uuid4()],
            start=None, notiz=None,
        )
    assert exc.value.status_code == 422


async def test_start_kolonne_ohne_mitglieder_422(monkeypatch):
    db = AsyncMock()
    repo = patch_repo(monkeypatch)
    svc = BuchungService(db)
    with pytest.raises(BuchungError) as exc:
        await svc.start_buchung(
            current_user=FUEHRER, tenant_id=TENANT,
            auftrag_id=None, auftrag_leistung_id=None,
            modus="kolonne", kolonne_id=uuid4(), mitglieder_ids=None,
            start=None, notiz=None,
        )
    assert exc.value.status_code == 422
    repo.create.assert_not_awaited()
