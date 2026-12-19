"""Befehle für die Konsole im Container: `card-manager status`, `import`, `backup`, `scryfall`."""

import argparse
import sys
from pathlib import Path

from card_manager import backup, carddb, collection_import, scryfall
from card_manager.config import backup_dir_from, db_path_from
from card_manager.db import Database


def _print(report: collection_import.Report) -> None:
    print(f"Karten in der Sammlung: {report.total}")
    for title, counts in (("Lagerorte", report.locations), ("Decklisten", report.decklists)):
        print(f"\n{title}:")
        for name, quantity in counts.items():
            print(f"  {quantity:5}  {name}")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="card-manager")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Zeigt, was in der Datenbank steht")
    commands.add_parser("backup", help="Sichert die Datenbank")
    commands.add_parser("scryfall", help="Holt neue Kartendaten")
    importer = commands.add_parser("import", help="Übernimmt sammlung.csv aus der App")
    importer.add_argument("datei", type=Path)
    importer.add_argument("--ersetzen", action="store_true", help="vorhandene Sammlung und Decklisten verwerfen")
    args = parser.parse_args(argv)

    db_path = db_path_from()
    if args.command == "backup":
        print("Sicherung:", backup.create(db_path, backup_dir_from()))
        return 0

    db = Database(db_path, backup_dir_from())
    if args.command == "scryfall":
        print(scryfall.refresh(db))
    elif args.command == "status":
        _print(collection_import.status(db))
        print("\nKartendaten:", carddb.stored_version(db.cards_path) or "noch nicht geladen")
    elif args.command == "import":
        try:
            rows = collection_import.parse(args.datei.read_text(encoding="utf-8"))
            if collection_import.has_data(db):
                if not args.ersetzen:
                    print("Es gibt schon eine Sammlung. Mit --ersetzen wird sie verworfen.", file=sys.stderr)
                    return 1
                print("Sicherung:", backup.create(db_path, backup_dir_from()))
            _print(collection_import.run(db, rows))
        except (collection_import.InvalidFile, OSError, UnicodeDecodeError) as error:
            print(f"Import abgebrochen, nichts geändert: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
