"""Die lesenden Werkzeuge."""

import asyncio
import json
import re

import pytest
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from card_manager import analysis, carddb, queries, scryfall, tools
from card_manager.db import Database
from card_manager.names import CardNames, CardsMissing, UnknownCard
from card_manager.queries import BadRequest, Filter, NotFound


def card(oid, name, lang="en", number="1", **extra):
    return {
        "id": f"{oid}-{lang}-{number}", "oracle_id": oid, "lang": lang, "name": name, "layout": "normal",
        "set": "tst", "set_name": "Test", "collector_number": number, "rarity": "rare", "released_at": "2021-01-01",
        "cmc": 0, "colors": [], "color_identity": [], "legalities": {"commander": "legal"}, **extra,
    }


CARDS = [
    card("dain", "Dáin Ironfoot", mana_cost="{2}{R}", cmc=3, type_line="Legendary Creature — Dwarf Warrior",
         colors=["R"], color_identity=["R"], oracle_text="Draw a card.", prices={"eur": "2.50"}),
    card("dain", "Dáin Ironfoot", lang="de", printed_name="Dáin Eisenfuß", printed_text="Ziehe eine Karte."),
    card("boros", "Boros Charm", mana_cost="{R}{W}", cmc=2, type_line="Instant", colors=["R", "W"],
         color_identity=["R", "W"], number="2", prices={"eur": "1.00", "eur_foil": "9.00"}),
    card("counter", "Counterspell", mana_cost="{U}{U}", cmc=2, type_line="Instant", colors=["U"],
         color_identity=["U"], number="3"),
    card("ring", "Sol Ring", mana_cost="{1}", cmc=1, type_line="Artifact", produced_mana=["C"], number="4",
         prices={"eur": "1.50"}),
    card("mountain", "Mountain", type_line="Basic Land — Mountain", color_identity=["R"], produced_mana=["R"],
         number="5"),
    card("fetch", "Fabled Passage", type_line="Land", number="6"),
    card("fire", "Fire // Ice", layout="split", cmc=4, type_line="Instant // Instant", color_identity=["R", "U"],
         colors=["R", "U"], number="7", card_faces=[
             {"name": "Fire", "mana_cost": "{1}{R}", "type_line": "Instant", "oracle_text": "Fire deals 2 damage."},
             {"name": "Ice", "mana_cost": "{1}{U}", "type_line": "Instant", "oracle_text": "Tap target permanent."}]),
    card("dwarf-token", "Dwarf", layout="token", type_line="Token Creature — Dwarf", colors=["R"], power="1",
         toughness="1", number="8"),
    card("maker", "Dwarf Maker", mana_cost="{X}{R}", cmc=1, type_line="Artifact Creature — Dwarf", colors=["R"],
         color_identity=["R"], number="9",
         all_parts=[{"id": "dwarf-token-en-8", "component": "token", "name": "Dwarf", "type_line": "Token"}]),
    card("ring-token", "Sol Ring", layout="token", type_line="Token", number="10"),
]


@pytest.fixture
def db(tmp_path):
    db = Database(tmp_path / "test.db")
    carddb.build(db.cards_path, "heute", CARDS, [
        {"oracle_id": "dain", "published_at": "2020-01-01", "comment": "Ein Ruling."},
    ])
    with db.transaction() as con:
        con.executemany("INSERT INTO locations VALUES (?, ?, ?)", [
            (1, "deck", "zwerge"), (2, "bulk", "Box 1"), (3, "deck", "blau"),
        ])
        entry = "INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at) VALUES (?,?,?,?,?,?,?,?)"
        con.executemany(entry, [
            ("dain-de-1", "dain", "Dáin Ironfoot", 0, 0, 1, 1, "2026-01-01"),
            ("mountain-en-5", "mountain", "Mountain", 0, 0, 1, 4, "2026-01-01"),
            ("mountain-en-5", "mountain", "Mountain", 0, 0, 2, 3, "2026-01-01"),
            ("ring-en-4", "ring", "Sol Ring", 0, 0, 2, 1, "2026-03-01"),
            ("ring-en-4", "ring", "Sol Ring", 0, 1, None, 2, "2026-02-01"),
            ("boros-en-2", "boros", "Boros Charm", 1, 0, None, 1, "2026-01-01"),
            ("counter-en-3", "counter", "Counterspell", 0, 0, 3, 1, "2026-01-01"),
        ])
        con.executemany("INSERT INTO decklists VALUES (?, ?, ?, 'heute')", [
            (1, "zwerge", 1), (2, "idee", None), (3, "blau", 3),
        ])
        line = "INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, category, quantity) VALUES (?,?,?,?,?,?)"
        con.executemany(line, [
            (1, "dain", "Dáin Ironfoot", "commander", None, 1),
            (1, "mountain", "Mountain", "deck", "Lands", 4),
            (1, "ring", "Sol Ring", "kandidaten", None, 1),
            (2, "ring", "Sol Ring", "deck", "Ramp", 1),
            (2, "counter", "Counterspell", "deck", None, 1),
            (2, "fire", "Fire // Ice", "deck", None, 1),
            (2, "mountain", "Mountain", "deck", "Lands", 5),
            (3, "counter", "Counterspell", "deck", None, 1),
        ])
        con.executemany("INSERT INTO changelog (decklist_id, at, author, text) VALUES (1, ?, 'Claude', ?)",
                        [("gestern", "alt"), ("heute", "neu")])
    return db


@pytest.fixture
def names(db):
    return CardNames(db)


def found(db, **filter):
    return [c["name"] for c in queries.search_collection(db, Filter(**filter))["karten"]]


# --- Namen ---


@pytest.mark.parametrize("name", ["Dáin Ironfoot", "dain ironfoot", "  DAIN   Ironfoot ", "Dáin Eisenfuß", "dain eisenfuss"])
def test_karte_ueber_jeden_namen(names, name):
    assert names.resolve(name) == "dain"


def test_karte_ueber_eine_seite(names):
    assert names.resolve("Ice") == names.resolve("Fire // Ice") == "fire"


def test_token_verdecken_keine_karten(names):
    assert names.resolve("Sol Ring") == "ring"
    with pytest.raises(UnknownCard):
        names.resolve("Dwarf")


def test_unbekannte_karte_nennt_aehnliche(names):
    with pytest.raises(UnknownCard, match="Boros Charm"):
        names.resolve("charm")


def test_neue_kartendaten_werden_bemerkt(db, names):
    names.resolve("Sol Ring")
    carddb.build(db.cards_path, "morgen", [*CARDS, card("neu", "Neue Karte", number="99")], [])
    assert names.resolve("Neue Karte") == "neu"


def test_ohne_kartendaten_gibt_es_einen_hinweis(tmp_path):
    empty = Database(tmp_path / "leer.db")
    with pytest.raises(CardsMissing):
        CardNames(empty).resolve("Sol Ring")
    with pytest.raises(CardsMissing):
        queries.search_collection(empty, Filter())


# --- Sammlung ---


@pytest.mark.parametrize("filter,expected", [
    ({"name": "eisen"}, ["Dáin Ironfoot"]),
    ({"name": "dain"}, ["Dáin Ironfoot"]),
    ({"text": "draw a CARD"}, ["Dáin Ironfoot"]),
    ({"type": "dwarf creature"}, ["Dáin Ironfoot"]),
    ({"identity": "R"}, ["Dáin Ironfoot", "Mountain", "Sol Ring"]),
    ({"identity": "RW", "identity_mode": "genau"}, ["Boros Charm"]),
    ({"identity": "R", "identity_mode": "enthält"}, ["Boros Charm", "Dáin Ironfoot", "Mountain"]),
    ({"identity": "C"}, ["Sol Ring"]),
    ({"colors": "r"}, ["Boros Charm", "Dáin Ironfoot"]),
    ({"colors": "C"}, ["Mountain", "Sol Ring"]),
    ({"min_value": 2, "max_value": 2}, ["Boros Charm", "Counterspell"]),
    ({"location": "box"}, ["Mountain", "Sol Ring"]),
    ({"location": "ohne lagerort"}, ["Boros Charm", "Sol Ring"]),
    ({"location": "deck"}, ["Counterspell", "Dáin Ironfoot", "Mountain"]),
    ({"only_free": True}, ["Boros Charm", "Mountain", "Sol Ring"]),
    ({"foil": True}, ["Boros Charm"]),
    ({"proxy": True}, ["Sol Ring"]),
    ({"lang": "DE"}, ["Dáin Ironfoot"]),
    ({"min_price": 2}, ["Boros Charm", "Dáin Ironfoot"]),
    ({"max_price": 2}, ["Sol Ring"]),
    ({"rarity": "mythic"}, []),
    ({"set_code": "TST", "type": "Basic Land"}, ["Mountain"]),
])
def test_filter(db, filter, expected):
    assert found(db, **filter) == expected


def test_unbekannte_farbe(db):
    with pytest.raises(BadRequest):
        found(db, identity="XY")


def test_besitz_und_exemplare(db):
    [ring] = queries.search_collection(db, Filter(name="sol ring", proxy=False))["karten"]
    assert ring["besitz"] == {"gesamt": 3, "frei": 1, "davon_proxies": 2, "frei_proxies": 2}
    assert ring["exemplare"] == [{"anzahl": 1, "lagerort": "Bulk: Box 1", "druck": "TST 4 en", "eur": 1.5}]


def test_preise(db):
    prices = {c["name"]: [e.get("eur") for e in c["exemplare"]] for c in queries.search_collection(db, Filter())["karten"]}
    assert prices["Dáin Ironfoot"] == [2.5], "deutscher Druck nimmt den englischen Preis"
    assert prices["Boros Charm"] == [9.0], "Foil nimmt den Foil-Preis"
    assert prices["Sol Ring"] == [1.5, None], "Proxies sind nichts wert"


@pytest.mark.parametrize("sort,first", [
    ("name", "Boros Charm"), ("preis", "Boros Charm"), ("manawert", "Mountain"), ("hinzugefügt", "Sol Ring"),
])
def test_sortierung(db, sort, first):
    assert queries.search_collection(db, Filter(), sort)["karten"][0]["name"] == first


def test_blaettern(db):
    first = queries.search_collection(db, Filter(), limit=3)
    rest = queries.search_collection(db, Filter(), limit=3, offset=first["weiter_mit_ab"])
    assert len(first["karten"]) + len(rest["karten"]) == first["karten_gefunden"] == 5
    assert "weiter_mit_ab" not in rest


# --- Karten ---


def test_karte_lesen(db, names):
    result = queries.read_card(db, names, "Dain Eisenfuß", rulings=True)
    assert result["text"] == "Draw a card."
    assert result["deutsch"] == {"name": "Dáin Eisenfuß", "text": "Ziehe eine Karte."}
    assert result["rulings"] == ["2020-01-01: Ein Ruling."]
    assert result["in_decklisten"] == [{"deck": "zwerge", "bereich": "commander", "anzahl": 1}]
    assert result["besitz"]["frei"] == 0


def test_karte_mit_zwei_seiten(db, names):
    result = queries.read_card(db, names, "Ice")
    assert [face["name"] for face in result["seiten"]] == ["Fire", "Ice"]
    assert result["besitz"]["gesamt"] == 0


# --- Decklisten ---


def test_decklisten(db):
    decks = {d["name"]: d for d in queries.list_decklists(db)}
    assert decks["zwerge"] == {
        "name": "zwerge", "gebaut": True, "commander": ["Dáin Ironfoot"], "karten": 5, "kandidaten": 1,
        "fehlende_karten": 0,
    }
    assert decks["idee"]["gebaut"] is False


def test_fehlende_karten(db):
    missing = {m["name"]: m for m in queries.read_decklist(db, "idee")["fehlende_karten"]}
    assert missing["Sol Ring"]["umzustecken"] == 1 and "zu_beschaffen" not in missing["Sol Ring"]
    assert missing["Counterspell"] == {
        "name": "Counterspell", "fehlt": 1, "zu_beschaffen": 1, "nur_in_anderen_decks": ["Deck: blau"],
    }
    assert missing["Fire // Ice"] == {"name": "Fire // Ice", "fehlt": 1, "zu_beschaffen": 1}
    assert (missing["Mountain"]["umzustecken"], missing["Mountain"]["zu_beschaffen"]) == (3, 2)


def test_abweichung_vom_lagerort(db):
    with db.transaction() as con:
        con.execute("UPDATE decklist_lines SET quantity = 2 WHERE decklist_id = 1 AND oracle_id = 'mountain'")
        con.execute("DELETE FROM decklist_lines WHERE decklist_id = 1 AND oracle_id = 'dain'")
    result = queries.read_decklist(db, "Zwerge")
    assert result["ueberzaehlig_im_lagerort"] == [
        {"name": "Dáin Ironfoot", "anzahl": 1}, {"name": "Mountain", "anzahl": 2},
    ]
    assert len(result["hinweise"]) == 2


def test_kandidaten_zeigen_den_besitz(db):
    [ring] = queries.read_decklist(db, "zwerge")["kandidaten"]
    assert ring["besitz"]["frei"] == 1


def test_deck_wird_auch_unvollstaendig_gefunden(db):
    assert queries.read_decklist(db, "ide")["name"] == "idee"
    with pytest.raises(NotFound, match="blau, idee, zwerge"):
        queries.read_decklist(db, "e")


def test_protokoll_neuestes_zuerst(db):
    assert [c["was"] for c in queries.changelog(db, "zwerge")] == ["neu", "alt"]


# --- Auswertung ---


def test_auswertung_ohne_kandidaten(db, names):
    result = queries.analyse(db, names, "zwerge", [], [])
    assert (result["karten"], result["lands"], result["nichtlands"]) == (5, 4, 1)
    assert result["durchschnittlicher_manawert"] == 3
    assert result["farben"]["Rot"] == {"farbsymbole": 1, "lands": 4, "nichtland_quellen": []}
    assert result["kategorien"] == {"Lands": 4, "ohne Kategorie": 1}


def test_tausch_durchrechnen(db, names):
    result = queries.analyse(db, names, "zwerge", ["Mountain", "Mountain"], ["Sol Ring", "Fabled Passage"])
    assert (result["karten"], result["lands"]) == (5, 3)
    assert result["farben"]["Farblos"]["nichtland_quellen"] == ["Sol Ring"]
    assert result["lands_ohne_eigenes_mana"] == ["Fabled Passage"]
    assert queries.analyse(db, names, "zwerge", [], [])["lands"] == 4, "das Deck bleibt unverändert"


def test_mehr_herausnehmen_als_da_ist(db, names):
    with pytest.raises(BadRequest):
        queries.analyse(db, names, "zwerge", ["Dáin Ironfoot", "Dáin Ironfoot"], [])


def test_token(db, names):
    result = queries.analyse(db, names, "zwerge", [], ["Dwarf Maker"], with_tokens=True)
    assert result["token"] == [{
        "token": "Dwarf", "staerke": "1/1", "farben": "R", "typ": "Token Creature — Dwarf", "text": "",
        "karten": ["Dwarf Maker"],
    }]


@pytest.mark.parametrize("data,value,cost", [
    ({"cmc": 3.0, "mana_cost": "{X}{2}{R}"}, 3, "{X}{2}{R}"),
    ({"layout": "split", "cmc": 5, "faces": [{"mana_cost": "{1}{R}"}, {"mana_cost": "{2}{U}"}]}, 2, "{1}{R}{2}{U}"),
    ({"layout": "adventure", "cmc": 4, "faces": [{"mana_cost": "{3}{G}"}, {"mana_cost": "{G}"}]}, 4, "{3}{G}{G}"),
    ({"layout": "transform", "cmc": 2, "faces": [{"mana_cost": "{1}{B}"}, {"mana_cost": ""}]}, 2, "{1}{B}"),
])
def test_manawert_und_kosten(data, value, cost):
    assert (analysis.mana_value(data), analysis.mana_cost(data)) == (value, cost)


def test_farbsymbole():
    assert analysis.color_symbols("{2/W}{W/U}{B/P}{X}{3}{C}") == {"W": 2, "U": 1, "B": 1}


# --- Werkzeuge ---


@pytest.fixture
def server(db):
    server = MCPServer("test")
    tools.register(server, db)
    return server


def call(server, name, **arguments):
    result = asyncio.run(server.call_tool(name, arguments))
    content = result.content if hasattr(result, "content") else result
    return json.loads(content[0].text)


def test_alle_werkzeuge_nur_lesend_und_fuer_claude_gueltig(server):
    listed = asyncio.run(server.list_tools())
    assert {tool.name for tool in listed} == {
        "sammlung_suchen", "karte_lesen", "karten_suchen", "decklisten_auflisten", "deckliste_lesen", "auswertung",
        "aenderungsprotokoll",
    }
    for tool in listed:
        assert tool.annotations.read_only_hint is True
        for key in (tool.name, *tool.input_schema["properties"]):
            assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", key), key


def test_werkzeuge_antworten(server):
    assert call(server, "sammlung_suchen", typ="Dwarf", farbidentitaet="R")["karten_gefunden"] == 1
    assert len(call(server, "decklisten_auflisten")) == 3
    assert call(server, "auswertung", deck="zwerge")["karten"] == 5
    assert call(server, "aenderungsprotokoll", deck="zwerge", limit=1)[0]["was"] == "neu"
    both = call(server, "karte_lesen", namen=["Sol Ring", "Gibtsnicht"])
    assert both[0]["name"] == "Sol Ring" and "nicht gefunden" in both[1]["fehler"]


def test_fehler_kommen_verstaendlich_an(server):
    with pytest.raises(ToolError, match="Es gibt: blau, idee, zwerge"):
        call(server, "deckliste_lesen", deck="weg")


def test_scryfall_suche_zeigt_den_besitz(server, monkeypatch):
    page = {"total_cards": 2, "data": [CARDS[4], CARDS[6]], "warnings": ["Achtung"]}
    monkeypatch.setattr(scryfall, "_get", lambda url: page)
    result = call(server, "karten_suchen", suche="t:artifact")
    assert result["gefunden"] == 2 and result["warnungen"] == ["Achtung"]
    assert [c["besitz"]["gesamt"] for c in result["karten"]] == [3, 0]


def test_scryfall_nicht_erreichbar(server, monkeypatch):
    def offline(url):
        raise TimeoutError

    monkeypatch.setattr(scryfall, "_get", offline)
    with pytest.raises(ToolError, match="nicht erreichbar"):
        call(server, "karten_suchen", suche="x")
