"""Zugriff auf Scryfall: die täglichen Bulk-Daten und die Suche."""

import gzip
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from card_manager import carddb
from card_manager.db import Database

API = "https://api.scryfall.com"
BULK_URL = API + "/bulk-data"
# Scryfall bittet um Abstand zwischen Anfragen.
PAUSE_SECONDS = 0.12
# So viele Treffer liefert Scryfall je Ergebnisseite.
PAGE_SIZE = 175
# Scryfall lehnt die Standard-Kennungen von HTTP-Bibliotheken ab.
HEADERS = {"User-Agent": "CardManager/0.3", "Accept": "application/json;q=0.9,*/*;q=0.8"}


@contextmanager
def _open(url: str):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        yield response


@contextmanager
def _jsonl(url: str) -> Iterator[Iterator[dict]]:
    with _open(url) as response, gzip.GzipFile(fileobj=response) as lines:
        yield carddb.read_jsonl(lines)


def refresh(db: Database) -> str:
    """Holt neue Kartendaten, falls es welche gibt. Gibt eine Meldung für das Log zurück."""
    with _open(BULK_URL) as response:
        bulk = {item["type"]: item for item in json.load(response)["data"]}
    cards = bulk["all_cards"]
    if carddb.stored_version(db.cards_path) == cards["updated_at"]:
        return f"Scryfall: schon aktuell ({cards['updated_at']})"

    with db.transaction() as con:
        keep = frozenset(row[0] for row in con.execute("SELECT DISTINCT scryfall_id FROM entries"))
    # Alle Sprachen, weil deutsche Drucke eigene IDs haben und in den kleineren Dateien fehlen.
    with _jsonl(cards["jsonl_download_uri"]) as all_cards, _jsonl(bulk["rulings"]["jsonl_download_uri"]) as rulings:
        # Die kleine Datei zuerst ganz lesen, sonst läuft deren Verbindung ab.
        count = carddb.build(db.cards_path, cards["updated_at"], all_cards, list(rulings), keep)
    return f"Scryfall: {count} Druckversionen geladen ({cards['updated_at']})"


# --- Suche ---


class SearchFailed(Exception):
    pass


@dataclass(frozen=True)
class FoundCard:
    oracle_id: str
    data: dict
    price: float | None


@dataclass(frozen=True)
class Found:
    total: int
    cards: list[FoundCard]
    warnings: list[str]


_lock = threading.Lock()
_last_request = 0.0


def search(query: str, order: str, offset: int, limit: int) -> Found:
    """Sucht in Scryfall-Syntax. Gibt die Treffer ab `offset` zurück, höchstens `limit`."""
    raw: list[dict] = []
    total, warnings = 0, []
    while len(raw) < limit:
        number, skip = divmod(offset + len(raw), PAGE_SIZE)
        page = _page(query, order, number + 1)
        total, warnings = page["total_cards"], page.get("warnings") or warnings
        new = page["data"][skip : skip + limit - len(raw)]
        raw += new
        if not new or offset + len(raw) >= total:
            break
    cards = []
    for card in raw:
        oracle_id = carddb.oracle_id_of(card)
        if oracle_id:
            price = (card.get("prices") or {}).get("eur")
            cards.append(FoundCard(oracle_id, carddb.card_data(card), float(price) if price else None))
    return Found(total, cards, warnings)


def _page(query: str, order: str, number: int) -> dict:
    params = urllib.parse.urlencode({"q": query, "order": order, "unique": "cards", "page": number})
    try:
        return _get(f"{API}/cards/search?{params}")
    except urllib.error.HTTPError as error:
        try:
            details = json.load(error).get("details", "")
        except ValueError:
            details = ""
        if error.code == 404:
            return {"total_cards": 0, "data": []}
        raise SearchFailed(f"Scryfall hat die Suche abgelehnt ({error.code}). {details}".strip()) from error
    except OSError as error:
        raise SearchFailed("Scryfall ist gerade nicht erreichbar.") from error


def _get(url: str) -> dict:
    global _last_request
    with _lock:
        wait = _last_request + PAUSE_SECONDS - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()
    with _open(url) as response:
        return json.load(response)
