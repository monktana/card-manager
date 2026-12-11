"""Kartendaten von Scryfall in einer eigenen Datei.

Die Datei wird jedes Mal neu gebaut und erst am Ende gegen die alte getauscht. Scheitert etwas,
bleibt der alte Stand. Das Schema darf sich deshalb ohne Migration ändern: SCHEMA_VERSION erhöhen,
dann wird beim nächsten Start neu geladen.
"""

import json
import os
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import closing
from pathlib import Path

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE cards (oracle_id TEXT PRIMARY KEY, name TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE printings (
    scryfall_id TEXT PRIMARY KEY, oracle_id TEXT NOT NULL, set_code TEXT NOT NULL, set_name TEXT NOT NULL,
    collector_number TEXT NOT NULL, lang TEXT NOT NULL, name TEXT NOT NULL, printed_name TEXT,
    printed_text TEXT, rarity TEXT NOT NULL, released_at TEXT NOT NULL, image_url TEXT, eur REAL, eur_foil REAL
);
CREATE TABLE rulings (oracle_id TEXT NOT NULL, published_at TEXT NOT NULL, comment TEXT NOT NULL);
"""
INDEXES = """
CREATE INDEX cards_name ON cards (name);
CREATE INDEX printings_oracle ON printings (oracle_id);
CREATE INDEX printings_number ON printings (set_code, collector_number);
CREATE INDEX rulings_oracle ON rulings (oracle_id);
"""

LANGUAGES = {"en", "de"}
CARD_FIELDS = (
    "name", "layout", "mana_cost", "cmc", "type_line", "oracle_text", "colors", "color_identity", "keywords",
    "produced_mana", "power", "toughness", "loyalty", "defense", "game_changer", "edhrec_rank",
)
FACE_FIELDS = ("name", "mana_cost", "type_line", "oracle_text", "colors", "power", "toughness", "loyalty", "defense")
PART_FIELDS = ("id", "component", "name", "type_line", "uri")


class ImportRejected(Exception):
    pass


def path_for(db_path: Path) -> Path:
    return db_path.with_name("cards.db")


def ensure(path: Path) -> None:
    """Legt eine leere Datei an, wenn es noch keine mit passendem Schema gibt."""
    if path.exists():
        with closing(sqlite3.connect(path)) as con:
            if con.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION:
                return
    _replace(path, lambda con: None)


def stored_version(path: Path) -> str | None:
    """Stand der Scryfall-Daten, None wenn noch nichts geladen ist."""
    with closing(sqlite3.connect(path)) as con:
        row = con.execute("SELECT value FROM meta WHERE key = 'updated_at'").fetchone()
    return row[0] if row else None


def build(
    path: Path, updated_at: str, cards: Iterable[dict], rulings: Iterable[dict], keep_ids: frozenset[str] = frozenset()
) -> int:
    """Baut die Datei neu und gibt die Zahl der Druckversionen zurück.

    Übernommen werden englische und deutsche Druckversionen und alles, was in [keep_ids] steht.
    """
    ensure(path)
    with closing(sqlite3.connect(path)) as con:
        before = con.execute("SELECT COUNT(*) FROM printings").fetchone()[0]
    count = 0

    def fill(con: sqlite3.Connection) -> None:
        nonlocal count
        best: dict[str, tuple] = {}
        for card in cards:
            if card["lang"] not in LANGUAGES and card["id"] not in keep_ids:
                continue
            oracle_id = oracle_id_of(card)
            if oracle_id is None:
                continue
            con.execute("INSERT INTO printings VALUES (" + ", ".join("?" * 14) + ")", _printing(card, oracle_id))
            count += 1
            # Eine Karte je Oracle-ID: am liebsten englisch, einfach gedruckt und möglichst neu.
            rank = (card["lang"] == "en", card["layout"] != "reversible_card", card["released_at"])
            if oracle_id not in best or rank > best[oracle_id]:
                best[oracle_id] = rank
                con.execute(
                    "INSERT OR REPLACE INTO cards VALUES (?, ?, ?)",
                    (oracle_id, card["name"], json.dumps(card_data(card), ensure_ascii=False)),
                )
        con.executemany(
            "INSERT INTO rulings VALUES (?, ?, ?)",
            ((r["oracle_id"], r["published_at"], r["comment"]) for r in rulings),
        )
        if count == 0 or count < before * 0.9:
            raise ImportRejected(f"Nur {count} Druckversionen statt zuletzt {before}, alter Stand bleibt.")
        con.execute("INSERT INTO meta VALUES ('updated_at', ?)", (updated_at,))

    _replace(path, fill)
    return count


def _replace(path: Path, fill) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".neu")
    temp.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(temp)) as con:
            con.execute("PRAGMA synchronous = OFF")
            con.executescript(SCHEMA)
            fill(con)
            con.commit()
            con.executescript(INDEXES)
            con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            con.commit()
        with temp.open("rb+") as file:
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _faces(card: dict) -> list[dict]:
    return card.get("card_faces") or []


def oracle_id_of(card: dict) -> str | None:
    if "oracle_id" in card:
        return card["oracle_id"]
    # Beidseitig bedruckte Sonderdrucke (reversible_card) haben die ID nur je Seite.
    return next((face["oracle_id"] for face in _faces(card) if "oracle_id" in face), None)


def card_data(card: dict) -> dict:
    data = {key: card[key] for key in CARD_FIELDS if key in card}
    data["commander_legal"] = card.get("legalities", {}).get("commander")
    if _faces(card):
        data["faces"] = [{key: face[key] for key in FACE_FIELDS if key in face} for face in _faces(card)]
    parts = [{key: p[key] for key in PART_FIELDS if key in p} for p in card.get("all_parts") or []]
    if parts:
        data["parts"] = parts
    return data


def _joined(card: dict, key: str, separator: str) -> str | None:
    """Gedruckter Text: direkt an der Karte oder auf allen Seiten."""
    if card.get(key):
        return card[key]
    values = [face.get(key) for face in _faces(card)]
    return separator.join(values) if values and all(values) else None


def _price(card: dict, key: str) -> float | None:
    value = (card.get("prices") or {}).get(key)
    return float(value) if value else None


def _printing(card: dict, oracle_id: str) -> tuple:
    images = card.get("image_uris") or next((f["image_uris"] for f in _faces(card) if f.get("image_uris")), {})
    return (
        card["id"], oracle_id, card["set"], card["set_name"], card["collector_number"], card["lang"], card["name"],
        _joined(card, "printed_name", " // "), _joined(card, "printed_text", "\n//\n"), card["rarity"],
        card["released_at"], images.get("normal"), _price(card, "eur"), _price(card, "eur_foil"),
    )


def read_jsonl(lines: Iterable[bytes]) -> Iterator[dict]:
    for line in lines:
        if line.strip():
            yield json.loads(line)
