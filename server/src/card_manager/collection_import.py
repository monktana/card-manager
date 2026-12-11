"""Übernimmt `sammlung.csv` aus der App.

Der Import ersetzt Sammlung und Decklisten vollständig. Bis zur Umstellung lässt er sich beliebig
oft wiederholen, danach würde er alles verwerfen, was seitdem auf dem Server geändert wurde.
"""

import csv
import io
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime

from card_manager.db import Database

COLUMNS = {"scryfall_id", "oracle_id", "name", "foil", "proxy", "anzahl", "art", "lagerort", "hinzugefuegt"}
KINDS = {"": None, "Deck": "deck", "Bulk": "bulk"}
YES_NO = {"ja": True, "nein": False}
# Diesen Lagerort der App gibt es nicht mehr, seine Karten sind künftig ohne Lagerort.
DROPPED_LOCATION = ("bulk", "Aus Decks")


class InvalidFile(Exception):
    """Die Datei passt nicht. Es wurde nichts geändert."""


@dataclass(frozen=True)
class Row:
    scryfall_id: str
    oracle_id: str
    name: str
    foil: bool
    proxy: bool
    quantity: int
    location: tuple[str, str] | None
    added_at: str


@dataclass(frozen=True)
class Report:
    total: int
    locations: dict[str, int]
    decklists: dict[str, int]


def parse(text: str) -> list[Row]:
    reader = csv.DictReader(io.StringIO(text.removeprefix("﻿"), newline=""), delimiter=";", strict=True)
    missing = COLUMNS - set(reader.fieldnames or [])
    if missing:
        raise InvalidFile("Spalten fehlen: " + ", ".join(sorted(missing)))
    rows = []
    for number, raw in enumerate(reader, start=2):
        if None in raw or None in raw.values():
            raise InvalidFile(f"Zeile {number}: falsche Zahl von Spalten.")
        try:
            kind, foil, proxy = KINDS[raw["art"]], YES_NO[raw["foil"]], YES_NO[raw["proxy"]]
        except KeyError as error:
            raise InvalidFile(f"Zeile {number}: unbekannter Wert {error}.") from None
        if not raw["anzahl"].isdecimal() or int(raw["anzahl"]) < 1:
            raise InvalidFile(f"Zeile {number}: Anzahl „{raw['anzahl']}“ ist keine positive Zahl.")
        if not (raw["scryfall_id"] and raw["oracle_id"] and raw["name"]):
            raise InvalidFile(f"Zeile {number}: ID oder Name fehlt.")
        if (kind is None) != (raw["lagerort"] == ""):
            raise InvalidFile(f"Zeile {number}: Art und Lagerort passen nicht zusammen.")
        location = (kind, raw["lagerort"]) if kind else None
        rows.append(Row(
            raw["scryfall_id"], raw["oracle_id"], raw["name"], foil, proxy, int(raw["anzahl"]),
            None if location == DROPPED_LOCATION else location, raw["hinzugefuegt"],
        ))
    if not rows:
        raise InvalidFile("Die Datei enthält keine Karten.")
    return rows


def has_data(db: Database) -> bool:
    with db.transaction() as con:
        return con.execute("SELECT EXISTS (SELECT 1 FROM entries) OR EXISTS (SELECT 1 FROM decklists)").fetchone()[0] == 1


def run(db: Database, rows: list[Row]) -> Report:
    """Alles oder nichts."""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with db.transaction() as con:
        for table in ("decklists", "entries", "locations"):
            con.execute(f"DELETE FROM {table}")

        ids: dict[tuple[str, str], int] = {}
        for location in sorted({row.location for row in rows if row.location}):
            ids[location] = con.execute("INSERT INTO locations (kind, name) VALUES (?, ?)", location).lastrowid
        for row in rows:
            con.execute(
                """INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT DO UPDATE SET quantity = quantity + excluded.quantity,
                                             added_at = MIN(added_at, excluded.added_at)""",
                (row.scryfall_id, row.oracle_id, row.name, row.foil, row.proxy,
                 ids[row.location] if row.location else None, row.quantity, row.added_at),
            )
        for (kind, name), location_id in ids.items():
            if kind != "deck":
                continue
            deck_id = con.execute(
                "INSERT INTO decklists (name, location_id, created_at) VALUES (?, ?, ?)", (name, location_id, now)
            ).lastrowid
            con.execute(
                """INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, quantity, proxy_planned)
                   SELECT ?, oracle_id, MIN(name), 'deck', SUM(quantity), MIN(proxy)
                   FROM entries WHERE location_id = ? GROUP BY oracle_id""",
                (deck_id, location_id),
            )
            con.execute(
                "INSERT INTO changelog (decklist_id, at, author, text) VALUES (?, ?, 'Import', ?)",
                (deck_id, now, "Deckliste aus dem Lagerort übernommen."),
            )
        report = _report(con)
        expected = sum(row.quantity for row in rows)
        if report.total != expected:
            raise InvalidFile(f"{report.total} Karten gespeichert, aber {expected} in der Datei.")
    return report


def status(db: Database) -> Report:
    with db.transaction() as con:
        return _report(con)


def _report(con) -> Report:
    locations: Counter[str] = Counter()
    query = """SELECT l.kind, l.name, SUM(e.quantity) FROM entries e
               LEFT JOIN locations l ON l.id = e.location_id GROUP BY e.location_id ORDER BY l.kind, l.name"""
    for kind, name, quantity in con.execute(query):
        locations[f"{kind.capitalize()}: {name}" if kind else "Ohne Lagerort"] = quantity
    decklists = dict(con.execute(
        """SELECT d.name, COALESCE(SUM(l.quantity), 0) FROM decklists d
           LEFT JOIN decklist_lines l ON l.decklist_id = d.id AND l.section != 'kandidaten'
           GROUP BY d.id ORDER BY d.name"""
    ).fetchall())
    return Report(sum(locations.values()), dict(locations), decklists)
