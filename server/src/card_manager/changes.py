"""Alle Änderungen an Decklisten. Jede Funktion ist eine Transaktion: alles oder nichts.

Bei einem gebauten Deck ändert ein Tausch Deckliste und Lagerort gemeinsam. Exemplare kommen nur
aus Bulk, nie aus einem anderen Deck. Was hinausgeht, kommt in den Bulk,
aus dem die neue Karte kommt, ein Proxy nach Proxies, sonst in das genannte Ziel.
"""

import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from card_manager import journal, queries
from card_manager.db import Database
from card_manager.names import CardNames, UnknownCard, fold
from card_manager.queries import Copy, location_label

AUTHOR = "Claude"
PROXIES_NAME = "Proxies"
REPEAT_WINDOW = timedelta(minutes=10)
MAX_DECK_NAME = 60


class ChangeRejected(Exception):
    """Die Änderung geht nicht. Es wurde nichts geändert."""


class NotFree(ChangeRejected):
    """Die neue Karte liegt nicht (oft genug) frei. Ein geplanter Tausch wäre möglich."""


class NeedsTarget(ChangeRejected):
    """Es ist unklar, in welchen Bulk die Karte kommt, die hinausgeht."""


class _Rollback(Exception):
    pass


@dataclass(frozen=True)
class Swap:
    """Ein gewünschter Tausch, mit Kartennamen."""

    out: str | None = None
    into: str | None = None
    quantity: int = 1
    planned: bool = False
    copy_in: int | None = None
    copy_out: int | None = None
    proxy_planned: bool = False
    target: str | None = None


@dataclass(frozen=True)
class _Cards:
    out_id: str | None
    out_name: str | None
    in_id: str | None
    in_name: str | None


@dataclass(frozen=True)
class NewLine:
    name: str
    quantity: int = 1
    section: Literal["commander", "deck", "kandidaten"] = "deck"
    category: str | None = None
    proxy_planned: bool = False


# --- Tausch ---


def swap(db: Database, names: CardNames, deck_name: str, swaps: list[Swap], reason: str, again: bool = False) -> dict:
    """Führt Tausche aus oder merkt sie als geplant vor, alle zusammen oder keinen."""
    cards = [_cards_of(names, s) for s in swaps]
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        _reject_repeat(con, ["tausch", deck["id"], [asdict(s) for s in swaps]], again)
        done = []
        with journal.booking(con, AUTHOR, "Tausch", reason):
            for wish, card in zip(swaps, cards, strict=True):
                act = _plan if wish.planned else _execute
                done.append(act(con, deck, wish, card, reason))
        return {"deck": deck["name"], "tausche": done, **_after(con, deck)}


def preview(db: Database, names: CardNames, deck_name: str, swaps: list[Swap]) -> dict:
    """Probiert die Tausche der Reihe nach aus und nimmt alles zurück."""
    cards = [_cards_of(names, s) for s in swaps]
    result: dict = {}
    try:
        with db.transaction() as con:
            deck = _deck(con, deck_name)
            items = []
            for wish, card in zip(swaps, cards, strict=True):
                item = {"raus": card.out_name, "rein": card.in_name, "anzahl": wish.quantity}
                choice = _choices(con, card.in_id) if deck["location_id"] is not None else []
                con.execute("SAVEPOINT einzeln")
                try:
                    item = _execute(con, deck, wish, card, "Vorschau") | {"ergebnis": "sofort möglich"}
                    if any(move.get("proxy") and move["nach"] == _label(deck) for move in item["umstecken"]):
                        item["ergebnis"] = "sofort möglich, mit Proxy"
                except NotFree as error:
                    con.execute("ROLLBACK TO einzeln")
                    item |= {"ergebnis": "nur als geplanter Tausch möglich", "grund": str(error)}
                except NeedsTarget as error:
                    con.execute("ROLLBACK TO einzeln")
                    item |= {"ergebnis": "möglich, braucht ein Ziel", "grund": str(error)}
                except ChangeRejected as error:
                    con.execute("ROLLBACK TO einzeln")
                    item |= {"ergebnis": "nicht möglich", "grund": str(error)}
                con.execute("RELEASE einzeln")
                if choice:
                    item["freie_exemplare"] = choice
                items.append(item)
            result = {"deck": deck["name"], "tausche": items, **_after(con, deck)}
            result.pop("noch_umzustecken", None)  # Es wurde ja nichts bewegt.
            raise _Rollback
    except _Rollback:
        pass
    return result


def finish_planned(
    db: Database, names: CardNames, swap_id: int, execute: bool, reason: str,
    copy_in: int | None = None, copy_out: int | None = None, target: str | None = None,
) -> dict:
    """Führt einen geplanten Tausch aus oder verwirft ihn."""
    with db.transaction() as con:
        row = con.execute("SELECT * FROM swaps WHERE id = ?", (swap_id,)).fetchone()
        if row is None:
            raise ChangeRejected(f"Es gibt keinen geplanten Tausch mit der Nummer {swap_id}.")
        if row["status"] != "geplant":
            raise ChangeRejected(f"Der Tausch {swap_id} ist schon abgeschlossen ({row['status']}).")
        deck = con.execute(_DECK_SQL + " WHERE d.id = ?", (row["decklist_id"],)).fetchone()
        cards = _Cards(row["out_oracle_id"], row["out_name"], row["in_oracle_id"], row["in_name"])
        result = {"deck": deck["name"]}
        if execute:
            wish = Swap(
                quantity=row["quantity"], copy_in=copy_in, copy_out=copy_out, proxy_planned=bool(row["proxy_planned"]),
                target=target,
            )
            with journal.booking(con, AUTHOR, "Geplanter Tausch", reason):
                result["tausche"] = [_execute(con, deck, wish, cards, reason)]
        else:
            _log(con, deck, f"Geplanter Tausch verworfen: {_title(cards, row['quantity'])}. {reason}")
            result["verworfen"] = _title(cards, row["quantity"])
        con.execute(
            "UPDATE swaps SET status = ?, closed_at = ? WHERE id = ?",
            ("ausgeführt" if execute else "verworfen", _now(), swap_id),
        )
        return result | _after(con, deck)


def _execute(con: sqlite3.Connection, deck: sqlite3.Row, wish: Swap, cards: _Cards, reason: str) -> dict:
    built = deck["location_id"] is not None
    moves: list[dict] = []
    incoming: list[tuple[Copy, int]] = []
    outgoing: list[tuple[Copy, int]] = []
    if cards.out_id:
        _require_in_list(con, deck, cards, wish.quantity)
    if built:
        # Beides erst aussuchen, dann bewegen. Sonst wäre das Herausgenommene gleich wieder „frei“.
        if cards.in_id:
            incoming = _pick_free(con, cards, wish)
        if cards.out_id:
            outgoing = _pick_from_deck(con, deck, cards, wish)
        for copy, count in outgoing:
            moves.append(_move(con, deck, copy, count, _target(con, wish, copy, incoming)))
        for copy, count in incoming:
            moves.append(_move(con, deck, copy, count, deck["location_id"]))

    notes: list[str] = []
    if cards.out_id != cards.in_id:
        if cards.out_id and _remove(con, deck["id"], cards.out_id, wish.quantity):
            notes.append(f"{cards.out_name} war Commander.")
        if cards.in_id:
            notes += _concerns(con, deck, cards, wish.quantity)
            category = _take_candidate(con, deck["id"], cards.in_id, wish.quantity)
            proxy = all(copy.proxy for copy, _ in incoming) if built else wish.proxy_planned
            _add(con, deck["id"], cards.in_id, cards.in_name, "deck", wish.quantity, category, proxy)
    _log(con, deck, f"{_title(cards, wish.quantity)}. {reason}")
    result: dict = {"raus": cards.out_name, "rein": cards.in_name, "anzahl": wish.quantity, "umstecken": moves}
    if notes:
        result["hinweise"] = notes
    return result


def _plan(con: sqlite3.Connection, deck: sqlite3.Row, wish: Swap, cards: _Cards, reason: str) -> dict:
    if not cards.in_id:
        raise ChangeRejected("Ein geplanter Tausch braucht eine Karte, die hineinkommt.")
    if deck["location_id"] is None:
        raise ChangeRejected("Eine Deckidee braucht keine geplanten Tausche, dort geht jeder Tausch sofort.")
    if cards.out_id:
        _require_in_list(con, deck, cards, wish.quantity)
    same = con.execute(
        """SELECT id FROM swaps WHERE decklist_id = ? AND status = 'geplant' AND out_oracle_id IS ? AND in_oracle_id = ?""",
        (deck["id"], cards.out_id, cards.in_id),
    ).fetchone()
    if same:
        raise ChangeRejected(f"Dieser Tausch ist schon geplant (Nummer {same['id']}).")
    swap_id = con.execute(
        """INSERT INTO swaps (decklist_id, out_oracle_id, out_name, in_oracle_id, in_name, quantity, reason,
                              proxy_planned, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'geplant', ?)""",
        (deck["id"], cards.out_id, cards.out_name, cards.in_id, cards.in_name, wish.quantity, reason,
         wish.proxy_planned, _now()),
    ).lastrowid
    _log(con, deck, f"Geplant: {_title(cards, wish.quantity)}. {reason}")
    result = {"geplant_als": swap_id, "raus": cards.out_name, "rein": cards.in_name, "anzahl": wish.quantity}
    notes = _concerns(con, deck, cards, wish.quantity)
    return result | ({"hinweise": notes} if notes else {})


def _cards_of(names: CardNames, wish: Swap) -> _Cards:
    if not wish.out and not wish.into:
        raise ChangeRejected("Ein Tausch braucht mindestens eine Karte, die hinein- oder hinausgeht.")
    out_id = names.resolve(wish.out) if wish.out else None
    in_id = names.resolve(wish.into) if wish.into else None
    return _Cards(out_id, names.name_of(out_id) if out_id else None, in_id, names.name_of(in_id) if in_id else None)


def _title(cards: _Cards, quantity: int) -> str:
    count = f"{quantity}x " if quantity > 1 else ""
    if cards.out_name and cards.in_name:
        return f"Tausch {count}{cards.out_name} → {cards.in_name}"
    return f"Hinein: {count}{cards.in_name}" if cards.in_name else f"Hinaus: {count}{cards.out_name}"


def _concerns(con: sqlite3.Connection, deck: sqlite3.Row, cards: _Cards, quantity: int) -> list[str]:
    """Was gegen die neue Karte spricht. Verhindert nichts."""
    data = _card_data(con, cards.in_id)
    if data is None:
        return []
    notes = []
    if data.get("commander_legal") != "legal":
        notes.append(f"{cards.in_name} ist im Commander-Format nicht erlaubt.")
    commanders = con.execute(
        "SELECT oracle_id FROM decklist_lines WHERE decklist_id = ? AND section = 'commander'", (deck["id"],)
    ).fetchall()
    if commanders:
        allowed = {c for row in commanders for c in (_card_data(con, row[0]) or {}).get("color_identity", [])}
        if not set(data.get("color_identity", [])) <= allowed:
            notes.append(f"{cards.in_name} passt nicht zur Farbidentität des Commanders.")
    present = con.execute(
        """SELECT COALESCE(SUM(quantity), 0) FROM decklist_lines
           WHERE decklist_id = ? AND oracle_id = ? AND section != 'kandidaten'""",
        (deck["id"], cards.in_id),
    ).fetchone()[0]
    limit = queries.allowed_copies(data)
    if limit is not None and present + quantity > limit:
        notes.append(f"{cards.in_name} wäre dann {present + quantity}x im Deck, erlaubt ist {limit}x.")
    return notes


# --- Exemplare aussuchen und bewegen ---


def _pick_free(con: sqlite3.Connection, cards: _Cards, wish: Swap) -> list[tuple[Copy, int]]:
    owned = queries.copies(con, [cards.in_id])
    free = [copy for copy in owned if copy.free]
    if wish.copy_in is not None:
        chosen = [copy for copy in free if copy.id == wish.copy_in]
        if not chosen:
            raise ChangeRejected(f"Das Exemplar {wish.copy_in} ist kein freies Exemplar von {cards.in_name}.")
        return _allocate(chosen, wish.quantity, cards.in_name)
    real = [copy for copy in free if not copy.proxy]
    if sum(copy.quantity for copy in real) >= wish.quantity:
        # Normale Karten vor Foils.
        return _allocate(sorted(real, key=lambda c: (c.foil, c.id)), wish.quantity, cards.in_name)
    if any(copy.proxy for copy in free):
        ids = ", ".join(str(copy.id) for copy in free if copy.proxy)
        raise NotFree(f"{cards.in_name} ist nur als Proxy frei. Mit exemplar_rein ({ids}) geht es sofort.")
    if not owned:
        raise NotFree(f"{cards.in_name} ist nicht in der Sammlung.")
    decks = ", ".join(sorted({copy.location for copy in owned if not copy.free}))
    raise NotFree(f"{cards.in_name} ist nicht oft genug frei." + (f" Steckt in: {decks}." if decks else ""))


def _pick_from_deck(con: sqlite3.Connection, deck: sqlite3.Row, cards: _Cards, wish: Swap) -> list[tuple[Copy, int]]:
    here = [c for c in queries.copies(con, [cards.out_id]) if c.location_id == deck["location_id"]]
    if wish.copy_out is not None:
        here = [copy for copy in here if copy.id == wish.copy_out]
        if not here:
            raise ChangeRejected(f"Das Exemplar {wish.copy_out} von {cards.out_name} liegt nicht im Deck.")
    if sum(copy.quantity for copy in here) < wish.quantity:
        raise ChangeRejected(
            f"{cards.out_name} steht in der Deckliste, liegt aber nicht (oft genug) in {_label(deck)}. "
            "Das Deck sollte neu gescannt werden."
        )
    return _allocate(sorted(here, key=lambda c: (not c.proxy, c.foil, c.id)), wish.quantity, cards.out_name)


def _target(con: sqlite3.Connection, wish: Swap, copy: Copy, incoming: list[tuple[Copy, int]]) -> int:
    """Wohin eine Karte kommt, die das Deck verlässt."""
    bulks = con.execute("SELECT id, name FROM locations WHERE kind = 'bulk' ORDER BY name").fetchall()
    proxies = next((row["id"] for row in bulks if row["name"] == PROXIES_NAME), None)
    if wish.target:
        row = next((row for row in bulks if fold(row["name"]) == fold(wish.target)), None)
        if row is None:
            raise ChangeRejected(
                f"Es gibt keinen Bulk-Lagerort „{wish.target}“. Es gibt: " + ", ".join(r["name"] for r in bulks)
            )
        if row["id"] == proxies and not copy.proxy:
            raise ChangeRejected(f"{copy.name} ist eine echte Karte und gehört nicht nach Proxies.")
        return row["id"]
    if copy.proxy and proxies is not None:
        return proxies
    sources = {c.location_id for c, _ in incoming if c.kind == "bulk" and c.location_id != proxies}
    if len(sources) == 1:
        return sources.pop()
    raise NeedsTarget(
        f"Wohin kommt {copy.name}? Frag den Nutzer nach einem Bulk-Lagerort und gib ihn als ziel an. Es gibt: "
        + ", ".join(r["name"] for r in bulks if r["id"] != proxies)
    )


def _allocate(copies: list[Copy], quantity: int, name: str) -> list[tuple[Copy, int]]:
    result = []
    for copy in copies:
        take = min(copy.quantity, quantity)
        if take:
            result.append((copy, take))
            quantity -= take
    if quantity:
        raise ChangeRejected(f"Von diesem Exemplar von {name} gibt es nicht genug.")
    return result


def _move(con: sqlite3.Connection, deck: sqlite3.Row, copy: Copy, count: int, location_id: int) -> dict:
    """Verschiebt Exemplare und setzt sie auf die Umsteck-Liste."""
    # Frisch gelesen: Eine Bewegung davor im selben Tausch kann die Anzahl verändert haben.
    if count == con.execute("SELECT quantity FROM entries WHERE id = ?", (copy.id,)).fetchone()[0]:
        con.execute("DELETE FROM entries WHERE id = ?", (copy.id,))
    else:
        con.execute("UPDATE entries SET quantity = quantity - ? WHERE id = ?", (count, copy.id))
    con.execute(
        """INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT DO UPDATE SET quantity = quantity + excluded.quantity,
                                     added_at = MIN(added_at, excluded.added_at)""",
        (copy.scryfall_id, copy.oracle_id, copy.name, copy.foil, copy.proxy, location_id, count, copy.added_at),
    )
    kind, name = con.execute("SELECT kind, name FROM locations WHERE id = ?", (location_id,)).fetchone()
    target = location_label(kind, name)
    con.execute(
        """INSERT INTO moves (decklist_id, name, printing, foil, proxy, quantity, source, target, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (deck["id"], copy.name, copy.printing, copy.foil, copy.proxy, count, copy.location, target, _now()),
    )
    result: dict = {"karte": copy.name, "anzahl": count, "druck": copy.printing, "von": copy.location, "nach": target}
    if copy.foil:
        result["foil"] = True
    if copy.proxy:
        result["proxy"] = True
    return result


def _choices(con: sqlite3.Connection, oracle_id: str | None) -> list[dict]:
    if oracle_id is None:
        return []
    return [{"exemplar": copy.id, **copy.describe()} for copy in queries.copies(con, [oracle_id]) if copy.free]


def check_off(db: Database, ids: list[int]) -> dict:
    """Hakt Einträge der Umsteck-Liste ab."""
    with db.transaction() as con:
        for move_id in ids:
            done = con.execute("UPDATE moves SET done_at = ? WHERE id = ? AND done_at IS NULL", (_now(), move_id))
            if done.rowcount != 1:
                raise ChangeRejected(f"Die Nummer {move_id} steht nicht offen auf der Umsteck-Liste.")
        left = con.execute("SELECT COUNT(*) FROM moves WHERE done_at IS NULL").fetchone()[0]
    return {"abgehakt": len(ids), "noch_offen": left}


# --- Decklisten bearbeiten ---


def set_candidates(db: Database, names: CardNames, deck_name: str, lines: list[NewLine], reason: str) -> dict:
    """Setzt Kandidaten. Steht eine Karte schon dort, werden Anzahl und Angaben ersetzt."""
    resolved = _resolve_all(names, [line.name for line in lines])
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        for line, (oracle_id, name) in zip(lines, resolved, strict=True):
            con.execute(
                """INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, quantity, category, proxy_planned)
                   VALUES (?, ?, ?, 'kandidaten', ?, ?, ?)
                   ON CONFLICT (decklist_id, oracle_id, section) DO UPDATE SET quantity = excluded.quantity,
                       category = COALESCE(excluded.category, category), proxy_planned = excluded.proxy_planned""",
                (deck["id"], oracle_id, name, line.quantity, line.category, line.proxy_planned),
            )
        _log(con, deck, f"Kandidaten: {_list(name for _, name in resolved)}. {reason}")
        return {"deck": deck["name"], "kandidaten_gesetzt": [name for _, name in resolved]}


def remove_candidates(db: Database, names: CardNames, deck_name: str, cards: list[str], reason: str) -> dict:
    resolved = _resolve_all(names, cards)
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        for oracle_id, name in resolved:
            gone = con.execute(
                "DELETE FROM decklist_lines WHERE decklist_id = ? AND oracle_id = ? AND section = 'kandidaten'",
                (deck["id"], oracle_id),
            )
            if gone.rowcount != 1:
                raise ChangeRejected(f"{name} ist kein Kandidat von {deck['name']}.")
        _log(con, deck, f"Keine Kandidaten mehr: {_list(name for _, name in resolved)}. {reason}")
        return {"deck": deck["name"], "kandidaten_entfernt": [name for _, name in resolved]}


def set_categories(db: Database, names: CardNames, deck_name: str, categories: dict[str, str | None]) -> dict:
    """Setzt die Kategorie je Karte, None oder leer entfernt sie."""
    resolved = _resolve_all(names, list(categories))
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        for (oracle_id, name), category in zip(resolved, categories.values(), strict=True):
            _update_lines(con, deck, oracle_id, name, "category", (category or "").strip() or None)
        _log(con, deck, f"Kategorien gesetzt für: {_list(name for _, name in resolved)}.")
        return {"deck": deck["name"], "geändert": len(resolved)}


def set_proxy_planned(db: Database, names: CardNames, deck_name: str, cards: list[str], planned: bool) -> dict:
    resolved = _resolve_all(names, cards)
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        for oracle_id, name in resolved:
            _update_lines(con, deck, oracle_id, name, "proxy_planned", planned)
        what = "Als Proxy geplant" if planned else "Nicht mehr als Proxy geplant"
        _log(con, deck, f"{what}: {_list(name for _, name in resolved)}.")
        return {"deck": deck["name"], "geändert": len(resolved)}


def set_commanders(db: Database, names: CardNames, deck_name: str, cards: list[str], reason: str) -> dict:
    """Macht Karten des Decks zum Commander. Bisherige Commander bleiben als normale Karten im Deck."""
    resolved = _resolve_all(names, cards)
    if len({oracle_id for oracle_id, _ in resolved}) != len(resolved):
        raise ChangeRejected("Dieselbe Karte ist doppelt genannt.")
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        old = con.execute(
            "SELECT * FROM decklist_lines WHERE decklist_id = ? AND section = 'commander'", (deck["id"],)
        ).fetchall()
        for line in old:
            con.execute("DELETE FROM decklist_lines WHERE id = ?", (line["id"],))
            _add(con, deck["id"], line["oracle_id"], line["name"], "deck", line["quantity"], line["category"],
                 bool(line["proxy_planned"]))
        for oracle_id, name in resolved:
            line = con.execute(
                "SELECT * FROM decklist_lines WHERE decklist_id = ? AND oracle_id = ? AND section = 'deck'",
                (deck["id"], oracle_id),
            ).fetchone()
            if line is None:
                raise ChangeRejected(f"{name} ist nicht im Deck. Die Karte muss erst mit einem Tausch hinein.")
            _remove(con, deck["id"], oracle_id, 1)
            _add(con, deck["id"], oracle_id, name, "commander", 1, line["category"], bool(line["proxy_planned"]))
        _log(con, deck, f"Commander: {_list(name for _, name in resolved)}. {reason}")
        return {"deck": deck["name"], "commander": [name for _, name in resolved], **_after(con, deck)}


def create_idea(db: Database, names: CardNames, name: str, lines: list[NewLine], reason: str) -> dict:
    """Legt eine Deckidee an, also eine Deckliste ohne Lagerort."""
    resolved = _resolve_all(names, [line.name for line in lines])
    if sum(line.section == "commander" for line in lines) > 2:
        raise ChangeRejected("Ein Deck hat höchstens zwei Commander.")
    with db.transaction() as con:
        deck = _new_decklist(con, name)
        for line, (oracle_id, card) in zip(lines, resolved, strict=True):
            _add(con, deck["id"], oracle_id, card, line.section, line.quantity, line.category, line.proxy_planned)
        _log(con, deck, f"Deckidee angelegt. {reason}")
        return {"deck": deck["name"], **_after(con, deck)}


def copy_decklist(db: Database, deck_name: str, new_name: str, reason: str) -> dict:
    with db.transaction() as con:
        source = _deck(con, deck_name)
        deck = _new_decklist(con, new_name)
        con.execute(
            """INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, category, quantity, proxy_planned)
               SELECT ?, oracle_id, name, section, category, quantity, proxy_planned
               FROM decklist_lines WHERE decklist_id = ?""",
            (deck["id"], source["id"]),
        )
        con.execute(
            "UPDATE decklists SET notes = (SELECT notes FROM decklists WHERE id = ?) WHERE id = ?",
            (source["id"], deck["id"]),
        )
        _log(con, deck, f"Kopie von {source['name']}. {reason}")
        return {"deck": deck["name"], "kopie_von": source["name"], **_after(con, deck)}


def set_display_name(db: Database, deck_name: str, value: str | None, reason: str) -> dict:
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        text = apply_display_name(con, deck["id"], value)
        _log(con, deck, f"{text} {reason}")
        return {"deck": deck["name"], "anzeigename": queries.display_name(con, deck["id"])}


def apply_display_name(con: sqlite3.Connection, decklist_id: int, value: str | None) -> str:
    """Setzt den Anzeigenamen, leer heißt: wieder abgeleitet. Gibt den Text fürs Protokoll zurück."""
    value = " ".join((value or "").split()) or None
    if value is not None and len(value) > MAX_DECK_NAME:
        raise ChangeRejected(f"Der Anzeigename darf höchstens {MAX_DECK_NAME} Zeichen lang sein.")
    con.execute("UPDATE decklists SET display_name = ? WHERE id = ?", (value, decklist_id))
    return f"Anzeigename: {value}." if value else "Anzeigename wieder vom Commander."


MAX_NOTES = 30_000


def set_notes(db: Database, deck_name: str, text: str, reason: str) -> dict:
    """Ersetzt die Notizen. Der alte Stand bleibt in note_versions, falls etwas verloren geht."""
    text = text.strip()
    if len(text) > MAX_NOTES:
        raise ChangeRejected(f"Die Notizen sind {len(text)} Zeichen lang, erlaubt sind {MAX_NOTES}.")
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        old = con.execute("SELECT notes FROM decklists WHERE id = ?", (deck["id"],)).fetchone()[0]
        if old == text:
            return {"deck": deck["name"], "zeichen": len(text), "geaendert": False}
        if old:
            con.execute(
                "INSERT INTO note_versions (decklist_id, at, text) VALUES (?, ?, ?)", (deck["id"], _now(), old)
            )
        con.execute("UPDATE decklists SET notes = ? WHERE id = ?", (text, deck["id"]))
        _log(con, deck, f"Notizen geändert. {reason}")
        return {"deck": deck["name"], "zeichen": len(text), "geaendert": True}


def delete_idea(db: Database, deck_name: str) -> dict:
    """Löscht eine Deckidee mit Protokoll. Gebaute Decks lassen sich so nicht löschen."""
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        if deck["location_id"] is not None:
            raise ChangeRejected(f"„{deck['name']}“ ist ein gebautes Deck. Abgebaut lässt es sich mit deck_loeschen löschen.")
        con.execute("DELETE FROM decklists WHERE id = ?", (deck["id"],))
        return {"geloescht": deck["name"]}


def delete_deck(db: Database, deck_name: str, reason: str) -> dict:
    """Löscht ein abgebautes Deck: die Deckliste samt Protokoll und den leeren Lagerort.

    Voraussetzungen: Im Lagerort liegt kein Exemplar mehr, im Bereich Deck steht keine Karte mehr und auf der
    Umsteck-Liste ist nichts mehr offen. Commander, Kandidaten, Notizen und geplante Tausche gehen mit.
    """
    with db.transaction() as con:
        deck = _deck(con, deck_name)
        if deck["location_id"] is None:
            raise ChangeRejected(f"„{deck['name']}“ ist eine Deckidee. Lösch sie mit deckidee_loeschen.")
        problems = []
        copies = con.execute(
            "SELECT COALESCE(SUM(quantity), 0) FROM entries WHERE location_id = ?", (deck["location_id"],)
        ).fetchone()[0]
        if copies:
            problems.append(f"Im Lagerort liegen noch {copies} Exemplare. Sie müssen erst an einen anderen Lagerort.")
        cards = con.execute(
            "SELECT COALESCE(SUM(quantity), 0) FROM decklist_lines WHERE decklist_id = ? AND section = 'deck'",
            (deck["id"],),
        ).fetchone()[0]
        if cards:
            problems.append(f"In der Deckliste stehen noch {cards} Karten im Bereich Deck.")
        moves = con.execute(
            "SELECT COUNT(*) FROM moves WHERE decklist_id = ? AND done_at IS NULL", (deck["id"],)
        ).fetchone()[0]
        if moves:
            problems.append(f"Auf der Umsteck-Liste sind noch {moves} Einträge offen.")
        if problems:
            raise ChangeRejected(f"„{deck['name']}“ lässt sich noch nicht löschen. " + " ".join(problems))
        with journal.booking(con, AUTHOR, "Deck gelöscht", reason):
            con.execute("DELETE FROM decklists WHERE id = ?", (deck["id"],))
            con.execute("DELETE FROM locations WHERE id = ?", (deck["location_id"],))
        return {"geloescht": deck["name"], "lagerort_geloescht": f"Deck: {deck['location_name']}"}


# --- Hilfen ---

_DECK_SQL = """SELECT d.id, d.name, d.location_id, l.kind, l.name AS location_name
               FROM decklists d LEFT JOIN locations l ON l.id = d.location_id"""


def _deck(con: sqlite3.Connection, name: str) -> sqlite3.Row:
    """Zum Ändern muss der Name ganz stimmen, beim Lesen reicht ein Teil."""
    rows = con.execute(_DECK_SQL + " ORDER BY d.name").fetchall()
    for row in rows:
        if fold(row["name"]) == fold(name):
            return row
    raise ChangeRejected(f"Es gibt keine Deckliste „{name}“. Es gibt: " + ", ".join(row["name"] for row in rows))


def _new_decklist(con: sqlite3.Connection, name: str) -> sqlite3.Row:
    name = " ".join(name.split())
    if not 1 <= len(name) <= MAX_DECK_NAME:
        raise ChangeRejected(f"Der Name muss 1 bis {MAX_DECK_NAME} Zeichen lang sein.")
    if any(fold(row["name"]) == fold(name) for row in con.execute("SELECT name FROM decklists")):
        raise ChangeRejected(f"Die Deckliste „{name}“ gibt es schon.")
    new = con.execute("INSERT INTO decklists (name, created_at) VALUES (?, ?)", (name, _now())).lastrowid
    return con.execute(_DECK_SQL + " WHERE d.id = ?", (new,)).fetchone()


def _resolve_all(names: CardNames, cards: list[str]) -> list[tuple[str, str]]:
    """Alle Namen auf einmal, damit Claude auch alle Fehler auf einmal erfährt."""
    resolved, errors = [], []
    for card in cards:
        try:
            oracle_id = names.resolve(card)
            resolved.append((oracle_id, names.name_of(oracle_id)))
        except UnknownCard as error:
            errors.append(str(error))
    if errors:
        raise ChangeRejected(" ".join(errors))
    return resolved


def _card_data(con: sqlite3.Connection, oracle_id: str | None) -> dict | None:
    row = con.execute("SELECT data FROM cards.cards WHERE oracle_id = ?", (oracle_id,)).fetchone()
    return json.loads(row["data"]) if row else None


def _require_in_list(con: sqlite3.Connection, deck: sqlite3.Row, cards: _Cards, quantity: int) -> None:
    have = con.execute(
        """SELECT COALESCE(SUM(quantity), 0) FROM decklist_lines
           WHERE decklist_id = ? AND oracle_id = ? AND section != 'kandidaten'""",
        (deck["id"], cards.out_id),
    ).fetchone()[0]
    if have < quantity:
        raise ChangeRejected(f"{cards.out_name} ist nicht (oft genug) in der Deckliste {deck['name']}.")


def _add(
    con: sqlite3.Connection, deck_id: int, oracle_id: str, name: str, section: str, quantity: int,
    category: str | None, proxy: bool,
) -> None:
    con.execute(
        """INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, quantity, category, proxy_planned)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (decklist_id, oracle_id, section) DO UPDATE SET quantity = quantity + excluded.quantity,
               category = COALESCE(category, excluded.category), proxy_planned = proxy_planned AND excluded.proxy_planned""",
        (deck_id, oracle_id, name, section, quantity, category, proxy),
    )


def _remove(con: sqlite3.Connection, deck_id: int, oracle_id: str, quantity: int) -> bool:
    """Nimmt Karten aus Deck und notfalls Commander. Sagt, ob ein Commander betroffen war."""
    lines = con.execute(
        """SELECT id, section, quantity FROM decklist_lines
           WHERE decklist_id = ? AND oracle_id = ? AND section != 'kandidaten' ORDER BY section = 'commander'""",
        (deck_id, oracle_id),
    ).fetchall()
    commander = False
    for line in lines:
        take = min(quantity, line["quantity"])
        if take:
            _shrink(con, line, take)
            quantity -= take
            commander |= line["section"] == "commander"
    return commander


def _take_candidate(con: sqlite3.Connection, deck_id: int, oracle_id: str, quantity: int) -> str | None:
    """Wer ins Deck kommt, ist kein Kandidat mehr. Gibt die Kategorie weiter."""
    line = con.execute(
        "SELECT * FROM decklist_lines WHERE decklist_id = ? AND oracle_id = ? AND section = 'kandidaten'",
        (deck_id, oracle_id),
    ).fetchone()
    if line is None:
        return None
    _shrink(con, line, min(quantity, line["quantity"]))
    return line["category"]


def _shrink(con: sqlite3.Connection, line: sqlite3.Row, count: int) -> None:
    if count == line["quantity"]:
        con.execute("DELETE FROM decklist_lines WHERE id = ?", (line["id"],))
    else:
        con.execute("UPDATE decklist_lines SET quantity = quantity - ? WHERE id = ?", (count, line["id"]))


def _update_lines(con: sqlite3.Connection, deck: sqlite3.Row, oracle_id: str, name: str, column: str, value) -> None:
    changed = con.execute(
        f"UPDATE decklist_lines SET {column} = ? WHERE decklist_id = ? AND oracle_id = ?",
        (value, deck["id"], oracle_id),
    )
    if changed.rowcount == 0:
        raise ChangeRejected(f"{name} steht nicht in der Deckliste {deck['name']}.")


def _after(con: sqlite3.Connection, deck: sqlite3.Row) -> dict:
    count = con.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM decklist_lines WHERE decklist_id = ? AND section != 'kandidaten'",
        (deck["id"],),
    ).fetchone()[0]
    result = {"karten_im_deck_danach": count}
    if deck["location_id"] is not None:
        result["noch_umzustecken"] = len(queries.open_moves(con, deck["id"]))
    return result


def _label(deck: sqlite3.Row) -> str:
    return location_label(deck["kind"], deck["location_name"])


def _list(names) -> str:
    return ", ".join(names)


def _log(con: sqlite3.Connection, deck: sqlite3.Row, text: str) -> None:
    con.execute(
        "INSERT INTO changelog (decklist_id, at, author, text) VALUES (?, ?, ?, ?)",
        (deck["id"], _now(), AUTHOR, text.strip()),
    )


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _reject_repeat(con: sqlite3.Connection, request: list, again: bool) -> None:
    """Fängt ab, dass derselbe Aufruf versehentlich zweimal ankommt."""
    key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    oldest = (datetime.now(UTC) - REPEAT_WINDOW).isoformat(timespec="seconds")
    con.execute("DELETE FROM requests WHERE at < ?", (oldest,))
    if con.execute("SELECT 1 FROM requests WHERE key = ?", (key,)).fetchone() and not again:
        raise ChangeRejected(
            "Genau dieser Tausch wurde in den letzten zehn Minuten schon ausgeführt. "
            "Nur wenn der Nutzer ihn wirklich noch einmal will: nochmal=true."
        )
    con.execute("INSERT OR REPLACE INTO requests VALUES (?, ?)", (key, _now()))
