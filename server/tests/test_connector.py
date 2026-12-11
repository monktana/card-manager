"""Der ganze Weg, den Claude geht: registrieren, anmelden, Werkzeug aufrufen."""

import base64
import hashlib
import json
from urllib.parse import parse_qs, urlparse

import pytest
from starlette.testclient import TestClient

from card_manager import auth
from card_manager.app import create_app
from card_manager.config import ConfigError, Settings

URL = "https://cards.example.test"
PASSWORD = "ein-langes-testpasswort"
CALLBACK = "https://claude.ai/api/mcp/auth_callback"
VERIFIER = "v" * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")


class Clock:
    now = 1_900_000_000.0  # in der Zukunft, weil das SDK Abläufe zusätzlich gegen die echte Uhr prüft

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def settings(tmp_path):
    return Settings(public_url=URL, login_password=PASSWORD, db_path=tmp_path / "test.db")


def serve(settings, clock):
    return TestClient(create_app(settings, clock), base_url=URL, follow_redirects=False)


@pytest.fixture
def client(settings, clock):
    with serve(settings, clock) as c:
        yield c


def register(c, redirect=CALLBACK):
    return c.post("/register", json={"client_name": "Claude", "redirect_uris": [redirect]})


def start_login(c, registered, **extra):
    r = c.get("/authorize", params={
        "response_type": "code", "client_id": registered["client_id"], "redirect_uri": CALLBACK,
        "code_challenge": CHALLENGE, "code_challenge_method": "S256", "state": "s1",
        "resource": URL + "/mcp", **extra,
    })
    assert r.status_code == 302, r.text
    return r.headers["location"]


def login(c, location, password=PASSWORD):
    login_id = parse_qs(urlparse(location).query)["id"][0]
    return c.post("/login", data={"id": login_id, "password": password})


def token(c, registered, **data):
    credentials = {"client_id": registered["client_id"], "client_secret": registered["client_secret"]}
    return c.post("/token", data=credentials | data)


def redeem(c, registered, code, verifier=VERIFIER):
    return token(c, registered, grant_type="authorization_code", code=code, redirect_uri=CALLBACK,
                 code_verifier=verifier)


def get_code(c, registered):
    r = login(c, start_login(c, registered))
    assert r.status_code == 302, r.text
    return parse_qs(urlparse(r.headers["location"]).query)["code"][0]


def connect(c):
    registered = register(c).json()
    r = redeem(c, registered, get_code(c, registered))
    assert r.status_code == 200, r.text
    return registered, r.json()


def ping(c, access_token=None, **headers):
    headers |= {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    return c.post("/mcp", headers=headers, json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "ping", "arguments": {}},
    })


def ping_result(r):
    assert r.status_code == 200, r.text
    result = r.json()["result"]
    assert not result.get("isError"), result
    return json.loads(result["content"][0]["text"])


def test_ohne_anmeldung_kein_zugriff(client):
    r = ping(client)
    assert r.status_code == 401
    assert URL + "/.well-known/oauth-protected-resource/mcp" in r.headers["www-authenticate"]
    assert ping(client, "erfunden").status_code == 401


def test_metadaten_nennen_die_eingestellte_domain(client):
    resource = client.get("/.well-known/oauth-protected-resource/mcp").json()
    assert resource["resource"] == URL + "/mcp"
    assert resource["authorization_servers"] == [URL]
    server = client.get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == URL
    assert server["registration_endpoint"] == URL + "/register"


def test_nach_der_anmeldung_antwortet_ping(client):
    _, tokens = connect(client)
    assert ping_result(ping(client, tokens["access_token"]))["status"] == "ok"


def test_state_kommt_zu_claude_zurueck(client):
    r = login(client, start_login(client, register(client).json()))
    target = urlparse(r.headers["location"])
    assert f"{target.scheme}://{target.netloc}{target.path}" == CALLBACK
    assert parse_qs(target.query)["state"] == ["s1"]


@pytest.mark.parametrize("uri", [
    "https://evil.example/callback",
    "https://claude.ai.evil.example/api/mcp/auth_callback",
    "https://claude.ai/anderer/pfad",
])
def test_fremde_weiterleitung_wird_abgelehnt(client, uri):
    r = register(client, uri)
    assert r.status_code == 400
    assert r.json()["error"] == "invalid_redirect_uri"


def test_fremde_ressource_wird_abgelehnt(client):
    location = start_login(client, register(client).json(), resource="https://woanders.example/mcp")
    assert "error=invalid_target" in location


def test_falsches_passwort_und_sperre(client, clock):
    registered = register(client).json()
    location = start_login(client, registered)
    for _ in range(auth.MAX_FAILURES):
        assert login(client, location, "falsch").status_code == 401
    assert login(client, location).status_code == 429
    clock.now += auth.LOCK_SECONDS + 1
    assert login(client, start_login(client, registered)).status_code == 302


def test_login_seite(client):
    r = client.get(start_login(client, register(client).json()))
    assert r.status_code == 200
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_login_laeuft_ab(client, clock):
    location = start_login(client, register(client).json())
    clock.now += auth.LOGIN_SECONDS + 1
    assert client.get(location).status_code == 400
    assert login(client, location).status_code == 400


def test_code_gilt_nur_einmal(client):
    registered = register(client).json()
    code = get_code(client, registered)
    assert redeem(client, registered, code).status_code == 200
    assert redeem(client, registered, code).status_code == 400


def test_code_braucht_den_richtigen_verifier(client):
    registered = register(client).json()
    assert redeem(client, registered, get_code(client, registered), "x" * 64).status_code == 400


def test_code_gilt_nur_fuer_seinen_client(client):
    code = get_code(client, register(client).json())
    assert redeem(client, register(client).json(), code).status_code == 400


def test_erneuern(client, clock):
    registered, first = connect(client)

    def refresh():
        return token(client, registered, grant_type="refresh_token", refresh_token=first["refresh_token"])

    renewed = refresh()
    assert renewed.status_code == 200, renewed.text
    assert ping(client, renewed.json()["access_token"]).status_code == 200
    clock.now += auth.REFRESH_GRACE_SECONDS - 1
    assert refresh().status_code == 200, "eine kurze Wiederholung muss gehen"
    clock.now += 2
    assert refresh().status_code == 400


def test_zugriff_laeuft_ab(client, clock):
    _, tokens = connect(client)
    clock.now += auth.ACCESS_SECONDS + 1
    assert ping(client, tokens["access_token"]).status_code == 401


def test_trennen_macht_tokens_ungueltig(client):
    registered, tokens = connect(client)
    r = client.post("/revoke", data={
        "client_id": registered["client_id"], "client_secret": registered["client_secret"],
        "token": tokens["access_token"],
    })
    assert r.status_code == 200, r.text
    assert ping(client, tokens["access_token"]).status_code == 401


def test_verbindung_uebersteht_neustart(settings, clock):
    with serve(settings, clock) as c:
        _, tokens = connect(c)
    with serve(settings, clock) as c:
        assert ping_result(ping(c, tokens["access_token"]))["starts"] == 2


def test_geheimnisse_stehen_nicht_in_der_datenbank(client, settings):
    _, tokens = connect(client)
    raw = b"".join(p.read_bytes() for p in settings.db_path.parent.iterdir())
    for secret in (tokens["access_token"], tokens["refresh_token"], PASSWORD):
        assert secret.encode() not in raw


def test_fremder_hostname_wird_abgelehnt(client):
    _, tokens = connect(client)
    assert ping(client, tokens["access_token"], Host="woanders.example").status_code == 421


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("env", [
    {},
    {"PUBLIC_URL": URL},
    {"PUBLIC_URL": "http://cards.example.test", "LOGIN_PASSWORD": PASSWORD},
    {"PUBLIC_URL": URL + "/pfad", "LOGIN_PASSWORD": PASSWORD},
    {"PUBLIC_URL": URL, "LOGIN_PASSWORD": "kurz"},
])
def test_falsche_einstellungen_verhindern_den_start(env):
    with pytest.raises(ConfigError):
        Settings.from_env(env)
