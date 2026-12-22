"""Gemeinsame Stuecke der Urlaubskonto-Unit-Tests zum Kolonnenkreis (GitHub #216).

KolonneRepo.kolonnenkreis_im_zeitraum liest den Kolonnenkreis in einer Abfrage:
Mitgliedschaften, deren Gültigkeitsfenster den Zeitraum schneidet, dazu die
Haupt-Kolonne aus der Alt-Spalte mitarbeiter.kolonne_id. Die Tests von Prüfung
und Matrix geben den Kreis als festes Doppel vor (kreis_repo); die Abfrage und
das Beenden einer Mitgliedschaft prüft test_kolonne_repo_kreis.py am echten
Repo über die Session- und Ergebnis-Doppel.
"""
from datetime import date
from types import SimpleNamespace
from uuid import UUID

TENANT = UUID("eeeeeeee-0000-4000-8000-000000000001")
SUED = UUID("eeeeeeee-0000-4000-8000-000000000011")
NORD = UUID("eeeeeeee-0000-4000-8000-000000000012")
PAULA = UUID("eeeeeeee-0000-4000-8000-000000000021")
ANTON = UUID("eeeeeeee-0000-4000-8000-000000000022")
BERTA = UUID("eeeeeeee-0000-4000-8000-000000000023")
VERA = UUID("eeeeeeee-0000-4000-8000-000000000024")
NORA = UUID("eeeeeeee-0000-4000-8000-000000000025")
LOTTE = UUID("eeeeeeee-0000-4000-8000-000000000026")
OLAF = UUID("eeeeeeee-0000-4000-8000-000000000027")
ADMIN = UUID("eeeeeeee-0000-4000-8000-000000000030")
VON, BIS = date(2026, 12, 14), date(2026, 12, 18)


def person(user_id: UUID, name: str, kolonne_id=None) -> SimpleNamespace:
    return SimpleNamespace(
        id=user_id,
        tenant_id=TENANT,
        name=name,
        personalnummer=None,
        kolonne_id=kolonne_id,
        is_active=True,
        abteilung=None,
    )


class Ergebnis:
    def __init__(self, *, paare=(), zeilen=()):
        self._paare = list(paare)
        self._zeilen = list(zeilen)

    def all(self):
        return list(self._paare)

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._zeilen))

    def scalar_one_or_none(self):
        return self._zeilen[0] if self._zeilen else None


class Session:
    """Session-Doppel des Repos: merkt sich das Statement, antwortet mit Paaren."""

    def __init__(self, paare=()):
        self.paare = list(paare)
        self.stmts = []

    async def execute(self, stmt):
        self.stmts.append(stmt)
        return SimpleNamespace(all=lambda: list(self.paare))


def kreis_repo(kreis: dict[UUID, set[UUID]]):
    """Eine KolonneRepo-Klasse über einem festen Kreis (user_id -> Kolonnen)."""

    class _KreisRepo:
        def __init__(self, _db):
            pass

        async def kolonnenkreis_im_zeitraum(
            self, *, tenant_id, von, bis, user_ids=None, kolonne_ids=None
        ):
            # wie die Abfrage: eine Person ohne treffende Kolonne fehlt ganz
            ergebnis = {}
            for user_id, kolonnen in kreis.items():
                if user_ids is not None and user_id not in user_ids:
                    continue
                treffer = kolonnen if kolonne_ids is None else kolonnen & set(kolonne_ids)
                if treffer:
                    ergebnis[user_id] = treffer
            return ergebnis

    return _KreisRepo
