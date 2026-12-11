"""Die Login-Seite, auf der der Nutzer eine Verbindung bestätigt."""

import html
from collections.abc import Iterable
from urllib.parse import urlparse

from starlette.responses import HTMLResponse

PAGE = """<!doctype html>
<html lang="de">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Card Manager: Anmelden</title>
<style>
  :root {{ color-scheme: light dark; font: 17px/1.5 system-ui, sans-serif; }}
  main {{ max-width: 22rem; margin: 15vh auto 0; padding: 0 1.25rem; }}
  h1 {{ font-size: 1.4rem; line-height: 1.25; }}
  label, input, button {{ display: block; width: 100%; box-sizing: border-box; font: inherit; }}
  input, button {{ padding: .7rem; margin: .4rem 0 1rem; border-radius: .5rem; border: 1px solid #888; }}
  button {{ background: #1d5fd1; color: #fff; border: 0; cursor: pointer; }}
  [role=alert] {{ border-left: 4px solid #d33; padding-left: .75rem; }}
</style>
<main>
<h1>Card Manager mit Claude verbinden</h1>
{body}
</main>
</html>"""

FORM = """<p>Melde dich nur an, wenn du die Verbindung gerade selbst in Claude gestartet hast.</p>
{alert}
<form method="post" action="/login">
<input type="hidden" name="id" value="{login_id}">
<label for="password">Passwort</label>
<input id="password" name="password" type="password" autocomplete="current-password" required autofocus>
<button>Verbinden</button>
</form>"""


def _headers(redirect_uris: Iterable[str]) -> dict[str, str]:
    # form-action gilt auch für die Weiterleitung nach dem Absenden, darum steht Claude dabei.
    origins = sorted({f"{u.scheme}://{u.netloc}" for u in map(urlparse, redirect_uris)})
    return {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
        f"frame-ancestors 'none'; form-action 'self' {' '.join(origins)}",
    }


def form(login_id: str, redirect_uris: Iterable[str], error: str | None = None, status: int = 200) -> HTMLResponse:
    alert = f'<p role="alert">{html.escape(error)}</p>' if error else ""
    body = FORM.format(alert=alert, login_id=html.escape(login_id, quote=True))
    return HTMLResponse(PAGE.format(body=body), status, _headers(redirect_uris))


def message(text: str, redirect_uris: Iterable[str], status: int) -> HTMLResponse:
    body = f'<p role="alert">{html.escape(text)}</p>'
    return HTMLResponse(PAGE.format(body=body), status, _headers(redirect_uris))
