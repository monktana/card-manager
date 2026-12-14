"""Mana-Auswertung eines Decks. Die Zählweise stammt aus `kartentexte.py`."""

import re
from collections import Counter
from dataclasses import dataclass

SYMBOL = re.compile(r"\{([^}]+)\}")
COLORS = "WUBRG"
COLOR_NAMES = {"W": "Weiß", "U": "Blau", "B": "Schwarz", "R": "Rot", "G": "Grün", "C": "Farblos"}
# Layouts, bei denen alle Seiten für die Farbsymbole zählen.
ALL_FACES_COUNT = {"split", "adventure"}
TYPES = (
    "Land", "Creature", "Planeswalker", "Battle", "Instant", "Sorcery", "Artifact", "Enchantment",
)
NOTES = (
    "Manawert: Vorderseite, bei Split-Karten die niedrigere Hälfte, {X} zählt 0. Lands stehen nicht in der Kurve.",
    "Farbsymbole: nur aus den Manakosten. Hybrid zählt für beide Farben.",
    "Farbquellen: laut Scryfall. Bedingungen und „kommt getappt“ sind nicht berücksichtigt, Treasure-Erzeuger "
    "zählen teils als Quelle. Suchlands stehen unter lands_ohne_eigenes_mana.",
)


@dataclass(frozen=True)
class Line:
    data: dict
    quantity: int
    category: str | None = None


def faces(data: dict) -> list[dict]:
    return data.get("faces") or [data]


def type_line(data: dict) -> str:
    return faces(data)[0].get("type_line") or data.get("type_line") or ""


def is_land(data: dict) -> bool:
    return "Land" in type_line(data)


def main_type(data: dict) -> str:
    """Ein Typ je Karte, in der Reihenfolge von TYPES („Artifact Creature“ ist eine Kreatur)."""
    words = type_line(data).split("—")[0].split()
    return next((t for t in TYPES if t in words), "Other")


def symbol_value(symbol: str) -> int:
    if symbol.isdigit():
        return int(symbol)
    if symbol in ("X", "Y", "Z"):
        return 0
    numbers = [int(part) for part in symbol.split("/") if part.isdigit()]
    return max(numbers) if numbers else 1


def cost_value(cost: str | None) -> int:
    return sum(symbol_value(s) for s in SYMBOL.findall(cost or ""))


def color_symbols(cost: str | None) -> Counter[str]:
    count: Counter[str] = Counter()
    for symbol in SYMBOL.findall(cost or ""):
        for color in set(symbol.split("/")) & set(COLORS):
            count[color] += 1
    return count


def mana_value(data: dict) -> int:
    parts = faces(data)
    if len(parts) > 1 and data.get("layout") == "split":
        return min(cost_value(part.get("mana_cost")) for part in parts)
    if len(parts) > 1:
        return cost_value(parts[0].get("mana_cost"))
    return int(data.get("cmc", cost_value(parts[0].get("mana_cost"))))


def mana_cost(data: dict) -> str:
    parts = faces(data)
    if len(parts) > 1 and data.get("layout") in ALL_FACES_COUNT:
        return "".join(part.get("mana_cost") or "" for part in parts)
    return parts[0].get("mana_cost") or ""


def _names(lines: list[Line]) -> list[str]:
    return sorted(
        line.data["name"] if line.quantity == 1 else f"{line.data['name']} ({line.quantity}x)" for line in lines
    )


def mana(lines: list[Line]) -> dict:
    lands = [line for line in lines if is_land(line.data)]
    spells = [line for line in lines if not is_land(line.data)]
    n_lands = sum(line.quantity for line in lands)
    n_spells = sum(line.quantity for line in spells)

    curve: dict[int, list[Line]] = {}
    symbols: Counter[str] = Counter()
    total_value = 0
    for line in spells:
        value = mana_value(line.data)
        curve.setdefault(min(value, 7), []).append(line)
        total_value += value * line.quantity
        for color, count in color_symbols(mana_cost(line.data)).items():
            symbols[color] += count * line.quantity

    types: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    for line in lines:
        types[main_type(line.data)] += line.quantity
        categories[line.category or "ohne Kategorie"] += line.quantity

    def makes(line: Line, color: str) -> bool:
        return color in (line.data.get("produced_mana") or [])

    return {
        "karten": n_lands + n_spells,
        "lands": n_lands,
        "nichtlands": n_spells,
        "durchschnittlicher_manawert": round(total_value / n_spells, 2) if n_spells else 0,
        "manakurve": {
            ("7+" if value == 7 else str(value)): {
                "anzahl": sum(line.quantity for line in curve[value]), "karten": _names(curve[value]),
            }
            for value in sorted(curve)
        },
        "farben": {
            COLOR_NAMES[color]: {
                "farbsymbole": symbols[color],
                "lands": sum(line.quantity for line in lands if makes(line, color)),
                "nichtland_quellen": _names([line for line in spells if makes(line, color)]),
            }
            for color in COLORS + "C"
        },
        "kartentypen": dict(types.most_common()),
        "kategorien": dict(categories.most_common()),
        "lands_ohne_eigenes_mana": _names([line for line in lands if not line.data.get("produced_mana")]),
        "mehrseitige_karten": sorted(line.data["name"] for line in lines if len(faces(line.data)) > 1),
        "hinweise": list(NOTES),
    }


def tokens(lines: list[Line], lookup, image=None) -> list[dict]:
    """Welche Karten welche Token erzeugen. [lookup] liefert die Daten zu einer Token-ID oder None,
    [image] auf Wunsch die Bild-URL zu einer Token-ID (dann bekommt jeder Token „bild“)."""
    grouped: dict[tuple, set[str]] = {}
    ids: dict[tuple, set[str]] = {}
    for line in lines:
        for part in line.data.get("parts") or []:
            if part.get("component") != "token":
                continue
            token = lookup(part["id"]) or {}
            power = f"{token['power']}/{token['toughness']}" if token.get("power") is not None else ""
            colors = "".join(c for c in COLORS if c in (token.get("colors") or []))
            text = " // ".join(face.get("oracle_text") or "" for face in faces(token)).strip(" /")
            key = (part["name"], power, colors, token.get("type_line") or part.get("type_line", ""), text)
            grouped.setdefault(key, set()).add(line.data["name"])
            ids.setdefault(key, set()).add(part["id"])
    result = []
    for key, cards in sorted(grouped.items()):
        name, power, colors, kind, text = key
        item = {"token": name, "staerke": power, "farben": colors or "farblos", "typ": kind, "text": text,
                "karten": sorted(cards)}
        if image is not None:
            item["bild"] = next((url for url in map(image, sorted(ids[key])) if url), None)
        result.append(item)
    return result
