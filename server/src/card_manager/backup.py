"""Sicherungen der eigenen Daten. Die Kartendaten gehören nicht dazu, sie lassen sich neu laden."""

import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

KEEP_DAYS = 14
# So viele bleiben in jedem Fall, auch wenn der Server länger aus war.
KEEP_AT_LEAST = 3
NAME = "card-manager-%Y-%m-%d-%H%M%S.db"


def _all(directory: Path) -> list[tuple[datetime, Path]]:
    found = []
    for path in directory.glob("card-manager-*.db"):
        try:
            found.append((datetime.strptime(path.name, NAME).replace(tzinfo=UTC), path))
        except ValueError:
            continue
    return sorted(found)


def newest(directory: Path) -> Path | None:
    backups = _all(directory)
    return backups[-1][1] if backups else None


def done_on(directory: Path, day: datetime) -> bool:
    return any(at.date() == day.date() for at, _ in _all(directory))


def create(db_path: Path, directory: Path, now: datetime | None = None) -> Path:
    """Sichert im laufenden Betrieb, prüft die Kopie und räumt alte Sicherungen weg."""
    now = now or datetime.now(UTC)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / now.strftime(NAME)
    temp = target.with_suffix(".tmp")
    temp.unlink(missing_ok=True)
    try:
        # mode=rw, damit ein falscher Pfad auffällt, statt eine leere Datenbank zu sichern.
        with (
            closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=rw", uri=True)) as source,
            closing(sqlite3.connect(temp)) as copy,
        ):
            source.backup(copy)
            copy.execute("PRAGMA journal_mode = DELETE")
            result = copy.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise RuntimeError(f"Die Sicherung ist beschädigt: {result}")
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)

    for at, path in _all(directory)[:-KEEP_AT_LEAST]:
        if at < now - timedelta(days=KEEP_DAYS):
            path.unlink()
    return target
