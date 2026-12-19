"""Import, Kartendaten, Sicherung und regelmäßige Aufgaben."""

import shutil
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from card_manager import backup, carddb, cli, collection_import, db as db_module
from card_manager.db import Database
from card_manager.jobs import Schedule

HEADER = "scryfall_id;oracle_id;name;druckname;set;set_name;nr;sprache;foil;proxy;anzahl;art;lagerort;bild_url;hinzugefuegt"


def line(sid="p1", oid="o1", name="Sol Ring", foil="nein", proxy="nein", count="1", kind="Bulk", place="Box 1", at="2026-11-23"):
    return f"{sid};{oid};{name};;c21;Commander;1;en;{foil};{proxy};{count};{kind};{place};;{at}"


def text(*lines):
    return "\n".join((HEADER, *lines)) + "\n"


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "test.db")


def load(db, *lines):
    return collection_import.run(db, collection_import.parse(text(*lines)))


def query(db, sql, *params):
    with db.transaction() as con:
        return [tuple(row) for row in con.execute(sql, params)]


# --- Import ---


def test_import_zaehlt_je_lagerort(db):
    report = load(
        db,
        line(kind="Deck", place="aang"),
        line(sid="p2", oid="o2", name="Forest", count="7", kind="Deck", place="aang"),
        line(sid="p3", kind="Bulk", place="Box 1", count="2"),
    )
    assert report.total == 10
    assert report.locations == {"Bulk: Box 1": 2, "Deck: aang": 8}
    assert report.decklists == {"aang": 8}


def test_gleiche_eintraege_werden_zusammengefuehrt(db):
    report = load(db, line(count="2", at="2026-12-01"), line(at="2026-11-01"))
    assert report.locations == {"Bulk: Box 1": 3}
    assert query(db, "SELECT quantity, added_at FROM entries") == [(3, "2026-11-01")]
    assert query(db, "SELECT kind, name, container FROM locations") == [("bulk", "Box 1", "box")]


def test_ein_deck_namens_aus_decks_bleibt(db):
    assert load(db, line(kind="Deck", place="Aus Decks")).locations == {"Deck: Aus Decks": 1}


def test_foil_und_proxy_bleiben_getrennt(db):
    load(db, line(), line(foil="ja"), line(proxy="ja"))
    assert query(db, "SELECT COUNT(*) FROM entries") == [(3,)]


def test_deckliste_fasst_druckversionen_zusammen(db):
    load(
        db,
        line(sid="p1", oid="forest", name="Forest", count="4", kind="Deck", place="faf"),
        line(sid="p2", oid="forest", name="Forest", count="3", kind="Deck", place="faf"),
    )
    assert query(db, "SELECT name, section, quantity FROM decklist_lines") == [("Forest", "deck", 7)]


def test_proxy_geplant_nur_wenn_alle_exemplare_proxies_sind(db):
    load(
        db,
        line(sid="p1", oid="o1", proxy="ja", kind="Deck", place="d"),
        line(sid="p2", oid="o2", proxy="ja", kind="Deck", place="d"),
        line(sid="p3", oid="o2", kind="Deck", place="d"),
    )
    assert query(db, "SELECT oracle_id, proxy_planned FROM decklist_lines ORDER BY oracle_id") == [("o1", 1), ("o2", 0)]


def test_wiederholter_import_ergibt_dasselbe(db):
    lines = (line(kind="Deck", place="aang"), line(sid="p2", count="4"))
    assert load(db, *lines) == load(db, *lines)


def test_namen_mit_semikolon_und_anfuehrungszeichen(db):
    load(db, line(name='"A; ""B"" // C"'))
    assert query(db, "SELECT name FROM entries") == [('A; "B" // C',)]


@pytest.mark.parametrize("bad", [
    line(count="0"), line(count="x"), line(foil="vielleicht"), line(sid=""), line(oid=""),
    line(kind="Schrank", place="1"), line(kind="Bulk", place=""), line(kind="", place="Box 1"),
    line(kind="", place=""), "nur;drei;felder",
])
def test_fehlerhafte_datei_aendert_nichts(db, bad):
    load(db, line(count="5"))
    with pytest.raises(collection_import.InvalidFile):
        load(db, line(), bad)
    assert query(db, "SELECT SUM(quantity) FROM entries") == [(5,)]


def test_datei_ohne_proxy_spalte_wird_abgelehnt():
    with pytest.raises(collection_import.InvalidFile, match="proxy"):
        collection_import.parse(text(line()).replace(";proxy", ""))


def test_konsole_ersetzt_nur_auf_wunsch_und_sichert_vorher(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "cm.db"))
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    file = tmp_path / "sammlung.csv"
    file.write_text(text(line(count="3")), encoding="utf-8-sig")
    assert cli.main(["import", str(file)]) == 0
    assert cli.main(["import", str(file)]) == 1
    assert backup.newest(tmp_path / "backups") is None
    assert cli.main(["import", str(file), "--ersetzen"]) == 0
    assert backup.newest(tmp_path / "backups") is not None
    assert cli.main(["status"]) == 0
    assert cli.main(["import", str(tmp_path / "fehlt.csv"), "--ersetzen"]) == 1


# --- Kartendaten ---


def card(id="c1", oracle_id="o1", lang="en", name="Sol Ring", **extra):
    return {
        "id": id, "oracle_id": oracle_id, "lang": lang, "name": name, "layout": "normal", "set": "c21",
        "set_name": "Commander 2021", "collector_number": "1", "rarity": "uncommon", "released_at": "2021-04-23",
        "prices": {"eur": "1.50", "eur_foil": None}, "legalities": {"commander": "legal"}, **extra,
    }


def build(db, *cards, rulings=(), keep=frozenset(), at="heute"):
    return carddb.build(db.cards_path, at, cards, rulings, keep)


def test_nur_englisch_deutsch_und_besessene(db):
    build(db, card("en"), card("de", lang="de"), card("fr", lang="fr"), card("ja", lang="ja"), keep=frozenset({"ja"}))
    assert query(db, "SELECT scryfall_id FROM cards.printings ORDER BY 1") == [("de",), ("en",), ("ja",)]


def test_karte_bevorzugt_den_neuesten_englischen_druck(db):
    build(
        db,
        card("alt", oracle_text="alt", released_at="2000-01-01"),
        card("neu", oracle_text="neu", released_at="2020-01-01"),
        card("de", lang="de", oracle_text="deutsch", released_at="2025-01-01"),
        card("rev", layout="reversible_card", name="Sol Ring // Sol Ring", released_at="2026-01-01"),
    )
    [(name, data)] = query(db, "SELECT name, data FROM cards.cards")
    assert name == "Sol Ring" and '"neu"' in data


def test_oracle_id_nur_auf_den_seiten(db):
    both = card("rev", layout="reversible_card", card_faces=[{"oracle_id": "o9", "name": "A"}, {"oracle_id": "o9"}])
    del both["oracle_id"]
    build(db, both)
    assert query(db, "SELECT oracle_id FROM cards.printings") == [("o9",)]


def test_gedruckter_name_und_text_von_den_seiten(db):
    faces = [{"printed_name": "Vorn", "printed_text": "x"}, {"printed_name": "Hinten"}]
    build(db, card(lang="de", card_faces=faces))
    assert query(db, "SELECT printed_name, printed_text FROM cards.printings") == [("Vorn // Hinten", None)]


def test_abbruch_laesst_den_alten_stand(db):
    build(db, card("c1"), at="alt")

    def broken():
        yield card("c2")
        raise EOFError("Verbindung weg")

    with pytest.raises(EOFError):
        carddb.build(db.cards_path, "neu", broken(), [])
    assert carddb.stored_version(db.cards_path) == "alt"
    assert query(db, "SELECT scryfall_id FROM cards.printings") == [("c1",)]
    assert [p.name for p in db.cards_path.parent.glob("cards*")] == ["cards.db"]


def test_auffaellig_kleine_lieferung_wird_abgelehnt(db):
    build(db, *(card(str(i)) for i in range(10)), at="alt")
    with pytest.raises(carddb.ImportRejected):
        build(db, *(card(str(i)) for i in range(5)), at="neu")
    assert carddb.stored_version(db.cards_path) == "alt"


def test_kartendaten_mit_altem_schema_werden_verworfen(db, monkeypatch):
    build(db, card())
    monkeypatch.setattr(carddb, "SCHEMA_VERSION", carddb.SCHEMA_VERSION + 1)
    assert carddb.stored_version(Database(db.path).cards_path) is None


# --- Sicherung ---

NOW = datetime(2026, 12, 20, 3, 0, tzinfo=UTC)


def test_sicherung_laesst_sich_wiederherstellen(db, tmp_path):
    load(db, line(count="5"))
    saved = backup.create(db.path, tmp_path / "backups", NOW)
    load(db, line(count="1"))
    restored = tmp_path / "neu" / "test.db"
    restored.parent.mkdir()
    shutil.copy(saved, restored)
    assert collection_import.status(Database(restored)).total == 5


def test_alte_sicherungen_werden_geloescht(db, tmp_path):
    for days in range(20, -1, -1):
        backup.create(db.path, tmp_path / "b", NOW - timedelta(days=days))
    names = sorted(p.name for p in (tmp_path / "b").iterdir())
    assert len(names) == backup.KEEP_DAYS + 1
    assert names[-1].startswith("card-manager-2026-12-20")


def test_die_letzten_sicherungen_bleiben_auch_wenn_sie_alt_sind(db, tmp_path):
    for days in (90, 80, 70, 0):
        backup.create(db.path, tmp_path / "b", NOW - timedelta(days=days))
    assert len(list((tmp_path / "b").iterdir())) == backup.KEEP_AT_LEAST


def test_fehlende_datenbank_wird_nicht_gesichert(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        backup.create(tmp_path / "fehlt.db", tmp_path / "b", NOW)
    assert list((tmp_path / "b").iterdir()) == []
    assert not (tmp_path / "fehlt.db").exists()


# --- Aufgaben und Migration ---


def test_zeitplan(db, tmp_path):
    schedule = Schedule(db.path, tmp_path / "b")
    midnight = NOW.replace(hour=0)
    assert schedule.due(midnight) == ["scryfall"], "vor 2 Uhr keine Sicherung"
    assert schedule.due(midnight + timedelta(minutes=10)) == []
    assert schedule.due(midnight + timedelta(hours=1)) == ["scryfall"], "noch keine Daten, also neuer Versuch"
    build(db, card())
    assert schedule.due(midnight + timedelta(hours=3)) == ["backup"]
    backup.create(db.path, tmp_path / "b", NOW)
    assert schedule.due(midnight + timedelta(hours=5)) == []
    assert schedule.due(midnight + timedelta(hours=26)) == ["backup", "scryfall"]


def test_datenbank_aus_phase_0_wird_angehoben(tmp_path, monkeypatch):
    path = tmp_path / "alt.db"
    with monkeypatch.context() as m:
        m.setattr(db_module, "MIGRATIONS", db_module.MIGRATIONS[:1])
        old = Database(path)
        with old.transaction() as con:
            con.execute("INSERT INTO server_starts VALUES ('damals')")
    new = Database(path)
    assert query(new, "SELECT * FROM server_starts") == [("damals",)]
    assert collection_import.status(new).total == 0
    with closing(sqlite3.connect(path)) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == len(db_module.MIGRATIONS)


@pytest.fixture
def old_db(tmp_path, monkeypatch):
    """Eine Datenbank, der die letzte Migration fehlt."""
    path = tmp_path / "alt.db"
    with monkeypatch.context() as m:
        m.setattr(db_module, "MIGRATIONS", db_module.MIGRATIONS[:-1])
        with Database(path).transaction() as con:
            con.execute("INSERT INTO server_starts VALUES ('damals')")
    return path


def test_vor_einer_migration_wird_gesichert(old_db, tmp_path):
    folder = tmp_path / "backups"
    Database(old_db, folder)
    [saved] = folder.glob("*.db")
    with closing(sqlite3.connect(saved)) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == len(db_module.MIGRATIONS) - 1
        assert con.execute("SELECT * FROM server_starts").fetchall() == [("damals",)]
    Database(old_db, folder)
    assert len(list(folder.glob("*.db"))) == 1


def test_neue_datenbank_braucht_keine_sicherung(tmp_path):
    Database(tmp_path / "neu.db", tmp_path / "backups")
    assert not (tmp_path / "backups").exists()


def test_ohne_sicherung_keine_migration(old_db, tmp_path):
    blocked = tmp_path / "backups"
    blocked.write_text("kein Ordner")
    with pytest.raises(OSError):
        Database(old_db, blocked)
    with closing(sqlite3.connect(old_db)) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == len(db_module.MIGRATIONS) - 1


def test_gescheiterte_migration_sammelt_keine_sicherungen(old_db, tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "MIGRATIONS", [*db_module.MIGRATIONS[:-1], "KEIN SQL"])
    for _ in range(2):
        with pytest.raises(sqlite3.OperationalError):
            Database(old_db, tmp_path / "backups")
    assert list((tmp_path / "backups").iterdir()) == []
    with closing(sqlite3.connect(old_db)) as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == len(db_module.MIGRATIONS) - 1
