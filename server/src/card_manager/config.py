"""Einstellungen aus Umgebungsvariablen. Die Domain steht nirgends sonst im Code."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

# Nur hierhin darf ein Login weiterleiten. Das hält fremde Clients draußen, obwohl sich
# bei der dynamischen Registrierung jeder anmelden kann.
CLAUDE_REDIRECTS = (
    "https://claude.ai/api/mcp/auth_callback",
    "https://claude.com/api/mcp/auth_callback",
)
MIN_PASSWORD_LENGTH = 16
MIN_TOKEN_LENGTH = 32


class ConfigError(Exception):
    pass


def db_path_from(env: Mapping[str, str] = os.environ) -> Path:
    return Path(env.get("DB_PATH", "card-manager.db"))


def backup_dir_from(env: Mapping[str, str] = os.environ) -> Path:
    return Path(env["BACKUP_DIR"]) if env.get("BACKUP_DIR") else db_path_from(env).parent / "backups"


@dataclass(frozen=True)
class Settings:
    public_url: str
    login_password: str = field(repr=False)
    db_path: Path
    redirect_uris: tuple[str, ...] = CLAUDE_REDIRECTS
    app_token: str | None = field(default=None, repr=False)
    # Die gebaute Weboberfläche. Ohne Ordner gibt es nur API und MCP.
    web_dir: Path | None = None

    def __post_init__(self) -> None:
        url = urlparse(self.public_url)
        local = url.hostname in ("localhost", "127.0.0.1")
        if not url.hostname or url.scheme not in ("http", "https") or (url.scheme == "http" and not local):
            raise ConfigError("PUBLIC_URL muss mit https:// beginnen (http:// nur für localhost).")
        if url.path or url.query or url.fragment:
            raise ConfigError("PUBLIC_URL darf nur aus Schema und Domain bestehen, ohne Pfad.")
        if len(self.login_password) < MIN_PASSWORD_LENGTH:
            raise ConfigError(f"LOGIN_PASSWORD braucht mindestens {MIN_PASSWORD_LENGTH} Zeichen.")
        if self.app_token is not None and len(self.app_token) < MIN_TOKEN_LENGTH:
            raise ConfigError(f"APP_TOKEN braucht mindestens {MIN_TOKEN_LENGTH} Zeichen.")

    @property
    def host(self) -> str:
        return urlparse(self.public_url).netloc

    @property
    def mcp_url(self) -> str:
        return self.public_url + "/mcp"

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        missing = [name for name in ("PUBLIC_URL", "LOGIN_PASSWORD") if not env.get(name)]
        if missing:
            raise ConfigError("Umgebungsvariable fehlt: " + ", ".join(missing))
        return cls(
            public_url=env["PUBLIC_URL"].rstrip("/"),
            login_password=env["LOGIN_PASSWORD"],
            db_path=db_path_from(env),
            app_token=env.get("APP_TOKEN") or None,
            web_dir=Path(env["WEB_DIR"]) if env.get("WEB_DIR") else None,
        )
