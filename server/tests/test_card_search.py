"""Suche der Weboberfläche nach Karten, Commandern und Druckversionen."""

import pytest
from starlette.testclient import TestClient

from card_manager import card_search, carddb
from card_manager.app import create_app
from card_manager.db import Database
from card_manager.names import CardNames, search_key
from conftest import card
from test_web import TOKEN, URL, settings


@pytest.fixture
def api(db):
    return TestClient(create_app(settings(db)), base_url=URL, headers={"Authorization": f"Bearer {TOKEN}"})


def found(db, text, **options):
    return [c["name"] for c in card_search.by_name(db, CardNames(db), text, **options)["karten"]]


def test_findet_englisch_und_deutsch_ohne_akzente_und_satzzeichen(db):
    assert found(db, "dain") == ["Dáin Ironfoot"]
    assert found(db, "eisenfuss") == ["Dáin Ironfoot"]
    assert found(db, "fire ice") == ["Fire // Ice"]
    assert found(db, "  ") == []
    assert found(db, "gibtesnicht") == []


def test_spielsteine_gehoeren_nicht_dazu(db):
    assert found(db, "dwarf") == ["Dwarf Maker"]
    assert found(db, "sol ring") == ["Sol Ring"]


def test_suchschluessel_wie_im_web():
    assert search_key("Dáin's Forge") == "dains forge"
    assert search_key("Aang’s  Straße") == "aangs strasse"
    assert search_key("Æther-Vial") == "aether vial"


def test_beste_treffer_zuerst(tmp_path):
    db = Database(tmp_path / "x.db")
    cards = ["Spellbolt", "Great Bolt", "Boltwave", "Bolt"]
    carddb.build(db.cards_path, "heute", [card(n, n, type_line="Instant", number=str(i)) for i, n in enumerate(cards)], [])
    assert found(db, "bolt") == ["Bolt", "Boltwave", "Great Bolt", "Spellbolt"]


def test_hoechstens_sechzig_treffer(tmp_path):
    db = Database(tmp_path / "x.db")
    carddb.build(db.cards_path, "heute", [card(f"n{i}", f"Karte {i}", number=str(i)) for i in range(61)], [])
    result = card_search.by_name(db, CardNames(db), "karte")
    assert (len(result["karten"]), result["mehr"]) == (60, True)


def test_druckversionen_neueste_zuerst_und_direkt_buchbar(tmp_path):
    db = Database(tmp_path / "x.db")
    carddb.build(db.cards_path, "heute", [
        card("ring", "Sol Ring", number="9", released_at="2020-01-01"),
        card("ring", "Sol Ring", number="10", released_at="2022-01-01"),
        card("ring", "Sol Ring", lang="de", number="10", released_at="2022-01-01", printed_name="Sonnenring"),
        card("ring", "Sol Ring", lang="ja", number="10", released_at="2022-01-01"),
    ], [], frozenset({"ring-ja-10"}))
    api = TestClient(create_app(settings(db)), base_url=URL, headers={"Authorization": f"Bearer {TOKEN}"})
    prints = api.get("/api/suche/drucke", params={"oracle_id": "ring"}).json()["drucke"]
    assert [p["scryfall_id"] for p in prints] == ["ring-en-10", "ring-de-10", "ring-en-9"]
    body = {"lagerort": {"art": "bulk", "name": "Box 1"}, "herkunft": "manuell",
            "karten": [{"druck": prints[1], "foil": False, "proxy": False, "anzahl": 2}]}
    answer = api.post("/api/scan", json=body, headers={"Idempotency-Key": "k" * 10})
    assert answer.status_code == 200
    assert answer.json()["stand"]["eintraege"][0]["printed_name"] == "Sonnenring"


def test_endpunkte(api):
    assert api.get("/api/suche/karten", params={"name": "Sol"}).json() == {"mehr": False, "karten": [{
        "oracle_id": "ring", "name": "Sol Ring", "kosten": "{1}", "typ": "Artifact", "manawert": 1,
        "farbidentitaet": "C", "name_de": None, "bild": None,
    }]}
    names = [c["name"] for c in api.get("/api/suche/commander", params={"name": "d"}).json()["karten"]]
    assert names == ["Dáin Ironfoot"]
    assert api.get("/api/suche/drucke", params={"oracle_id": "fehlt"}).json() == {"drucke": []}
    assert api.get("/api/suche/karten", params={"name": "x" * 201}).status_code == 400


def test_suche_braucht_anmeldung(db):
    api = TestClient(create_app(settings(db)), base_url=URL)
    for path in ("karten", "commander", "drucke"):
        assert api.get(f"/api/suche/{path}").status_code == 401


def test_ohne_kartendaten_eine_klare_meldung(tmp_path):
    api = TestClient(create_app(settings(Database(tmp_path / "leer.db"))), base_url=URL, headers={"Authorization": f"Bearer {TOKEN}"})
    answer = api.get("/api/suche/karten", params={"name": "Sol"})
    assert answer.status_code == 503
    assert "Kartendaten" in answer.json()["fehler"]


@pytest.mark.parametrize(("expected", "fields"), [
    (True, {"type_line": "Legendary Creature — Dwarf"}),
    (False, {"type_line": "Creature — Dwarf"}),
    (False, {"type_line": "Legendary Creature — Dwarf", "commander_legal": "banned"}),
    (False, {"type_line": "Legendary Planeswalker — Jace", "oracle_text": "Draw."}),
    (True, {"type_line": "Legendary Planeswalker — Teferi", "oracle_text": "Teferi can be your commander."}),
    (True, {"type_line": "Legendary Planeswalker — Grist", "oracle_text":
            "As long as Grist isn't on the battlefield, it's a 1/1 Insect creature in addition to its other types."}),
    (True, {"type_line": "Legendary Artifact — Vehicle", "power": "5"}),
    (True, {"type_line": "Legendary Artifact — Spacecraft", "power": "5"}),
    (False, {"type_line": "Legendary Artifact — Spacecraft"}),
    (True, {"type_line": "Legendary Enchantment — Background"}),
    (False, {"type_line": "Legendary Artifact"}),
    # Es zählt nur die Vorderseite.
    (True, {"type_line": "Legendary Creature — God // Land", "faces": [
        {"type_line": "Legendary Creature — God"}, {"type_line": "Land"}]}),
    (False, {"type_line": "Creature — Human // Legendary Creature — Angel", "faces": [
        {"type_line": "Creature — Human"}, {"type_line": "Legendary Creature — Angel"}]}),
    (False, {"type_line": "Legendary Creature — Angel", "parts": [{"component": "meld_result", "name": "X"}]}),
    (True, {"type_line": "Legendary Creature — Angel", "parts": [{"component": "meld_result", "name": "Y"}]}),
])
def test_wer_commander_sein_kann(expected, fields):
    assert card_search.can_be_commander({"name": "X", "commander_legal": "legal"} | fields) is expected
