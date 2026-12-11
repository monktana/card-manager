"""Regelmäßige Aufgaben: Kartendaten holen und sichern.

Ein Thread sieht alle zehn Minuten nach, was ansteht, und startet es als eigenen Prozess. So
bremst das Verarbeiten der Kartendaten den Dienst nicht aus.
"""

import logging
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from card_manager import backup, carddb

log = logging.getLogger("uvicorn.error")

CHECK_SECONDS = 10 * 60
# Nachts, in UTC.
NIGHT_HOUR = 2
RETRY = timedelta(hours=1)
REFRESH_EVERY = timedelta(hours=24)


class Schedule:
    def __init__(self, db_path: Path, backup_dir: Path):
        self._cards_path = carddb.path_for(db_path)
        self._backup_dir = backup_dir
        self._last_try: dict[str, datetime] = {}

    def due(self, now: datetime) -> list[str]:
        """Was jetzt ansteht. Nach einem Versuch ist mindestens eine Stunde Pause."""
        due = []
        if now.hour >= NIGHT_HOUR and not backup.done_on(self._backup_dir, now) and self._may_try("backup", now, RETRY):
            due.append("backup")
        empty = carddb.stored_version(self._cards_path) is None
        if self._may_try("scryfall", now, RETRY if empty else REFRESH_EVERY):
            due.append("scryfall")
        for job in due:
            self._last_try[job] = now
        return due

    def _may_try(self, job: str, now: datetime, pause: timedelta) -> bool:
        return job not in self._last_try or now - self._last_try[job] >= pause


def start(db_path: Path, backup_dir: Path) -> None:
    schedule = Schedule(db_path, backup_dir)

    def loop() -> None:
        while True:
            try:
                for job in schedule.due(datetime.now(UTC)):
                    _run(job)
            except Exception:
                log.exception("Regelmäßige Aufgaben")
            time.sleep(CHECK_SECONDS)

    threading.Thread(target=loop, name="jobs", daemon=True).start()


def _run(job: str) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "card_manager.cli", job],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30 * 60,
    )
    if result.returncode == 0:
        log.info("%s", result.stdout.strip())
    else:
        log.error("Aufgabe %s fehlgeschlagen:\n%s", job, (result.stderr or result.stdout).strip())
