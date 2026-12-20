"""Sammeländerung: viele Einträge auf einmal, alles oder nichts."""

from card_manager import card_search
from test_api import TOKEN, api, entry, post  # noqa: F401
from test_journal import log, replay, stock

URL = "/api/sammelaenderung"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def line(e, *targets, **seen):
    """Eine Zeile mit dem Stand aus der Antwort des Servers. Jedes Ziel nennt nur, was sich ändert."""
    same = {"foil": e["foil"], "proxy": e["proxy"], "lagerort_id": e["lagerort_id"], "scryfall_id": e["scryfall_id"]}
    return {
        "id": e["id"], "gesehen": same | {"anzahl": e["anzahl"]} | seen,
        "ziele": [same | {"anzahl": e["anzahl"]} | target for target in targets],
    }


def deck(api, name):
    return next(d for d in api.get("/api/decks", headers=AUTH).json()["decks"] if d["name"] == name)


def test_viele_verschiedene_aenderungen_in_einer_buchung(api, db):
    start = stock(db)
    mountain, ring, boros = entry(api, "mountain-en-5", 2), entry(api, "ring-en-4", 2), entry(api, "boros-en-2", 5)
    answer = post(api, URL, zeilen=[
        line(mountain, {"anzahl": 1}, {"anzahl": 1, "lagerort_id": 5}),
        line(ring, {"foil": True, "anzahl": 4}),
        line(boros),
    ])
    assert answer["ergebnis"] == {"eintraege": 3, "exemplare": 1}
    assert entry(api, "mountain-en-5", 2)["anzahl"] == entry(api, "mountain-en-5", 5)["anzahl"] == 1
    assert (entry(api, "ring-en-4", 2)["anzahl"], entry(api, "ring-en-4", 2)["foil"]) == (4, True)
    assert entry(api, "boros-en-2", 5) is None
    [booking] = log(db)
    assert booking["art"] == "Sammeländerung"
    assert replay(db, start) == stock(db)


def test_weicht_eine_zeile_ab_wird_nichts_gebucht(api, db):
    start = stock(db)
    ring, mountain = entry(api, "ring-en-4", 2), entry(api, "mountain-en-5", 2)
    for seen in ({"anzahl": 2}, {"foil": True}, {"proxy": True}, {"lagerort_id": 5}, {"scryfall_id": "dain-en-1"}):
        answer = post(api, URL, status=409, zeilen=[line(mountain, {"anzahl": 1}), line(ring, **seen)])
        assert answer["fehler"] == "Nichts gebucht. Inzwischen geändert: Sol Ring."
    gone = line(ring) | {"id": 999}
    assert "Sol Ring" in post(api, URL, status=409, zeilen=[gone])["fehler"]
    assert stock(db) == start
    assert log(db) == []


def test_zwei_eintraege_tauschen_den_platz(api, db):
    start = stock(db)
    deck_mountains, box_mountains = entry(api, "mountain-en-5", 1), entry(api, "mountain-en-5", 2)
    post(api, URL, zeilen=[line(deck_mountains, {"lagerort_id": 2}), line(box_mountains, {"lagerort_id": 1})])
    assert (entry(api, "mountain-en-5", 1)["anzahl"], entry(api, "mountain-en-5", 2)["anzahl"]) == (3, 4)
    assert replay(db, start) == stock(db)


def test_gleiche_ziele_werden_zusammengelegt(api):
    real, proxy = entry(api, "ring-en-4", 2), entry(api, "ring-en-4", 4)
    post(api, URL, zeilen=[line(real, {"lagerort_id": 5}), line(proxy, {"lagerort_id": 5, "proxy": False})])
    assert entry(api, "ring-en-4", 5)["anzahl"] == 3


def test_deckliste_folgt_und_der_commander_bleibt(api):
    dain, mountain = entry(api, "dain-de-1", 1), entry(api, "mountain-en-5", 1)
    post(api, URL, zeilen=[line(dain), line(mountain, {"anzahl": 2})])
    lines = {z["name"]: (z["bereich"], z["anzahl"]) for z in deck(api, "zwerge")["zeilen"]}
    assert lines["Dáin Ironfoot"] == ("commander", 1)
    assert lines["Mountain"] == ("deck", 2)


def test_sprache_wechseln(api, db):
    dain = entry(api, "dain-de-1", 1)
    assert card_search.translations(db, ["dain-de-1", "ring-en-4", "fehlt"], "en") == {
        "dain-de-1": "dain-en-1", "ring-en-4": "ring-en-4"
    }
    answer = api.post("/api/suche/uebersetzungen", json={"sprache": "de", "scryfall_ids": ["ring-en-4"]}, headers=AUTH)
    assert answer.json() == {"drucke": {}}
    post(api, URL, zeilen=[line(dain, {"scryfall_id": "dain-en-1"})])
    assert entry(api, "dain-en-1", 1)["anzahl"] == 1


def test_falsche_ziele_aendern_nichts(api, db):
    start = stock(db)
    ring = entry(api, "ring-en-4", 2)
    assert "andere Karte" in post(api, URL, status=400, zeilen=[line(ring, {"scryfall_id": "boros-en-2"})])["fehler"]
    assert "kennt der Server nicht" in post(api, URL, status=400, zeilen=[line(ring, {"scryfall_id": "neu"})])["fehler"]
    post(api, URL, status=409, zeilen=[line(ring, {"lagerort_id": 99})])
    assert "doppelt" in post(api, URL, status=400, zeilen=[line(ring), line(ring)])["fehler"]
    post(api, URL, status=400, zeilen=[])
    assert stock(db) == start


def test_wiederholte_anfrage_bucht_nur_einmal(api, db):
    ring = entry(api, "ring-en-4", 2)
    for _ in range(2):
        post(api, URL, key="sammel-12345", zeilen=[line(ring, {"anzahl": 3})])
    assert entry(api, "ring-en-4", 2)["anzahl"] == 3
    assert len(log(db)) == 1
