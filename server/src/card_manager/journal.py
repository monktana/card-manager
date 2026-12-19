"""Das Buchungsprotokoll: jede Änderung an Sammlung und Lagerorten, mit Urheber und Anzahl vorher und nachher.

Die Posten entstehen durch den Vergleich der Sammlung vor und nach der Buchung, nicht an den einzelnen
Schreibstellen. So kann keine Änderung fehlen, egal welcher Code sie ausführt.
"""

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from card_manager.db import Database
from card_manager.names import fold
from card_manager.queries import BadRequest, NotFound, location_label

# Angaben ohne Zeitzone, z. B. nur ein Datum, meinen die Zeit des Nutzers.
LOCAL = "Europe/Berlin"
PRINTING = """(SELECT scryfall_id, set_code, collector_number, lang FROM cards.printings
               UNION ALL SELECT scryfall_id, set_code, collector_number, lang FROM main.printing_cache
               WHERE scryfall_id NOT IN (SELECT scryfall_id FROM cards.printings))"""


@dataclass(frozen=True)
class SingleScan:
    """Ein einzelner Schritt einer Scan-Sitzung, wie die App ihn gezählt hat."""

    at: str
    scryfall_id: str
    name: str
    foil: bool
    proxy: bool
    source: str


# --- Schreiben ---


@contextmanager
def booking(
    con: sqlite3.Connection, author: str, kind: str, reason: str | None = None, request_key: str | None = None,
    scans: Sequence[SingleScan] = (), always: bool = False, rebuilt: bool = False,
) -> Iterator[None]:
    """Protokolliert, was im Block an der Sammlung geändert wird, in derselben Transaktion.

    Ändert sich nichts, gibt es keinen Eintrag, außer mit `always` (eine Inventur ohne Abweichung zählt auch).
    `rebuilt`: Lagerorte werden neu angelegt, ihre IDs bedeuten danach etwas anderes. Verglichen wird dann nach Namen.
    """
    old_places, old = _snapshot(con, rebuilt)
    yield
    new_places, new = _snapshot(con, rebuilt)

    changed = [key for key in old.keys() | new.keys() if _quantity(old, key) != _quantity(new, key)]
    places = [key for key in old_places.keys() | new_places.keys() if old_places.get(key) != new_places.get(key)]
    if not (changed or places or scans or always):
        return
    booking_id = con.execute(
        "INSERT INTO bookings (at, author, kind, reason, request_key) VALUES (?, ?, ?, ?, ?)",
        (datetime.now(UTC).isoformat(timespec="seconds"), author, kind, reason, request_key),
    ).lastrowid

    lines = []
    for key in changed:
        scryfall_id, foil, proxy, place = key
        row = new.get(key) or old[key]
        location = new_places.get(place) or old_places[place]
        lines.append((
            booking_id, scryfall_id, row["oracle_id"], row["name"], _printing(con, scryfall_id), foil, proxy,
            location[0], location[1], _quantity(old, key), _quantity(new, key),
        ))
    lines.sort(key=lambda line: (line[3], line[4], line[5], line[6], line[7], line[8]))
    con.executemany(
        """INSERT INTO booking_lines (booking_id, scryfall_id, oracle_id, name, printing, foil, proxy,
                                      location_kind, location_name, quantity_before, quantity_after)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        lines,
    )
    nothing = (None, None, None)
    con.executemany(
        """INSERT INTO booking_locations (booking_id, kind_before, name_before, container_before,
                                          kind_after, name_after, container_after)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        sorted(
            ((booking_id, *old_places.get(key, nothing), *new_places.get(key, nothing)) for key in places),
            key=lambda row: [str(value) for value in row],
        ),
    )
    con.executemany(
        """INSERT INTO booking_scans (booking_id, at, scryfall_id, name, printing, foil, proxy, source)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [(booking_id, s.at, s.scryfall_id, s.name, _printing(con, s.scryfall_id), s.foil, s.proxy, s.source)
         for s in scans],
    )


def _snapshot(con: sqlite3.Connection, by_name: bool) -> tuple[dict, dict]:
    """Lagerorte (Art, Name, Behälter) und Einträge, jeweils nach einem Schlüssel, der die Buchung übersteht."""
    key_of = {}
    places = {}
    for row in con.execute("SELECT id, kind, name, container FROM locations"):
        key_of[row["id"]] = key = (row["kind"], row["name"]) if by_name else row["id"]
        places[key] = (row["kind"], row["name"], row["container"])
    entries = {
        (row["scryfall_id"], row["foil"], row["proxy"], key_of[row["location_id"]]): row
        for row in con.execute("SELECT scryfall_id, oracle_id, name, foil, proxy, location_id, quantity FROM entries")
    }
    return places, entries


def _quantity(entries: dict, key: tuple) -> int:
    return entries[key]["quantity"] if key in entries else 0


def _printing(con: sqlite3.Connection, scryfall_id: str) -> str:
    row = con.execute(f"SELECT * FROM {PRINTING} WHERE scryfall_id = ?", (scryfall_id,)).fetchone()
    return f"{row['set_code'].upper()} {row['collector_number']} {row['lang']}" if row else "unbekannt"


# --- Lesen ---


@dataclass(frozen=True)
class Filter:
    number: int | None = None
    oracle_id: str | None = None
    location: str | None = None
    author: str | None = None
    since: str | None = None
    until: str | None = None
    before: int | None = None


def read(db: Database, wanted: Filter, limit: int = 20, line_limit: int = 40, with_ids: bool = False) -> dict:
    """Buchungen, die neueste zuerst. Bei einem Filter auf Karte oder Lagerort nur die passenden Posten."""
    with db.transaction() as con:
        places = _places(con, wanted.location) if wanted.location else []
        where, values = ["1"], []
        for condition, value in (
            ("b.id = ?", wanted.number), ("b.author = ?", wanted.author), ("b.id < ?", wanted.before),
            ("b.at >= ?", _moment(wanted.since, end=False)), ("b.at < ?", _moment(wanted.until, end=True)),
        ):
            if value is not None:
                where.append(condition)
                values.append(value)

        line, line_values = ["1"], []
        if wanted.oracle_id:
            line.append("l.oracle_id = ?")
            line_values.append(wanted.oracle_id)
        if places:
            line.append("(" + " OR ".join(["(l.location_kind, l.location_name) = (?, ?)"] * len(places)) + ")")
            line_values += [value for place in places for value in place]
        line_sql = " AND ".join(line)
        if line_values:
            matches = [f"EXISTS (SELECT 1 FROM booking_lines l WHERE l.booking_id = b.id AND {line_sql})"]
            values += line_values
            if places and not wanted.oracle_id:
                for kind, name in places:
                    matches.append(
                        """EXISTS (SELECT 1 FROM booking_locations o WHERE o.booking_id = b.id
                           AND ((o.kind_before, o.name_before) = (?, ?) OR (o.kind_after, o.name_after) = (?, ?)))"""
                    )
                    values += [kind, name, kind, name]
            where.append("(" + " OR ".join(matches) + ")")

        rows = con.execute(
            f"SELECT b.* FROM bookings b WHERE {' AND '.join(where)} ORDER BY b.id DESC LIMIT ?", (*values, limit + 1)
        ).fetchall()
        if wanted.number is not None and not rows:
            raise NotFound(f"Es gibt keine passende Buchung mit der Nummer {wanted.number}.")
        whole = wanted.number is not None
        result: dict = {"buchungen": [
            _describe(con, row, line_sql, line_values, None if whole else line_limit, whole, with_ids)
            for row in rows[:limit]
        ]}
        if len(rows) > limit:
            result["weiter_mit_vor"] = rows[limit - 1]["id"]
        return result


def _describe(
    con: sqlite3.Connection, row: sqlite3.Row, line_sql: str, line_values: list, line_limit: int | None,
    with_scans: bool, with_ids: bool,
) -> dict:
    result: dict = {"nummer": row["id"], "wann": row["at"], "wer": row["author"], "art": row["kind"]}
    if row["reason"]:
        result["grund"] = row["reason"]
    count, before, after = con.execute(
        """SELECT COUNT(*), COALESCE(SUM(quantity_before), 0), COALESCE(SUM(quantity_after), 0)
           FROM booking_lines WHERE booking_id = ?""",
        (row["id"],),
    ).fetchone()
    result["exemplare_mehr_oder_weniger"] = after - before
    changes = con.execute("SELECT * FROM booking_locations WHERE booking_id = ? ORDER BY id", (row["id"],)).fetchall()
    if changes:
        result["lagerorte"] = [{"vorher": _place(c, "before"), "nachher": _place(c, "after")} for c in changes]
    lines = con.execute(
        f"SELECT l.* FROM booking_lines l WHERE l.booking_id = ? AND {line_sql} ORDER BY l.id LIMIT ?",
        (row["id"], *line_values, -1 if line_limit is None else line_limit),
    ).fetchall()
    result["posten"] = [_line(line, with_ids) for line in lines]
    if count > len(lines):
        result["weitere_posten"] = count - len(lines)
    if with_scans:
        scans = con.execute("SELECT * FROM booking_scans WHERE booking_id = ? ORDER BY id", (row["id"],)).fetchall()
        if scans:
            result["einzelne_scans"] = [
                {"wann": s["at"], "karte": s["name"], "druck": s["printing"], "quelle": s["source"], **_marks(s)}
                for s in scans
            ]
    else:
        scans = con.execute("SELECT COUNT(*) FROM booking_scans WHERE booking_id = ?", (row["id"],)).fetchone()[0]
        if scans:
            result["zahl_einzelner_scans"] = scans
    return result


def _line(line: sqlite3.Row, with_ids: bool) -> dict:
    result = {
        "karte": line["name"], "druck": line["printing"], **_marks(line),
        "lagerort": location_label(line["location_kind"], line["location_name"]),
        "vorher": line["quantity_before"], "nachher": line["quantity_after"],
    }
    return result | ({"oracle_id": line["oracle_id"], "scryfall_id": line["scryfall_id"]} if with_ids else {})


def _marks(row: sqlite3.Row) -> dict:
    return {mark: True for mark in ("foil", "proxy") if row[mark]}


def _place(row: sqlite3.Row, when: str) -> str | None:
    kind, name, container = row[f"kind_{when}"], row[f"name_{when}"], row[f"container_{when}"]
    if kind is None:
        return None
    return location_label(kind, name) + (f" ({container.capitalize()})" if container else "")


def _places(con: sqlite3.Connection, wanted: str) -> list[tuple[str, str]]:
    """Lagerorte zu einem Namen, „Box 1“ oder „Bulk: Box 1“, auch solche, die es nicht mehr gibt."""
    known = {tuple(row) for row in con.execute(
        """SELECT kind, name FROM locations
           UNION SELECT location_kind, location_name FROM booking_lines
           UNION SELECT kind_before, name_before FROM booking_locations WHERE kind_before IS NOT NULL
           UNION SELECT kind_after, name_after FROM booking_locations WHERE kind_after IS NOT NULL"""
    )}
    found = sorted(p for p in known if fold(wanted) in (fold(p[1]), fold(location_label(*p))))
    if not found:
        raise NotFound(f"Es gibt und gab keinen Lagerort „{wanted}“. Nötig ist der genaue Name.")
    return found


def _moment(text: str | None, end: bool) -> str | None:
    """Ein Datum oder Zeitpunkt als UTC. Ein reines Datum schließt den ganzen Tag ein."""
    if not text:
        return None
    # Erst hier geladen: Fehlen einmal die Zeitzonendaten im Image, startet der Server trotzdem.
    local = ZoneInfo(LOCAL)
    try:
        if len(text) == 10:
            day = date.fromisoformat(text)
            moment = datetime.combine(day + timedelta(days=1) if end else day, time(), local)
        else:
            moment = datetime.fromisoformat(text)
            moment = moment if moment.tzinfo else moment.replace(tzinfo=local)
        return moment.astimezone(UTC).isoformat(timespec="seconds")
    except (ValueError, OverflowError):
        raise BadRequest(f"„{text}“ ist kein Datum. Nötig ist z. B. 2026-12-19 oder 2026-12-19T17:30.") from None
