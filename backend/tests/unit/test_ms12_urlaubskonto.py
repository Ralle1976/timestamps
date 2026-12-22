"""
Unit-Tests MS 12: Urlaubskonto-Engine (pure Teile).

Deckt ab: anteiliger Anspruch (§3 BUrlG: 1/12 je voller
Beschäftigungsmonat, kaufmännische Rundung), Standard-Verfallsdatum
(§7 BUrlG: 31.03.) und Arbeitstage-Zuschnitt über den tenant-Kontext.
DB-abhängige Pfade (konto_stand, verbrauchte_tage) laufen in den
Router-/Integrations-Tests. Die Zeitraum-Regel der Kollisionsprüfung
(#120) ist hier mit einem DB-Doppel geprüft.
"""
import uuid
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app.core.auth import get_current_tenant_id, get_current_user
from app.core.limiter import limiter, rate_limit_exceeded_handler
from app.core.middleware import tenant_context_middleware
from app.db.database import get_db
from app.routers import urlaubskonten as urlaub_router
from app.routers import urlaubskonten_abfragen as abfragen_router
from app.services.auth_service import build_token_pair
from app.services.urlaubskonto_engine import (
    anteiliger_anspruch,
    arbeitstage_im_zeitraum,
    standard_verfallen_am,
)
from app.services.urlaubskonto_service import kollisionen_pruefen

TENANT = uuid.uuid4()
USER_ID = uuid.uuid4()


class _LeeresResultat:
    """Abfrage-Antwort ohne Zeilen."""

    def scalars(self):
        return self

    def all(self):
        return []

    def scalar_one_or_none(self):
        return None


class _Db:
    """Zählt die Abfragen: eine abgelehnte Eingabe darf keine stellen."""

    def __init__(self):
        self.abfragen = 0
        self.commit = AsyncMock()

    async def execute(self, _stmt):
        self.abfragen += 1
        return _LeeresResultat()


def _client(db) -> TestClient:
    user = SimpleNamespace(
        user_id=USER_ID,
        tenant_id=TENANT,
        email="mitarbeiter@demo.local",
        role="mitarbeiter",
        mitarbeiter=SimpleNamespace(id=USER_ID, rolle="mitarbeiter"),
    )
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
    app.middleware("http")(tenant_context_middleware)
    app.include_router(abfragen_router.router, prefix="/api/v1")
    app.include_router(urlaub_router.router, prefix="/api/v1")

    async def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_current_tenant_id] = lambda: TENANT
    token = build_token_pair(
        SimpleNamespace(
            id=USER_ID,
            tenant_id=TENANT,
            email=user.email,
            rolle="mitarbeiter",
            token_version=0,
        )
    )["access_token"]
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


async def test_kollisionen_umgekehrt_raises():
    with pytest.raises(ValueError, match="^bis liegt vor von$"):
        await kollisionen_pruefen(
            _Db(), TENANT, USER_ID, date(2026, 12, 22), date(2026, 12, 14)
        )


async def test_kollisionen_gleicher_tag_ist_gueltig():
    db = _Db()
    assert await kollisionen_pruefen(
        db, TENANT, USER_ID, date(2026, 12, 14), date(2026, 12, 14)
    ) == []
    # Kolonne und Urlaubskonto (Vertreter, #215) werden gelesen, danach ist Schluss.
    assert db.abfragen == 2


@pytest.mark.parametrize(
    "pfad",
    ["/api/v1/urlaubskonten/kollisionen", "/api/v1/urlaubskonten/matrix"],
)
def test_zeitraum_routen_antworten_gleich(pfad):
    """#120: dieselbe Eingabe, dieselbe Antwort auf beiden Routen."""
    db = _Db()
    antwort = _client(db).get(pfad, params={"von": "2026-12-22", "bis": "2026-12-14"})

    assert antwort.status_code == 400
    assert antwort.json() == {"detail": "bis liegt vor von"}
    assert db.abfragen == 0


def test_kollisionen_route_gibt_liste():
    db = _Db()
    antwort = _client(db).get(
        "/api/v1/urlaubskonten/kollisionen", params={"von": "2026-12-14", "bis": "2026-12-18"}
    )

    assert antwort.status_code == 200
    assert antwort.json() == []


def test_ganzjahres_anspruch_ohne_datums_bedingungen():
    assert anteiliger_anspruch(Decimal(30), 2026) == Decimal("30.0")


def test_eintritt_1_juli_halber_anspruch():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 7, 1)) == Decimal("15.0")


def test_austritt_30_juni_halber_anspruch():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 1, 1), date(2026, 6, 30)) == Decimal("15.0")


def test_eintritt_mitten_im_monat_rest_monate():
    # 15.07.-Eintritt: Juli zählt nicht, Aug-Dez = 5 Monate -> 30 * 5/12 = 12.5
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 7, 15)) == Decimal("12.5")


def test_nur_voll_monate_zaehlen():
    # 01.04.-20.05.: nur April ist ein voller Monat -> 24 * 1/12 = 2.0
    assert anteiliger_anspruch(Decimal(24), 2026, date(2026, 4, 1), date(2026, 5, 20)) == Decimal("2.0")


def test_eintritt_vor_dem_jahr_zaehlt_voll():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2025, 3, 1)) == Decimal("30.0")


def test_invertiertes_fenster_gibt_null():
    assert anteiliger_anspruch(Decimal(30), 2026, date(2026, 3, 1), date(2025, 1, 1)) == Decimal("0.0")


def test_rundung_kaufmaennisch_halb_auf():
    # 21 Tage * 3/12 = 5.25 -> kaufmännisch 5.3
    assert anteiliger_anspruch(Decimal(21), 2026, date(2026, 4, 1), date(2026, 6, 30)) == Decimal("5.3")


def test_standard_verfallen_am_31_märz_folgejahr():
    assert standard_verfallen_am(2026) == date(2027, 3, 31)


def test_arbeitstage_im_zeitraum_mit_kontext():
    from app.services.feiertagskalender import feiertage_fuer_jahr
    kontext = {
        "arbeitstage_set": frozenset({0, 1, 2, 3, 4}),
        "feiertage": feiertage_fuer_jahr("de-by", 2026),
        "betriebsferien": [],
    }
    assert arbeitstage_im_zeitraum(
        date(2026, 12, 21), date(2026, 12, 24), kontext
    ) == Decimal("3.5")


def test_urlaubskonto_update_schema_rejects_null_pflichtfelder_und_invertierten_zeitraum():
    import pytest
    from pydantic import ValidationError
    from app.schemas.urlaubskonto import UrlaubskontoUpdateRequest

    with pytest.raises(ValidationError):
        UrlaubskontoUpdateRequest(jahresanspruch_tage=None)
    with pytest.raises(ValidationError):
        UrlaubskontoUpdateRequest(uebertrag_tage=None)
    with pytest.raises(ValidationError):
        UrlaubskontoUpdateRequest(verfallen_am=None)
    with pytest.raises(ValidationError):
        UrlaubskontoUpdateRequest(
            eintrittsdatum=date(2026, 6, 1),
            austrittsdatum=date(2026, 5, 31),
        )

    valid = UrlaubskontoUpdateRequest(
        eintrittsdatum=None,
        austrittsdatum=date(2026, 12, 31),
        vertreter_id=None,
        uebertrag_tage=Decimal("4.5"),
    )
    assert valid.uebertrag_tage == Decimal("4.5")


async def test_konto_aktualisieren_prueft_partielle_datumsplausibilitaet():
    from unittest.mock import AsyncMock, MagicMock
    from uuid import uuid4
    import pytest
    from app.models.urlaubskonto import Urlaubskonto
    from app.services.urlaubskonto_service import konto_aktualisieren

    konto = Urlaubskonto(
        id=uuid4(),
        tenant_id=uuid4(),
        user_id=uuid4(),
        jahr=2026,
        jahresanspruch_tage=Decimal("30.0"),
        uebertrag_tage=Decimal("2.0"),
        eintrittsdatum=date(2026, 4, 1),
        austrittsdatum=None,
        verfallen_am=date(2027, 3, 31),
    )
    res = MagicMock()
    res.scalar_one_or_none.return_value = konto
    db = MagicMock()
    db.execute = AsyncMock(return_value=res)
    db.flush = AsyncMock()

    with pytest.raises(ValueError, match="austrittsdatum"):
        await konto_aktualisieren(
            db, konto.tenant_id, konto.id, austrittsdatum=date(2026, 3, 15)
        )

    vertreter = uuid4()
    updated = await konto_aktualisieren(
        db,
        konto.tenant_id,
        konto.id,
        austrittsdatum=date(2026, 10, 31),
        vertreter_id=vertreter,
        uebertrag_tage=Decimal("5.0"),
    )
    assert updated is konto
    assert updated.austrittsdatum == date(2026, 10, 31)
    assert updated.vertreter_id == vertreter
    assert updated.uebertrag_tage == Decimal("5.0")