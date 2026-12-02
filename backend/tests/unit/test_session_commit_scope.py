"""The user session commits before the response is sent.

FastAPI ends a `yield` dependency after the response by default (scope "request"). The session
commits when the dependency ends, so a client could receive 200 and read the old row before the
commit: "Confirm all" showed an item as unconfirmed that the server had saved (CI, v1.4.1).
"""

from fastapi.routing import APIRoute

from app.core.db import get_user_session
from app.main import create_app


def _session_scopes(dependant, out: list) -> None:
    for d in dependant.dependencies:
        if d.call is get_user_session:
            out.append(d.scope)
        _session_scopes(d, out)


def _api_routes(routes) -> list[APIRoute]:
    """Routes, including those of included routers (wrapped in recent FastAPI versions)."""
    out = []
    for r in routes:
        if isinstance(r, APIRoute):
            out.append(r)
        elif hasattr(r, "original_router"):
            out += _api_routes(r.original_router.routes)
    return out


def test_every_route_commits_before_responding() -> None:
    routes = _api_routes(create_app().routes)
    assert len(routes) > 20  # the walk really reaches the API
    wrong = []
    for route in routes:
        if True:
            scopes: list = []
            _session_scopes(route.dependant, scopes)
            if any(s != "function" for s in scopes):
                wrong.append(f"{sorted(route.methods)} {route.path}")
    assert not wrong, "user session must use scope='function': " + ", ".join(wrong)
