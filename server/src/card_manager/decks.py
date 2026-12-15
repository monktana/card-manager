"""Die Decklisten für die Deck-Ansichten der App. Nur lesen."""

import sqlite3

from card_manager import analysis, queries
from card_manager.db import Database

CHANGELOG_LIMIT = 100


def all_decks(db: Database) -> list[dict]:
    with db.transaction() as con:
        rows = con.execute(
            """SELECT d.id, d.name, d.display_name, d.location_id, d.notes, l.kind, l.name AS location_name FROM decklists d
               LEFT JOIN locations l ON l.id = d.location_id ORDER BY d.name"""
        ).fetchall()
        return [_deck(con, row) for row in rows]


def _deck(con: sqlite3.Connection, deck: sqlite3.Row) -> dict:
    lines = queries._lines(con, deck["id"])
    missing, extra = queries._compare(con, deck, lines)
    pictures = images(con, deck, [line["oracle_id"] for line in lines])
    in_deck = [line for line in lines if line["section"] != "kandidaten"]
    count = sum(line["quantity"] for line in in_deck)

    notes = []
    if count != 100:
        notes.append(f"Das Deck hat {count} statt 100 Karten.")
    if not any(line["section"] == "commander" for line in lines):
        notes.append("Es ist noch kein Commander gesetzt.")
    notes += queries.deck_problems(
        [(line["name"], line["section"], line["quantity"], queries._data(line)) for line in lines]
    )

    log = con.execute(
        "SELECT at, author, text FROM changelog WHERE decklist_id = ? ORDER BY id DESC LIMIT ?",
        (deck["id"], CHANGELOG_LIMIT),
    ).fetchall()
    return {
        "id": deck["id"],
        "name": deck["name"],
        "anzeigename": queries.display_name(con, deck["id"]),
        "eigener_anzeigename": deck["display_name"] is not None,
        "gebaut": deck["location_id"] is not None,
        "lagerort_id": deck["location_id"],
        "karten": count,
        "hinweise": notes,
        "notizen": deck["notes"],
        "zeilen": [_line(line, pictures.get(line["oracle_id"])) for line in lines],
        "fehlende_karten": missing,
        "ueberzaehlig_im_lagerort": extra,
        "geplante_tausche": queries.planned_swaps(con, deck["id"]),
        "umstecken": queries.open_moves(con, deck["id"]),
        "auswertung": _analysis(con, in_deck),
        "protokoll": [{"wann": r["at"], "wer": r["author"], "was": r["text"]} for r in log],
    }


def _analysis(con: sqlite3.Connection, in_deck: list[sqlite3.Row]) -> dict:
    """Wie das Werkzeug `auswertung`, dazu die Token mit Bild."""
    lines = [analysis.Line(queries._data(line), line["quantity"], line["category"]) for line in in_deck]
    return {**analysis.mana(lines), "token": analysis.tokens(lines, queries.token_lookup(con), queries.token_image(con))}


def _line(line: sqlite3.Row, image: str | None) -> dict:
    data = queries._data(line)
    return {
        "oracle_id": line["oracle_id"],
        "bereich": line["section"],
        "anzahl": line["quantity"],
        "kategorie": line["category"],
        "als_proxy_geplant": bool(line["proxy_planned"]),
        **queries.brief(data),
        "haupttyp": analysis.main_type(data),
        "land": analysis.is_land(data),
        "bild": image,
    }


def images(con: sqlite3.Connection, deck: sqlite3.Row, oracle_ids: list[str]) -> dict[str, str]:
    """Bild je Karte: das eigene Exemplar im Lagerort des Decks, sonst der neueste englische Druck."""
    found: dict[str, str] = {}
    if deck["location_id"] is not None:
        for oracle_id, image in con.execute(
            """SELECT e.oracle_id, COALESCE(p.image_url, c.image_url) FROM entries e
               LEFT JOIN cards.printings p ON p.scryfall_id = e.scryfall_id
               LEFT JOIN printing_cache c ON c.scryfall_id = e.scryfall_id
               WHERE e.location_id = ? ORDER BY e.id""",
            (deck["location_id"],),
        ):
            if image:
                found.setdefault(oracle_id, image)
    for oracle_id in set(oracle_ids) - set(found):
        row = con.execute(
            """SELECT image_url FROM cards.printings WHERE oracle_id = ? AND image_url IS NOT NULL
               ORDER BY lang = 'en' DESC, released_at DESC LIMIT 1""",
            (oracle_id,),
        ).fetchone()
        if row:
            found[oracle_id] = row[0]
    return found
