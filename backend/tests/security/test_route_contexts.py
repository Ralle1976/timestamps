"""The operation reader the route guards rely on sees every operation the app
serves. A reader that returned nothing would turn every guard on top of it
into a passing check of an empty set."""
from app.main import app
from tests.route_contexts import operations


def test_liefert_jede_operation_der_openapi():
    """Every (method, path) of the OpenAPI schema is reported. Since FastAPI
    0.137 the included routers are no routes of the top level, so app.routes
    alone reports four operations instead of all."""
    gelesen = {(op.method, op.path) for op in operations(app)}
    schema = app.openapi()
    erwartet = {(methode.upper(), pfad) for pfad, methoden in schema["paths"].items() for methode in methoden}
    assert len(erwartet) > 400
    assert erwartet <= gelesen
