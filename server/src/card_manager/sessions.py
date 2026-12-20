"""Anmeldung der Weboberfläche: ein Passwort, danach ein Sitzungs-Cookie.

Das Cookie ist für JavaScript unsichtbar und gilt nur für diese Domain. In der Datenbank steht nur ein
Hash, in den das Passwort eingeht: Ein neues Passwort beendet alle Sitzungen.
"""

import hashlib
import hmac
import secrets
import time
from collections.abc import Callable

from starlette.requests import Request
from starlette.responses import Response

from card_manager.auth import PasswordGate
from card_manager.config import Settings
from card_manager.db import Database

SESSION_SECONDS = 90 * 24 * 60 * 60
# Verlängert wird höchstens einmal am Tag, sonst schriebe jede Anfrage in die Datenbank.
RENEW_SECONDS = 24 * 60 * 60


class WebSessions:
    def __init__(self, settings: Settings, db: Database, clock: Callable[[], float] = time.time):
        self._settings = settings
        self._db = db
        self._clock = clock
        self._gate = PasswordGate(settings.login_password, clock)
        self._secure = settings.public_url.startswith("https://")
        # __Host- nimmt der Browser nur über HTTPS an und nie für oder von Subdomains.
        self._cookie = "__Host-sitzung" if self._secure else "sitzung"

    def log_in(self, password: str, response: Response) -> None:
        self._gate.check(password)
        token, now = secrets.token_urlsafe(32), self._clock()
        with self._db.transaction() as con:
            con.execute("DELETE FROM web_sessions WHERE expires_at < ?", (now,))
            con.execute("INSERT INTO web_sessions VALUES (?, ?, ?)", (self._hash(token), now, now + SESSION_SECONDS))
        self._set(response, token)

    def log_out(self, request: Request, response: Response) -> None:
        with self._db.transaction() as con:
            con.execute("DELETE FROM web_sessions WHERE token_hash = ?", (self._hash(self._token(request)),))
        response.delete_cookie(self._cookie, path="/", secure=self._secure, httponly=True, samesite="strict")

    def valid(self, request: Request) -> bool:
        token = self._token(request)
        if not token:
            return False
        with self._db.transaction() as con:
            return con.execute(
                "SELECT 1 FROM web_sessions WHERE token_hash = ? AND expires_at >= ?", (self._hash(token), self._clock())
            ).fetchone() is not None

    def renew(self, request: Request, response: Response) -> None:
        """Verlängert eine benutzte Sitzung wieder auf die volle Dauer."""
        token, now = self._token(request), self._clock()
        with self._db.transaction() as con:
            renewed = con.execute(
                "UPDATE web_sessions SET expires_at = ? WHERE token_hash = ? AND expires_at BETWEEN ? AND ?",
                (now + SESSION_SECONDS, self._hash(token), now, now + SESSION_SECONDS - RENEW_SECONDS),
            )
        if renewed.rowcount:
            self._set(response, token)

    def same_origin(self, request: Request) -> bool:
        """Schreibende Anfragen müssen von der eigenen Seite kommen. Browser schicken den Origin immer mit."""
        return request.headers.get("origin") == self._settings.public_url

    def _token(self, request: Request) -> str:
        return request.cookies.get(self._cookie, "")

    def _hash(self, token: str) -> str:
        return hmac.new(self._settings.login_password.encode(), token.encode(), hashlib.sha256).hexdigest()

    def _set(self, response: Response, token: str) -> None:
        response.set_cookie(
            self._cookie, token, max_age=SESSION_SECONDS, path="/", secure=self._secure, httponly=True, samesite="strict"
        )
