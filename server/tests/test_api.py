"""Die API der App, über HTTP. Daten aus conftest: Deck „zwerge“ (Lagerort 1), Box 1 (2), Deck „blau“ (3)."""

import gzip
import json
import uuid

import pytest
from starlette.testclient import TestClient

from card_manager import changes, queries
from card_manager.app import create_app
from card_manager.config import Settings

URL = "https://cards.example.com"
TOKEN = "t" * 40


@pytest.fixture
def api(db):
    settings = Settings(public_url=URL, login_password="p" * 16, db_path=db.path, app_token=TOKEN)
    return TestClient(create_app(settings), base_url=URL)


def post(api, path, key=None, status=200, **body):
    headers = {"Authorization": f"Bearer {TOKEN}", "Idempotency-Key": key or str(uuid.uuid4())}
    response = api.post(path, json=body, headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def stand(api):
    return api.get("/api/stand", headers={"Authorization": f"Bearer {TOKEN}"}).json()["stand"]


def entry(api, scryfall_id, location_id):
    found = [e for e in stand(api)["eintraege"] if e["scryfall_id"] == scryfall_id and e["lagerort_id"] == location_id]
    return found[0] if found else None


def druck(scryfall_id="ring-en-4", oracle_id="ring", name="Sol Ring", **extra):
    return {"scryfall_id": scryfall_id, "oracle_id": oracle_id, "name": name, "set_code": "tst", "set_name": "Test",
            "collector_number": "4", "lang": "en", **extra}


BOX = {"art": "bulk", "name": "Box 1"}


def scan(api, karten, lagerort=BOX, ersetzen=False, key=None, status=200, **extra):
    return post(api, "/api/scan", key, status, lagerort=lagerort, ersetzen=ersetzen, karten=karten, **extra)


def deck_lines(db, deck, section="deck"):
    return {c["name"]: c["anzahl"] for c in queries.read_decklist(db, deck)[section]}


# --- Zugang ---


def test_ohne_token_kein_zugriff(api):
    assert api.get("/api/stand").status_code == 401
    assert api.get("/api/stand", headers={"Authorization": "Bearer falsch"}).status_code == 401


def test_ohne_eingestellten_token_ist_die_api_aus(db):
    settings = Settings(public_url=URL, login_password="p" * 16, db_path=db.path)
    response = TestClient(create_app(settings), base_url=URL).get("/api/stand", headers={"Authorization": "Bearer "})
    assert response.status_code == 503


def test_aenderung_braucht_eine_id(api):
    response = api.post("/api/loeschen", json={"ids": [1]}, headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 400


def test_stand(api):
    result = stand(api)
    assert {(l["art"], l["name"]) for l in result["lagerorte"]} == {
        ("deck", "zwerge"), ("bulk", "Box 1"), ("deck", "blau"), ("bulk", "Proxies"), ("bulk", "Ordner 1"),
    }
    dain = [e for e in result["eintraege"] if e["oracle_id"] == "dain"][0]
    assert (dain["printed_name"], dain["lang"], dain["lagerort_id"], dain["anzahl"]) == ("Dáin Eisenfuß", "de", 1, 1)


def test_stand_komprimiert(api):
    response = api.get("/api/stand", headers={"Authorization": f"Bearer {TOKEN}", "Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    assert "eintraege" in response.json()["stand"]


# --- Scans ---


def test_scan_kommt_genau_einmal_an(api, db):
    """Eine im Flugmodus abgeschlossene Sitzung wird nach dem Verbinden vielleicht mehrmals gesendet."""
    karten = [{"druck": druck(), "anzahl": 2}]
    first = scan(api, karten, key="sitzung-1")
    again = scan(api, karten, key="sitzung-1")
    assert again["ergebnis"] == first["ergebnis"] | {"wiederholt": True}
    assert entry(api, "ring-en-4", 2)["anzahl"] == 3


def test_scan_in_bulk_aendert_keine_deckliste(api, db):
    before = deck_lines(db, "zwerge")
    scan(api, [{"druck": druck(), "anzahl": 1}], {"art": "bulk", "name": "Box 1"})
    assert entry(api, "ring-en-4", 2)["anzahl"] == 2 and deck_lines(db, "zwerge") == before


def test_ergaenzen_aendert_die_deckliste(api, db):
    scan(api, [{"druck": druck(), "anzahl": 1}], {"art": "deck", "name": "zwerge"})
    assert deck_lines(db, "zwerge") == {"Mountain": 4, "Sol Ring": 1}
    assert deck_lines(db, "zwerge", "kandidaten") == {}, "der Kandidat ist jetzt im Deck"
    assert queries.changelog(db, "zwerge")[0]["wer"] == "App"


def test_scan_braucht_einen_lagerort(api):
    scan(api, [{"druck": druck(), "anzahl": 1}], None, status=400)


def test_neues_deck_nur_mit_commander(api, db):
    before = stand(api)
    scan(api, [{"druck": druck(), "anzahl": 1}], {"art": "deck", "name": "neu"}, status=400)
    post(api, "/api/lagerort/anlegen", status=400, art="deck", name="neu")
    assert stand(api) == before
    commander = {"oracle_id": "dain", "name": "egal"}
    post(api, "/api/lagerort/anlegen", art="deck", name="neu", commander=[commander])
    scan(api, [{"druck": druck(), "anzahl": 1}], {"art": "deck", "name": "neu"})
    result = queries.read_decklist(db, "neu")
    assert result["gebaut"] and deck_lines(db, "neu") == {"Sol Ring": 1}
    assert deck_lines(db, "neu", "commander") == {"Dáin Ironfoot": 1}, "Name aus den Kartendaten"
    assert result["anzeigename"] == "Dáin Ironfoot"
    assert [m["name"] for m in result["fehlende_karten"]] == ["Dáin Ironfoot"]
    post(api, "/api/lagerort/anlegen", status=409, art="deck", name="neu", commander=[commander])


def test_deckidee_ohne_commander_wird_nicht_gebaut(api, db):
    scan(api, [{"druck": druck(), "anzahl": 1}], {"art": "deck", "name": "idee"}, status=400)
    assert queries.read_decklist(db, "idee")["gebaut"] is False


def test_deckidee_wird_gebaut(api, db, names):
    changes.set_commanders(db, names, "idee", ["Sol Ring"], "Test")
    scan(api, [{"druck": druck(), "anzahl": 1}], {"art": "deck", "name": "idee"})
    result = queries.read_decklist(db, "idee")
    assert result["gebaut"] and result["lagerort"] == "Deck: idee"
    assert {m["name"] for m in result["fehlende_karten"]} == {"Counterspell", "Fire // Ice", "Mountain"}


def test_unbekannte_druckversion_hat_trotzdem_kartendaten(api, db):
    new = druck("ring-ja", lang="ja", printed_name="太陽の指輪", set_code="new", collector_number="9")
    scan(api, [{"druck": new, "anzahl": 1}])
    assert entry(api, "ring-ja", 2)["printed_name"] == "太陽の指輪"
    with db.transaction() as con:
        [copy] = [c for c in queries.copies(con, ["ring"]) if c.scryfall_id == "ring-ja"]
    assert copy.printing == "NEW 9 ja"


def test_ungueltige_anfrage(api):
    scan(api, [{"druck": druck(), "anzahl": 0}], status=400)
    scan(api, [{"druck": druck()}], {"art": "bulk", "name": "Box 1"}, ersetzen=True, status=400)


# --- Inventur ---


def test_inventur(api, db):
    with db.transaction() as con:
        con.execute("INSERT INTO swaps (decklist_id, in_oracle_id, in_name, quantity, reason, status, created_at) "
                    "VALUES (1, 'counter', 'Counterspell', 1, 'x', 'geplant', 'heute')")
        con.execute("INSERT INTO moves (decklist_id, name, printing, foil, proxy, quantity, source, target, created_at) "
                    "VALUES (1, 'x', 'x', 0, 0, 1, 'a', 'b', 'heute')")
    mountain = druck("mountain-en-5", "mountain", "Mountain")
    karten = [{"druck": mountain, "anzahl": 2}, {"druck": druck(), "anzahl": 1}]
    zwerge = {"art": "deck", "name": "zwerge"}
    scan(api, karten, zwerge, ersetzen=True, status=400)
    scan(api, karten, zwerge, ersetzen=True, rest_nach=zwerge, status=400)
    scan(api, karten, zwerge, ersetzen=True, rest_nach={"art": "bulk", "name": "Rest", "behaelter": "ordner"})
    rest = [l for l in stand(api)["lagerorte"] if l["name"] == "Rest"][0]
    assert rest["behaelter"] == "ordner"
    assert entry(api, "mountain-en-5", 1)["anzahl"] == 2
    assert entry(api, "mountain-en-5", rest["id"])["anzahl"] == 2, "was fehlt, kommt in den Rest-Bulk"
    assert entry(api, "dain-de-1", rest["id"])["anzahl"] == 1
    assert deck_lines(db, "zwerge") == {"Mountain": 2, "Sol Ring": 1}
    assert deck_lines(db, "zwerge", "commander") == {"Dáin Ironfoot": 1}, "der Commander bleibt"
    result = queries.read_decklist(db, "zwerge")
    assert [m["name"] for m in result["fehlende_karten"]] == ["Dáin Ironfoot"]
    assert result["umsteck_liste"] == [] and len(result["geplante_tausche"]) == 1
    assert queries.changelog(db, "zwerge")[0]["was"] == "Inventur. Hinein: Sol Ring. Hinaus: 2x Mountain."


def test_inventur_ohne_abweichung(api, db):
    scan(api, [{"druck": druck("dain-de-1", "dain", "Dáin Ironfoot"), "anzahl": 1},
               {"druck": druck("mountain-en-5", "mountain", "Mountain"), "anzahl": 4}],
         {"art": "deck", "name": "zwerge"}, ersetzen=True, rest_nach=BOX)
    assert deck_lines(db, "zwerge", "commander") == {"Dáin Ironfoot": 1}
    assert queries.changelog(db, "zwerge")[0]["was"] == "Inventur. Keine Abweichung."


# --- Bearbeiten, Verschieben, Löschen ---


def test_mehrere_verschieben(api, db):
    dain, mountain = entry(api, "dain-de-1", 1), entry(api, "mountain-en-5", 1)
    post(api, "/api/verschieben", eintraege=[{"id": dain["id"], "anzahl": 1}, {"id": mountain["id"], "anzahl": 3}],
         lagerort_id=2)
    assert entry(api, "mountain-en-5", 2)["anzahl"] == 6 and entry(api, "dain-de-1", 2)["anzahl"] == 1
    assert deck_lines(db, "zwerge") == {"Mountain": 1}
    assert deck_lines(db, "zwerge", "commander") == {"Dáin Ironfoot": 1}, "der Commander bleibt, fehlt jetzt"


def test_verschieben_braucht_ein_ziel(api):
    ring = entry(api, "ring-en-4", 2)
    post(api, "/api/verschieben", status=400, eintraege=[{"id": ring["id"], "anzahl": 1}])
    post(api, "/api/verschieben", status=400, eintraege=[{"id": ring["id"], "anzahl": 1}], lagerort_id=None)


def test_in_ein_deck_verschieben(api, db):
    ring = entry(api, "ring-en-4", 2)
    post(api, "/api/verschieben", eintraege=[{"id": ring["id"], "anzahl": 1}], lagerort_id=1)
    assert deck_lines(db, "zwerge")["Sol Ring"] == 1


def test_zu_viel_verschieben(api, db):
    ring = entry(api, "ring-en-4", 2)
    post(api, "/api/verschieben", status=409, eintraege=[{"id": ring["id"], "anzahl": 2}], lagerort_id=1)
    post(api, "/api/verschieben", status=409, eintraege=[{"id": 999, "anzahl": 1}], lagerort_id=1)


def test_bearbeiten(api, db):
    mountain = entry(api, "mountain-en-5", 1)
    post(api, "/api/eintrag/aendern", id=mountain["id"], anzahl=3, foil=True, proxy=False, lagerort_id=1)
    assert entry(api, "mountain-en-5", 1)["foil"] is True and deck_lines(db, "zwerge")["Mountain"] == 3


def test_sprache_aendern(api, db):
    ring = entry(api, "ring-en-4", 2)
    german = druck("ring-de-4", lang="de", printed_name="Sol-Ring")
    post(api, "/api/eintrag/aendern", id=ring["id"], anzahl=1, foil=False, proxy=False, lagerort_id=2, druck=german)
    assert entry(api, "ring-de-4", 2)["printed_name"] == "Sol-Ring" and entry(api, "ring-en-4", 2) is None
    post(api, "/api/eintrag/aendern", status=400, id=entry(api, "ring-de-4", 2)["id"], anzahl=1, foil=False,
         proxy=False, lagerort_id=2, druck=druck("x", "counter", "Counterspell"))


def test_anzahl_null_loescht(api, db):
    dain = entry(api, "dain-de-1", 1)
    post(api, "/api/eintrag/aendern", id=dain["id"], anzahl=0, foil=False, proxy=False, lagerort_id=1)
    assert entry(api, "dain-de-1", 1) is None and deck_lines(db, "zwerge", "commander") == {"Dáin Ironfoot": 1}


def test_loeschen(api, db):
    mountain, ring = entry(api, "mountain-en-5", 1), entry(api, "ring-en-4", 2)
    result = post(api, "/api/loeschen", ids=[mountain["id"], ring["id"]])
    assert result["ergebnis"] == {"geloescht": 5} and deck_lines(db, "zwerge") == {}


# --- Lagerorte ---


def test_lagerort_anlegen_und_umbenennen(api, db):
    new = post(api, "/api/lagerort/anlegen", art="deck", name="Drachen",
               commander=[{"oracle_id": "dain", "name": "Dáin Ironfoot"}])["ergebnis"]["lagerort_id"]
    assert queries.read_decklist(db, "Drachen")["gebaut"]
    post(api, "/api/lagerort/aendern", id=new, art="deck", name="Große Drachen")
    assert queries.read_decklist(db, "Große Drachen")["lagerort"] == "Deck: Große Drachen"


def test_deck_wird_zu_bulk_und_zurueck(api, db):
    post(api, "/api/lagerort/aendern", id=1, art="bulk", name="zwerge")
    assert queries.read_decklist(db, "zwerge")["gebaut"] is False
    post(api, "/api/lagerort/aendern", id=1, art="deck", name="zwerge")
    assert queries.read_decklist(db, "zwerge")["gebaut"] is True


def test_lagerorte_zusammenfuehren(api, db):
    post(api, "/api/lagerort/aendern", status=409, id=3, art="deck", name="zwerge")
    post(api, "/api/lagerort/aendern", id=3, art="deck", name="zwerge", zusammenfuehren=True)
    assert deck_lines(db, "zwerge")["Counterspell"] == 1
    assert queries.read_decklist(db, "blau")["gebaut"] is False


def test_behaelter(api):
    ordner = post(api, "/api/lagerort/anlegen", art="bulk", name="Ordner 2", behaelter="ordner")["ergebnis"]["lagerort_id"]
    by_name = {l["name"]: l for l in stand(api)["lagerorte"]}
    assert (by_name["Ordner 2"]["behaelter"], by_name["Box 1"]["behaelter"], by_name["zwerge"]["behaelter"]) == (
        "ordner", "box", None)
    post(api, "/api/lagerort/aendern", id=ordner, art="bulk", name="Ordner 2", behaelter="box")
    assert {l["name"]: l for l in stand(api)["lagerorte"]}["Ordner 2"]["behaelter"] == "box"
    post(api, "/api/lagerort/anlegen", status=400, art="bulk", name="Kiste", behaelter="kiste")


def test_lagerort_loeschen(api, db):
    post(api, "/api/lagerort/loeschen", status=400, id=1, ziel_id=None)
    empty = post(api, "/api/lagerort/anlegen", art="bulk", name="leer")["ergebnis"]["lagerort_id"]
    post(api, "/api/lagerort/loeschen", id=empty)
    post(api, "/api/lagerort/loeschen", id=1, ziel_id=2)
    assert entry(api, "mountain-en-5", 2)["anzahl"] == 7
    assert queries.read_decklist(db, "zwerge")["gebaut"] is False and deck_lines(db, "zwerge") == {}


def test_proxies_bleiben_fest(api, db):
    proxies = 4
    post(api, "/api/lagerort/aendern", status=409, id=proxies, art="bulk", name="Anders")
    post(api, "/api/lagerort/loeschen", status=409, id=proxies)
    post(api, "/api/lagerort/aendern", id=proxies, art="bulk", name="Proxies", behaelter="ordner")
    post(api, "/api/lagerort/aendern", status=409, id=2, art="bulk", name="Proxies", zusammenfuehren=True)


# --- Umsteck-Liste ---


def test_anzeigename(api, db):
    by_name = {l["name"]: l for l in stand(api)["lagerorte"]}
    assert by_name["zwerge"]["anzeigename"] == "Dáin Ironfoot" and isinstance(by_name["zwerge"]["bilder"], list)
    assert "anzeigename" not in by_name["Box 1"]
    post(api, "/api/deck/anzeigename", deck_id=1, anzeigename="Die Zwerge")
    assert {l["name"]: l for l in stand(api)["lagerorte"]}["zwerge"]["anzeigename"] == "Die Zwerge"
    decks = api.get("/api/decks", headers={"Authorization": f"Bearer {TOKEN}"}).json()["decks"]
    zwerge = [d for d in decks if d["name"] == "zwerge"][0]
    assert (zwerge["anzeigename"], zwerge["eigener_anzeigename"]) == ("Die Zwerge", True)
    assert queries.changelog(db, "zwerge")[0] == queries.changelog(db, "zwerge")[0] | {
        "wer": "App", "was": "Anzeigename: Die Zwerge."}
    post(api, "/api/deck/anzeigename", deck_id=1, anzeigename=None)
    assert queries.read_decklist(db, "zwerge")["anzeigename"] == "Dáin Ironfoot"
    post(api, "/api/deck/anzeigename", status=409, deck_id=99, anzeigename="x")
    post(api, "/api/deck/anzeigename", status=400, deck_id=1, anzeigename="x" * 61)


def test_umstecken_abhaken(api, db):
    with db.transaction() as con:
        con.execute("INSERT INTO moves (decklist_id, name, printing, foil, proxy, quantity, source, target, created_at) "
                    "VALUES (1, 'Sol Ring', 'TST 4 en', 0, 0, 1, 'Bulk: Box 1', 'Deck: zwerge', 'heute')")
    [move] = stand(api)["umstecken"]
    post(api, "/api/umstecken/abhaken", ids=[move["nummer"]])
    assert stand(api)["umstecken"] == []
    post(api, "/api/umstecken/abhaken", status=409, ids=[move["nummer"]])


def test_fehler_aendert_nichts(api, db):
    before = stand(api)
    mountain = entry(api, "mountain-en-5", 1)
    post(api, "/api/verschieben", status=409, eintraege=[{"id": mountain["id"], "anzahl": 1}, {"id": 999, "anzahl": 1}],
         lagerort_id=2)
    assert stand(api) == before


def test_antwort_bringt_den_neuen_stand(api):
    result = scan(api, [{"druck": druck(), "anzahl": 1}])
    assert result["stand"] == stand(api)
    assert json.loads(gzip.decompress(gzip.compress(b"{}"))) == {}


# --- Decks ---


def test_decks_wie_bei_claude(api, db, names):
    response = api.get("/api/decks", headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 200
    by_name = {d["name"]: d for d in response.json()["decks"]}
    assert set(by_name) == {d["name"] for d in queries.list_decklists(db)}
    for name, deck in by_name.items():
        claude = queries.read_decklist(db, name)
        assert deck["karten"] == claude["karten"] and deck["hinweise"] == claude["hinweise"]
        assert deck["fehlende_karten"] == claude["fehlende_karten"]
        assert deck["ueberzaehlig_im_lagerort"] == claude["ueberzaehlig_im_lagerort"]
        assert deck["notizen"] == claude["notizen"]
        for section in ("commander", "deck", "kandidaten"):
            assert sorted((z["name"], z["anzahl"]) for z in deck["zeilen"] if z["bereich"] == section) == sorted(
                (c["name"], c["anzahl"]) for c in claude[section]
            )
        analysed = queries.analyse(db, names, name, [], [], with_tokens=True)
        token = [{k: v for k, v in t.items() if k != "bild"} for t in deck["auswertung"]["token"]]
        assert {**deck["auswertung"], "token": token} == {k: v for k, v in analysed.items() if k != "deck"}
        assert deck["protokoll"] == queries.changelog(db, name, 100)


def test_decks_zeilen_haben_kartendaten(api):
    decks = api.get("/api/decks", headers={"Authorization": f"Bearer {TOKEN}"}).json()["decks"]
    zwerge = next(d for d in decks if d["name"] == "zwerge")
    assert zwerge["gebaut"] and zwerge["lagerort_id"] == 1
    line = next(z for z in zwerge["zeilen"] if z["name"] == "Mountain")
    assert line["haupttyp"] == "Land" and line["land"] is True and line["manawert"] == 0


def test_decks_token_mit_bild(api, db):
    with db.transaction() as con:
        deck = con.execute("SELECT id FROM decklists WHERE name = 'zwerge'").fetchone()
        con.execute(
            "INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, quantity) VALUES (?, 'maker', 'Dwarf Maker', 'deck', 1)",
            (deck["id"],),
        )
    decks = api.get("/api/decks", headers={"Authorization": f"Bearer {TOKEN}"}).json()["decks"]
    zwerge = next(d for d in decks if d["name"] == "zwerge")
    assert zwerge["auswertung"]["token"] == [{
        "token": "Dwarf", "staerke": "1/1", "farben": "R", "typ": "Token Creature — Dwarf", "text": "",
        "karten": ["Dwarf Maker"], "bild": "https://img/dwarf.jpg",
    }]


def test_decks_nur_mit_token(api):
    assert api.get("/api/decks").status_code == 401


# --- Sammlung: Preise und Kartendaten ---


def test_stand_hat_preis_und_seltenheit(api):
    by_key = {(e["scryfall_id"], e["foil"], e["proxy"]): e for e in stand(api)["eintraege"]}
    # Deutscher Druck ohne eigenen Preis: Preis des englischen Drucks mit gleichem Set und gleicher Nummer.
    assert by_key[("dain-de-1", False, False)]["preis"] == 2.5
    assert by_key[("boros-en-2", True, False)]["preis"] == 9.0
    assert by_key[("ring-en-4", False, False)]["preis"] == 1.5
    assert by_key[("ring-en-4", False, True)]["preis"] is None  # Proxy
    assert by_key[("counter-en-3", False, False)]["preis"] is None
    assert by_key[("dain-de-1", False, False)]["seltenheit"] == "rare"


def test_preis_faellt_auf_die_andere_ausfuehrung_zurueck():
    from card_manager.catalog import price
    assert price(False, None, 4.0, None, None) == 4.0
    assert price(True, 1.0, None, None, None) == 1.0
    assert price(True, None, None, 1.0, 3.0) == 3.0
    assert price(False, None, None, None, None) is None


def test_karten_der_sammlung(api):
    response = api.get("/api/karten", headers={"Authorization": f"Bearer {TOKEN}"})
    assert response.status_code == 200
    karten = {k["oracle_id"]: k for k in response.json()["karten"]}
    # Sammlung und alle Decklisten
    with_decks = {"dain", "mountain", "ring", "boros", "counter"} | {
        z["oracle_id"] for d in api.get("/api/decks", headers={"Authorization": f"Bearer {TOKEN}"}).json()["decks"]
        for z in d["zeilen"]
    }
    assert set(karten) == with_decks
    dain = karten["dain"]
    assert (dain["name"], dain["name_de"], dain["text"], dain["text_de"]) == (
        "Dáin Ironfoot", "Dáin Eisenfuß", "Draw a card.", "Ziehe eine Karte."
    )
    assert (dain["typ"], dain["haupttyp"], dain["manawert"], dain["farben"], dain["farbidentitaet"]) == (
        "Legendary Creature — Dwarf Warrior", "Creature", 3, "R", "R"
    )
    assert karten["boros"]["farben"] == "WR"
    assert karten["ring"]["farben"] == "C" and karten["ring"]["name_de"] is None
    assert karten["mountain"]["haupttyp"] == "Land"
    assert (dain["preis_ab"], karten["counter"]["preis_ab"], karten["boros"]["preis_ab"]) == (2.5, None, 1.0)
    assert dain["werte"] == "3/4" and karten["ring"]["werte"] is None
    assert karten["fire"]["text"] == "Fire deals 2 damage.\n//\nTap target permanent."


def test_karten_nur_mit_token(api):
    assert api.get("/api/karten").status_code == 401


def test_nur_die_anzahl_aendern_behaelt_die_id(api, db):
    before = entry(api, "mountain-en-5", 1)
    post(api, "/api/eintrag/aendern", id=before["id"], anzahl=6, foil=False, proxy=False, lagerort_id=1)
    after = entry(api, "mountain-en-5", 1)
    assert (after["id"], after["anzahl"], after["hinzugefuegt"]) == (before["id"], 6, before["hinzugefuegt"])
    assert deck_lines(db, "zwerge")["Mountain"] == 6
