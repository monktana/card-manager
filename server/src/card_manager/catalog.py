"""Kartendaten und Preise für die Sammlungsansicht der App. Nur lesen."""

import json
import sqlite3

from card_manager import analysis, queries
from card_manager.db import Database


def price(foil: bool, eur: float | None, eur_foil: float | None, en_eur: float | None, en_foil: float | None):
    """EUR-Preis eines Exemplars. Deutsche Drucke haben bei Scryfall meist keinen Preis, dann gilt der englische Druck
    mit gleichem Set und gleicher Nummer. Fehlt die passende Ausführung (Foil oder nicht), gilt die andere: Manche
    Drucke gibt es nur in einer davon."""
    for value in ((eur_foil, eur, en_foil, en_eur) if foil else (eur, eur_foil, en_eur, en_foil)):
        if value is not None:
            return value
    return None


# Karten, die die App kennen muss: aus der Sammlung und aus allen Decklisten (auch noch zu beschaffende).
KNOWN = "SELECT oracle_id FROM entries UNION SELECT oracle_id FROM decklist_lines"


def known_cards(db: Database) -> list[dict]:
    """Je Karte aus Sammlung und Decklisten: Texte EN/DE, Typen, Farben, Manawert, Werte, Bild und Preis ab.
    Ändert sich nur mit den Scryfall-Daten und neuen Karten."""
    with db.transaction() as con:
        rows = con.execute(
            f"SELECT c.oracle_id, c.name, c.data FROM cards.cards c WHERE c.oracle_id IN ({KNOWN}) ORDER BY c.name"
        ).fetchall()
        german = _german(con)
        english = _english(con)
        return [_card(row, german.get(row["oracle_id"]), english.get(row["oracle_id"], {})) for row in rows]


def _german(con: sqlite3.Connection) -> dict[str, sqlite3.Row]:
    """Name und Text DE je Karte: der neueste deutsche Druck, der beides hat."""
    rows = con.execute(
        f"""SELECT oracle_id, printed_name, printed_text FROM cards.printings
            WHERE lang = 'de' AND printed_name IS NOT NULL AND oracle_id IN ({KNOWN})
            ORDER BY printed_text IS NULL, released_at"""
    ).fetchall()
    # Spätere Zeilen gewinnen: zuerst Drucke ohne Text, dann nach Erscheinen.
    return {row["oracle_id"]: row for row in rows}


def _english(con: sqlite3.Connection) -> dict[str, dict]:
    """Bild des neuesten englischen Drucks und der günstigste englische Preis (ohne Foil) je Karte."""
    result: dict[str, dict] = {}
    for row in con.execute(
        f"""SELECT oracle_id, image_url, eur FROM cards.printings
            WHERE lang = 'en' AND oracle_id IN ({KNOWN}) ORDER BY released_at"""
    ):
        item = result.setdefault(row["oracle_id"], {"bild": None, "preis_ab": None})
        if row["image_url"]:
            item["bild"] = row["image_url"]
        if row["eur"] is not None and (item["preis_ab"] is None or row["eur"] < item["preis_ab"]):
            item["preis_ab"] = row["eur"]
    return result


def _stats(data: dict) -> str | None:
    """Stärke/Widerstand, Loyalität oder Verteidigung der Vorderseite."""
    front = analysis.faces(data)[0]
    get = lambda key: front.get(key) if front.get(key) is not None else data.get(key)  # noqa: E731
    if get("power") is not None:
        return f"{get('power')}/{get('toughness')}"
    if get("loyalty") is not None:
        return f"Loyalität {get('loyalty')}"
    if get("defense") is not None:
        return f"Verteidigung {get('defense')}"
    return None


def _card(row: sqlite3.Row, german: sqlite3.Row | None, english: dict) -> dict:
    data = json.loads(row["data"])
    colors = data.get("colors")
    if colors is None:
        colors = sorted({c for face in analysis.faces(data) for c in face.get("colors") or []})
    return {
        "oracle_id": row["oracle_id"],
        **queries.brief(data),
        "name_de": german["printed_name"] if german else None,
        "farben": "".join(c for c in analysis.COLORS if c in colors) or "C",
        "haupttyp": analysis.main_type(data),
        "text": queries.full_text(data),
        "text_de": german["printed_text"] if german else None,
        "werte": _stats(data),
        "bild": english.get("bild"),
        "preis_ab": english.get("preis_ab"),
    }
