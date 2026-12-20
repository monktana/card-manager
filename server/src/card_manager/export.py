"""`sammlung.txt` und `sammlung.csv`, im selben Format wie der Export der App (`CollectionExport.kt`).

- `sammlung.txt` ist eine Namen-Datei: `1 Lightning Bolt (M11) 149`, gruppiert mit `#! Deck: name`. Proxies
  stehen in einer eigenen Gruppe. Foil und Sprache stehen nur in der CSV.
- `sammlung.csv` enthält alle Felder und lässt sich mit `card-manager import` wieder einlesen.
"""

import csv
import io
from collections import Counter
from datetime import UTC, date, datetime

from card_manager import bookings
from card_manager.bookings import PROXIES
from card_manager.db import Database
from card_manager.queries import location_label

COLUMNS = (
    "scryfall_id", "oracle_id", "name", "druckname", "set", "set_name", "nr", "sprache", "foil", "proxy", "anzahl",
    "art", "lagerort", "bild_url", "hinzugefuegt",
)


def names_file(db: Database, day: date) -> str:
    entries = _entries(db)
    total = sum(e["anzahl"] for e in entries)
    proxies = sum(e["anzahl"] for e in entries if e["proxy"])
    count = f"{total} Karten, davon {proxies} Proxies" if proxies else f"{total} Karten"
    lines = [
        f"# Sammlung (card-scanner), exportiert am {day.isoformat()}",
        f"# {count}. Foil und Sprache stehen in sammlung.csv.",
    ]
    groups: dict[tuple[str, str, bool], Counter] = {}
    for e in entries:
        # Gleiche Druckversion (z. B. DE und EN, Foil und nicht Foil) wird eine Zeile.
        printing = (e["name"], e["set_code"], e["collector_number"])
        groups.setdefault((e["art"], e["lagerort"], e["proxy"]), Counter())[printing] += e["anzahl"]
    # Decks zuerst, dann Bulk; jeweils nach Name, echte Karten vor Proxies.
    for key in sorted(groups, key=lambda g: (g[0] != "deck", g[1].lower(), g[2])):
        lines += ["", f"#! {_group_label(*key)}"]
        for (name, set_code, number), quantity in sorted(
            groups[key].items(), key=lambda item: (item[0][0].lower(), item[0][1], item[0][2])
        ):
            lines.append(f"{quantity} {name} ({set_code.upper()}) {number}")
    return "\n".join(lines) + "\n"


def csv_file(db: Database) -> str:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(COLUMNS)
    entries = _entries(db)
    for e in sorted(entries, key=lambda e: (location_label(e["art"], e["lagerort"]), e["name"].lower())):
        writer.writerow([
            e["scryfall_id"], e["oracle_id"], e["name"], e["printed_name"] or "", e["set_code"], e["set_name"],
            e["collector_number"], e["lang"], _yes_no(e["foil"]), _yes_no(e["proxy"]), e["anzahl"],
            e["art"].capitalize(), e["lagerort"], e["image_url"] or "", _utc(e["hinzugefuegt"]),
        ])
    return out.getvalue()


def _entries(db: Database) -> list[dict]:
    """Einträge aus demselben Stand, den App und Web bekommen, mit Art und technischem Namen des Lagerorts."""
    state = bookings.state(db)
    places = {place["id"]: place for place in state["lagerorte"]}
    return [
        e | {"art": places[e["lagerort_id"]]["art"], "lagerort": places[e["lagerort_id"]]["name"]}
        for e in state["eintraege"]
    ]


def _group_label(kind: str, name: str, proxy: bool) -> str:
    """Im Lagerort „Proxies“ sind Proxies der Normalfall; dort werden die echten Karten markiert."""
    label = location_label(kind, name)
    if (kind, name) == PROXIES:
        return label if proxy else f"{label} (echte Karten)"
    return f"{label} (Proxies)" if proxy else label


def _yes_no(value: bool) -> str:
    return "ja" if value else "nein"


def _utc(text: str) -> str:
    """Zeitpunkte wie in der App mit „Z“. Was keiner ist, bleibt, wie es ist."""
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return text
    if moment.tzinfo is None:
        return text
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
