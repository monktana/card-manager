"""Das Buchungsprotokoll. Daten aus conftest: Deck „zwerge“ (1), Box 1 (2), Deck „blau“ (3), Proxies (4), Ordner 1 (5)."""

from collections import Counter

import pytest

from card_manager import changes, collection_import, journal
from card_manager.changes import Swap
from card_manager.journal import Filter
from card_manager.queries import BadRequest, NotFound
from conftest import call
from test_api import BOX, TOKEN, api, druck, entry, post, scan  # noqa: F401

ZWERGE = {"art": "deck", "name": "zwerge"}


def log(db, limit=100, **filter):
    return journal.read(db, Filter(**filter), limit)["buchungen"]


def stock(db):
    """Der Bestand, wie ihn das Protokoll beschreibt: je Druckversion, Foil, Proxy und Lagerort."""
    with db.transaction() as con:
        return Counter({tuple(row)[:-1]: row[-1] for row in con.execute(
            """SELECT e.scryfall_id, e.foil, e.proxy, l.kind, l.name, e.quantity
               FROM entries e JOIN locations l ON l.id = e.location_id"""
        )})


def replay(db, start):
    """Wendet alle Posten auf den Anfangsbestand an und prüft dabei jedes „vorher“."""
    state = Counter(start)
    with db.transaction() as con:
        for booking in con.execute("SELECT id FROM bookings ORDER BY id").fetchall():
            for o in con.execute("SELECT * FROM booking_locations WHERE booking_id = ?", (booking["id"],)):
                if o["kind_before"] and o["kind_after"]:
                    for key in [k for k in state if k[3:] == (o["kind_before"], o["name_before"])]:
                        state[(*key[:3], o["kind_after"], o["name_after"])] = state.pop(key)
            for l in con.execute("SELECT * FROM booking_lines WHERE booking_id = ?", (booking["id"],)):
                key = (l["scryfall_id"], l["foil"], l["proxy"], l["location_kind"], l["location_name"])
                assert state[key] == l["quantity_before"], key
                state[key] = l["quantity_after"]
    return +state


def test_das_protokoll_ergibt_genau_den_bestand(api, db, names):
    """Jede Art von Buchung einmal, danach muss der nachgespielte Bestand stimmen."""
    start = stock(db)
    scan(api, [{"druck": druck(), "anzahl": 2}, {"druck": druck(), "anzahl": 1, "foil": True}])
    post(api, "/api/verschieben", eintraege=[{"id": entry(api, "mountain-en-5", 2)["id"], "anzahl": 2}], lagerort_id=1)
    ring = entry(api, "ring-en-4", 5) or entry(api, "ring-en-4", 2)
    post(api, "/api/eintrag/aendern", id=ring["id"], anzahl=5, foil=False, proxy=True, lagerort_id=5)
    post(api, "/api/loeschen", ids=[entry(api, "boros-en-2", 5)["id"]])
    post(api, "/api/lagerort/aendern", id=2, art="bulk", name="Kiste")
    post(api, "/api/lagerort/aendern", id=2, art="bulk", name="Ordner 1", zusammenfuehren=True)
    changes.swap(db, names, "zwerge", [Swap(out="Mountain", target="Ordner 1")], "Zu viele Länder.")
    scan(api, [{"druck": druck(), "anzahl": 1}], ZWERGE, ersetzen=True, rest_nach={"art": "bulk", "name": "Neu"})
    post(api, "/api/lagerort/loeschen", id=3, ziel_id=5)
    rows = [collection_import.Row("ring-en-4", "ring", "Sol Ring", False, False, 7, ("bulk", "Ordner 1"), "heute")]
    collection_import.run(db, rows)

    assert replay(db, start) == stock(db) == {("ring-en-4", 0, 0, "bulk", "Ordner 1"): 7}
    assert [b["art"] for b in reversed(log(db))] == [
        "Hinzugefügt", "Verschoben", "Bearbeitet", "Gelöscht", "Lagerort geändert", "Lagerort geändert", "Tausch",
        "Inventur", "Lagerort gelöscht", "Import",
    ]


def test_eine_buchung_nennt_urheber_und_anzahl(api, db):
    scan(api, [{"druck": druck(), "anzahl": 2}], herkunft="scan")
    [booking] = log(db)
    assert (booking["wer"], booking["art"], booking["exemplare_mehr_oder_weniger"]) == ("App", "Scan", 2)
    assert booking["posten"] == [
        {"karte": "Sol Ring", "druck": "TST 4 en", "lagerort": "Bulk: Box 1", "vorher": 1, "nachher": 3}
    ]


def test_von_hand_hinzugefuegt(api, db):
    scan(api, [{"druck": druck(), "anzahl": 1}], herkunft="manuell")
    assert log(db)[0]["art"] == "Manuell hinzugefügt"


def test_wiederholte_anfrage_steht_nur_einmal_im_protokoll(api, db):
    for _ in range(2):
        scan(api, [{"druck": druck(), "anzahl": 2}], key="sitzung-1")
    assert len(log(db)) == 1


def test_doppelt_gebuchte_sitzung_ist_erkennbar(api, db):
    """Der Fehler vom 19.12.2026: dieselbe Sitzung mit zwei verschiedenen IDs."""
    for key in ("sitzung-1", "sitzung-2"):
        scan(api, [{"druck": druck(), "anzahl": 1}], key=key)
    assert [b["posten"][0]["nachher"] for b in log(db, oracle_id="ring")] == [3, 2]


def test_einzelne_scans(api, db):
    step = {"scryfall_id": "ring-en-4", "name": "Sol Ring"}
    scan(api, [{"druck": druck(), "anzahl": 2}], herkunft="scan", scans=[
        step | {"wann": "2026-12-19T18:00:01.5+01:00", "quelle": "kamera"},
        step | {"wann": "2026-12-19T18:00:04+01:00", "quelle": "plus"},
    ])
    [booking] = log(db)
    assert booking["zahl_einzelner_scans"] == 2 and "einzelne_scans" not in booking
    [whole] = log(db, number=booking["nummer"])
    assert whole["einzelne_scans"][0] == {
        "wann": "2026-12-19T17:00:01.500+00:00", "karte": "Sol Ring", "druck": "TST 4 en", "quelle": "kamera",
    }


def test_abgelehnte_buchung_steht_nicht_im_protokoll(api, db):
    post(api, "/api/verschieben", status=409, eintraege=[{"id": 999, "anzahl": 1}], lagerort_id=2)
    assert log(db) == []


def test_ohne_aenderung_kein_eintrag(api, db):
    mountain = entry(api, "mountain-en-5", 2)
    post(api, "/api/verschieben", eintraege=[{"id": mountain["id"], "anzahl": 1}], lagerort_id=2)
    post(api, "/api/deck/anzeigename", deck_id=1, anzeigename="Zwerge!")
    assert log(db) == []


def test_inventur_ohne_abweichung_steht_im_protokoll(api, db):
    karten = [{"druck": druck("counter-en-3", "counter", "Counterspell"), "anzahl": 1}]
    scan(api, karten, {"art": "deck", "name": "blau"}, ersetzen=True, rest_nach=BOX)
    [booking] = log(db)
    assert (booking["art"], booking["posten"]) == ("Inventur", [])


def test_sprachwechsel_zeigt_beide_druckversionen(api, db):
    dain = entry(api, "dain-de-1", 1)
    english = druck("dain-en-1", "dain", "Dáin Ironfoot", collector_number="1")
    post(api, "/api/eintrag/aendern", id=dain["id"], anzahl=1, foil=False, proxy=False, lagerort_id=1, druck=english)
    assert [(p["druck"], p["vorher"], p["nachher"]) for p in log(db)[0]["posten"]] == [
        ("TST 1 de", 1, 0), ("TST 1 en", 0, 1),
    ]


def test_lagerort_umbenennen_laesst_alte_buchungen_lesbar(api, db):
    scan(api, [{"druck": druck(), "anzahl": 1}])
    post(api, "/api/lagerort/aendern", id=2, art="bulk", name="Kiste", behaelter="ordner")
    renamed, added = log(db)
    assert renamed["lagerorte"] == [{"vorher": "Bulk: Box 1 (Box)", "nachher": "Bulk: Kiste (Ordner)"}]
    assert renamed["posten"] == [] and added["posten"][0]["lagerort"] == "Bulk: Box 1"
    # Der alte Name bleibt als Filter brauchbar.
    assert len(log(db, location="box 1")) == 2 and len(log(db, location="Bulk: Kiste")) == 1


def test_neuer_und_geloeschter_lagerort(api, db):
    new = post(api, "/api/lagerort/anlegen", art="bulk", name="Neu")["ergebnis"]["lagerort_id"]
    post(api, "/api/lagerort/loeschen", id=new)
    assert [b["lagerorte"] for b in log(db)] == [
        [{"vorher": "Bulk: Neu (Box)", "nachher": None}], [{"vorher": None, "nachher": "Bulk: Neu (Box)"}],
    ]


def test_tausch_steht_mit_grund_im_protokoll(db, names):
    changes.swap(db, names, "zwerge", [Swap(out="Mountain", into="Sol Ring")], "Mehr Ramp.")
    [booking] = log(db)
    assert (booking["wer"], booking["art"], booking["grund"]) == ("Claude", "Tausch", "Mehr Ramp.")
    assert booking["exemplare_mehr_oder_weniger"] == 0 and len(booking["posten"]) == 4


def test_geplanter_tausch_erst_beim_ausfuehren(db, names):
    result = changes.swap(db, names, "zwerge", [Swap(out="Mountain", into="Sol Ring", planned=True)], "Später.")
    assert log(db) == []
    changes.finish_planned(db, names, result["tausche"][0]["geplant_als"], True, "Jetzt.")
    assert (log(db)[0]["art"], log(db)[0]["grund"]) == ("Geplanter Tausch", "Jetzt.")


def test_vorschau_hinterlaesst_nichts(db, names):
    changes.preview(db, names, "zwerge", [Swap(out="Mountain", into="Sol Ring")])
    assert log(db) == []


def test_filter_und_blaettern(api, db):
    scan(api, [{"druck": druck(), "anzahl": 1}, {"druck": druck("mountain-en-5", "mountain", "Mountain"), "anzahl": 1}])
    scan(api, [{"druck": druck("mountain-en-5", "mountain", "Mountain"), "anzahl": 1}], ZWERGE)
    [booking] = log(db, oracle_id="ring")
    assert [p["karte"] for p in booking["posten"]] == ["Sol Ring"] and booking["weitere_posten"] == 1
    assert len(log(db, oracle_id="mountain")) == 2
    # Karte und Lagerort müssen im selben Posten zusammenkommen.
    assert log(db, oracle_id="ring", location="Deck: zwerge") == []
    assert len(log(db, author="App")) == 2 and log(db, author="Claude") == []
    first = journal.read(db, Filter(), 1)
    assert len(first["buchungen"]) == 1
    rest = journal.read(db, Filter(before=first["weiter_mit_vor"]), 1)
    assert rest["buchungen"][0]["nummer"] == booking["nummer"] and "weiter_mit_vor" not in rest


def test_zeitraum_in_deutscher_zeit(api, db):
    scan(api, [{"druck": druck(), "anzahl": 1}])
    with db.transaction() as con:
        con.execute("UPDATE bookings SET at = '2026-12-18T23:30:00+00:00'")
    assert len(log(db, since="2026-12-19", until="2026-12-19")) == 1
    assert log(db, until="2026-12-18") == [] and log(db, since="2026-12-19T01:00") == []
    with pytest.raises(BadRequest):
        log(db, since="gestern")


def test_unbekannter_lagerort(db):
    with pytest.raises(NotFound):
        log(db, location="Keller")


def test_ueber_die_api(api):
    scan(api, [{"druck": druck(), "anzahl": 1}])
    headers = {"Authorization": f"Bearer {TOKEN}"}
    answer = api.get("/api/buchungen", params={"lagerort": "Box 1", "wer": "App"}, headers=headers)
    assert answer.json()["buchungen"][0]["posten"][0]["scryfall_id"] == "ring-en-4"
    assert api.get("/api/buchungen").status_code == 401
    assert api.get("/api/buchungen", params={"nummer": 99}, headers=headers).status_code == 404
    assert api.get("/api/buchungen", params={"von": "x"}, headers=headers).status_code == 400
    assert api.get("/api/buchungen", params={"quatsch": 1}, headers=headers).status_code == 400


def test_werkzeug(api, db, server):
    scan(api, [{"druck": druck(), "anzahl": 1}])
    [booking] = call(server, "buchungsprotokoll", karte="sol ring")["buchungen"]
    assert booking["posten"][0]["nachher"] == 2 and "scryfall_id" not in booking["posten"][0]
