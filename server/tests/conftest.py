"""Gemeinsame Testdaten: drei Decks, eine Bulk-Box und ein paar Karten."""

import asyncio
import json

import pytest
from mcp.server.mcpserver import MCPServer

from card_manager import carddb, tools
from card_manager.db import Database
from card_manager.names import CardNames


def card(oid, name, lang="en", number="1", **extra):
    return {
        "id": f"{oid}-{lang}-{number}", "oracle_id": oid, "lang": lang, "name": name, "layout": "normal",
        "set": "tst", "set_name": "Test", "collector_number": number, "rarity": "rare", "released_at": "2021-01-01",
        "cmc": 0, "colors": [], "color_identity": [], "legalities": {"commander": "legal"}, **extra,
    }


CARDS = [
    card("dain", "Dáin Ironfoot", mana_cost="{2}{R}", cmc=3, type_line="Legendary Creature — Dwarf Warrior",
         colors=["R"], color_identity=["R"], oracle_text="Draw a card.", prices={"eur": "2.50"}, power="3", toughness="4"),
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
         toughness="1", number="8", image_uris={"normal": "https://img/dwarf.jpg"}),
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
        con.executemany("INSERT INTO locations (id, kind, name, container) VALUES (?, ?, ?, ?)", [
            (1, "deck", "zwerge", None), (2, "bulk", "Box 1", "box"), (3, "deck", "blau", None),
            (4, "bulk", "Proxies", "box"), (5, "bulk", "Ordner 1", "ordner"),
        ])
        entry = "INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at) VALUES (?,?,?,?,?,?,?,?)"
        con.executemany(entry, [
            ("dain-de-1", "dain", "Dáin Ironfoot", 0, 0, 1, 1, "2026-01-01"),
            ("mountain-en-5", "mountain", "Mountain", 0, 0, 1, 4, "2026-01-01"),
            ("mountain-en-5", "mountain", "Mountain", 0, 0, 2, 3, "2026-01-01"),
            ("ring-en-4", "ring", "Sol Ring", 0, 0, 2, 1, "2026-03-01"),
            ("ring-en-4", "ring", "Sol Ring", 0, 1, 4, 2, "2026-02-01"),
            ("boros-en-2", "boros", "Boros Charm", 1, 0, 5, 1, "2026-01-01"),
            ("counter-en-3", "counter", "Counterspell", 0, 0, 3, 1, "2026-01-01"),
        ])
        con.executemany("INSERT INTO decklists (id, name, location_id, created_at) VALUES (?, ?, ?, 'heute')", [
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


@pytest.fixture
def server(db):
    server = MCPServer("test")
    tools.register(server, db)
    return server


def call(server, name, /, **arguments):
    result = asyncio.run(server.call_tool(name, arguments))
    content = result.content if hasattr(result, "content") else result
    return json.loads(content[0].text)
