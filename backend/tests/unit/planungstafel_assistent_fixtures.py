"""
Fixtures fuer Woche kopieren, Ersatz-Vorschlag und Tafel-Hinweise
(Planer 2.0, Slice 2): Stub-Repos ohne DB — list_einsaetze erkennt das
Quellfenster, sonst liefert es den Ziel-Bestand.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from app.models.planungstafel_assistent_schemas import WocheKopierenRequest
from app.services.planungstafel_klon import woche_kopieren
from tests.unit.planungstafel_zuweisung_fixtures import make_session

TENANT = uuid4()
QUELLE = date(2026, 12, 7)  # Montag
QUELLE_BIS = date(2026, 12, 13)
ZIEL = date(2026, 12, 14)
TAG = f"{ZIEL:%d.%m.%Y}"


async def kopieren(repo, ass=None, *, quell_von=QUELLE, ziel_von=ZIEL, dry_run=True):
    """Woche kopieren mit Stub-Session; liefert (session, Antwort)."""
    session = make_session()
    antwort = await woche_kopieren(
        session, repo, ass or make_ass_repo(), tenant_id=TENANT,
        data=WocheKopierenRequest(quell_von=quell_von, ziel_von=ziel_von, dry_run=dry_run),
    )
    return session, antwort


def auftrag(name="Baustelle Süd", *, status="aktiv", aktiv=True):
    return SimpleNamespace(id=uuid4(), name=name, status=status, is_active=aktiv)


def maschine():
    return SimpleNamespace(id=uuid4(), name="Bagger", is_active=True)


def kolonne(name="Kolonne 1"):
    return SimpleNamespace(id=uuid4(), name=name, is_active=True)


def einsatz(*, datum=QUELLE, slot="tag", mitarbeiter=None, ressource=None, auftrag=None,
            maschine=None, start=None, end=None, status="geplant", notiz=None):
    return SimpleNamespace(
        id=uuid4(), tenant_id=TENANT,
        mitarbeiter_id=getattr(mitarbeiter, "id", None),
        ressource_id=getattr(ressource, "id", None),
        auftrag_id=getattr(auftrag, "id", None),
        kolonne_id=getattr(mitarbeiter, "kolonne_id", None),
        maschine_id=getattr(maschine, "id", None),
        datum=datum, slot=slot, start_zeit=start, end_zeit=end,
        status=status, is_storniert=False, notiz=notiz,
    )


# Der Antraggrund einer Abwesenheit gehoert nicht in eine Antwort
# (Art. 9 DSGVO) — mit diesem Wert pruefen die Tests, dass er draussen bleibt.
ANTRAG_GRUND = "privater Antraggrund, der nie in einer Antwort stehen darf"


def abwesenheit(mitarbeiter, *, von, bis, status="genehmigt", typ="urlaub"):
    return SimpleNamespace(
        user_id=mitarbeiter.id, von_datum=von, bis_datum=bis,
        status=status, typ=typ, grund=ANTRAG_GRUND,
    )


def plan_qualifikation(code="KRAN"):
    return SimpleNamespace(id=uuid4(), code=code, name=code)


def maschinen_ressource(name="Kran", *, pflicht=None, aktiv=True):
    return SimpleNamespace(
        id=uuid4(), typ="maschine", mitarbeiter_id=None, name=name,
        anzeigename=name, ist_aktiv=aktiv, benoetigte_qualifikation=pflicht,
        qualifikationen=(),
    )


def mitarbeiter_ressource(mitarbeiter, *nachweise):
    """nachweise: (PlanQualifikation, gueltig_bis) — None = unbegrenzt."""
    return SimpleNamespace(
        id=uuid4(), typ="mitarbeiter", mitarbeiter_id=mitarbeiter.id,
        anzeigename=mitarbeiter.name, ist_aktiv=True, benoetigte_qualifikation=None,
        qualifikationen=[
            SimpleNamespace(
                qualifikation_id=q.id, qualifikation=SimpleNamespace(id=q.id, code=q.code),
                gueltig_bis=bis,
            )
            for q, bis in nachweise
        ],
    )


def einstellung(tage, *, kolonne_id=None):
    return SimpleNamespace(kolonne_id=kolonne_id, sichtbarkeits_horizont_tage=tage)


def make_tafel_repo(
    *, quelle=(), bestand=(), mitarbeiter=(), auftraege=(), maschinen=(),
    ressourcen=(), abwesenheiten=(), kolonnen=(), einsatz=None, inaktiver=None,
    standorte=None,
):
    """list_einsaetze liefert das Quellfenster und sonst den Ziel-Bestand.
    list_mitarbeiter_alle kennt auch die deaktivierte Mitarbeiterin — wie
    das echte Repo: eine Abfrage fuer alle, statt einer je Einsatz."""

    async def _einsaetze(*, tenant_id, von, bis):
        if (von, bis) == (QUELLE, QUELLE_BIS):
            return list(quelle)
        return list(bestand)

    async def _abwesenheiten(*, tenant_id, von, bis):
        return [a for a in abwesenheiten if a.von_datum <= bis and a.bis_datum >= von]

    # wie das echte Repo: jede Mitarbeiterin des Mandanten, aktiv oder nicht
    async def _get_mitarbeiter(*, tenant_id, mitarbeiter_id):
        bekannt = [*mitarbeiter, *([inaktiver] if inaktiver is not None else [])]
        return next((m for m in bekannt if m.id == mitarbeiter_id), None)

    alle = [*mitarbeiter, *([inaktiver] if inaktiver is not None else [])]
    return SimpleNamespace(
        list_einsaetze=AsyncMock(side_effect=_einsaetze),
        list_mitarbeiter=AsyncMock(return_value=list(mitarbeiter)),
        list_mitarbeiter_alle=AsyncMock(return_value=alle),
        list_maschinen=AsyncMock(return_value=list(maschinen)),
        list_auftraege=AsyncMock(return_value=list(auftraege)),
        list_planbare_ressourcen=AsyncMock(return_value=list(ressourcen)),
        list_abwesenheiten=AsyncMock(side_effect=_abwesenheiten),
        list_kolonnen=AsyncMock(return_value=list(kolonnen)),
        get_mitarbeiter=AsyncMock(side_effect=_get_mitarbeiter),
        get_einsatz=AsyncMock(return_value=einsatz),
        list_primare_standorte=AsyncMock(return_value=standorte or {}),
    )


def make_ass_repo(
    *, feiertage=None, pflichten=(), mitarbeiter_ressourcen=(), einstellungen=(),
):
    async def _nachweise(*, tenant_id, mitarbeiter_ids):
        return [r for r in mitarbeiter_ressourcen if r.mitarbeiter_id in mitarbeiter_ids]

    return SimpleNamespace(
        list_bedienerpflichten=AsyncMock(return_value=list(pflichten)),
        list_mitarbeiter_ressourcen=AsyncMock(side_effect=_nachweise),
        list_feiertage=AsyncMock(return_value=feiertage or {}),
        list_plan_einstellungen=AsyncMock(return_value=list(einstellungen)),
    )


def assert_mandant(*repos):
    """Jede Repo-Abfrage traegt die Mandanten-ID."""
    for repo in repos:
        for name, attr in vars(repo).items():
            for aufruf in getattr(attr, "await_args_list", []):
                assert aufruf.kwargs["tenant_id"] == TENANT, f"{name} ohne Mandant"
