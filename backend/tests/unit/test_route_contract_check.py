"""The comparison behind ``scripts/route_contract.py --check``: a handler that
only moved inside the module family passes, every other difference fails."""
from scripts.route_contract import _pruefen

FAMILIE = "app.routers.urlaubskonten"
META = {"operationen": 2, "pfade": 1, "openapi_bytes": 10, "openapi_sha256": "abc"}


def _dump(endpoint, *, globals_=None, status=200, helfer=None):
    op = {
        "nr": 0,
        "method": "GET",
        "path": "/api/v1/urlaubskonten/me",
        "name": "get_mein_konto",
        "endpoint": endpoint,
        "status_code": status,
        "response_model": "KontoMitStandResponse",
        "tags": ["Urlaubskonten"],
        "guards": ["get_current_user", "get_current_tenant_id", "get_db"],
        "security": [{"HTTPBearer": []}],
        "globals": {"_konto_mit_stand": f"{FAMILIE}._konto_mit_stand", "HTTPException": "fastapi.HTTPException"},
    }
    op["globals"].update(globals_ or {})
    return ([op], helfer, dict(META))


def _ohne_ausgabe(capsys):
    capsys.readouterr()


def test_verschiebung_in_der_familie_besteht(capsys):
    vor = _dump(f"{FAMILIE}.get_mein_konto")
    nach = _dump(
        f"{FAMILIE}_abfragen.get_mein_konto",
        globals_={"_konto_mit_stand": f"{FAMILIE}_common._konto_mit_stand"},
        helfer={f"{FAMILIE}_common._konto_mit_stand": {}},
    )
    vor = (vor[0], {f"{FAMILIE}._konto_mit_stand": {}}, dict(vor[2]))

    assert _pruefen(vor, nach, FAMILIE) == []

    assert "verschoben  GET /api/v1/urlaubskonten/me" in capsys.readouterr().out


def test_geaenderter_statuscode_fails(capsys):
    fehler = _pruefen(_dump(f"{FAMILIE}.get_mein_konto"), _dump(f"{FAMILIE}.get_mein_konto", status=201), FAMILIE)

    assert fehler == ["GET /api/v1/urlaubskonten/me: status_code 200 -> 201"]


def test_anderes_binding_hinter_demselben_namen_failt(capsys):
    """A helper name that now resolves to a service is not a move."""
    vor = _dump(f"{FAMILIE}.get_mein_konto")
    nach = _dump(f"{FAMILIE}.get_mein_konto", globals_={"_konto_mit_stand": "app.services.urlaubskonto_service.x"})

    fehler = _pruefen(vor, nach, FAMILIE)

    assert fehler == [
        "GET /api/v1/urlaubskonten/me: global _konto_mit_stand "
        f"{FAMILIE}._konto_mit_stand -> app.services.urlaubskonto_service.x"
    ]


def test_verschobener_handler_ausserhalb_der_familie_failt(capsys):
    fehler = _pruefen(_dump(f"{FAMILIE}.get_mein_konto"), _dump("app.routers.zeitbuchungen.get_mein_konto"), FAMILIE)

    assert fehler == [
        f"GET /api/v1/urlaubskonten/me: endpoint {FAMILIE}.get_mein_konto -> app.routers.zeitbuchungen.get_mein_konto"
    ]


def test_andere_openapi_summe_failt():
    vor = _dump(f"{FAMILIE}.get_mein_konto")
    vor[2]["openapi_sha256"] = "anders"

    assert _pruefen(vor, _dump(f"{FAMILIE}.get_mein_konto"), FAMILIE) == ["Metadaten weichen ab"]


def test_operation_gekommen_oder_verloren_failt():
    vor = _dump(f"{FAMILIE}.get_mein_konto")
    nach = _dump(f"{FAMILIE}.get_mein_konto")
    nach[0].append({**nach[0][0], "nr": 1, "path": "/api/v1/urlaubskonten/neu"})

    assert _pruefen(vor, nach, FAMILIE) == ["Operationen gekommen oder verloren"]


def test_helfer_gekommen_oder_verloren_failt():
    vor = _dump(f"{FAMILIE}.get_mein_konto", helfer={f"{FAMILIE}._konto_mit_stand": {}})
    nach = _dump(f"{FAMILIE}.get_mein_konto", helfer={f"{FAMILIE}._konto_mit_stand": {}, f"{FAMILIE}._neu": {}})

    assert _pruefen(vor, nach, FAMILIE) == ["Helfer gekommen oder verloren: ['_neu']"]
