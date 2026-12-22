"""Operations of a FastAPI app or router, the same way across FastAPI versions.

From 0.137 on, ``include_router`` keeps the included router alive: ``app.routes``
holds ``_IncludedRouter`` entries, and a walk with ``isinstance(route, APIRoute)``
sees only the routes of the top level. ``iter_route_contexts`` yields the
flattened tree with the full path. Older versions only have the flat list.
"""
from collections.abc import Iterator
from typing import Any, NamedTuple

from fastapi.routing import APIRoute

try:
    from fastapi.routing import iter_route_contexts
except ImportError:  # FastAPI < 0.137
    iter_route_contexts = None


class Operation(NamedTuple):
    method: str
    path: str
    name: str
    endpoint: Any
    status_code: int
    response_model: Any
    tags: tuple
    guards: tuple


def _name(call) -> str:
    return getattr(call, "__qualname__", None) or type(call).__name__


def operations(target) -> Iterator[Operation]:
    """One Operation per method, in serving order. ``guards`` are the direct
    dependencies of the handler, in signature order."""
    if iter_route_contexts is None:
        entries = [r for r in target.routes if isinstance(r, APIRoute)]
    else:
        entries = [
            c for c in iter_route_contexts(target.routes) if isinstance(c.original_route, APIRoute)
        ]
    for entry in entries:
        guards = tuple(_name(d.call) for d in entry.dependant.dependencies)
        for method in sorted(entry.methods):
            yield Operation(
                method,
                entry.path_format,
                entry.name,
                entry.endpoint,
                entry.status_code or 200,
                entry.response_model,
                tuple(entry.tags),
                guards,
            )
