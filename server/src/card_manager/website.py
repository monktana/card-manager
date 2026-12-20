"""Liefert die gebaute Weboberfläche aus (Ordner `web/dist`, siehe Dockerfile)."""

import gzip
import mimetypes
from dataclasses import dataclass
from pathlib import Path

from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

TEXT = {".html", ".js", ".css", ".svg", ".json", ".txt", ".webmanifest"}
# Adressen des Servers. Fehlt dort etwas, ist das ein 404 und keine Seite der Weboberfläche.
SERVER_PATHS = ("api", "mcp", ".well-known", "authorize", "token", "register", "revoke", "login", "health", "assets")
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
    "img-src 'self' data: https://cards.scryfall.io https://svgs.scryfall.io; connect-src 'self'; "
    "manifest-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    # Scryfall soll beim Laden der Bilder die Domain nicht erfahren.
    "Referrer-Policy": "same-origin",
    "X-Robots-Tag": "noindex",
}


@dataclass(frozen=True)
class _File:
    body: bytes
    packed: bytes | None
    media_type: str


def route(folder: Path) -> Route:
    """Eine Route für alles, was keine andere Route hat. Sie muss als letzte stehen."""
    files = {path.relative_to(folder).as_posix(): _load(path) for path in folder.rglob("*") if path.is_file()}
    if "index.html" not in files:
        raise RuntimeError(f"In {folder} fehlt die gebaute Weboberfläche (index.html).")

    async def serve(request: Request) -> Response:
        name = request.path_params["path"]
        file = files.get(name)
        if file is None:
            if name.split("/")[0] in SERVER_PATHS:
                return PlainTextResponse("Nicht gefunden.", 404)
            # Adressen wie /decks/aang kennt nur die Weboberfläche selbst.
            name, file = "index.html", files["index.html"]
        # Namen unter assets/ enthalten einen Hash ihres Inhalts und ändern sich mit ihm.
        cache = "public, max-age=31536000, immutable" if name.startswith("assets/") else "no-cache"
        headers = HEADERS | {"Cache-Control": cache, "Vary": "Accept-Encoding"}
        if file.packed and "gzip" in request.headers.get("accept-encoding", ""):
            return Response(file.packed, 200, headers | {"Content-Encoding": "gzip"}, file.media_type)
        return Response(file.body, 200, headers, file.media_type)

    return Route("/{path:path}", serve, methods=["GET"])


def _load(path: Path) -> _File:
    body = path.read_bytes()
    media_type = "font/woff2" if path.suffix == ".woff2" else mimetypes.guess_type(path.name)[0]
    packed = gzip.compress(body, 9) if path.suffix in TEXT else None
    return _File(body, packed, media_type or "application/octet-stream")
