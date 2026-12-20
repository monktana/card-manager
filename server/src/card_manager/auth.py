"""OAuth für genau einen Nutzer.

Claude registriert sich selbst (dynamische Registrierung), der Nutzer bestätigt die Verbindung mit
einem Passwort. Tokens, Codes und Login-IDs stehen nur als Hash in der Datenbank.
"""

import hashlib
import hmac
import secrets
import sqlite3
import time
from collections.abc import Callable

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from card_manager.config import Settings
from card_manager.db import Database

LOGIN_SECONDS = 10 * 60
CODE_SECONDS = 5 * 60
ACCESS_SECONDS = 60 * 60
REFRESH_SECONDS = 90 * 24 * 60 * 60
# Geht die Antwort auf eine Erneuerung verloren, darf Claude sie kurz wiederholen.
REFRESH_GRACE_SECONDS = 60
# Registrierungen, die nie zu einer Verbindung geführt haben, werden danach gelöscht.
UNUSED_CLIENT_SECONDS = 24 * 60 * 60

MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60


class LoginExpired(Exception):
    pass


class LoginLocked(Exception):
    pass


class WrongPassword(Exception):
    pass


class PasswordGate:
    """Prüft das eine Passwort und sperrt nach zu vielen Fehlversuchen.

    Claude und die Weboberfläche haben je eine eigene Sperre, damit Fehlversuche auf der öffentlichen
    Login-Seite die Verbindung von Claude nicht blockieren. Gezählt wird für alle zusammen: Es gibt nur
    ein Passwort und einen Nutzer.
    """

    def __init__(self, password: str, clock: Callable[[], float]):
        self._password = password
        self._clock = clock
        self._failures: list[float] = []

    def check(self, password: str) -> None:
        now = self._clock()
        self._failures = [t for t in self._failures if t > now - LOCK_SECONDS]
        if len(self._failures) >= MAX_FAILURES:
            raise LoginLocked
        if not hmac.compare_digest(password.encode(), self._password.encode()):
            self._failures.append(now)
            raise WrongPassword
        self._failures.clear()


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class SingleUserProvider(OAuthAuthorizationServerProvider[AuthorizationCode, RefreshToken, AccessToken]):
    def __init__(self, settings: Settings, db: Database, clock: Callable[[], float] = time.time):
        self._settings = settings
        self._db = db
        self._clock = clock
        self._gate = PasswordGate(settings.login_password, clock)

    # --- Clients ---

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        with self._db.transaction() as con:
            row = con.execute("SELECT info FROM oauth_clients WHERE client_id = ?", (client_id,)).fetchone()
        return OAuthClientInformationFull.model_validate_json(row["info"]) if row else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        uris = [str(uri) for uri in client_info.redirect_uris or []]
        if not uris or any(uri not in self._settings.redirect_uris for uri in uris):
            raise RegistrationError("invalid_redirect_uri", "Diese Weiterleitungsadresse ist nicht erlaubt.")
        now = self._clock()
        with self._db.transaction() as con:
            con.execute(
                "DELETE FROM oauth_clients WHERE created_at < ? "
                "AND client_id NOT IN (SELECT client_id FROM oauth_tokens WHERE expires_at > ?)",
                (now - UNUSED_CLIENT_SECONDS, now),
            )
            con.execute(
                "INSERT INTO oauth_clients VALUES (?, ?, ?)",
                (client_info.client_id, client_info.model_dump_json(), now),
            )

    # --- Login ---

    async def authorize(self, client: OAuthClientInformationFull, params: AuthorizationParams) -> str:
        if params.resource is not None and params.resource.rstrip("/") != self._settings.mcp_url:
            raise AuthorizeError("invalid_target", "Unbekannte Ressource.")
        login_id = secrets.token_urlsafe(32)
        now = self._clock()
        with self._db.transaction() as con:
            for table in ("oauth_logins", "oauth_codes", "oauth_tokens"):
                con.execute(f"DELETE FROM {table} WHERE expires_at < ?", (now,))
            con.execute(
                "INSERT INTO oauth_logins VALUES (?, ?, ?, ?)",
                (_hash(login_id), client.client_id, params.model_dump_json(), now + LOGIN_SECONDS),
            )
        return f"{self._settings.public_url}/login?id={login_id}"

    def login_pending(self, login_id: str) -> bool:
        with self._db.transaction() as con:
            row = con.execute(
                "SELECT 1 FROM oauth_logins WHERE id_hash = ? AND expires_at >= ?", (_hash(login_id), self._clock())
            ).fetchone()
        return row is not None

    def complete_login(self, login_id: str, password: str) -> str:
        """Prüft das Passwort und gibt die Adresse zurück, zu der es weitergeht."""
        now = self._clock()
        if not self.login_pending(login_id):
            raise LoginExpired
        self._gate.check(password)

        code = secrets.token_urlsafe(32)
        with self._db.transaction() as con:
            row = con.execute(
                "DELETE FROM oauth_logins WHERE id_hash = ? RETURNING client_id, params", (_hash(login_id),)
            ).fetchone()
            if row is None:
                raise LoginExpired
            con.execute(
                "INSERT INTO oauth_codes VALUES (?, ?, ?, ?)",
                (_hash(code), row["client_id"], row["params"], now + CODE_SECONDS),
            )
        params = AuthorizationParams.model_validate_json(row["params"])
        return construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state)

    # --- Codes und Tokens ---

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        with self._db.transaction() as con:
            row = con.execute(
                "SELECT * FROM oauth_codes WHERE code_hash = ?", (_hash(authorization_code),)
            ).fetchone()
        if row is None:
            return None
        params = AuthorizationParams.model_validate_json(row["params"])
        return AuthorizationCode(
            code=authorization_code,
            scopes=params.scopes or [],
            expires_at=row["expires_at"],
            client_id=row["client_id"],
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self._settings.mcp_url,
        )

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        with self._db.transaction() as con:
            used = con.execute("DELETE FROM oauth_codes WHERE code_hash = ?", (_hash(authorization_code.code),))
            if used.rowcount != 1:
                raise TokenError("invalid_grant", "Der Code wurde schon verwendet.")
            return self._issue(con, client.client_id)

    async def load_refresh_token(self, client: OAuthClientInformationFull, refresh_token: str) -> RefreshToken | None:
        row = self._token("refresh", refresh_token)
        if row is None:
            return None
        return RefreshToken(
            token=refresh_token,
            client_id=row["client_id"],
            scopes=[],
            expires_at=int(row["expires_at"]),
            resource=row["resource"],
        )

    async def exchange_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        with self._db.transaction() as con:
            con.execute(
                "UPDATE oauth_tokens SET expires_at = MIN(expires_at, ?) WHERE token_hash = ?",
                (self._clock() + REFRESH_GRACE_SECONDS, _hash(refresh_token.token)),
            )
            return self._issue(con, client.client_id)

    async def load_access_token(self, token: str) -> AccessToken | None:
        row = self._token("access", token)
        if row is None:
            return None
        return AccessToken(
            token=token,
            client_id=row["client_id"],
            scopes=[],
            expires_at=int(row["expires_at"]),
            resource=row["resource"],
        )

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        with self._db.transaction() as con:
            con.execute("DELETE FROM oauth_tokens WHERE client_id = ?", (token.client_id,))

    def _token(self, kind: str, token: str) -> sqlite3.Row | None:
        with self._db.transaction() as con:
            return con.execute(
                "SELECT * FROM oauth_tokens WHERE token_hash = ? AND kind = ? AND expires_at >= ?",
                (_hash(token), kind, self._clock()),
            ).fetchone()

    def _issue(self, con: sqlite3.Connection, client_id: str) -> OAuthToken:
        now = self._clock()
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        for kind, token, seconds in (("access", access, ACCESS_SECONDS), ("refresh", refresh, REFRESH_SECONDS)):
            con.execute(
                "INSERT INTO oauth_tokens VALUES (?, ?, ?, ?, ?)",
                (_hash(token), kind, client_id, self._settings.mcp_url, now + seconds),
            )
        return OAuthToken(access_token=access, refresh_token=refresh, expires_in=ACCESS_SECONDS)
