"""HTTP-Harness fuer die Router-Familie /urlaubskonten (Konten, Abfragen,
Bewegungen): Auth, Middleware und Rate-Limit sind die echten; nur die Services
sind gefakt. Die Tests sind wie die Router geteilt: Konten in
test_urlaubskonten_rbac.py, Bewegungen in test_urlaubskonten_ledger_rbac.py."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_tenant_id, get_current_user
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import urlaubskonten as urlaub_router
from app.routers import urlaubskonten_abfragen as abfragen_router
from app.routers import urlaubskonten_bewegungen as bewegungen_router
from app.services.auth_service import build_token_pair

TENANT = uuid.uuid4()
STAND = {
    "jahr": 2026,
    "jahresanspruch_tage": 30.0,
    "anspruch_anteilig_tage": 30.0,
    "uebertrag_tage": 2.0,
    "uebertrag_verfallen": False,
    "verfallen_am": date(2027, 3, 31),
    "verbraucht_tage": 5.0,
    "bewegungen_tage": 0.0,
    "verbleibend_tage": 27.0,
    "gesamtkontingent_tage": 32.0,
}


def konto(rolle, *, abteilung=None):
    user_id = uuid.uuid4()
    return SimpleNamespace(
        user_id=user_id,
        tenant_id=TENANT,
        email=f"{rolle}@demo.local",
        mitarbeiter=SimpleNamespace(
            rolle=rolle,
            is_active=True,
            tenant_id=TENANT,
            email=f"{rolle}@demo.local",
            abteilung=abteilung,
            kolonne_id=None,
        ),
    )


def konto_zeile(user_id):
    jetzt = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid.uuid4(),
        tenant_id=TENANT,
        user_id=user_id,
        vertreter_id=None,
        jahr=2026,
        jahresanspruch_tage=Decimal("30"),
        uebertrag_tage=Decimal("2"),
        eintrittsdatum=None,
        austrittsdatum=None,
        verfallen_am=date(2027, 3, 31),
        verreichte_tage_snapshot=None,
        notiz=None,
        created_at=jetzt,
        updated_at=jetzt,
    )


def fake_konten(monkeypatch, zeilen):
    """Die Liste seit #124: eine Seite Zeilen mit Name, Personalnummer und
    aktiv-Flag, der Live-Stand je Konto aus dem Batch."""
    seite = [(zeile, "Name", None, True) for zeile in zeilen]
    monkeypatch.setattr(urlaub_router, "konten_fuer_jahr_seite", AsyncMock(return_value=(seite, len(seite))))
    monkeypatch.setattr(
        urlaub_router,
        "konten_staende_batch",
        AsyncMock(return_value={zeile.user_id: dict(STAND) for zeile in zeilen}),
    )
    monkeypatch.setattr(urlaub_router, "konto_stand", AsyncMock(return_value=dict(STAND)))


def baue_app():
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(abfragen_router.router, prefix="/api/v1")
    app.include_router(urlaub_router.router, prefix="/api/v1")
    app.include_router(bewegungen_router.router, prefix="/api/v1")
    return app


def db_leer():
    """Generatorfunktion wie das echte get_db: Ergebnislisten sind leer, eine
    Einzelzeile gibt es nicht (beim Anlegen liest der Router das Fenster aus
    dem Mitarbeiterstamm, #117)."""
    leeres_resultat = MagicMock()
    leeres_resultat.all.return_value = []
    leeres_resultat.scalars.return_value.all.return_value = []
    leeres_resultat.one_or_none.return_value = None
    db = AsyncMock()
    db.execute.return_value = leeres_resultat
    yield db


def mitarbeiter(user_id, abteilung):
    return SimpleNamespace(id=user_id, abteilung=abteilung, kolonne_id=None)


def db_mit_mitarbeitern(zeilen, bewegung=None):
    """Baut eine Ersatz-Dependency fuer get_db: Abfragen auf mitarbeiter liefern
    `zeilen`, alles andere (Kolonnen, Monatsabschluesse) kommt leer zurueck. So
    laeuft die echte Scope-Kette (resolve_department_scope, load_scoped_user_ids,
    assert_target_user_access) statt eines Fakes. Jede Abfrage auf mitarbeiter
    liefert `zeilen`, eine Suche nach einer Zeile die erste davon.
    `bewegung` ist die Originalbuchung: Die erste Abfrage auf konto_bewegungen
    findet sie, die Bereits-storniert-Pruefung danach keine; die Liste bleibt leer."""

    def resultate(stamm):
        resultat = MagicMock()
        resultat.scalars.return_value.all.return_value = list(stamm)
        resultat.all.return_value = [(m.id, "Name", None, True) for m in stamm]
        resultat.scalar_one_or_none.return_value = stamm[0] if stamm else None
        return resultat

    def get_db():
        funde = iter([bewegung, None])

        async def execute(stmt):
            sql = str(stmt)
            if "FROM mitarbeiter" in sql:
                return resultate(zeilen)
            if "FROM konto_bewegungen" in sql:
                resultat = MagicMock()
                resultat.scalars.return_value.all.return_value = []
                resultat.scalar_one_or_none.side_effect = lambda: next(funde, None)
                return resultat
            return resultate([])

        yield SimpleNamespace(execute=execute, commit=AsyncMock())

    return get_db


def client_fuer(app, konto_=None, db=None):
    app.dependency_overrides[get_db] = db or db_leer
    if konto_ is None:
        return TestClient(app)
    app.dependency_overrides[get_current_user] = lambda: konto_
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    token = build_token_pair(SimpleNamespace(
        id=konto_.user_id, tenant_id=TENANT, email=konto_.email,
        rolle=konto_.mitarbeiter.rolle, token_version=0,
    ))["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})
