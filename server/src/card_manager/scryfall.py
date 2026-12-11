"""Lädt die Bulk-Daten von Scryfall."""

import gzip
import json
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager

from card_manager import carddb
from card_manager.db import Database

BULK_URL = "https://api.scryfall.com/bulk-data"
# Scryfall lehnt die Standard-Kennungen von HTTP-Bibliotheken ab.
HEADERS = {"User-Agent": "CardManager/0.2", "Accept": "application/json;q=0.9,*/*;q=0.8"}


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
