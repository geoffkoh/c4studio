"""Which host names the server answers to."""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

#: How a browser on this machine names a server on its loopback interface.
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _host_name(value: str) -> str:
    """The name in a ``Host`` header or an ``Origin``, without its port."""
    try:
        return urlsplit(value if "://" in value else f"//{value}").hostname or ""
    except ValueError:
        return ""


class HostGuard:
    """Refuse requests that were not addressed to this machine by name.

    The Studio has no login: listening only on the loopback interface is
    what keeps others out. A web page can get past that by pointing its own
    host name at 127.0.0.1 (DNS rebinding), after which the browser lets it
    read and write files here as if it were the Studio. The browser still
    sends the page's own name, so checking it is enough (PP-347).
    """

    def __init__(self, app: ASGIApp, allowed: frozenset[str]) -> None:
        self._app = app
        self._allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and not self._accepts(Headers(scope=scope)):
            response = JSONResponse(
                {
                    "detail": "This server answers only at "
                    f"{', '.join(sorted(self._allowed))}. Start it with --host "
                    "to serve another name."
                },
                status_code=403,
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)

    def _accepts(self, headers: Headers) -> bool:
        origin = headers.get("origin")
        return _host_name(headers.get("host", "")) in self._allowed and (
            origin is None or _host_name(origin) in self._allowed
        )


def allowed_hosts(host: str) -> frozenset[str] | None:
    """The names a server bound to ``host`` answers to; ``None`` for any.

    Bound to the loopback interface, only this machine's own names. Bound
    to anything else it was exposed on purpose, under names it cannot know.
    """
    if host in LOOPBACK_HOSTS or host.startswith("127."):
        return LOOPBACK_HOSTS | {host}
    return None
