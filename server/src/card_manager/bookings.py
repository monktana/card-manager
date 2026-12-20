"""Was App und Weboberfläche buchen: Scans, Bearbeiten, Verschieben, Löschen und Lagerorte.

Die Deckliste eines gebauten Decks folgt seinem Lagerort. Jede Buchung merkt sich, welche Karten sie in
Deck-Lagerorten berührt hat, und gleicht am Ende die Decklisten daran an.
Jede Änderung trägt eine ID. Kommt dieselbe ID noch einmal, gilt das Ergebnis vom ersten Mal.
"""

import json
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

from card_manager import catalog, changes, decks, journal, queries
from card_manager.db import Database

INVENTORY = "Inventur"
Author = Literal["App", "Web"]
PROXIES = ("bulk", "Proxies")
KEEP_REQUESTS = timedelta(days=30)


class Rejected(Exception):
    """Die Änderung geht nicht. Es wurde nichts geändert."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Printing:
    """Eine Druckversion, wie die App sie von Scryfall kennt."""

    scryfall_id: str
    oracle_id: str
    name: str
    set_code: str
    set_name: str
    collector_number: str
    lang: str
    printed_name: str | None = None
    image_url: str | None = None


@dataclass(frozen=True)
class Place:
    """Ein Lagerort nach Art und Name. Gibt es ihn noch nicht, wird er angelegt."""

    kind: str
    name: str
    container: str | None = None


@dataclass(frozen=True)
class ScanItem:
    printing: Printing
    foil: bool
    proxy: bool
    quantity: int


@dataclass(frozen=True)
class Seen:
    """Ein Eintrag, wie ihn der Nutzer beim Vormerken gesehen hat."""

    scryfall_id: str
    foil: bool
    proxy: bool
    location_id: int
    quantity: int


@dataclass(frozen=True)
class Portion:
    """Exemplare, die nach einer Sammeländerung zusammen einen Eintrag bilden."""

    quantity: int
    foil: bool
    proxy: bool
    location_id: int
    scryfall_id: str


@dataclass(frozen=True)
class EntryChange:
    """Ein Eintrag einer Sammeländerung und was aus ihm wird. Ohne `portions` wird er gelöscht."""

    entry_id: int
    seen: Seen
    portions: list[Portion]


# --- Ablauf ---


def run(
    db: Database, key: str, kind: str, change: Callable[["Booking"], dict],
    scans: Sequence[journal.SingleScan] = (), author: Author = "App",
) -> dict:
    """Führt eine Änderung genau einmal aus und gibt Ergebnis und neuen Stand zurück.

    `kind` ist die Art der Buchung, wie sie im Buchungsprotokoll steht.
    """
    with db.transaction() as con:
        oldest = (datetime.now(UTC) - KEEP_REQUESTS).isoformat(timespec="seconds")
        con.execute("DELETE FROM api_requests WHERE at < ?", (oldest,))
        done = con.execute("SELECT result FROM api_requests WHERE key = ?", (key,)).fetchone()
        if done:
            result = json.loads(done[0]) | {"wiederholt": True}
        else:
            with journal.booking(con, author, kind, request_key=key, scans=scans, always=kind == INVENTORY):
                booking = Booking(con, author)
                result = change(booking)
                booking.finish()
            con.execute("INSERT INTO api_requests VALUES (?, ?, ?)", (key, json.dumps(result), _now()))
        return {"ergebnis": result, "stand": snapshot(con)}


def state(db: Database) -> dict:
    with db.transaction() as con:
        return snapshot(con)


def snapshot(con: sqlite3.Connection) -> dict:
    """Alles, was die App für ihre Kopie braucht."""
    locations = con.execute("SELECT id, kind, name, container FROM locations ORDER BY kind, name").fetchall()
    entries = con.execute(
        """SELECT e.id, e.scryfall_id, e.oracle_id, e.name, e.foil, e.proxy, e.location_id, e.quantity, e.added_at,
                  COALESCE(p.printed_name, c.printed_name) AS printed_name,
                  COALESCE(p.set_code, c.set_code, '') AS set_code, COALESCE(p.set_name, c.set_name, '') AS set_name,
                  COALESCE(p.collector_number, c.collector_number, '') AS collector_number,
                  COALESCE(p.lang, c.lang, '') AS lang, COALESCE(p.image_url, c.image_url) AS image_url,
                  p.rarity, p.eur, p.eur_foil, en.eur AS en_eur, en.eur_foil AS en_eur_foil
           FROM entries e
           LEFT JOIN cards.printings p ON p.scryfall_id = e.scryfall_id
           LEFT JOIN printing_cache c ON c.scryfall_id = e.scryfall_id
           LEFT JOIN cards.printings en ON p.lang != 'en' AND en.set_code = p.set_code
                AND en.collector_number = p.collector_number AND en.lang = 'en'
           ORDER BY e.name, e.id"""
    ).fetchall()
    return {
        "lagerorte": [_location(con, r) for r in locations],
        "eintraege": [
            {
                "id": r["id"], "scryfall_id": r["scryfall_id"], "oracle_id": r["oracle_id"], "name": r["name"],
                "printed_name": r["printed_name"], "set_code": r["set_code"], "set_name": r["set_name"],
                "collector_number": r["collector_number"], "lang": r["lang"], "image_url": r["image_url"],
                "foil": bool(r["foil"]), "proxy": bool(r["proxy"]), "lagerort_id": r["location_id"],
                "anzahl": r["quantity"], "hinzugefuegt": r["added_at"], "seltenheit": r["rarity"],
                # Proxies sind keine echten Karten und haben keinen Preis.
                "preis": None if r["proxy"] else catalog.price(
                    bool(r["foil"]), r["eur"], r["eur_foil"], r["en_eur"], r["en_eur_foil"]
                ),
            }
            for r in entries
        ],
        "umstecken": queries.open_moves(con),
    }


def _location(con: sqlite3.Connection, row: sqlite3.Row) -> dict:
    """Ein Lagerort, bei Decks mit Anzeigename und Commander-Bildern für die Kacheln."""
    result = {"id": row["id"], "art": row["kind"], "name": row["name"], "behaelter": row["container"]}
    deck = con.execute("SELECT id, location_id FROM decklists WHERE location_id = ?", (row["id"],)).fetchone()
    if deck:
        commanders = [r[0] for r in con.execute(
            "SELECT oracle_id FROM decklist_lines WHERE decklist_id = ? AND section = 'commander' ORDER BY name",
            (deck["id"],),
        )]
        images = decks.images(con, deck, commanders)
        result["anzeigename"] = queries.display_name(con, deck["id"])
        result["bilder"] = [images[c] for c in commanders if c in images]
    return result


# --- Buchungen ---


@dataclass
class Booking:
    """Eine Änderung in einer Transaktion. Merkt sich, welche Karten in welchem Deck-Lagerort berührt wurden."""

    con: sqlite3.Connection
    author: Author = "App"
    touched: dict[int, set[str]] = field(default_factory=dict)
    inventories: set[int] = field(default_factory=set)

    def add(
        self, scryfall_id: str, oracle_id: str, name: str, foil: bool, proxy: bool, location_id: int,
        count: int, added_at: str | None = None,
    ) -> int:
        self.con.execute(
            """INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT DO UPDATE SET quantity = quantity + excluded.quantity,
                                         added_at = MIN(added_at, excluded.added_at)""",
            (scryfall_id, oracle_id, name, foil, proxy, location_id, count, added_at or _now()),
        )
        self._touch(location_id, oracle_id)
        return self.con.execute(
            "SELECT id FROM entries WHERE scryfall_id = ? AND foil = ? AND proxy = ? AND location_id = ?",
            (scryfall_id, foil, proxy, location_id),
        ).fetchone()[0]

    def take(self, entry: sqlite3.Row, count: int) -> None:
        if count >= entry["quantity"]:
            self.con.execute("DELETE FROM entries WHERE id = ?", (entry["id"],))
        else:
            self.con.execute("UPDATE entries SET quantity = quantity - ? WHERE id = ?", (count, entry["id"]))
        self._touch(entry["location_id"], entry["oracle_id"])

    def set_quantity(self, entry: sqlite3.Row, count: int) -> None:
        self.con.execute("UPDATE entries SET quantity = ? WHERE id = ?", (count, entry["id"]))
        self._touch(entry["location_id"], entry["oracle_id"])

    def move(self, entry: sqlite3.Row, count: int, location_id: int, foil: bool, proxy: bool) -> int:
        self.take(entry, count)
        return self.add(
            entry["scryfall_id"], entry["oracle_id"], entry["name"], foil, proxy, location_id, count, entry["added_at"]
        )

    def entry(self, entry_id: int) -> sqlite3.Row:
        row = self.con.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise Rejected("Diesen Eintrag gibt es nicht mehr. Lade die Sammlung neu.")
        return row

    def location(self, location_id: int | None) -> sqlite3.Row | None:
        if location_id is None:
            return None
        row = self.con.execute("SELECT * FROM locations WHERE id = ?", (location_id,)).fetchone()
        if row is None:
            raise Rejected("Diesen Lagerort gibt es nicht mehr. Lade die Sammlung neu.")
        return row

    def remember(self, printing: Printing) -> None:
        """Kartendaten, die Scryfall erst beim nächsten täglichen Abruf liefert."""
        known = self.con.execute(
            "SELECT 1 FROM cards.printings WHERE scryfall_id = ?", (printing.scryfall_id,)
        ).fetchone()
        if not known:
            self.con.execute(
                "INSERT OR REPLACE INTO printing_cache VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (printing.scryfall_id, printing.oracle_id, printing.name, printing.printed_name, printing.set_code,
                 printing.set_name, printing.collector_number, printing.lang, printing.image_url),
            )

    def finish(self) -> None:
        """Gleicht die Decklisten der berührten Deck-Lagerorte an."""
        for location_id, oracle_ids in self.touched.items():
            follow(self, location_id, oracle_ids, inventory=location_id in self.inventories)

    def _touch(self, location_id: int, oracle_id: str) -> None:
        kind = self.con.execute("SELECT kind FROM locations WHERE id = ?", (location_id,)).fetchone()
        if kind and kind[0] == "deck":
            self.touched.setdefault(location_id, set()).add(oracle_id)


def follow(booking: Booking, location_id: int, oracle_ids: set[str], inventory: bool = False) -> None:
    """Setzt in der Deckliste die Anzahl dieser Karten auf das, was im Lagerort liegt."""
    con = booking.con
    deck = deck_of(booking, location_id)
    if deck is None:
        return
    inside, outside = [], []
    for oracle_id in sorted(oracle_ids):
        rows = con.execute(
            "SELECT quantity, proxy, name FROM entries WHERE location_id = ? AND oracle_id = ?",
            (location_id, oracle_id),
        ).fetchall()
        present = sum(row["quantity"] for row in rows)
        listed, name = con.execute(
            """SELECT COALESCE(SUM(quantity), 0), MIN(name) FROM decklist_lines
               WHERE decklist_id = ? AND oracle_id = ? AND section != 'kandidaten'""",
            (deck["id"], oracle_id),
        ).fetchone()
        name = rows[0]["name"] if rows else name
        if present > listed:
            proxy = all(row["proxy"] for row in rows)
            changes._take_candidate(con, deck["id"], oracle_id, present - listed)
            changes._add(con, deck["id"], oracle_id, name, "deck", present - listed, None, proxy)
            inside.append(_count(present - listed, name))
        elif present < listed:
            # Der Commander bleibt in der Deckliste, sein fehlendes Exemplar ist dann eine fehlende Karte.
            commander = con.execute(
                """SELECT COALESCE(SUM(quantity), 0) FROM decklist_lines
                   WHERE decklist_id = ? AND oracle_id = ? AND section = 'commander'""",
                (deck["id"], oracle_id),
            ).fetchone()[0]
            gone = min(listed - present, listed - commander)
            if gone > 0:
                changes._remove(con, deck["id"], oracle_id, gone)
                outside.append(_count(gone, name))
    if inventory:
        con.execute(
            "UPDATE moves SET done_at = ? WHERE decklist_id = ? AND done_at IS NULL", (_now(), deck["id"])
        )
    if inside or outside or inventory:
        text = ("Inventur" if inventory else "Lagerort geändert") + ". "
        text += " ".join(part for part in (
            "Hinein: " + ", ".join(inside) + "." if inside else "",
            "Hinaus: " + ", ".join(outside) + "." if outside else "",
        ) if part) or "Keine Abweichung."
        _log(booking, deck["id"], text.strip())


def deck_of(
    booking: Booking, location_id: int, commanders: list[tuple[str, str]] | None = None
) -> sqlite3.Row | None:
    """Die Deckliste eines Deck-Lagerorts. Fehlt sie, wird sie angelegt, aber nur mit Commander.

    `commanders` (Oracle-ID, Name) gelten nur für eine neue Deckliste oder eine Deckidee ohne Commander.
    """
    con = booking.con
    location = con.execute("SELECT * FROM locations WHERE id = ?", (location_id,)).fetchone()
    if location is None or location["kind"] != "deck":
        return None
    deck = con.execute("SELECT * FROM decklists WHERE location_id = ?", (location_id,)).fetchone()
    if deck:
        return deck
    same = con.execute("SELECT * FROM decklists WHERE name = ?", (location["name"],)).fetchone()
    if same and same["location_id"] is not None:
        raise Rejected(f"Die Deckliste „{location['name']}“ gehört schon zu einem anderen Lagerort.")
    if same:
        # Eine Deckidee wird gebaut: Sie bekommt den Lagerort.
        deck_id = same["id"]
        con.execute("UPDATE decklists SET location_id = ? WHERE id = ?", (location_id, deck_id))
        _log(booking, deck_id, f"Gebaut im Lagerort Deck: {location['name']}.")
    else:
        deck_id = con.execute(
            "INSERT INTO decklists (name, location_id, created_at) VALUES (?, ?, ?)",
            (location["name"], location_id, _now()),
        ).lastrowid
        _log(booking, deck_id, "Deckliste zum neuen Deck-Lagerort angelegt.")
    has_commander = con.execute(
        "SELECT 1 FROM decklist_lines WHERE decklist_id = ? AND section = 'commander'", (deck_id,)
    ).fetchone()
    if not has_commander:
        if not commanders:
            raise Rejected(f"Ein neues Deck braucht einen Commander. Lege „{location['name']}“ mit Commander an.", 400)
        for oracle_id, name in commanders:
            changes._add(con, deck_id, oracle_id, name, "commander", 1, None, False)
        _log(booking, deck_id, "Commander: " + ", ".join(name for _, name in commanders) + ".")
    return con.execute("SELECT * FROM decklists WHERE id = ?", (deck_id,)).fetchone()


# --- Was die App tun kann ---


def scan(
    booking: Booking, location: Place, replace: bool, items: list[ScanItem], rest: Place | None = None,
) -> dict:
    """Bucht eine abgeschlossene Scan-Sitzung. Ersetzen heißt Inventur: Im Deck liegt danach genau das Gescannte.

    Was bei einer Inventur übrig bleibt, kommt in den Bulk `rest`.
    """
    if replace and location.kind != "deck":
        raise Rejected("Ersetzen geht nur bei einem Deck.", 400)
    if replace and (rest is None or rest.kind != "bulk"):
        raise Rejected("Bei einer Inventur braucht es einen Bulk-Lagerort für die übrigen Karten.", 400)
    location_id = _location_id(booking, location)
    for item in items:
        booking.remember(item.printing)
    if replace:
        _inventory(booking, location_id, items, _location_id(booking, rest))
    else:
        for item in items:
            p = item.printing
            booking.add(p.scryfall_id, p.oracle_id, p.name, item.foil, item.proxy, location_id, item.quantity)
    deck_of(booking, location_id)
    return {"karten": sum(item.quantity for item in items), "lagerort_id": location_id}


def _inventory(booking: Booking, location_id: int, items: list[ScanItem], rest_id: int) -> None:
    wanted: dict[tuple[str, bool, bool], int] = {}
    printings = {}
    for item in items:
        key = (item.printing.scryfall_id, item.foil, item.proxy)
        wanted[key] = wanted.get(key, 0) + item.quantity
        printings[key] = item.printing
    for entry in booking.con.execute("SELECT * FROM entries WHERE location_id = ?", (location_id,)).fetchall():
        key = (entry["scryfall_id"], bool(entry["foil"]), bool(entry["proxy"]))
        keep = min(entry["quantity"], wanted.get(key, 0))
        if entry["quantity"] > keep:
            booking.move(entry, entry["quantity"] - keep, rest_id, bool(entry["foil"]), bool(entry["proxy"]))
        wanted[key] = wanted.get(key, 0) - keep
    for (scryfall_id, foil, proxy), count in wanted.items():
        if count > 0:
            p = printings[(scryfall_id, foil, proxy)]
            booking.add(scryfall_id, p.oracle_id, p.name, foil, proxy, location_id, count)
    deck = deck_of(booking, location_id)
    listed = {
        row[0] for row in booking.con.execute(
            "SELECT oracle_id FROM decklist_lines WHERE decklist_id = ? AND section != 'kandidaten'", (deck["id"],)
        )
    }
    booking.touched.setdefault(location_id, set()).update(listed)
    booking.inventories.add(location_id)


def change_entry(
    booking: Booking, entry_id: int, quantity: int, foil: bool, proxy: bool, location_id: int,
    printing: Printing | None,
) -> dict:
    """Bearbeiten: Anzahl, Foil, Proxy, Lagerort oder Sprache. Anzahl 0 löscht."""
    entry = booking.entry(entry_id)
    booking.location(location_id)
    same_place = (entry["foil"], entry["proxy"], entry["location_id"]) == (foil, proxy, location_id)
    if quantity > 0 and same_place and (printing is None or printing.scryfall_id == entry["scryfall_id"]):
        # Nur die Anzahl: Der Eintrag behält seine ID, damit Auswahl und Vorgemerktes im Web ihn wiederfinden.
        booking.set_quantity(entry, quantity)
        return {"eintrag": entry_id}
    booking.take(entry, entry["quantity"])
    if quantity == 0:
        return {"geloescht": entry_id}
    if printing:
        if printing.oracle_id != entry["oracle_id"]:
            raise Rejected("Die neue Druckversion ist eine andere Karte.", 400)
        booking.remember(printing)
        target = (printing.scryfall_id, printing.oracle_id, printing.name)
    else:
        target = (entry["scryfall_id"], entry["oracle_id"], entry["name"])
    new = booking.add(*target, foil, proxy, location_id, quantity, entry["added_at"])
    return {"eintrag": new}


def move(booking: Booking, items: list[tuple[int, int]], location_id: int) -> dict:
    """Verschiebt Exemplare mehrerer Einträge. Foil und Proxy bleiben."""
    booking.location(location_id)
    if len({entry_id for entry_id, _ in items}) != len(items):
        raise Rejected("Ein Eintrag ist doppelt genannt.", 400)
    moved = 0
    for entry_id, count in items:
        entry = booking.entry(entry_id)
        if count > entry["quantity"]:
            raise Rejected(f"Von {entry['name']} gibt es dort nur {entry['quantity']}. Lade die Sammlung neu.")
        if entry["location_id"] != location_id:
            booking.move(entry, count, location_id, bool(entry["foil"]), bool(entry["proxy"]))
            moved += count
    return {"verschoben": moved}


def delete(booking: Booking, ids: list[int]) -> dict:
    count = 0
    for entry_id in set(ids):
        entry = booking.entry(entry_id)
        count += entry["quantity"]
        booking.take(entry, entry["quantity"])
    return {"geloescht": count}


def change_many(booking: Booking, changes_: list[EntryChange]) -> dict:
    """Sammeländerung: viele Einträge auf einmal. Weicht einer vom gesehenen Stand ab, ändert sich nichts."""
    con = booking.con
    if len({c.entry_id for c in changes_}) != len(changes_):
        raise Rejected("Ein Eintrag ist doppelt genannt.", 400)
    entries: dict[int, sqlite3.Row] = {}
    outdated = []
    for change in changes_:
        row = con.execute("SELECT * FROM entries WHERE id = ?", (change.entry_id,)).fetchone()
        now = row and Seen(
            row["scryfall_id"], bool(row["foil"]), bool(row["proxy"]), row["location_id"], row["quantity"]
        )
        if now == change.seen:
            entries[change.entry_id] = row
        else:
            outdated.append(row["name"] if row else _name_of(con, change.seen.scryfall_id))
    if outdated:
        more = f" und {len(outdated) - 5} weitere" if len(outdated) > 5 else ""
        raise Rejected(f"Nichts gebucht. Inzwischen geändert: {', '.join(outdated[:5])}{more}.")
    for change in changes_:
        for portion in change.portions:
            booking.location(portion.location_id)
            if portion.scryfall_id != change.seen.scryfall_id:
                _same_card(con, portion.scryfall_id, entries[change.entry_id])
    # Erst alles herausnehmen, dann alles ablegen. So stört sich nichts, wenn zwei Einträge die Plätze tauschen.
    for entry in entries.values():
        booking.take(entry, entry["quantity"])
    for change in changes_:
        entry = entries[change.entry_id]
        for p in change.portions:
            booking.add(
                p.scryfall_id, entry["oracle_id"], entry["name"], p.foil, p.proxy, p.location_id, p.quantity,
                entry["added_at"],
            )
    before = sum(entry["quantity"] for entry in entries.values())
    return {"eintraege": len(changes_), "exemplare": sum(p.quantity for c in changes_ for p in c.portions) - before}


def _name_of(con: sqlite3.Connection, scryfall_id: str) -> str:
    row = con.execute("SELECT name FROM cards.printings WHERE scryfall_id = ?", (scryfall_id,)).fetchone()
    return row[0] if row else "ein gelöschter Eintrag"


def _same_card(con: sqlite3.Connection, scryfall_id: str, entry: sqlite3.Row) -> None:
    row = con.execute("SELECT oracle_id FROM cards.printings WHERE scryfall_id = ?", (scryfall_id,)).fetchone()
    if row is None:
        raise Rejected(f"Die neue Druckversion von {entry['name']} kennt der Server nicht.", 400)
    if row[0] != entry["oracle_id"]:
        raise Rejected(f"Die neue Druckversion von {entry['name']} ist eine andere Karte.", 400)


def create_location(booking: Booking, place: Place, commanders: list[tuple[str, str]] | None = None) -> dict:
    """Legt einen Lagerort an. Ein neues Deck braucht einen oder zwei Commander."""
    name = _clean(place.name)
    if booking.con.execute("SELECT 1 FROM locations WHERE kind = ? AND name = ?", (place.kind, name)).fetchone():
        raise Rejected(f"Den Lagerort {place.kind.capitalize()}: {name} gibt es schon.")
    if place.kind == "deck" and not 1 <= len(commanders or []) <= 2:
        raise Rejected("Ein neues Deck braucht einen oder zwei Commander.", 400)
    return {"lagerort_id": _location_id(booking, place, commanders)}


def set_display_name(booking: Booking, decklist_id: int, value: str | None) -> dict:
    """Anzeigename aus der App, leer heißt: wieder vom Commander."""
    if not booking.con.execute("SELECT 1 FROM decklists WHERE id = ?", (decklist_id,)).fetchone():
        raise Rejected("Diese Deckliste gibt es nicht mehr. Lade neu.")
    try:
        text = changes.apply_display_name(booking.con, decklist_id, value)
    except changes.ChangeRejected as error:
        raise Rejected(str(error), 400) from error
    _log(booking, decklist_id, text)
    return {"anzeigename": queries.display_name(booking.con, decklist_id)}


def rename_location(
    booking: Booking, location_id: int, kind: str, name: str, merge: bool, container: str | None = None,
) -> dict:
    location = booking.location(location_id)
    name = _clean(name)
    if (location["kind"], location["name"]) == PROXIES and (kind, name) == PROXIES:
        # Bei Proxies lässt sich nur der Behälter ändern.
        booking.con.execute("UPDATE locations SET container = ? WHERE id = ?", (container or "box", location_id))
        return {"lagerort_id": location_id}
    _not_proxies(location)
    if (kind, name) == PROXIES:
        raise Rejected("„Bulk: Proxies“ ist fest vergeben.")
    other = booking.con.execute(
        "SELECT * FROM locations WHERE kind = ? AND name = ? AND id != ?", (kind, name, location_id)
    ).fetchone()
    if other and not merge:
        raise Rejected(f"Den Lagerort {kind.capitalize()}: {name} gibt es schon. Zusammenführen?")
    if other:
        return delete_location(booking, location_id, other["id"])
    deck = booking.con.execute("SELECT * FROM decklists WHERE location_id = ?", (location_id,)).fetchone()
    booking.con.execute(
        "UPDATE locations SET kind = ?, name = ?, container = ? WHERE id = ?",
        (kind, name, (container or "box") if kind == "bulk" else None, location_id),
    )
    if deck and kind == "bulk":
        booking.con.execute("UPDATE decklists SET location_id = NULL WHERE id = ?", (deck["id"],))
        _log(booking, deck["id"], f"Lagerort ist jetzt Bulk: {name}, die Deckliste ist wieder eine Deckidee.")
    elif deck and deck["name"] != name:
        if booking.con.execute("SELECT 1 FROM decklists WHERE name = ? AND id != ?", (name, deck["id"])).fetchone():
            raise Rejected(f"Es gibt schon eine Deckliste „{name}“.")
        booking.con.execute("UPDATE decklists SET name = ? WHERE id = ?", (name, deck["id"]))
        _log(booking, deck["id"], f"Umbenannt von {deck['name']} in {name}.")
    elif kind == "deck" and not deck:
        oracle_ids = {r[0] for r in booking.con.execute("SELECT oracle_id FROM entries WHERE location_id = ?", (location_id,))}
        booking.touched.setdefault(location_id, set()).update(oracle_ids)
        deck_of(booking, location_id)
    return {"lagerort_id": location_id}


def delete_location(booking: Booking, location_id: int, target_id: int | None) -> dict:
    """Löscht einen Lagerort, seine Karten kommen nach `target_id`. Ohne Ziel geht das nur, wenn er leer ist."""
    location = booking.location(location_id)
    _not_proxies(location)
    if target_id == location_id:
        raise Rejected("Ziel und Lagerort sind gleich.", 400)
    full = booking.con.execute("SELECT 1 FROM entries WHERE location_id = ?", (location_id,)).fetchone()
    if full and target_id is None:
        raise Rejected("Der Lagerort ist nicht leer. Wohin sollen seine Karten?", 400)
    booking.location(target_id)
    for entry in booking.con.execute("SELECT * FROM entries WHERE location_id = ?", (location_id,)).fetchall():
        booking.move(entry, entry["quantity"], target_id, bool(entry["foil"]), bool(entry["proxy"]))
    booking.finish()
    booking.touched.pop(location_id, None)
    deck = booking.con.execute("SELECT * FROM decklists WHERE location_id = ?", (location_id,)).fetchone()
    if deck:
        booking.con.execute("UPDATE decklists SET location_id = NULL WHERE id = ?", (deck["id"],))
        _log(booking, deck["id"], "Lagerort gelöscht, die Deckliste ist wieder eine Deckidee.")
    booking.con.execute("DELETE FROM locations WHERE id = ?", (location_id,))
    return {"lagerort_id": target_id}


def check_off(booking: Booking, ids: list[int]) -> dict:
    for move_id in ids:
        done = booking.con.execute(
            "UPDATE moves SET done_at = ? WHERE id = ? AND done_at IS NULL", (_now(), move_id)
        )
        if done.rowcount != 1:
            raise Rejected(f"Die Nummer {move_id} steht nicht offen auf der Umsteck-Liste. Lade neu.")
    return {"abgehakt": len(ids)}


# --- Hilfen ---


def _location_id(booking: Booking, place: Place, commanders: list[tuple[str, str]] | None = None) -> int:
    kind, name = place.kind, _clean(place.name)
    row = booking.con.execute("SELECT id FROM locations WHERE kind = ? AND name = ?", (kind, name)).fetchone()
    if row:
        return row[0]
    container = (place.container or "box") if kind == "bulk" else None
    new = booking.con.execute(
        "INSERT INTO locations (kind, name, container) VALUES (?, ?, ?)", (kind, name, container)
    ).lastrowid
    deck_of(booking, new, commanders)
    return new


def _clean(name: str) -> str:
    name = " ".join(name.split())
    if not 1 <= len(name) <= changes.MAX_DECK_NAME:
        raise Rejected(f"Der Name muss 1 bis {changes.MAX_DECK_NAME} Zeichen lang sein.", 400)
    return name


def _not_proxies(location: sqlite3.Row) -> None:
    if (location["kind"], location["name"]) == PROXIES:
        raise Rejected("„Bulk: Proxies“ ist fest und lässt sich nicht ändern oder löschen.")


def _count(quantity: int, name: str) -> str:
    return f"{quantity}x {name}" if quantity > 1 else name


def _log(booking: Booking, decklist_id: int, text: str) -> None:
    booking.con.execute(
        "INSERT INTO changelog (decklist_id, at, author, text) VALUES (?, ?, ?, ?)",
        (decklist_id, _now(), booking.author, text),
    )


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
