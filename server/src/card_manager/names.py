"""Findet Karten über ihren Namen, englisch oder deutsch, auch ohne Akzente („Dain“ für „Dáin“)."""

import unicodedata
from dataclasses import dataclass
from functools import cached_property

from card_manager.db import Database

# Teilen sich oft den Namen mit echten Karten.
NOT_PLAYABLE = ("token", "double_faced_token", "emblem", "art_series", "vanguard", "scheme", "planar", "front_card")
MAX_SUGGESTIONS = 8


class UnknownCard(Exception):
    def __init__(self, name: str, suggestions: list[str]):
        self.name = name
        self.suggestions = suggestions
        hint = " Ähnlich: " + "; ".join(suggestions) if suggestions else ""
        super().__init__(f"Karte „{name}“ nicht gefunden.{hint}")


class CardsMissing(Exception):
    def __init__(self) -> None:
        super().__init__("Die Kartendaten werden gerade geladen. Versuche es in zwei Minuten noch einmal.")


def fold(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.replace("’", "'"))
    return " ".join("".join(c for c in plain if not unicodedata.combining(c)).casefold().split())


def search_key(text: str) -> str:
    """Wie `normalize` im Web: ohne Akzente, Apostrophe und Satzzeichen („Aang's“ → „aangs“)."""
    for old, new in (("æ", "ae"), ("œ", "oe"), ("ø", "o"), ("'", "")):
        text = fold(text).replace(old, new)
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


@dataclass(frozen=True)
class _Index:
    version: tuple
    exact: dict[str, str]  # gefalteter Name -> Oracle-ID
    names: dict[str, str]  # Oracle-ID -> englischer Name
    german: list[tuple[str, str]]  # Oracle-ID, deutscher Name

    @cached_property
    def keys(self) -> list[tuple[str, str]]:
        """Suchschlüssel und Oracle-ID, erst gebraucht bei der ersten Suche."""
        return [(search_key(name), oracle_id) for oracle_id, name in [*self.names.items(), *self.german]]


class CardNames:
    def __init__(self, db: Database):
        self._db = db
        self._index: _Index | None = None

    def resolve(self, name: str) -> str:
        """Oracle-ID zu einem Namen: ganzer Name, eine Seite davon oder der deutsche Name."""
        index = self._current()
        key = fold(name)
        if key in index.exact:
            return index.exact[key]
        similar = []
        if len(key) >= 3:
            found = {index.names[oracle_id] for known, oracle_id in index.exact.items() if key in known}
            similar = sorted(found, key=lambda n: (len(n), n))[:MAX_SUGGESTIONS]
        raise UnknownCard(name, similar)

    def name_of(self, oracle_id: str) -> str:
        return self._current().names[oracle_id]

    def search(self, text: str) -> list[str]:
        """Oracle-IDs aller Karten, deren englischer oder deutscher Name alle Wörter enthält. Die besten zuerst: ganzer
        Name, dann Anfang des Namens, dann Anfang eines Worts."""
        index = self._current()
        wanted = search_key(text)
        words = wanted.split()
        if not words:
            return []
        best: dict[str, tuple] = {}
        for key, oracle_id in index.keys:
            if all(word in key for word in words):
                rank = 0 if key == wanted else 1 if key.startswith(wanted) else 2 if f" {wanted}" in key else 3
                order = (rank, len(key), key)
                if oracle_id not in best or order < best[oracle_id]:
                    best[oracle_id] = order
        return sorted(best, key=lambda oracle_id: (best[oracle_id], oracle_id))

    def _current(self) -> _Index:
        stat = self._db.cards_path.stat()
        version = (stat.st_mtime_ns, stat.st_size)
        if self._index is None or self._index.version != version:
            self._index = self._load(version)
        if not self._index.names:
            raise CardsMissing
        return self._index

    def _load(self, version: tuple) -> _Index:
        marks = ", ".join("?" * len(NOT_PLAYABLE))
        with self._db.transaction() as con:
            # Bei gleichen Namen zählt die Karte, die im Commander erlaubt ist.
            cards = con.execute(
                f"""SELECT oracle_id, name FROM cards.cards WHERE data ->> 'layout' NOT IN ({marks})
                    ORDER BY data ->> 'commander_legal' = 'legal' DESC, oracle_id""",
                NOT_PLAYABLE,
            ).fetchall()
            german = con.execute(
                """SELECT DISTINCT oracle_id, printed_name FROM cards.printings
                   WHERE lang = 'de' AND printed_name IS NOT NULL ORDER BY oracle_id"""
            ).fetchall()
        names = {row["oracle_id"]: row["name"] for row in cards}
        exact: dict[str, str] = {}
        for oracle_id, name in names.items():
            exact.setdefault(fold(name), oracle_id)
        for oracle_id, name in [*names.items(), *map(tuple, german)]:
            if oracle_id in names:
                for part in (name, *name.split(" // ")):
                    exact.setdefault(fold(part), oracle_id)
        return _Index(version, exact, names, [tuple(row) for row in german if row["oracle_id"] in names])
