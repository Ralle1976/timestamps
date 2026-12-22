"""Fakes for the tests of issue #117 (the Urlaubskonten follow the employment
window of the employee master): a session that knows the accounts of one
employee, his master row and nothing else."""
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from starlette.requests import Request

from app.core.auth import TokenPayload
from app.models.mitarbeiter import Mitarbeiter
from app.models.urlaubskonto import Urlaubskonto
from app.models.wave5 import MitarbeiterHistorie

TENANT = uuid.uuid4()
USER_ID = uuid.uuid4()
ACTOR_ID = uuid.uuid4()
OFFEN = (None, None)


class Result:
    def __init__(self, zeilen):
        self._zeilen = list(zeilen)

    def scalars(self):
        return self

    def all(self):
        return self._zeilen

    def scalar_one_or_none(self):
        return self._zeilen[0] if self._zeilen else None

    def one_or_none(self):
        return self._zeilen[0] if self._zeilen else None


class KontoDb:
    """Session with the accounts of one employee, the master row passed in
    `stamm` and the answer of the employment history. Every other table
    answers empty. Keeps the statements for checks."""

    def __init__(self, konten=(), stamm=(), historie=()):
        self.konten = list(konten)
        self.stamm = list(stamm)
        self.historie = list(historie)
        self.stmts = []
        self.added = []
        self.flushes = 0

    async def execute(self, stmt):
        self.stmts.append(stmt)
        tabelle = stmt.column_descriptions[0]["entity"]
        if tabelle is Urlaubskonto:
            return Result(self.konten)
        if tabelle is Mitarbeiter:
            return Result(self.stamm)
        if tabelle is MitarbeiterHistorie:
            return Result(self.historie)
        return Result([])

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        self.flushes += 1

    async def commit(self):
        pass


def konto(jahr, eintritt=None, austritt=None):
    return SimpleNamespace(
        id=uuid.uuid4(), jahr=jahr, eintrittsdatum=eintritt, austrittsdatum=austritt
    )


def emp(uid=USER_ID, **felder):
    """Master row of an employee; `uid` is the id, `felder` override columns."""
    zeile = SimpleNamespace(
        id=uid,
        tenant_id=TENANT,
        auth_user_id=USER_ID,
        email="mitarbeiter@demo.local",
        email_privat=None,
        telefon="+4930123",
        telefon_privat=None,
        name="Test Mitarbeiter",
        vorname="Test",
        nachname="Mitarbeiter",
        namenskuerzel="TM",
        personalnummer="101",
        abteilung=None,
        stammabteilung=None,
        qualifikation_id=None,
        eintrittsdatum=None,
        austrittsdatum=None,
        rolle="mitarbeiter",
        kolonne_id=None,
        kolonne_mitgliedschaften=[],
        erfasst_eigene_zeit=True,
        erfassungsmodus="kommen_gehen",
        berechtigungen_json=None,
        is_active=True,
        token_version=0,
        created_at=datetime.now(timezone.utc),
    )
    for name, wert in felder.items():
        setattr(zeile, name, wert)
    return zeile


def token(mitarbeiter):
    """Access token of the given employee (the admin acts with his own row)."""
    payload = TokenPayload(
        {
            "sub": str(mitarbeiter.id),
            "tenant_id": str(mitarbeiter.tenant_id),
            "email": mitarbeiter.email,
            "type": "access",
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        }
    )
    payload.user_id = mitarbeiter.id
    payload.tenant_id = mitarbeiter.tenant_id
    payload.mitarbeiter = mitarbeiter
    return payload


def request():
    return Request(
        {
            "type": "http",
            "method": "PATCH",
            "path": f"/api/v1/mitarbeiter/{USER_ID}",
            "headers": [(b"user-agent", b"pytest")],
            "client": ("127.0.0.1", 12345),
            "query_string": b"",
            "server": ("testserver", 80),
            "scheme": "http",
        }
    )
