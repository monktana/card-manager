"""SQLite-Zugriff mit einfachen, nummerierten Migrationen.

Es gibt zwei Dateien: die eigenen Daten (Sammlung, Decks, Anmeldung) und daneben `cards.db` mit den
Kartendaten von Scryfall. Die zweite ist hier nur lesend als Schema `cards` eingebunden.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from card_manager import backup, carddb

# Nur anhängen, nie ändern: Die Position ist die Datenbankversion.
MIGRATIONS = [
    """
    CREATE TABLE server_starts (started_at TEXT NOT NULL);
    CREATE TABLE oauth_clients (
        client_id TEXT PRIMARY KEY, info TEXT NOT NULL, created_at REAL NOT NULL
    );
    CREATE TABLE oauth_logins (
        id_hash TEXT PRIMARY KEY, client_id TEXT NOT NULL, params TEXT NOT NULL, expires_at REAL NOT NULL
    );
    CREATE TABLE oauth_codes (
        code_hash TEXT PRIMARY KEY, client_id TEXT NOT NULL, params TEXT NOT NULL, expires_at REAL NOT NULL
    );
    CREATE TABLE oauth_tokens (
        token_hash TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('access', 'refresh')),
        client_id TEXT NOT NULL, resource TEXT NOT NULL, expires_at REAL NOT NULL
    );
    """,
    """
    CREATE TABLE locations (
        id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('deck', 'bulk')), name TEXT NOT NULL,
        UNIQUE (kind, name)
    );
    CREATE TABLE entries (
        id INTEGER PRIMARY KEY, scryfall_id TEXT NOT NULL, oracle_id TEXT NOT NULL, name TEXT NOT NULL,
        foil INTEGER NOT NULL, proxy INTEGER NOT NULL, location_id INTEGER REFERENCES locations (id),
        quantity INTEGER NOT NULL CHECK (quantity > 0), added_at TEXT NOT NULL
    );
    CREATE UNIQUE INDEX entries_identity ON entries (scryfall_id, foil, proxy, COALESCE(location_id, 0));
    CREATE INDEX entries_oracle ON entries (oracle_id);
    CREATE TABLE decklists (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
        location_id INTEGER UNIQUE REFERENCES locations (id), created_at TEXT NOT NULL
    );
    CREATE TABLE decklist_lines (
        id INTEGER PRIMARY KEY, decklist_id INTEGER NOT NULL REFERENCES decklists (id) ON DELETE CASCADE,
        oracle_id TEXT NOT NULL, name TEXT NOT NULL,
        section TEXT NOT NULL CHECK (section IN ('commander', 'deck', 'kandidaten')), category TEXT,
        quantity INTEGER NOT NULL CHECK (quantity > 0), proxy_planned INTEGER NOT NULL DEFAULT 0,
        UNIQUE (decklist_id, oracle_id, section)
    );
    CREATE TABLE changelog (
        id INTEGER PRIMARY KEY, decklist_id INTEGER NOT NULL REFERENCES decklists (id) ON DELETE CASCADE,
        at TEXT NOT NULL, author TEXT NOT NULL, text TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE swaps (
        id INTEGER PRIMARY KEY, decklist_id INTEGER NOT NULL REFERENCES decklists (id) ON DELETE CASCADE,
        out_oracle_id TEXT, out_name TEXT, in_oracle_id TEXT NOT NULL, in_name TEXT NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0), reason TEXT NOT NULL,
        proxy_planned INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL CHECK (status IN ('geplant', 'ausgeführt', 'verworfen')),
        created_at TEXT NOT NULL, closed_at TEXT
    );
    CREATE TABLE moves (
        id INTEGER PRIMARY KEY, decklist_id INTEGER NOT NULL REFERENCES decklists (id) ON DELETE CASCADE,
        name TEXT NOT NULL, printing TEXT NOT NULL, foil INTEGER NOT NULL, proxy INTEGER NOT NULL,
        quantity INTEGER NOT NULL, source TEXT NOT NULL, target TEXT NOT NULL,
        created_at TEXT NOT NULL, done_at TEXT
    );
    CREATE TABLE requests (key TEXT PRIMARY KEY, at TEXT NOT NULL);
    """,
    """
    CREATE TABLE api_requests (key TEXT PRIMARY KEY, result TEXT NOT NULL, at TEXT NOT NULL);
    CREATE TABLE printing_cache (
        scryfall_id TEXT PRIMARY KEY, oracle_id TEXT NOT NULL, name TEXT NOT NULL, printed_name TEXT,
        set_code TEXT NOT NULL, set_name TEXT NOT NULL, collector_number TEXT NOT NULL, lang TEXT NOT NULL,
        image_url TEXT
    );
    """,
    """
    ALTER TABLE decklists ADD COLUMN notes TEXT NOT NULL DEFAULT '';
    CREATE TABLE note_versions (
        id INTEGER PRIMARY KEY, decklist_id INTEGER NOT NULL REFERENCES decklists (id) ON DELETE CASCADE,
        at TEXT NOT NULL, text TEXT NOT NULL
    );
    """,
    """
    ALTER TABLE decklists ADD COLUMN display_name TEXT;
    ALTER TABLE locations ADD COLUMN container TEXT CHECK (container IN ('box', 'ordner'));
    UPDATE locations SET container = 'box' WHERE kind = 'bulk';
    """,
    # Jedes Exemplar hat einen Lagerort (ADR 0002). Liegt noch eines ohne, bricht die Migration ab.
    """
    CREATE TABLE entries_new (
        id INTEGER PRIMARY KEY, scryfall_id TEXT NOT NULL, oracle_id TEXT NOT NULL, name TEXT NOT NULL,
        foil INTEGER NOT NULL, proxy INTEGER NOT NULL, location_id INTEGER NOT NULL REFERENCES locations (id),
        quantity INTEGER NOT NULL CHECK (quantity > 0), added_at TEXT NOT NULL
    );
    INSERT INTO entries_new SELECT id, scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at
        FROM entries;
    DROP TABLE entries;
    ALTER TABLE entries_new RENAME TO entries;
    CREATE UNIQUE INDEX entries_identity ON entries (scryfall_id, foil, proxy, location_id);
    CREATE INDEX entries_oracle ON entries (oracle_id);
    CREATE INDEX entries_location ON entries (location_id);
    """,
    # Buchungsprotokoll. Namen stehen so darin, wie sie bei der Buchung waren, darum keine Verweise auf Lagerorte.
    """
    CREATE TABLE bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, author TEXT NOT NULL, kind TEXT NOT NULL,
        reason TEXT, request_key TEXT
    );
    CREATE TABLE booking_lines (
        id INTEGER PRIMARY KEY, booking_id INTEGER NOT NULL REFERENCES bookings (id),
        scryfall_id TEXT NOT NULL, oracle_id TEXT NOT NULL, name TEXT NOT NULL, printing TEXT NOT NULL,
        foil INTEGER NOT NULL, proxy INTEGER NOT NULL, location_kind TEXT NOT NULL, location_name TEXT NOT NULL,
        quantity_before INTEGER NOT NULL, quantity_after INTEGER NOT NULL
    );
    CREATE INDEX booking_lines_booking ON booking_lines (booking_id);
    CREATE INDEX booking_lines_oracle ON booking_lines (oracle_id);
    CREATE TABLE booking_locations (
        id INTEGER PRIMARY KEY, booking_id INTEGER NOT NULL REFERENCES bookings (id),
        kind_before TEXT, name_before TEXT, container_before TEXT,
        kind_after TEXT, name_after TEXT, container_after TEXT
    );
    CREATE INDEX booking_locations_booking ON booking_locations (booking_id);
    CREATE TABLE booking_scans (
        id INTEGER PRIMARY KEY, booking_id INTEGER NOT NULL REFERENCES bookings (id), at TEXT NOT NULL,
        scryfall_id TEXT NOT NULL, name TEXT NOT NULL, printing TEXT NOT NULL, foil INTEGER NOT NULL,
        proxy INTEGER NOT NULL, source TEXT NOT NULL
    );
    CREATE INDEX booking_scans_booking ON booking_scans (booking_id);
    """,
    """
    CREATE TABLE web_sessions (token_hash TEXT PRIMARY KEY, created_at REAL NOT NULL, expires_at REAL NOT NULL);
    """,
]


class Database:
    def __init__(self, path: Path, backup_dir: Path | None = None):
        """Hebt eine ältere Datenbank an. Mit `backup_dir` wird sie vorher gesichert, ohne Sicherung geht es nicht weiter."""
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.cards_path = carddb.path_for(path)
        carddb.ensure(self.cards_path)
        with self._connection() as con:
            con.execute("PRAGMA main.journal_mode = WAL")
        saved = self._save_before_migration(backup_dir) if backup_dir else None
        try:
            self._migrate()
        except BaseException:
            # Die Datenbank ist unverändert. Ohne Aufräumen käme bei jedem Neustart eine weitere Sicherung dazu.
            if saved:
                saved.unlink(missing_ok=True)
            raise

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, isolation_level=None, timeout=10, uri=True)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA foreign_keys = ON")
            con.execute("ATTACH DATABASE ? AS cards", (self.cards_path.resolve().as_uri() + "?mode=ro",))
            yield con
        finally:
            con.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Alles oder nichts. IMMEDIATE, damit Lesen und Schreiben darin zusammengehören."""
        with self._connection() as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
            except BaseException:
                con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")

    def _save_before_migration(self, backup_dir: Path) -> Path | None:
        with self._connection() as con:
            version = con.execute("PRAGMA user_version").fetchone()[0]
        # 0 ist eine neue, leere Datenbank.
        return backup.create(self.path, backup_dir) if 0 < version < len(MIGRATIONS) else None

    def _migrate(self) -> None:
        with self.transaction() as con:
            version = con.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise RuntimeError("Die Datenbank ist neuer als dieser Server.")
            for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
                for statement in filter(str.strip, script.split(";")):
                    con.execute(statement)
                con.execute(f"PRAGMA user_version = {number}")
