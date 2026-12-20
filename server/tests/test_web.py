"""Anmeldung der Weboberfläche, Urheber „Web“, Export und das Ausliefern der Seiten."""

import uuid
from datetime import date

import pytest
from starlette.testclient import TestClient

from card_manager import auth, collection_import, export, journal, queries, sessions
from card_manager.app import create_app
from card_manager.config import Settings
from test_connector import Clock

URL = "https://cards.example.test"
PASSWORD = "ein-langes-testpasswort"
TOKEN = "t" * 40


@pytest.fixture
def clock():
    return Clock()


def settings(db, **extra):
    return Settings(**({"public_url": URL, "login_password": PASSWORD, "db_path": db.path, "app_token": TOKEN} | extra))


def browser(db, clock, **extra):
    return TestClient(create_app(settings(db, **extra), clock), base_url=URL, headers={"Origin": URL})


@pytest.fixture
def web(db, clock):
    return browser(db, clock)


def login(client, password=PASSWORD, **headers):
    return client.post("/api/anmelden", json={"passwort": password}, headers=headers)


def rename(client, **headers):
    headers = {"Idempotency-Key": str(uuid.uuid4())} | headers
    body = {"id": 2, "art": "bulk", "name": "Kiste"}
    return client.post("/api/lagerort/aendern", json=body, headers=headers)


# --- Anmeldung ---


def test_erst_anmelden_dann_lesen(web):
    assert web.get("/api/stand").status_code == 401
    answer = login(web)
    assert answer.status_code == 204
    cookie = answer.headers["set-cookie"]
    assert cookie.startswith("__Host-sitzung=")
    for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/", f"Max-Age={sessions.SESSION_SECONDS}"):
        assert part in cookie
    assert web.get("/api/stand").status_code == 200


def test_abmelden_beendet_die_sitzung_auf_dem_server(web, db):
    login(web)
    stolen = dict(web.cookies)
    assert web.post("/api/abmelden").status_code == 204
    assert web.get("/api/stand").status_code == 401
    web.cookies.update(stolen)
    assert web.get("/api/stand").status_code == 401


def test_falsches_passwort_sperrt_nur_das_web(web, clock):
    for _ in range(auth.MAX_FAILURES):
        assert login(web, "falsch").status_code == 401
    assert login(web).status_code == 429
    clock.now += auth.LOCK_SECONDS + 1
    assert login(web).status_code == 204


def test_sperren_von_claude_und_web_sind_getrennt(clock):
    claude, web = auth.PasswordGate(PASSWORD, clock), auth.PasswordGate(PASSWORD, clock)
    for _ in range(auth.MAX_FAILURES):
        with pytest.raises(auth.WrongPassword):
            web.check("falsch")
    with pytest.raises(auth.LoginLocked):
        web.check(PASSWORD)
    claude.check(PASSWORD)


def test_sitzung_verlaengert_sich_bei_nutzung_und_laeuft_sonst_ab(web, clock):
    login(web)
    assert "set-cookie" not in web.get("/api/stand").headers
    clock.now += sessions.SESSION_SECONDS - 10
    assert "set-cookie" in web.get("/api/stand").headers
    clock.now += sessions.SESSION_SECONDS - 10
    assert web.get("/api/stand").status_code == 200
    clock.now += sessions.SESSION_SECONDS + 10
    assert web.get("/api/stand").status_code == 401


def test_sitzung_uebersteht_neustart_aber_kein_neues_passwort(web, db, clock):
    login(web)
    again = browser(db, clock)
    again.cookies.update(web.cookies)
    assert again.get("/api/stand").status_code == 200
    changed = browser(db, clock, login_password="ein-neues-testpasswort")
    changed.cookies.update(web.cookies)
    assert changed.get("/api/stand").status_code == 401


def test_cookie_steht_nicht_in_der_datenbank(web, db):
    login(web)
    [secret] = web.cookies.values()
    assert secret.encode() not in b"".join(p.read_bytes() for p in db.path.parent.iterdir() if p.is_file())


def test_fremde_seiten_koennen_nichts_ausloesen(web):
    evil = {"Origin": "https://evil.example"}
    assert login(web, **evil).status_code == 403
    login(web)
    assert rename(web, **evil).status_code == 403
    del web.headers["Origin"]
    assert rename(web).status_code == 403


def test_web_geht_auch_ohne_app_token(db, clock):
    web = browser(db, clock, app_token=None)
    login(web)
    assert web.get("/api/stand").status_code == 200


# --- Urheber ---


def test_buchungen_aus_dem_web_haben_den_urheber_web(web, db):
    login(web)
    assert rename(web).status_code == 200
    mountain = next(e for e in web.get("/api/stand").json()["stand"]["eintraege"] if e["name"] == "Mountain" and e["lagerort_id"] == 2)
    move = {"eintraege": [{"id": mountain["id"], "anzahl": 1}], "lagerort_id": 1}
    web.post("/api/verschieben", json=move, headers={"Idempotency-Key": str(uuid.uuid4())})
    assert [b["wer"] for b in journal.read(db, journal.Filter())["buchungen"]] == ["Web", "Web"]
    assert queries.changelog(db, "zwerge")[0]["wer"] == "Web"


def test_mit_token_bleibt_es_die_app(web, db):
    login(web)
    assert rename(web, Authorization=f"Bearer {TOKEN}").status_code == 200
    assert journal.read(db, journal.Filter())["buchungen"][0]["wer"] == "App"


# --- Export, dieselben Regeln wie in CollectionExportTest der App ---


def test_namen_datei(db):
    with db.transaction() as con:
        # Echte Karte im Lagerort Proxies, Proxy im Deck, dieselbe Druckversion auf Deutsch und als Foil.
        con.executemany(
            """INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, '2026-11-23T16:44:40.472+00:00')""",
            [("fetch-en-6", "fetch", "Fabled Passage", 0, 0, 4, 1), ("fire-en-7", "fire", "Fire // Ice", 0, 1, 1, 1),
             ("dain-en-1", "dain", "Dáin Ironfoot", 1, 0, 1, 2)],
        )
    assert export.names_file(db, date(2026, 11, 29)) == """\
# Sammlung (card-scanner), exportiert am 2026-11-29
# 17 Karten, davon 3 Proxies. Foil und Sprache stehen in sammlung.csv.

#! Deck: blau
1 Counterspell (TST) 3

#! Deck: zwerge
3 Dáin Ironfoot (TST) 1
4 Mountain (TST) 5

#! Deck: zwerge (Proxies)
1 Fire // Ice (TST) 7

#! Bulk: Box 1
3 Mountain (TST) 5
1 Sol Ring (TST) 4

#! Bulk: Ordner 1
1 Boros Charm (TST) 2

#! Bulk: Proxies (echte Karten)
1 Fabled Passage (TST) 6

#! Bulk: Proxies
2 Sol Ring (TST) 4
"""


def test_csv_hin_und_zurueck(db):
    with db.transaction() as con:
        con.execute("UPDATE entries SET name = 'Strange; \"Quoted\" Card', added_at = '2026-11-23T16:44:40+00:00' WHERE id = 1")
    text = export.csv_file(db)
    rows = collection_import.parse(text)
    assert len(rows) == 7 and sum(row.quantity for row in rows) == 13
    strange = next(row for row in rows if row.name.startswith("Strange"))
    assert (strange.name, strange.added_at) == ('Strange; "Quoted" Card', "2026-11-23T16:44:40Z")
    assert next(row for row in rows if row.oracle_id == "boros").foil
    assert text.splitlines()[0].split(";") == list(export.COLUMNS)


def test_export_als_download(web):
    assert web.get("/api/export/sammlung.csv").status_code == 401
    login(web)
    answer = web.get("/api/export/sammlung.txt")
    assert answer.headers["content-disposition"] == 'attachment; filename="sammlung.txt"'
    assert answer.headers["content-type"] == "text/plain; charset=utf-8" and "#! Deck: zwerge" in answer.text


# --- Seiten ---


@pytest.fixture
def site(db, clock, tmp_path):
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<!doctype html><title>Card Manager</title>")
    (folder / "assets" / "app-1234.js").write_text("console.log(1)")
    return browser(db, clock, web_dir=folder)


def test_seiten_der_weboberflaeche(site):
    for path in ("/", "/decks/zwerge", "/anmelden"):
        answer = site.get(path)
        assert answer.status_code == 200 and "Card Manager" in answer.text and answer.headers["cache-control"] == "no-cache"
        assert "script-src 'self'" in answer.headers["content-security-policy"]
    asset = site.get("/assets/app-1234.js")
    assert "immutable" in asset.headers["cache-control"] and asset.headers["content-type"].startswith("text/javascript")


def test_weboberflaeche_verdeckt_den_server_nicht(site):
    assert site.get("/health").json() == {"status": "ok"}
    assert site.get("/.well-known/oauth-authorization-server").json()["issuer"] == URL
    assert site.get("/api/stand").status_code == 401
    for missing in ("/api/quatsch", "/assets/alt.js", "/.well-known/quatsch", "/mcp/quatsch"):
        assert site.get(missing).status_code == 404, missing
    assert site.post("/mcp", json={}).status_code == 401


def test_kein_ausbruch_aus_dem_ordner(site, db):
    for path in ("/../test.db", "/%2e%2e/test.db", "/assets/..%2f..%2ftest.db"):
        assert "SQLite" not in site.get(path).text


def test_fehlende_weboberflaeche_faellt_beim_start_auf(db, clock, tmp_path):
    with pytest.raises(RuntimeError):
        browser(db, clock, web_dir=tmp_path / "leer")
