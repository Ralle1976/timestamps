"""Ressource anlegen mit einer echten AsyncSession (Regression).

Die Mock-Session der uebrigen Planer-Tests merkt nicht, wenn der Service nach
dem flush() eine Collection setzt: SQLAlchemy laedt dafuer den alten Stand
ohne await, unter Async gibt das MissingGreenlet und im API einen 500.
"""
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import CheckConstraint, MetaData
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import app.models  # noqa: F401 - registriert alle Tabellen auf Base.metadata
from app.db.database import Base
from app.models.ressource import Ressource  # noqa: F401 - registriert die Tabelle
from app.schemas.planung_ressource import RessourceIn
from app.services.planung_stammdaten_service import PlanungStammdatenService


TABELLEN = ("ressourcen", "ressource_qualifikationen")


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite://")
    # uuid_generate_v4()/NOW() und der Regex-Operator ~ kennt SQLite nicht; das ORM
    # schickt diese Spalten trotzdem, die Checks prueft hier der Regressionstest nicht.
    metadata = MetaData()
    for tabelle in Base.metadata.sorted_tables:  # alle, damit die Fremdschluessel aufloesen
        tabelle.to_metadata(metadata)
    for name in TABELLEN:
        kopie = metadata.tables[name]
        for spalte in kopie.columns:
            spalte.server_default = None
        kopie.constraints = {c for c in kopie.constraints if not isinstance(c, CheckConstraint)}
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: metadata.create_all(c, tables=[metadata.tables[n] for n in TABELLEN]))
    async with AsyncSession(engine) as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "daten",
    [
        RessourceIn(typ="fahrzeug", name="Sprinter Nord", kennzeichen="B-XY 123", kategorie="Transporter"),
        RessourceIn(typ="maschine", name="Bagger B-1", kennzeichen="INV-4471"),
    ],
    ids=["fahrzeug", "maschine"],
)
async def test_anlegen_mit_echter_session(session, daten):
    service = PlanungStammdatenService(session)
    # Der Audit-Eintrag braucht die Postgres-Spalten JSONB/INET, die SQLite nicht anlegen kann.
    service.audit = MagicMock()
    service.audit.log = AsyncMock()

    ressource = await service.ressource_anlegen(tenant_id=uuid4(), user_id=uuid4(), data=daten)

    assert ressource.id is not None
    assert ressource.qualifikationen == []
    assert ressource.benoetigte_qualifikation is None
    assert service.audit.log.await_count == 1
