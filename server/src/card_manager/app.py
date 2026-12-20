"""Baut den Dienst zusammen: MCP-Werkzeuge, OAuth und Login-Seite."""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp_types import ToolAnnotations
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response

from card_manager import api, backup, jobs, login_page, tools, website
from card_manager.auth import LoginExpired, LoginLocked, SingleUserProvider, WrongPassword
from card_manager.config import Settings, backup_dir_from
from card_manager.db import Database
from card_manager.sessions import WebSessions

VERSION = version("card-manager")


def create_app(
    settings: Settings, clock: Callable[[], float] = time.time, backup_dir: Path | None = None
) -> Starlette:
    db = Database(settings.db_path, backup_dir)
    with db.transaction() as con:
        con.execute("INSERT INTO server_starts VALUES (?)", (datetime.now(UTC).isoformat(timespec="seconds"),))

    provider = SingleUserProvider(settings, db, clock)
    server = MCPServer(
        "Card Manager",
        version=VERSION,
        instructions=tools.INSTRUCTIONS,
        auth_server_provider=provider,
        auth=AuthSettings(
            issuer_url=settings.public_url,
            resource_server_url=settings.mcp_url,
            validate_token_resource=True,
            client_registration_options=ClientRegistrationOptions(enabled=True),
            revocation_options=RevocationOptions(enabled=True),
        ),
    )

    tools.register(server, db)

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def ping() -> dict[str, str | int]:
        """Prüft die Verbindung zum Card Manager. Ändert nichts."""
        with db.transaction() as con:
            starts = con.execute("SELECT COUNT(*) FROM server_starts").fetchone()[0]
            owned = con.execute("SELECT COALESCE(SUM(quantity), 0) FROM entries").fetchone()[0]
            decks = con.execute("SELECT COUNT(*) FROM decklists").fetchone()[0]
            cards_at = con.execute("SELECT value FROM cards.meta WHERE key = 'updated_at'").fetchone()
        newest = backup.newest(backup_dir) if backup_dir else None
        return {
            "status": "ok",
            "version": VERSION,
            "starts": starts,
            "karten_in_der_sammlung": owned,
            "decklisten": decks,
            "scryfall_stand": cards_at[0] if cards_at else "noch nicht geladen",
            "letztes_backup": newest.name if newest else "keines",
        }

    @server.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> Response:
        with db.transaction() as con:
            con.execute("SELECT 1")
        return JSONResponse({"status": "ok"})

    for path, method, handle in api.routes(db, settings.app_token, WebSessions(settings, db, clock)):
        server.custom_route(path, methods=[method])(handle)

    expired = "Diese Anmeldung ist abgelaufen. Starte die Verbindung in Claude noch einmal."

    @server.custom_route("/login", methods=["GET"])
    async def show_login(request: Request) -> Response:
        login_id = request.query_params.get("id", "")
        if not provider.login_pending(login_id):
            return login_page.message(expired, settings.redirect_uris, 400)
        return login_page.form(login_id, settings.redirect_uris)

    @server.custom_route("/login", methods=["POST"])
    async def submit_login(request: Request) -> Response:
        async with request.form(max_files=0, max_fields=2) as data:
            login_id, password = str(data.get("id", "")), str(data.get("password", ""))
        try:
            target = provider.complete_login(login_id, password)
        except LoginExpired:
            return login_page.message(expired, settings.redirect_uris, 400)
        except LoginLocked:
            text = "Zu viele Fehlversuche. Warte 15 Minuten."
            return login_page.form(login_id, settings.redirect_uris, text, 429)
        except WrongPassword:
            return login_page.form(login_id, settings.redirect_uris, "Das Passwort stimmt nicht.", 401)
        return RedirectResponse(target, 302, {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    app = server.streamable_http_app(
        # Ohne Sitzungen im Speicher übersteht die Verbindung ein neues Deployment.
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=[settings.host],
            allowed_origins=[settings.public_url, "https://claude.ai", "https://claude.com"],
        ),
    )
    if settings.web_dir:
        app.router.routes.append(website.route(settings.web_dir))
    return app


def from_env() -> Starlette:
    settings = Settings.from_env()
    backup_dir = backup_dir_from()
    app = create_app(settings, backup_dir=backup_dir)
    jobs.start(settings.db_path, backup_dir)
    return app
