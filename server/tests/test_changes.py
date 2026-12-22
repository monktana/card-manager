"""Die schreibenden Werkzeuge: Tausch, Umsteck-Liste und Decklisten bearbeiten.

Ausgangslage (conftest): „zwerge“ ist gebaut (1 Dáin, 4 Mountain). In Box 1 liegen 3 Mountain und 1 Sol Ring.
In Proxies liegen 2 Sol Ring als Proxy, in Ordner 1 ein Boros Charm in Foil. Counterspell steckt im Deck „blau“.
"""

import sqlite3

import pytest
from conftest import call
from mcp.server.mcpserver.exceptions import ToolError

from card_manager import bookings, changes, queries
from card_manager import db as db_module
from card_manager.changes import ChangeRejected, NeedsTarget, NewLine, NotFree, Swap
from card_manager.db import Database


def dump(db):
    """Alles, was eine Änderung verändern könnte."""
    tables = ("entries", "decklists", "decklist_lines", "changelog", "swaps", "moves", "requests")
    with db.transaction() as con:
        return {t: [tuple(r) for r in con.execute(f"SELECT * FROM {t} ORDER BY 1")] for t in tables}


def where(db, oracle_id):
    """Wo die Exemplare liegen: (Lagerort, Proxy) -> Anzahl."""
    with db.transaction() as con:
        rows = con.execute(
            """SELECT l.name, e.proxy, SUM(e.quantity) FROM entries e LEFT JOIN locations l ON l.id = e.location_id
               WHERE e.oracle_id = ? GROUP BY 1, 2""",
            (oracle_id,),
        ).fetchall()
    return {(name, bool(proxy)): count for name, proxy, count in rows}


def lines(db, deck, section="deck"):
    with db.transaction() as con:
        return dict(map(tuple, con.execute(
            """SELECT n.oracle_id, n.quantity FROM decklist_lines n JOIN decklists d ON d.id = n.decklist_id
               WHERE d.name = ? AND n.section = ?""",
            (deck, section),
        )))


def total(db):
    with db.transaction() as con:
        return con.execute("SELECT SUM(quantity) FROM entries").fetchone()[0]


def add(db, scryfall_id, oracle_id, name, location=2, quantity=1, foil=0, proxy=0):
    with db.transaction() as con:
        return con.execute(
            """INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, '2026-01-01')""",
            (scryfall_id, oracle_id, name, foil, proxy, location, quantity),
        ).lastrowid


@pytest.fixture
def swap(db, names):
    def run(out=None, into=None, deck="zwerge", again=False, **options):
        return changes.swap(db, names, deck, [Swap(out, into, **options)], "Test", again)

    return run


@pytest.fixture
def preview(db, names):
    def run(out=None, into=None, deck="zwerge", **options):
        return changes.preview(db, names, deck, [Swap(out, into, **options)])["tausche"][0]

    return run


# --- Tausch: woher die neue Karte kommt ---


def test_karte_aus_bulk(db, swap):
    before = total(db)
    result = swap("Mountain", "Sol Ring")
    assert where(db, "ring") == {("zwerge", False): 1, ("Proxies", True): 2}
    assert where(db, "mountain") == {("zwerge", False): 3, ("Box 1", False): 4}, "an den Platz der neuen Karte"
    assert lines(db, "zwerge") == {"mountain": 3, "ring": 1}
    assert lines(db, "zwerge", "kandidaten") == {}, "wer ins Deck kommt, ist kein Kandidat mehr"
    assert result["karten_im_deck_danach"] == 5 and total(db) == before


def test_karte_aus_anderem_bulk(db, swap):
    result = swap("Mountain", "Boros Charm")
    assert where(db, "boros") == {("zwerge", False): 1}
    assert where(db, "mountain")["Ordner 1", False] == 1, "an den Platz der neuen Karte"
    assert result["tausche"][0]["umstecken"][1] == {
        "karte": "Boros Charm", "anzahl": 1, "druck": "TST 2 en", "von": "Bulk: Ordner 1", "nach": "Deck: zwerge",
        "foil": True,
    }
    swap("Mountain", None, target="box 1")
    assert where(db, "mountain")["Box 1", False] == 4


def test_karte_in_anderem_deck_wird_nie_genommen(db, swap):
    before = dump(db)
    with pytest.raises(NotFree, match="Steckt in: Deck: blau"):
        swap("Mountain", "Counterspell")
    assert dump(db) == before


def test_karte_nicht_in_der_sammlung(db, swap):
    before = dump(db)
    with pytest.raises(NotFree, match="nicht in der Sammlung"):
        swap("Mountain", "Fabled Passage")
    assert dump(db) == before


def test_exemplar_aus_anderem_deck_geht_auch_nicht_mit_nummer(db, swap):
    with db.transaction() as con:
        number = con.execute("SELECT id FROM entries WHERE oracle_id = 'counter'").fetchone()[0]
    with pytest.raises(ChangeRejected, match="kein freies Exemplar"):
        swap("Mountain", "Counterspell", copy_in=number)


# --- Tausch: mehrere Exemplare ---


def test_mehrere_druckversionen_normale_zuerst(db, swap):
    with db.transaction() as con:
        con.execute("UPDATE entries SET foil = 1 WHERE scryfall_id = 'ring-en-4' AND location_id = 2")
    add(db, "ring-de", "ring", "Sol Ring", location=5)
    swap("Mountain", "Sol Ring")
    with db.transaction() as con:
        [row] = con.execute("SELECT scryfall_id FROM entries WHERE oracle_id = 'ring' AND location_id = 1").fetchall()
    assert row[0] == "ring-de"
    assert where(db, "mountain")["Ordner 1", False] == 1


def test_bestimmte_druckversion(db, swap):
    number = add(db, "ring-en-foil", "ring", "Sol Ring", foil=1)
    result = swap("Mountain", "Sol Ring", copy_in=number)
    assert result["tausche"][0]["umstecken"][1]["foil"] is True


def test_standardlaender_mehrfach(db, swap):
    before = total(db)
    swap(None, "Mountain", quantity=3)
    assert where(db, "mountain") == {("zwerge", False): 7}
    assert lines(db, "zwerge") == {"mountain": 7}
    swap("Mountain", None, quantity=5, target="Box 1")
    assert where(db, "mountain") == {("zwerge", False): 2, ("Box 1", False): 5}
    assert lines(db, "zwerge") == {"mountain": 2} and total(db) == before


def test_mehr_als_frei_sind(db, swap):
    before = dump(db)
    with pytest.raises(NotFree, match="nicht oft genug frei"):
        swap(None, "Mountain", quantity=4)
    assert dump(db) == before


def test_mehrere_druckversionen_zusammen(db, swap):
    add(db, "mountain-de", "mountain", "Mountain", quantity=2)
    result = swap(None, "Mountain", quantity=4)
    assert [m["anzahl"] for m in result["tausche"][0]["umstecken"]] == [3, 1]


@pytest.mark.parametrize("loose", [0, 2])
def test_gleiche_karte_gegen_anderes_exemplar(db, swap, loose):
    if loose:
        add(db, "mountain-en-5", "mountain", "Mountain", location=5, quantity=loose)
    before = total(db)
    swap("Mountain", "Mountain", quantity=2)
    assert total(db) == before and where(db, "mountain")["zwerge", False] == 4
    assert lines(db, "zwerge") == {"mountain": 4}


# --- Tausch: einseitig, Deckidee, Commander ---


def test_nur_hinein_und_nur_hinaus(db, swap):
    assert swap(None, "Sol Ring")["karten_im_deck_danach"] == 6
    with pytest.raises(NeedsTarget):
        swap("Sol Ring", None)
    assert swap("Sol Ring", None, target="Box 1")["karten_im_deck_danach"] == 5
    assert where(db, "ring")["Box 1", False] == 1


def test_ziel_muss_ein_bulk_sein(db, swap):
    with pytest.raises(ChangeRejected, match="keinen Bulk-Lagerort „zwerge“"):
        swap("Mountain", None, target="zwerge")
    with pytest.raises(ChangeRejected, match="echte Karte"):
        swap("Mountain", None, target="Proxies")


def test_deckidee_braucht_keine_exemplare(db, swap):
    entries = dump(db)["entries"]
    result = swap("Sol Ring", "Dáin Ironfoot", deck="idee")
    assert result["tausche"][0]["umstecken"] == [] and dump(db)["entries"] == entries
    assert "dain" in lines(db, "idee") and "ring" not in lines(db, "idee")


def test_commander_hinaus_wird_erwaehnt(db, swap):
    result = swap("Dáin Ironfoot", "Sol Ring")
    assert result["tausche"][0]["hinweise"] == ["Dáin Ironfoot war Commander."]
    assert lines(db, "zwerge", "commander") == {}


def test_karte_die_nicht_im_deck_ist(db, swap):
    with pytest.raises(ChangeRejected, match="nicht .oft genug. in der Deckliste"):
        swap("Boros Charm", "Sol Ring")


def test_kandidat_ist_nicht_im_deck(swap):
    with pytest.raises(ChangeRejected, match="nicht .oft genug. in der Deckliste"):
        swap("Sol Ring", "Boros Charm")


def test_deckliste_und_lagerort_passen_nicht_zusammen(db, swap):
    with db.transaction() as con:
        con.execute("DELETE FROM entries WHERE oracle_id = 'dain'")
    with pytest.raises(ChangeRejected, match="neu gescannt"):
        swap("Dáin Ironfoot", "Sol Ring")


def test_leerer_tausch(swap):
    with pytest.raises(ChangeRejected):
        swap()


def test_hinweise_verhindern_nichts(db, swap):
    assert "Farbidentität" in swap("Mountain", "Boros Charm")["tausche"][0]["hinweise"][0]
    add(db, "dain-en-1", "dain", "Dáin Ironfoot")
    assert "wäre dann 2x im Deck, erlaubt ist 1x" in swap(None, "Dáin Ironfoot")["tausche"][0]["hinweise"][0]


def test_protokoll(db, swap):
    swap("Mountain", "Sol Ring")
    entry = queries.changelog(db, "zwerge")[0]
    assert "Tausch Mountain → Sol Ring. Test" in entry.values()


# --- Alles oder nichts, doppelte Aufrufe, Vorschau ---


def test_alles_oder_nichts(db, names):
    before = dump(db)
    with pytest.raises(NotFree):
        changes.swap(db, names, "zwerge", [Swap("Mountain", "Sol Ring"), Swap("Mountain", "Counterspell")], "Test")
    assert dump(db) == before


def test_dasselbe_exemplar_nicht_zweimal(db, names):
    with pytest.raises(NotFree):
        changes.swap(db, names, "zwerge", [Swap("Mountain", "Sol Ring"), Swap("Mountain", "Sol Ring")], "Test")


def test_derselbe_aufruf_kommt_zweimal_an(db, swap):
    swap(None, "Mountain")
    before = dump(db)
    with pytest.raises(ChangeRejected, match="schon ausgeführt"):
        swap(None, "Mountain")
    assert dump(db) == before
    swap(None, "Mountain", again=True)
    assert lines(db, "zwerge") == {"mountain": 6}


def test_nach_einer_weile_geht_derselbe_tausch_wieder(db, swap):
    swap(None, "Mountain")
    with db.transaction() as con:
        con.execute("UPDATE requests SET at = '2020-01-01T00:00:00+00:00'")
    swap(None, "Mountain")


def test_gescheiterter_tausch_zaehlt_nicht_als_aufruf(db, swap):
    with pytest.raises(NotFree):
        swap("Mountain", "Counterspell")
    add(db, "counter-en-3", "counter", "Counterspell", location=2)
    swap("Mountain", "Counterspell")


@pytest.mark.parametrize("into,expected", [
    ("Sol Ring", "sofort möglich"),
    ("Counterspell", "nur als geplanter Tausch möglich"),
    ("Fabled Passage", "nur als geplanter Tausch möglich"),
])
def test_vorschau_aendert_nichts(db, preview, into, expected):
    before = dump(db)
    assert preview("Mountain", into)["ergebnis"] == expected
    assert dump(db) == before


def test_vorschau_zeigt_die_auswahl(preview):
    result = preview("Mountain", "Sol Ring")
    assert [c.get("proxy", False) for c in result["freie_exemplare"]].count(True) == 1
    assert result["umstecken"][1]["von"] == "Bulk: Box 1"


def test_vorschau_fragt_nach_dem_ziel(preview):
    result = preview("Mountain", None)
    assert result["ergebnis"] == "möglich, braucht ein Ziel" and "Box 1" in result["grund"]


def test_vorschau_unmoeglich(preview):
    assert preview("Boros Charm", "Sol Ring")["ergebnis"] == "nicht möglich"


def test_vorschau_rechnet_der_reihe_nach(db, names):
    result = changes.preview(db, names, "zwerge", [
        Swap("Mountain", "Sol Ring"), Swap("Mountain", "Counterspell"), Swap("Mountain", "Sol Ring"),
    ])
    assert [s["ergebnis"] for s in result["tausche"]] == [
        "sofort möglich", "nur als geplanter Tausch möglich", "nur als geplanter Tausch möglich",
    ]
    assert result["karten_im_deck_danach"] == 5


def test_vorschau_verspricht_was_der_tausch_haelt(preview, swap):
    expected = preview("Mountain", "Sol Ring")
    assert swap("Mountain", "Sol Ring")["tausche"][0]["umstecken"] == expected["umstecken"]


# --- Proxies ---


@pytest.fixture
def only_proxies(db):
    with db.transaction() as con:
        con.execute("DELETE FROM entries WHERE oracle_id = 'ring' AND proxy = 0")
        return con.execute("SELECT id FROM entries WHERE oracle_id = 'ring'").fetchone()[0]


def test_proxy_nur_ausdruecklich(db, swap, preview, only_proxies):
    assert preview("Mountain", "Sol Ring")["ergebnis"] == "nur als geplanter Tausch möglich"
    with pytest.raises(NotFree, match=f"nur als Proxy frei.*{only_proxies}"):
        swap("Mountain", "Sol Ring")
    assert preview("Mountain", "Sol Ring", copy_in=only_proxies)["ergebnis"] == "möglich, braucht ein Ziel"
    assert preview("Mountain", "Sol Ring", copy_in=only_proxies, target="Box 1")["ergebnis"] == "sofort möglich, mit Proxy"
    with pytest.raises(NeedsTarget):
        swap("Mountain", "Sol Ring", copy_in=only_proxies)
    swap("Mountain", "Sol Ring", copy_in=only_proxies, target="Box 1")
    assert where(db, "ring") == {("zwerge", True): 1, ("Proxies", True): 1}
    [ring] = [c for c in queries.read_decklist(db, "zwerge")["deck"] if c["name"] == "Sol Ring"]
    assert ring["als_proxy_geplant"] is True


def test_proxy_geht_zuerst_hinaus(db, swap):
    add(db, "mountain-en-5", "mountain", "Mountain", location=1, proxy=1)
    with db.transaction() as con:
        con.execute("UPDATE decklist_lines SET quantity = 5 WHERE decklist_id = 1 AND oracle_id = 'mountain'")
    swap("Mountain", None)
    assert where(db, "mountain")["Proxies", True] == 1, "ein Proxy geht von selbst nach Proxies"


# --- Geplanter Tausch ---


@pytest.fixture
def planned(db, swap):
    return swap("Mountain", "Counterspell", planned=True)["tausche"][0]["geplant_als"]


def test_geplant_laesst_das_deck_unveraendert(db, planned):
    assert lines(db, "zwerge") == {"mountain": 4} and where(db, "counter") == {("blau", False): 1}
    [item] = queries.read_decklist(db, "zwerge")["geplante_tausche"]
    assert item["jetzt_möglich"] is False and item["zu_beschaffen"] == 1


def test_wird_moeglich_aber_nicht_von_selbst_ausgefuehrt(db, names, planned):
    add(db, "counter-en-3", "counter", "Counterspell", location=2)
    [deck] = [d for d in queries.list_decklists(db) if d["name"] == "zwerge"]
    assert (deck["geplante_tausche"], deck["davon_jetzt_möglich"]) == (1, 1)
    assert lines(db, "zwerge") == {"mountain": 4}, "nichts passiert ohne Freigabe"
    changes.finish_planned(db, names, planned, True, "Freigegeben")
    assert lines(db, "zwerge") == {"mountain": 3, "counter": 1}
    assert where(db, "counter") == {("blau", False): 1, ("zwerge", False): 1}
    assert queries.read_decklist(db, "zwerge")["geplante_tausche"] == []


def test_zweimal_abschliessen(db, names, planned):
    add(db, "counter-en-3", "counter", "Counterspell", quantity=2)
    changes.finish_planned(db, names, planned, True, "Test")
    with pytest.raises(ChangeRejected, match="schon abgeschlossen"):
        changes.finish_planned(db, names, planned, True, "Test")


def test_zu_frueh_ausfuehren(db, names, planned):
    before = dump(db)
    with pytest.raises(NotFree):
        changes.finish_planned(db, names, planned, True, "Test")
    assert dump(db) == before


def test_verwerfen(db, names, planned):
    changes.finish_planned(db, names, planned, False, "Doch nicht")
    assert queries.read_decklist(db, "zwerge")["geplante_tausche"] == []
    assert lines(db, "zwerge") == {"mountain": 4}


def test_unbekannte_nummer(db, names):
    with pytest.raises(ChangeRejected):
        changes.finish_planned(db, names, 99, True, "Test")


def test_nicht_doppelt_planen(swap, planned):
    with pytest.raises(ChangeRejected, match="schon geplant"):
        swap("Mountain", "Counterspell", planned=True, again=True)


def test_planen_nur_bei_gebauten_decks(swap):
    with pytest.raises(ChangeRejected, match="Deckidee"):
        swap("Sol Ring", "Boros Charm", deck="idee", planned=True)
    with pytest.raises(ChangeRejected, match="hineinkommt"):
        swap("Mountain", None, planned=True)


# --- Umsteck-Liste ---


def test_umsteck_liste(db, swap):
    swap("Mountain", "Sol Ring")
    out, into = queries.move_list(db)
    assert (out["karte"], out["von"], out["nach"]) == ("Mountain", "Deck: zwerge", "Bulk: Box 1")
    assert out["deck_anzeigename"] == "Dáin Ironfoot"
    assert (into["karte"], into["von"], into["nach"]) == ("Sol Ring", "Bulk: Box 1", "Deck: zwerge")
    assert changes.check_off(db, [out["nummer"]]) == {"abgehakt": 1, "noch_offen": 1}
    assert queries.move_list(db) == [into]
    with pytest.raises(ChangeRejected):
        changes.check_off(db, [into["nummer"], out["nummer"]])
    assert queries.move_list(db) == [into], "alles oder nichts"


def test_tausch_sagt_was_noch_umzustecken_ist(db, names, swap, preview):
    assert swap("Mountain", "Sol Ring")["noch_umzustecken"] == 2
    number = swap("Mountain", "Counterspell", planned=True)["tausche"][0]["geplant_als"]
    result = changes.finish_planned(db, names, number, False, "Doch nicht")
    assert result["noch_umzustecken"] == 2, "auch was von einem früheren Tausch noch offen ist"
    assert "noch_umzustecken" not in changes.preview(db, names, "zwerge", [Swap("Mountain", "Boros Charm")])
    assert "noch_umzustecken" not in swap("Sol Ring", None, deck="idee")


# --- Decklisten bearbeiten ---


def test_kandidaten(db, names):
    changes.set_candidates(db, names, "zwerge", [NewLine("Boros Charm", category="Schutz"), NewLine("Sol Ring", 2)], "x")
    assert lines(db, "zwerge", "kandidaten") == {"boros": 1, "ring": 2}
    changes.remove_candidates(db, names, "zwerge", ["Sol Ring"], "x")
    assert lines(db, "zwerge", "kandidaten") == {"boros": 1}
    with pytest.raises(ChangeRejected, match="kein Kandidat"):
        changes.remove_candidates(db, names, "zwerge", ["Boros Charm", "Mountain"], "x")
    assert lines(db, "zwerge", "kandidaten") == {"boros": 1}


def test_kategorie_des_kandidaten_kommt_mit(db, names, swap):
    changes.set_candidates(db, names, "zwerge", [NewLine("Sol Ring", category="Ramp")], "x")
    swap("Mountain", "Sol Ring")
    assert queries.analyse(db, names, "zwerge", [], [])["kategorien"]["Ramp"] == 1


def test_kategorien(db, names):
    changes.set_categories(db, names, "zwerge", {"Dain Ironfoot": " Chef ", "Mountain": None})
    assert queries.analyse(db, names, "zwerge", [], [])["kategorien"] == {"Chef": 1, "ohne Kategorie": 4}
    with pytest.raises(ChangeRejected, match="steht nicht in der Deckliste"):
        changes.set_categories(db, names, "zwerge", {"Counterspell": "x"})


def test_als_proxy_geplant(db, names):
    changes.set_proxy_planned(db, names, "idee", ["Sol Ring"], True)
    ring = [c for c in queries.read_decklist(db, "idee")["deck"] if c["name"] == "Sol Ring"][0]
    assert ring["als_proxy_geplant"] is True


def test_commander_wechseln(db, names):
    result = changes.set_commanders(db, names, "zwerge", ["Mountain"], "x")
    assert lines(db, "zwerge", "commander") == {"mountain": 1}
    assert lines(db, "zwerge") == {"mountain": 3, "dain": 1} and result["karten_im_deck_danach"] == 5


def test_commander_noch_einmal_setzen(db, names):
    changes.set_commanders(db, names, "zwerge", ["Dáin Ironfoot"], "x")
    assert lines(db, "zwerge", "commander") == {"dain": 1} and lines(db, "zwerge") == {"mountain": 4}


def test_commander_muss_im_deck_sein(db, names):
    before = dump(db)
    with pytest.raises(ChangeRejected, match="nicht im Deck"):
        changes.set_commanders(db, names, "zwerge", ["Sol Ring"], "x")
    assert dump(db) == before


def test_deckidee_anlegen(db, names):
    changes.create_idea(db, names, " Neue  Idee ", [NewLine("Dáin Ironfoot", section="commander"), NewLine("Mountain", 9)], "x")
    assert lines(db, "Neue Idee", "commander") == {"dain": 1} and lines(db, "Neue Idee") == {"mountain": 9}
    for name in ("neue idee", "ZWERGE", "", "x" * 61):
        with pytest.raises(ChangeRejected):
            changes.create_idea(db, names, name, [], "x")


def test_deckidee_nennt_alle_unbekannten_namen(db, names):
    with pytest.raises(ChangeRejected, match="Quatsch.*Unfug"):
        changes.create_idea(db, names, "Neu", [NewLine("Quatsch"), NewLine("Unfug")], "x")


def test_kopie_ist_eine_unabhaengige_deckidee(db, swap):
    changes.copy_decklist(db, "zwerge", "Zwerge 2", "x")
    assert lines(db, "Zwerge 2") == lines(db, "zwerge")
    swap("Mountain", None, deck="Zwerge 2", quantity=4)
    assert lines(db, "Zwerge 2") == {} and lines(db, "zwerge") == {"mountain": 4}
    assert [d["gebaut"] for d in queries.list_decklists(db) if d["name"] == "Zwerge 2"] == [False]


def test_nur_deckideen_lassen_sich_loeschen(db, swap):
    swap("Mountain", "Sol Ring", deck="zwerge")
    before = dump(db)
    with pytest.raises(ChangeRejected, match="gebautes Deck"):
        changes.delete_idea(db, "zwerge")
    with pytest.raises(ChangeRejected, match="Es gibt keine"):
        changes.delete_idea(db, "zwer")
    assert dump(db) == before
    changes.delete_idea(db, "idee")
    assert "idee" not in [d["name"] for d in queries.list_decklists(db)]
    with db.transaction() as con:
        assert con.execute("SELECT COUNT(*) FROM changelog c LEFT JOIN decklists d ON d.id = c.decklist_id WHERE d.id IS NULL").fetchone()[0] == 0


def abbauen(db, location_id):
    """Verschiebt wie die App alle Exemplare eines Deck-Lagerorts nach Box 1."""
    with db.transaction() as con:
        ids = [tuple(r) for r in con.execute("SELECT id, quantity FROM entries WHERE location_id = ?", (location_id,))]
    bookings.run(db, f"abbauen-{location_id}", "Verschoben", lambda b: bookings.move(b, ids, 2))


def test_abgebautes_deck_loeschen(db):
    changes.set_notes(db, "zwerge", "Plan", "x")
    abbauen(db, 1)
    assert lines(db, "zwerge") == {} and lines(db, "zwerge", "commander") == {"dain": 1}
    result = changes.delete_deck(db, "zwerge", "Abgebaut")
    assert result == {"geloescht": "zwerge", "lagerort_geloescht": "Deck: zwerge"}
    assert "zwerge" not in [d["name"] for d in queries.list_decklists(db)]
    assert where(db, "mountain") == {("Box 1", False): 7}
    with db.transaction() as con:
        assert con.execute("SELECT 1 FROM locations WHERE id = 1").fetchone() is None
        for table in ("decklist_lines", "changelog", "note_versions", "swaps", "moves"):
            assert con.execute(f"SELECT COUNT(*) FROM {table} WHERE decklist_id = 1").fetchone()[0] == 0
        booking = con.execute("SELECT * FROM bookings ORDER BY id DESC").fetchone()
        assert (booking["author"], booking["kind"], booking["reason"]) == ("Claude", "Deck gelöscht", "Abgebaut")
        place = con.execute("SELECT * FROM booking_locations WHERE booking_id = ?", (booking["id"],)).fetchone()
        assert (place["kind_before"], place["name_before"], place["kind_after"]) == ("deck", "zwerge", None)


def test_deck_mit_karten_laesst_sich_nicht_loeschen(db):
    before = dump(db)
    with pytest.raises(ChangeRejected, match="5 Exemplare.*4 Karten im Bereich Deck"):
        changes.delete_deck(db, "zwerge", "x")
    with pytest.raises(ChangeRejected, match="Deckidee"):
        changes.delete_deck(db, "idee", "x")
    assert dump(db) == before


def test_fehlende_karten_in_der_deckliste_verhindern_das_loeschen(db):
    abbauen(db, 1)
    with db.transaction() as con:
        con.execute("""INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, quantity)
                       VALUES (1, 'fire', 'Fire // Ice', 'deck', 1)""")
    with pytest.raises(ChangeRejected, match="Bereich Deck") as error:
        changes.delete_deck(db, "zwerge", "x")
    assert "Exemplare" not in str(error.value)


def test_offene_umsteck_liste_verhindert_das_loeschen(db, swap):
    swap("Mountain", None, target="Box 1", quantity=4)
    with db.transaction() as con:
        open_moves = [r[0] for r in con.execute("SELECT id FROM moves WHERE decklist_id = 1")]
    assert open_moves
    abbauen(db, 1)
    with pytest.raises(ChangeRejected, match="Umsteck-Liste"):
        changes.delete_deck(db, "zwerge", "x")
    bookings.run(db, "abhaken", "Abgehakt", lambda b: bookings.check_off(b, open_moves))
    changes.delete_deck(db, "zwerge", "x")


def test_notizen_ersetzen_und_alten_stand_behalten(db):
    assert queries.read_decklist(db, "zwerge")["notizen"] == ""
    assert changes.set_notes(db, "zwerge", "  Plan: angreifen.  ", "Start")["geaendert"] is True
    assert changes.set_notes(db, "zwerge", "Plan: angreifen.", "gleich")["geaendert"] is False
    changes.set_notes(db, "zwerge", "Plan: verteidigen.", "Umbau")
    assert queries.read_decklist(db, "zwerge")["notizen"] == "Plan: verteidigen."
    with db.transaction() as con:
        assert [r[0] for r in con.execute("SELECT text FROM note_versions")] == ["Plan: angreifen."]
    assert queries.changelog(db, "zwerge", 1)[0]["was"] == "Notizen geändert. Umbau"
    changes.copy_decklist(db, "zwerge", "Zwerge 2", "x")
    assert queries.read_decklist(db, "Zwerge 2")["notizen"] == "Plan: verteidigen."
    before = dump(db)
    with pytest.raises(ChangeRejected, match="erlaubt sind"):
        changes.set_notes(db, "zwerge", "x" * 30_001, "zu lang")
    assert dump(db) == before


def test_schreiben_braucht_den_genauen_namen(swap):
    with pytest.raises(ChangeRejected, match="Es gibt: blau, idee, zwerge"):
        swap("Mountain", "Sol Ring", deck="zwer")


# --- Werkzeuge ---


def test_tausch_ueber_die_werkzeuge(server):
    wish = {"raus": "Mountain", "rein": "Sol Ring"}
    assert call(server, "tausch_pruefen", deck="zwerge", tausche=[wish])["tausche"][0]["ergebnis"] == "sofort möglich"
    call(server, "tauschen", deck="zwerge", tausche=[wish | {"art": "sofort"}], grund="Test")
    number = call(server, "umsteck_liste")[0]["nummer"]
    assert call(server, "umstecken_abhaken", nummern=[number])["noch_offen"] == 1
    with pytest.raises(ToolError, match="schon ausgeführt"):
        call(server, "tauschen", deck="zwerge", tausche=[wish | {"art": "sofort"}], grund="Anderer Grund")


def test_geplanter_tausch_ueber_die_werkzeuge(server):
    wish = {"raus": "Mountain", "rein": "Counterspell", "art": "geplant"}
    result = call(server, "tauschen", deck="zwerge", tausche=[wish], grund="Test")
    number = result["tausche"][0]["geplant_als"]
    with pytest.raises(ToolError, match="nicht oft genug frei"):
        call(server, "geplanten_tausch_abschliessen", nummer=number, aktion="ausführen", grund="Test")
    call(server, "geplanten_tausch_abschliessen", nummer=number, aktion="verwerfen", grund="Test")


def test_art_des_tauschs_ist_pflicht(server):
    with pytest.raises(ToolError):
        call(server, "tauschen", deck="zwerge", tausche=[{"raus": "Mountain", "rein": "Sol Ring"}], grund="Test")


def test_uebrige_werkzeuge(server):
    call(server, "kandidat_setzen", deck="zwerge", karten=[{"name": "Boros Charm"}], grund="Test")
    call(server, "kandidat_entfernen", deck="zwerge", karten=["Boros Charm"], grund="Test")
    call(server, "kategorie_setzen", deck="zwerge", kategorien={"Mountain": "Land"})
    call(server, "proxy_planen", deck="idee", karten=["Sol Ring"])
    call(server, "commander_setzen", deck="zwerge", karten=["Dáin Ironfoot"], grund="Test")
    call(server, "deckidee_anlegen", name="Neu", karten=[{"name": "Sol Ring", "bereich": "deck"}], grund="Test")
    call(server, "deckliste_kopieren", deck="Neu", neuer_name="Neu 2", grund="Test")
    assert len(call(server, "decklisten_auflisten")) == 5
    assert call(server, "deckidee_loeschen", deck="Neu 2") == {"geloescht": "Neu 2"}
    assert call(server, "notizen_schreiben", deck="Neu", notizen="Idee", grund="Test")["geaendert"] is True
    assert len(call(server, "decklisten_auflisten")) == 4
    with pytest.raises(ToolError, match="noch nicht löschen"):
        call(server, "deck_loeschen", deck="zwerge", grund="Test")


# --- Migration ---


def test_migration_behaelt_die_daten(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "MIGRATIONS", db_module.MIGRATIONS[:2])
    old = Database(tmp_path / "alt.db")
    with old.transaction() as con:
        con.execute("INSERT INTO decklists VALUES (1, 'zwerge', NULL, 'heute')")
    monkeypatch.undo()
    new = Database(tmp_path / "alt.db")
    with new.transaction() as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == len(db_module.MIGRATIONS)
        assert con.execute("SELECT name FROM decklists").fetchone()[0] == "zwerge"
        assert con.execute("SELECT COUNT(*) FROM swaps").fetchone()[0] == 0
        with pytest.raises(sqlite3.IntegrityError):
            con.execute("INSERT INTO moves (decklist_id, name) VALUES (1, 'x')")


def _version_6(tmp_path, monkeypatch, location):
    monkeypatch.setattr(db_module, "MIGRATIONS", db_module.MIGRATIONS[:6])
    old = Database(tmp_path / "alt.db")
    with old.transaction() as con:
        con.execute("INSERT INTO locations (id, kind, name, container) VALUES (1, 'bulk', 'Box 1', 'box')")
        con.execute(
            "INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at) "
            "VALUES ('s', 'o', 'Sol Ring', 0, 0, ?, 2, 'heute')", (location,),
        )
    monkeypatch.undo()


def test_migration_jedes_exemplar_hat_einen_lagerort(tmp_path, monkeypatch):
    _version_6(tmp_path, monkeypatch, 1)
    with Database(tmp_path / "alt.db").transaction() as con:
        assert tuple(con.execute("SELECT name, location_id, quantity FROM entries").fetchone()) == ("Sol Ring", 1, 2)
        with pytest.raises(sqlite3.IntegrityError, match="NOT NULL"):
            con.execute(
                "INSERT INTO entries (scryfall_id, oracle_id, name, foil, proxy, location_id, quantity, added_at) "
                "VALUES ('t', 'o', 'Sol Ring', 0, 0, NULL, 1, 'heute')"
            )


def test_migration_bricht_bei_altbestand_ohne_lagerort_ab(tmp_path, monkeypatch):
    _version_6(tmp_path, monkeypatch, None)
    with pytest.raises(sqlite3.IntegrityError, match="NOT NULL"):
        Database(tmp_path / "alt.db")
    with sqlite3.connect(tmp_path / "alt.db") as con:
        assert con.execute("PRAGMA user_version").fetchone()[0] == 6, "nichts geändert"
        assert con.execute("SELECT COUNT(*) FROM entries").fetchone()[0] == 1


# --- Anzeigename ---


def test_anzeigename(db):
    assert queries.read_decklist(db, "zwerge")["anzeigename"] == "Dáin Ironfoot", "ohne eigenen: der Commander"
    assert queries.read_decklist(db, "idee")["anzeigename"] == "idee", "ohne Commander: der technische Name"
    changes.set_display_name(db, "zwerge", "  Die   Zwerge ", "Wunsch")
    [deck] = [d for d in queries.list_decklists(db) if d["name"] == "zwerge"]
    assert deck["anzeigename"] == "Die Zwerge"
    assert queries.changelog(db, "zwerge")[0]["was"] == "Anzeigename: Die Zwerge. Wunsch"
    changes.set_display_name(db, "zwerge", "", "zurück")
    assert queries.read_decklist(db, "zwerge")["anzeigename"] == "Dáin Ironfoot"
    with pytest.raises(ChangeRejected, match="höchstens 60"):
        changes.set_display_name(db, "zwerge", "x" * 61, "zu lang")


def test_anzeigename_bei_zwei_commandern(db, names):
    changes.swap(db, names, "idee", [Swap(None, "Dáin Ironfoot")], "Test")
    changes.set_commanders(db, names, "idee", ["Sol Ring", "Dáin Ironfoot"], "Test")
    assert queries.read_decklist(db, "idee")["anzeigename"] == "Dáin Ironfoot + Sol Ring"
