"""Suche nach Karten, Commandern und Druckversionen für die Weboberfläche, aus den eigenen Scryfall-Daten."""

import json
import re
import sqlite3

from card_manager import analysis, queries
from card_manager.db import Database
from card_manager.names import CardNames

LIMIT = 60
# Grist ist überall außer im Spiel eine Kreatur und darf deshalb Commander sein.
CREATURE_OUTSIDE_PLAY = re.compile(r"isn't on the battlefield, it's an? [^.]*creature", re.IGNORECASE)


def by_name(db: Database, names: CardNames, text: str, only_commanders: bool = False) -> dict:
    """Karten zu einem englischen oder deutschen Namen, höchstens LIMIT. `mehr` heißt: Es gibt weitere."""
    found = names.search(text)
    cards: list[dict] = []
    with db.transaction() as con:
        for oracle_id in found:
            row = con.execute("SELECT data FROM cards.cards WHERE oracle_id = ?", (oracle_id,)).fetchone()
            data = json.loads(row["data"]) if row else None
            if data is None or (only_commanders and not can_be_commander(data)):
                continue
            if len(cards) == LIMIT:
                return {"karten": cards, "mehr": True}
            cards.append(_card(con, oracle_id, data))
    return {"karten": cards, "mehr": False}


def printings(db: Database, oracle_id: str) -> list[dict]:
    """Alle englischen und deutschen Druckversionen, die neuesten zuerst. Die Felder sind die von `Druck` in `api.py`."""
    with db.transaction() as con:
        rows = con.execute(
            """SELECT p.scryfall_id, p.oracle_id, c.name, p.set_code, p.set_name, p.collector_number, p.lang,
                      p.printed_name, p.image_url
               FROM cards.printings p JOIN cards.cards c ON c.oracle_id = p.oracle_id
               WHERE p.oracle_id = ? AND p.lang IN ('en', 'de')
               ORDER BY p.released_at DESC, p.set_code, CAST(p.collector_number AS INTEGER), p.collector_number,
                        p.lang DESC""",
            (oracle_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def translations(db: Database, scryfall_ids: list[str], lang: str) -> dict[str, str]:
    """Zu jeder Druckversion die ID derselben Karte (Set und Nummer) in `lang`. Was es nicht gibt, fehlt."""
    found = {}
    with db.transaction() as con:
        for scryfall_id in scryfall_ids:
            row = con.execute(
                """SELECT p.scryfall_id FROM cards.printings p
                   JOIN (SELECT oracle_id, set_code, collector_number FROM cards.printings WHERE scryfall_id = :id
                         UNION SELECT oracle_id, set_code, collector_number FROM main.printing_cache
                         WHERE scryfall_id = :id) old
                     ON p.set_code = old.set_code AND p.collector_number = old.collector_number
                        AND p.oracle_id = old.oracle_id
                   WHERE p.lang = :lang""",
                {"id": scryfall_id, "lang": lang},
            ).fetchone()
            if row:
                found[scryfall_id] = row[0]
    return found


def can_be_commander(data: dict) -> bool:
    """Scryfall speichert das nicht an der Karte, deshalb aus Typ, Text und Legalität abgeleitet.

    Es zählt die Vorderseite. Hintergründe gehören als zweiter Commander dazu.
    """
    if data.get("commander_legal") != "legal" or _is_meld_result(data):
        return False
    front = analysis.faces(data)[0]
    types = set(analysis.type_line(data).replace("—", " ").split())
    text = front.get("oracle_text") or data.get("oracle_text") or ""
    if "can be your commander" in text:
        return True
    if "Legendary" not in types:
        return False
    has_power = front.get("power") is not None or data.get("power") is not None
    return (
        "Creature" in types
        or "Background" in types
        or (has_power and bool(types & {"Vehicle", "Spacecraft"}))
        or bool(CREATURE_OUTSIDE_PLAY.search(text))
    )


def _is_meld_result(data: dict) -> bool:
    """Die zusammengesetzte Rückseite zweier Karten ist selbst keine Karte im Deck."""
    return any(p.get("component") == "meld_result" and p.get("name") == data["name"] for p in data.get("parts", []))


def _card(con: sqlite3.Connection, oracle_id: str, data: dict) -> dict:
    german = con.execute(
        """SELECT printed_name FROM cards.printings WHERE oracle_id = ? AND lang = 'de' AND printed_name IS NOT NULL
           ORDER BY released_at DESC LIMIT 1""",
        (oracle_id,),
    ).fetchone()
    image = con.execute(
        """SELECT image_url FROM cards.printings WHERE oracle_id = ? AND image_url IS NOT NULL
           ORDER BY lang = 'en' DESC, released_at DESC LIMIT 1""",
        (oracle_id,),
    ).fetchone()
    return {
        "oracle_id": oracle_id,
        **queries.brief(data),
        "name_de": german[0] if german else None,
        "bild": image[0] if image else None,
    }
