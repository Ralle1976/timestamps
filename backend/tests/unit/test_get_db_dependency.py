"""The signature of the get_db dependency is a contract: FastAPI reads it.

The tenant binding (#282) hangs in get_db; the request reaches it through the
type annotation of its only parameter.
"""
import inspect

from starlette.requests import Request

from app.db.database import get_db


def test_get_db_takes_the_request_by_annotation():
    parameters = inspect.signature(get_db).parameters
    assert list(parameters) == ["request"]
    assert parameters["request"].annotation is Request
