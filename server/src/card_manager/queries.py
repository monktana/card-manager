"""Alle lesenden Abfragen. Die Ergebnisse sind schon so benannt, wie Claude sie sieht."""

import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from card_manager import analysis
from card_manager.db import Database
from card_manager.names import CardNames, CardsMissing, fold

ColorMode = Literal["genau", "enthält", "höchstens"]
Sort = Literal["name", "manawert", "preis", "hinzugefügt", "set"]
NO_LOCATION = "Ohne Lagerort"
DECK_LIMIT = re.compile(r"A deck can have (?:any number of|up to (?P<up_to>\w+)) cards named")
NUMBERS = {"seven": 7, "nine": 9}


class NotFound(Exception):
    pass


class BadRequest(Exception):
    pass


# --- Exemplare ---


@dataclass(frozen=True)
class Copy:
    """Ein Eintrag der Sammlung samt Druckversion."""

    id: int
    scryfall_id: str
    location_id: int | None
    oracle_id: str
    name: str
    quantity: int
    foil: bool
    proxy: bool
    kind: str | None
    location: str
    printing: str
    set_code: str
    lang: str
    rarity: str
    price: float | None
    added_at: str
    data: dict

    @property
    def free(self) -> bool:
        """Frei ist, was in keinem Deck steckt."""
        return self.kind != "deck"

    def describe(self) -> dict:
        result: dict = {"anzahl": self.quantity, "lagerort": self.location, "druck": self.printing}
        if self.foil:
            result["foil"] = True
        if self.proxy:
            result["proxy"] = True
        if self.price is not None:
            result["eur"] = self.price
        return result


def location_label(kind: str | None, name: str | None) -> str:
    return f"{kind.capitalize()}: {name}" if kind else NO_LOCATION


def display_name(con: sqlite3.Connection, decklist_id: int) -> str:
    """Der gesetzte Anzeigename, sonst die Commander („A + B“), sonst der technische Name."""
    name, own = con.execute("SELECT name, display_name FROM decklists WHERE id = ?", (decklist_id,)).fetchone()
    if own:
        return own
    commanders = [row[0] for row in con.execute(
        "SELECT name FROM decklist_lines WHERE decklist_id = ? AND section = 'commander' ORDER BY name",
        (decklist_id,),
    )]
    return " + ".join(commanders) or name


def copies(con: sqlite3.Connection, oracle_ids: list[str] | None = None) -> list[Copy]:
    """Alle Exemplare oder nur die zu bestimmten Karten."""
    where = "WHERE e.oracle_id IN (SELECT value FROM json_each(?))" if oracle_ids is not None else ""
    rows = con.execute(
        # Deutsche Drucke haben bei Scryfall meist keinen Preis, dann gilt der englische.
        f"""SELECT e.*, l.kind, l.name AS location_name, p.set_code, p.collector_number, p.lang, p.rarity,
                   COALESCE(p.eur, en.eur) AS eur, COALESCE(p.eur_foil, en.eur_foil) AS eur_foil, c.data
            FROM entries e
            LEFT JOIN locations l ON l.id = e.location_id
            LEFT JOIN (SELECT scryfall_id, set_code, collector_number, lang, '' AS rarity, NULL AS eur, NULL AS eur_foil
                       FROM main.printing_cache
                       WHERE scryfall_id NOT IN (SELECT scryfall_id FROM cards.printings)
                       UNION ALL SELECT scryfall_id, set_code, collector_number, lang, rarity, eur, eur_foil
                       FROM cards.printings) p ON p.scryfall_id = e.scryfall_id
            LEFT JOIN cards.printings en
                   ON en.set_code = p.set_code AND en.collector_number = p.collector_number AND en.lang = 'en'
            LEFT JOIN cards.cards c ON c.oracle_id = e.oracle_id
            {where} ORDER BY e.name, e.id""",
        (json.dumps(oracle_ids),) if oracle_ids is not None else (),
    ).fetchall()
    return [
        Copy(
            id=r["id"], scryfall_id=r["scryfall_id"], location_id=r["location_id"],
            oracle_id=r["oracle_id"], name=r["name"], quantity=r["quantity"], foil=bool(r["foil"]),
            proxy=bool(r["proxy"]), kind=r["kind"], location=location_label(r["kind"], r["location_name"]),
            printing=f"{r['set_code'].upper()} {r['collector_number']} {r['lang']}" if r["set_code"] else "unbekannt",
            set_code=r["set_code"] or "", lang=r["lang"] or "", rarity=r["rarity"] or "",
            price=None if r["proxy"] else r["eur_foil"] if r["foil"] else r["eur"],
            added_at=r["added_at"], data=json.loads(r["data"]) if r["data"] else {"name": r["name"]},
        )
        for r in rows
    ]


def ownership(owned: list[Copy]) -> dict:
    result = {
        "gesamt": sum(c.quantity for c in owned),
        "frei": sum(c.quantity for c in owned if c.free and not c.proxy),
    }
    proxies = sum(c.quantity for c in owned if c.proxy)
    if proxies:
        result["davon_proxies"] = proxies
        result["frei_proxies"] = sum(c.quantity for c in owned if c.free and c.proxy)
    return result


# --- Karten beschreiben ---


def full_text(data: dict) -> str:
    return "\n//\n".join(face.get("oracle_text") or "" for face in analysis.faces(data))


def allowed_copies(data: dict) -> int | None:
    """Wie oft eine Karte in ein Commander-Deck darf, None heißt beliebig oft."""
    if "Basic" in (data.get("type_line") or ""):
        return None
    limit = DECK_LIMIT.search(full_text(data))
    if limit is None:
        return 1
    return NUMBERS.get(limit["up_to"]) if limit["up_to"] else None


def deck_problems(lines: list[tuple[str, str, int, dict]]) -> list[str]:
    """Was den Commander-Regeln widerspricht. Je Zeile: Name, Bereich, Anzahl, Kartendaten."""
    commanders = [data for _, section, _, data in lines if section == "commander"]
    identity = {color for data in commanders for color in data.get("color_identity", [])}
    identity_known = bool(commanders) and all("color_identity" in data for data in commanders)
    counts: dict[str, int] = {}
    cards: dict[str, dict] = {}
    for name, section, quantity, data in lines:
        if section != "kandidaten" and "commander_legal" in data:  # sonst fehlen die Kartendaten
            counts[name] = counts.get(name, 0) + quantity
            cards[name] = data
    problems = []
    for name, data in cards.items():
        limit = allowed_copies(data)
        if limit is not None and counts[name] > limit:
            problems.append(f"{name} ist {counts[name]}x im Deck, erlaubt ist {limit}x.")
        if data.get("commander_legal") != "legal":
            problems.append(f"{name} ist im Commander-Format nicht erlaubt.")
        if identity_known and not set(data.get("color_identity", [])) <= identity:
            problems.append(f"{name} passt nicht zur Farbidentität des Commanders.")
    return problems


def colors_of(data: dict) -> set[str]:
    if "colors" in data:
        return set(data["colors"])
    return {color for face in analysis.faces(data) for color in face.get("colors") or []}


def brief(data: dict, text: bool = False) -> dict:
    cost = " // ".join(face["mana_cost"] for face in analysis.faces(data) if face.get("mana_cost"))
    result = {
        "name": data["name"],
        "kosten": data.get("mana_cost") or cost,
        "typ": data.get("type_line") or analysis.type_line(data),
        "manawert": analysis.mana_value(data),
        "farbidentitaet": "".join(c for c in analysis.COLORS if c in data.get("color_identity", [])) or "C",
    }
    if text:
        result["text"] = full_text(data)
    return result


def _face(face: dict) -> dict:
    result = {"name": face.get("name"), "kosten": face.get("mana_cost"), "typ": face.get("type_line")}
    if face.get("power") is not None:
        result["staerke"] = f"{face['power']}/{face['toughness']}"
    for key, label in (("loyalty", "loyalitaet"), ("defense", "verteidigung"), ("oracle_text", "text")):
        if face.get(key):
            result[label] = face[key]
    return {key: value for key, value in result.items() if value}


def describe(data: dict) -> dict:
    result = _face(data)
    if data.get("faces"):
        result = {"name": data["name"], "seiten": [_face(face) for face in data["faces"]]}
    return result | {
        "manawert": analysis.mana_value(data),
        "farbidentitaet": "".join(c for c in analysis.COLORS if c in data.get("color_identity", [])) or "C",
        "commander_legal": data.get("commander_legal") == "legal",
        "game_changer": bool(data.get("game_changer")),
    }


# --- Sammlung ---


@dataclass(frozen=True)
class Filter:
    name: str | None = None
    text: str | None = None
    type: str | None = None
    identity: str | None = None
    identity_mode: ColorMode = "höchstens"
    colors: str | None = None
    colors_mode: ColorMode = "enthält"
    min_value: int | None = None
    max_value: int | None = None
    rarity: str | None = None
    set_code: str | None = None
    location: str | None = None
    only_free: bool = False
    foil: bool | None = None
    proxy: bool | None = None
    lang: str | None = None
    min_price: float | None = None
    max_price: float | None = None


def _color_set(text: str) -> set[str]:
    letters = set(text.upper().replace(" ", ""))
    if not letters <= set("WUBRGC"):
        raise BadRequest(f"Farben „{text}“: erlaubt sind die Buchstaben W, U, B, R, G und C für farblos.")
    return letters - {"C"}


def _color_test(wanted: str | None, mode: ColorMode) -> Callable[[set[str]], bool]:
    if wanted is None:
        return lambda have: True
    want = _color_set(wanted)
    if mode == "genau" or (mode == "enthält" and not want):  # „enthält farblos“ heißt: ohne Farbe
        return lambda have: have == want
    return (lambda have: have >= want) if mode == "enthält" else (lambda have: have <= want)


def _card_matches(filter: Filter, names: str, data: dict, identity_ok, colors_ok) -> bool:
    if filter.name and fold(filter.name) not in names:
        return False
    if filter.text and fold(filter.text) not in fold(full_text(data)):
        return False
    if filter.type:
        types = fold(data.get("type_line") or analysis.type_line(data)).replace("—", " ").split()
        if not all(word in types for word in fold(filter.type).split()):
            return False
    value = analysis.mana_value(data)
    if filter.min_value is not None and value < filter.min_value:
        return False
    if filter.max_value is not None and value > filter.max_value:
        return False
    return identity_ok(set(data.get("color_identity", []))) and colors_ok(colors_of(data))


def _copy_matches(filter: Filter, copy: Copy) -> bool:
    return (
        (not filter.rarity or copy.rarity == filter.rarity.lower())
        and (not filter.set_code or copy.set_code == filter.set_code.lower())
        and (not filter.location or fold(filter.location) in fold(copy.location))
        and (not filter.only_free or copy.free)
        and (filter.foil is None or copy.foil == filter.foil)
        and (filter.proxy is None or copy.proxy == filter.proxy)
        and (not filter.lang or copy.lang == filter.lang.lower())
        and (filter.min_price is None or (copy.price is not None and copy.price >= filter.min_price))
        and (filter.max_price is None or (copy.price is not None and copy.price <= filter.max_price))
    )


SORT_KEYS: dict[str, Callable[[list[Copy]], object]] = {
    "name": lambda group: 0,
    "manawert": lambda group: analysis.mana_value(group[0].data),
    "preis": lambda group: -max((c.price or 0 for c in group), default=0),
    "set": lambda group: min(c.set_code for c in group),
}


def search_collection(
    db: Database, filter: Filter, sort: Sort = "name", with_text: bool = False, limit: int = 50, offset: int = 0
) -> dict:
    identity_ok = _color_test(filter.identity, filter.identity_mode)
    colors_ok = _color_test(filter.colors, filter.colors_mode)
    with db.transaction() as con:
        _require_cards(con)
        owned = copies(con)
        german = con.execute(
            """SELECT oracle_id, group_concat(DISTINCT printed_name) AS names FROM cards.printings
               WHERE lang = 'de' AND oracle_id IN (SELECT oracle_id FROM entries) GROUP BY oracle_id"""
        ).fetchall()
    german_names = {row["oracle_id"]: row["names"] or "" for row in german}

    all_groups: dict[str, list[Copy]] = {}
    for copy in owned:
        all_groups.setdefault(copy.oracle_id, []).append(copy)
    found: list[tuple[list[Copy], list[Copy]]] = []
    for oracle_id, group in all_groups.items():
        names = fold(f"{group[0].name}\n{german_names.get(oracle_id, '')}")
        if _card_matches(filter, names, group[0].data, identity_ok, colors_ok):
            matching = [copy for copy in group if _copy_matches(filter, copy)]
            if matching:
                found.append((matching, group))

    found.sort(key=lambda pair: fold(pair[0][0].name))
    if sort == "hinzugefügt":
        found.sort(key=lambda pair: max(c.added_at for c in pair[0]), reverse=True)
    else:
        found.sort(key=lambda pair: SORT_KEYS[sort](pair[0]))

    page = found[offset:offset + limit]
    result = {
        "karten_gefunden": len(found),
        "exemplare_gefunden": sum(c.quantity for matching, _ in found for c in matching),
        "karten": [
            brief(matching[0].data, with_text)
            | {"besitz": ownership(group), "exemplare": [c.describe() for c in matching]}
            for matching, group in page
        ],
    }
    if offset + len(page) < len(found):
        result["weiter_mit_ab"] = offset + len(page)
    return result


def _require_cards(con: sqlite3.Connection) -> None:
    if not con.execute("SELECT EXISTS (SELECT 1 FROM cards.cards)").fetchone()[0]:
        raise CardsMissing


# --- Einzelne Karten ---


def read_card(db: Database, names: CardNames, name: str, rulings: bool = False) -> dict:
    oracle_id = names.resolve(name)
    with db.transaction() as con:
        data = json.loads(con.execute("SELECT data FROM cards.cards WHERE oracle_id = ?", (oracle_id,)).fetchone()[0])
        german = con.execute(
            """SELECT printed_name, printed_text FROM cards.printings WHERE oracle_id = ? AND lang = 'de'
               ORDER BY printed_text IS NULL, released_at DESC LIMIT 1""",
            (oracle_id,),
        ).fetchone()
        price = con.execute("SELECT MIN(eur) FROM cards.printings WHERE oracle_id = ?", (oracle_id,)).fetchone()[0]
        owned = copies(con, [oracle_id])
        decks = con.execute(
            """SELECT d.name, l.section, l.quantity FROM decklist_lines l JOIN decklists d ON d.id = l.decklist_id
               WHERE l.oracle_id = ? ORDER BY d.name""",
            (oracle_id,),
        ).fetchall()
        rules = con.execute(
            "SELECT published_at, comment FROM cards.rulings WHERE oracle_id = ? ORDER BY published_at", (oracle_id,)
        ).fetchall() if rulings else []

    result = describe(data)
    if german:
        result["deutsch"] = {"name": german["printed_name"], "text": german["printed_text"]}
    result["guenstigster_druck_eur"] = price
    result["besitz"] = ownership(owned) | {"exemplare": [c.describe() for c in owned]}
    result["in_decklisten"] = [{"deck": d["name"], "bereich": d["section"], "anzahl": d["quantity"]} for d in decks]
    if rulings:
        result["rulings"] = [f"{r['published_at']}: {r['comment']}" for r in rules]
    return result


def ownership_of(db: Database, oracle_ids: list[str]) -> dict[str, dict]:
    with db.transaction() as con:
        owned = copies(con, oracle_ids)
    return {oid: ownership([c for c in owned if c.oracle_id == oid]) for oid in oracle_ids}


# --- Decklisten ---


def _decklist(con: sqlite3.Connection, name: str) -> sqlite3.Row:
    rows = con.execute(
        """SELECT d.id, d.name, d.location_id, d.notes, l.kind, l.name AS location_name FROM decklists d
           LEFT JOIN locations l ON l.id = d.location_id ORDER BY d.name"""
    ).fetchall()
    exact = [row for row in rows if fold(row["name"]) == fold(name)]
    partial = [row for row in rows if fold(name) in fold(row["name"])]
    if exact:
        return exact[0]
    if len(partial) == 1:
        return partial[0]
    raise NotFound(f"Deckliste „{name}“ nicht eindeutig gefunden. Es gibt: " + ", ".join(r["name"] for r in rows))


def _lines(con: sqlite3.Connection, decklist_id: int) -> list[sqlite3.Row]:
    return con.execute(
        """SELECT l.*, c.data FROM decklist_lines l LEFT JOIN cards.cards c ON c.oracle_id = l.oracle_id
           WHERE l.decklist_id = ? ORDER BY l.name""",
        (decklist_id,),
    ).fetchall()


def _data(line: sqlite3.Row) -> dict:
    return json.loads(line["data"]) if line["data"] else {"name": line["name"]}


def _compare(con: sqlite3.Connection, deck: sqlite3.Row, lines: list[sqlite3.Row]) -> tuple[list[dict], list[dict]]:
    """Was dem Deck noch fehlt und was in seinem Lagerort zu viel liegt."""
    needed: dict[str, int] = {}
    names: dict[str, str] = {}
    for line in lines:
        if line["section"] != "kandidaten":
            needed[line["oracle_id"]] = needed.get(line["oracle_id"], 0) + line["quantity"]
            names[line["oracle_id"]] = line["name"]
    present: dict[str, int] = {}
    if deck["location_id"] is not None:
        for oracle_id, name, quantity in con.execute(
            "SELECT oracle_id, MIN(name), SUM(quantity) FROM entries WHERE location_id = ? GROUP BY oracle_id",
            (deck["location_id"],),
        ):
            present[oracle_id] = quantity
            names.setdefault(oracle_id, name)

    short = {oid: count - present.get(oid, 0) for oid, count in needed.items() if count > present.get(oid, 0)}
    free: dict[str, list[Copy]] = {}
    other_decks: dict[str, set[str]] = {}
    for copy in copies(con, list(short)):
        if copy.free:
            free.setdefault(copy.oracle_id, []).append(copy)
        else:
            other_decks.setdefault(copy.oracle_id, set()).add(copy.location)
    missing = []
    for oid, count in sorted(short.items(), key=lambda item: names[item[0]]):
        available = sum(c.quantity for c in free.get(oid, []))
        item: dict = {"name": names[oid], "fehlt": count}
        if available:
            item["umzustecken"] = min(count, available)
            item["liegt_in"] = [c.describe() for c in free[oid]]
        if count > available:
            item["zu_beschaffen"] = count - available
            if oid in other_decks:
                item["nur_in_anderen_decks"] = sorted(other_decks[oid])
        missing.append(item)
    extra = [
        {"name": names[oid], "anzahl": count - needed.get(oid, 0)}
        for oid, count in sorted(present.items(), key=lambda item: names[item[0]])
        if count > needed.get(oid, 0)
    ]
    return missing, extra


def planned_swaps(con: sqlite3.Connection, decklist_id: int) -> list[dict]:
    """Offene geplante Tausche und ob sie inzwischen möglich sind."""
    rows = con.execute(
        "SELECT * FROM swaps WHERE decklist_id = ? AND status = 'geplant' ORDER BY id", (decklist_id,)
    ).fetchall()
    result = []
    for row in rows:
        free = ownership(copies(con, [row["in_oracle_id"]]))
        item = {
            "nummer": row["id"], "raus": row["out_name"], "rein": row["in_name"], "anzahl": row["quantity"],
            "grund": row["reason"], "jetzt_möglich": free["frei"] >= row["quantity"],
        }
        if not item["jetzt_möglich"]:
            item["zu_beschaffen"] = row["quantity"] - free["frei"]
            if free.get("frei_proxies"):
                item["als_proxy_frei"] = free["frei_proxies"]
        if row["proxy_planned"]:
            item["als_proxy_geplant"] = True
        result.append(item)
    return result


def open_moves(con: sqlite3.Connection, decklist_id: int | None = None) -> list[dict]:
    """Was physisch noch umgesteckt werden muss."""
    rows = con.execute(
        """SELECT m.*, d.name AS deck, d.id AS deck_id FROM moves m JOIN decklists d ON d.id = m.decklist_id
           WHERE m.done_at IS NULL AND (?1 IS NULL OR m.decklist_id = ?1) ORDER BY m.id""",
        (decklist_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = {
            "nummer": row["id"], "deck": row["deck"], "deck_anzeigename": display_name(con, row["deck_id"]),
            "karte": row["name"], "anzahl": row["quantity"],
            "druck": row["printing"], "von": row["source"], "nach": row["target"],
        }
        result.append(item | {key: True for key in ("foil", "proxy") if row[key]})
    return result


def move_list(db: Database) -> list[dict]:
    with db.transaction() as con:
        return open_moves(con)


def list_decklists(db: Database) -> list[dict]:
    result = []
    with db.transaction() as con:
        for (name,) in con.execute("SELECT name FROM decklists ORDER BY name").fetchall():
            deck = _decklist(con, name)
            lines = _lines(con, deck["id"])
            missing, _ = _compare(con, deck, lines)
            result.append({
                "name": name,
                "anzeigename": display_name(con, deck["id"]),
                "gebaut": deck["location_id"] is not None,
                "commander": [line["name"] for line in lines if line["section"] == "commander"],
                "karten": sum(line["quantity"] for line in lines if line["section"] != "kandidaten"),
                "kandidaten": sum(line["quantity"] for line in lines if line["section"] == "kandidaten"),
                "fehlende_karten": sum(item["fehlt"] for item in missing),
                "geplante_tausche": len(planned := planned_swaps(con, deck["id"])),
                "davon_jetzt_möglich": sum(item["jetzt_möglich"] for item in planned),
                "noch_umzustecken": len(open_moves(con, deck["id"])),
            })
    return result


def read_decklist(db: Database, name: str, with_text: bool = False) -> dict:
    with db.transaction() as con:
        deck = _decklist(con, name)
        lines = _lines(con, deck["id"])
        missing, extra = _compare(con, deck, lines)
        candidates = [line["oracle_id"] for line in lines if line["section"] == "kandidaten"]
        owned = copies(con, candidates)
        planned = planned_swaps(con, deck["id"])
        moves = open_moves(con, deck["id"])
        shown = display_name(con, deck["id"])

    def entry(line: sqlite3.Row) -> dict:
        item = {"anzahl": line["quantity"], **brief(_data(line), with_text)}
        if line["category"]:
            item["kategorie"] = line["category"]
        if line["proxy_planned"]:
            item["als_proxy_geplant"] = True
        if line["section"] == "kandidaten":
            item["besitz"] = ownership([c for c in owned if c.oracle_id == line["oracle_id"]])
        return item

    sections = {
        section: [entry(line) for line in lines if line["section"] == section]
        for section in ("commander", "deck", "kandidaten")
    }
    count = sum(line["quantity"] for line in lines if line["section"] != "kandidaten")
    notes = []
    if count != 100:
        notes.append(f"Das Deck hat {count} statt 100 Karten.")
    if not sections["commander"]:
        notes.append("Es ist noch kein Commander gesetzt.")
    notes += deck_problems([(line["name"], line["section"], line["quantity"], _data(line)) for line in lines])
    return {
        "name": deck["name"],
        "anzeigename": shown,
        "gebaut": deck["location_id"] is not None,
        "lagerort": location_label(deck["kind"], deck["location_name"]) if deck["location_id"] is not None else None,
        "karten": count,
        "hinweise": notes,
        "notizen": deck["notes"],
        **sections,
        "fehlende_karten": missing,
        "ueberzaehlig_im_lagerort": extra,
        "geplante_tausche": planned,
        "umsteck_liste": moves,
    }


def analyse(
    db: Database, names: CardNames, name: str, without: list[str], plus: list[str], with_tokens: bool = False
) -> dict:
    """Auswertung eines Decks, auf Wunsch mit probeweise entfernten und ergänzten Karten."""
    out_ids = [names.resolve(card) for card in without]
    in_ids = [names.resolve(card) for card in plus]
    with db.transaction() as con:
        _require_cards(con)
        deck = _decklist(con, name)
        quantity: dict[str, int] = {}
        category: dict[str, str | None] = {}
        data: dict[str, dict] = {}
        for line in _lines(con, deck["id"]):
            if line["section"] != "kandidaten":
                oid = line["oracle_id"]
                quantity[oid] = quantity.get(oid, 0) + line["quantity"]
                category[oid] = line["category"]
                data[oid] = _data(line)
        for oid, card in zip(out_ids, without, strict=True):
            if not quantity.get(oid):
                raise BadRequest(f"„{card}“ ist nicht (oft genug) in der Deckliste {deck['name']}.")
            quantity[oid] -= 1
        for oid in in_ids:
            quantity[oid] = quantity.get(oid, 0) + 1
            if oid not in data:
                row = con.execute("SELECT data FROM cards.cards WHERE oracle_id = ?", (oid,)).fetchone()
                data[oid] = json.loads(row["data"])

        lines = [analysis.Line(data[oid], n, category.get(oid)) for oid, n in quantity.items() if n > 0]
        result = {"deck": deck["name"], **analysis.mana(lines)}
        if with_tokens:
            result["token"] = analysis.tokens(lines, token_lookup(con))
    return result


def token_lookup(con: sqlite3.Connection):
    """Kartendaten zu einer Token-ID (Scryfall-ID eines Drucks) oder None."""
    def lookup(token_id: str) -> dict | None:
        row = con.execute(
            """SELECT c.data FROM cards.printings p JOIN cards.cards c ON c.oracle_id = p.oracle_id
               WHERE p.scryfall_id = ?""",
            (token_id,),
        ).fetchone()
        return json.loads(row["data"]) if row else None
    return lookup


def token_image(con: sqlite3.Connection):
    """Bild-URL zu einer Token-ID oder None."""
    def image(token_id: str) -> str | None:
        row = con.execute("SELECT image_url FROM cards.printings WHERE scryfall_id = ?", (token_id,)).fetchone()
        return row["image_url"] if row else None
    return image


def changelog(db: Database, name: str, limit: int = 20) -> list[dict]:
    with db.transaction() as con:
        deck = _decklist(con, name)
        rows = con.execute(
            "SELECT at, author, text FROM changelog WHERE decklist_id = ? ORDER BY id DESC LIMIT ?", (deck["id"], limit)
        ).fetchall()
    return [{"wann": row["at"], "wer": row["author"], "was": row["text"]} for row in rows]
