"""Baut den Dienst zusammen: MCP-Werkzeuge, OAuth und Login-Seite."""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response

from card_manager import login_page
from card_manager.auth import LoginExpired, LoginLocked, SingleUserProvider, WrongPassword
from card_manager.config import Settings
from card_manager.db import Database

VERSION = version("card-manager")


def create_app(settings: Settings, clock: Callable[[], float] = time.time) -> Starlette:
    db = Database(settings.db_path)
    with db.transaction() as con:
        con.execute("INSERT INTO server_starts VALUES (?)", (datetime.now(UTC).isoformat(timespec="seconds"),))

    provider = SingleUserProvider(settings, db, clock)
    server = MCPServer(
        "Card Manager",
        version=VERSION,
        instructions="Magic-Sammlung und Decks. Bisher gibt es nur das Testwerkzeug ping.",
        auth_server_provider=provider,
        auth=AuthSettings(
            issuer_url=settings.public_url,
            resource_server_url=settings.mcp_url,
            validate_token_resource=True,
            client_registration_options=ClientRegistrationOptions(enabled=True),
            revocation_options=RevocationOptions(enabled=True),
        ),
    )

    @server.tool()
    def ping() -> dict[str, str | int]:
        """Prüft die Verbindung zum Card Manager. Ändert nichts."""
        with db.transaction() as con:
            row = con.execute("SELECT COUNT(*) AS n, MIN(started_at) AS first FROM server_starts").fetchone()
        return {"status": "ok", "version": VERSION, "starts": row["n"], "daten_seit": row["first"]}

    @server.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> Response:
        with db.transaction() as con:
            con.execute("SELECT 1")
        return JSONResponse({"status": "ok"})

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

    return server.streamable_http_app(
        # Ohne Sitzungen im Speicher übersteht die Verbindung ein neues Deployment.
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=[settings.host],
            allowed_origins=[settings.public_url, "https://claude.ai", "https://claude.com"],
        ),
    )


def from_env() -> Starlette:
    return create_app(Settings.from_env())
