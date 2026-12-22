"""Die lesenden Werkzeuge."""

import asyncio
import re

import pytest
from conftest import CARDS, call, card
from mcp.server.mcpserver.exceptions import ToolError

from card_manager import analysis, carddb, queries, scryfall
from card_manager.db import Database
from card_manager.names import CardNames, CardsMissing, UnknownCard
from card_manager.queries import BadRequest, Filter, NotFound


def found(db, **filter):
    return [c["name"] for c in queries.search_collection(db, Filter(**filter))["karten"]]


# --- Namen ---


@pytest.mark.parametrize("name", ["Dáin Ironfoot", "dain ironfoot", "  DAIN   Ironfoot ", "Dáin Eisenfuß", "dain eisenfuss"])
def test_karte_ueber_jeden_namen(names, name):
    assert names.resolve(name) == "dain"


def test_karte_ueber_eine_seite(names):
    assert names.resolve("Ice") == names.resolve("Fire // Ice") == "fire"


def test_token_verdecken_keine_karten(names):
    assert names.resolve("Sol Ring") == "ring"
    with pytest.raises(UnknownCard):
        names.resolve("Dwarf")


def test_unbekannte_karte_nennt_aehnliche(names):
    with pytest.raises(UnknownCard, match="Boros Charm"):
        names.resolve("charm")


def test_neue_kartendaten_werden_bemerkt(db, names):
    names.resolve("Sol Ring")
    carddb.build(db.cards_path, "morgen", [*CARDS, card("neu", "Neue Karte", number="99")], [])
    assert names.resolve("Neue Karte") == "neu"


def test_ohne_kartendaten_gibt_es_einen_hinweis(tmp_path):
    empty = Database(tmp_path / "leer.db")
    with pytest.raises(CardsMissing):
        CardNames(empty).resolve("Sol Ring")
    with pytest.raises(CardsMissing):
        queries.search_collection(empty, Filter())


# --- Sammlung ---


@pytest.mark.parametrize("filter,expected", [
    ({"name": "eisen"}, ["Dáin Ironfoot"]),
    ({"name": "dain"}, ["Dáin Ironfoot"]),
    ({"text": "draw a CARD"}, ["Dáin Ironfoot"]),
    ({"type": "dwarf creature"}, ["Dáin Ironfoot"]),
    ({"identity": "R"}, ["Dáin Ironfoot", "Mountain", "Sol Ring"]),
    ({"identity": "RW", "identity_mode": "genau"}, ["Boros Charm"]),
    ({"identity": "R", "identity_mode": "enthält"}, ["Boros Charm", "Dáin Ironfoot", "Mountain"]),
    ({"identity": "C"}, ["Sol Ring"]),
    ({"colors": "r"}, ["Boros Charm", "Dáin Ironfoot"]),
    ({"colors": "C"}, ["Mountain", "Sol Ring"]),
    ({"min_value": 2, "max_value": 2}, ["Boros Charm", "Counterspell"]),
    ({"location": "box"}, ["Mountain", "Sol Ring"]),
    ({"location": "ordner"}, ["Boros Charm"]),
    ({"location": "proxies"}, ["Sol Ring"]),
    ({"location": "deck"}, ["Counterspell", "Dáin Ironfoot", "Mountain"]),
    ({"only_free": True}, ["Boros Charm", "Mountain", "Sol Ring"]),
    ({"foil": True}, ["Boros Charm"]),
    ({"proxy": True}, ["Sol Ring"]),
    ({"lang": "DE"}, ["Dáin Ironfoot"]),
    ({"min_price": 2}, ["Boros Charm", "Dáin Ironfoot"]),
    ({"max_price": 2}, ["Sol Ring"]),
    ({"rarity": "mythic"}, []),
    ({"set_code": "TST", "type": "Basic Land"}, ["Mountain"]),
])
def test_filter(db, filter, expected):
    assert found(db, **filter) == expected


def test_unbekannte_farbe(db):
    with pytest.raises(BadRequest):
        found(db, identity="XY")


def test_besitz_und_exemplare(db):
    [ring] = queries.search_collection(db, Filter(name="sol ring", proxy=False))["karten"]
    assert ring["besitz"] == {"gesamt": 3, "frei": 1, "davon_proxies": 2, "frei_proxies": 2}
    assert ring["exemplare"] == [{"anzahl": 1, "lagerort": "Bulk: Box 1", "druck": "TST 4 en", "eur": 1.5}]


def test_preise(db):
    prices = {c["name"]: [e.get("eur") for e in c["exemplare"]] for c in queries.search_collection(db, Filter())["karten"]}
    assert prices["Dáin Ironfoot"] == [2.5], "deutscher Druck nimmt den englischen Preis"
    assert prices["Boros Charm"] == [9.0], "Foil nimmt den Foil-Preis"
    assert prices["Sol Ring"] == [1.5, None], "Proxies sind nichts wert"


@pytest.mark.parametrize("sort,first", [
    ("name", "Boros Charm"), ("preis", "Boros Charm"), ("manawert", "Mountain"), ("hinzugefügt", "Sol Ring"),
])
def test_sortierung(db, sort, first):
    assert queries.search_collection(db, Filter(), sort)["karten"][0]["name"] == first


def test_blaettern(db):
    first = queries.search_collection(db, Filter(), limit=3)
    rest = queries.search_collection(db, Filter(), limit=3, offset=first["weiter_mit_ab"])
    assert len(first["karten"]) + len(rest["karten"]) == first["karten_gefunden"] == 5
    assert "weiter_mit_ab" not in rest


# --- Karten ---


def test_karte_lesen(db, names):
    result = queries.read_card(db, names, "Dain Eisenfuß", rulings=True)
    assert result["text"] == "Draw a card."
    assert result["deutsch"] == {"name": "Dáin Eisenfuß", "text": "Ziehe eine Karte."}
    assert result["rulings"] == ["2020-01-01: Ein Ruling."]
    assert result["in_decklisten"] == [{"deck": "zwerge", "bereich": "commander", "anzahl": 1}]
    assert result["besitz"]["frei"] == 0


def test_karte_mit_zwei_seiten(db, names):
    result = queries.read_card(db, names, "Ice")
    assert [face["name"] for face in result["seiten"]] == ["Fire", "Ice"]
    assert result["besitz"]["gesamt"] == 0


# --- Decklisten ---


def test_decklisten(db):
    decks = {d["name"]: d for d in queries.list_decklists(db)}
    assert decks["zwerge"] == {
        "name": "zwerge", "anzeigename": "Dáin Ironfoot", "gebaut": True, "commander": ["Dáin Ironfoot"], "karten": 5, "kandidaten": 1,
        "fehlende_karten": 0, "geplante_tausche": 0, "davon_jetzt_möglich": 0, "noch_umzustecken": 0,
    }
    assert decks["idee"]["gebaut"] is False


def test_fehlende_karten(db):
    missing = {m["name"]: m for m in queries.read_decklist(db, "idee")["fehlende_karten"]}
    assert missing["Sol Ring"]["umzustecken"] == 1 and "zu_beschaffen" not in missing["Sol Ring"]
    assert missing["Counterspell"] == {
        "name": "Counterspell", "fehlt": 1, "zu_beschaffen": 1, "nur_in_anderen_decks": ["Deck: blau"],
    }
    assert missing["Fire // Ice"] == {"name": "Fire // Ice", "fehlt": 1, "zu_beschaffen": 1}
    assert (missing["Mountain"]["umzustecken"], missing["Mountain"]["zu_beschaffen"]) == (3, 2)


def test_abweichung_vom_lagerort(db):
    with db.transaction() as con:
        con.execute("UPDATE decklist_lines SET quantity = 2 WHERE decklist_id = 1 AND oracle_id = 'mountain'")
        con.execute("DELETE FROM decklist_lines WHERE decklist_id = 1 AND oracle_id = 'dain'")
    result = queries.read_decklist(db, "Zwerge")
    assert result["ueberzaehlig_im_lagerort"] == [
        {"name": "Dáin Ironfoot", "anzahl": 1}, {"name": "Mountain", "anzahl": 2},
    ]
    assert len(result["hinweise"]) == 2


def test_regelverstoesse_im_deck(db):
    with db.transaction() as con:
        con.execute("UPDATE decklist_lines SET section = 'commander' WHERE decklist_id = 2 AND oracle_id = 'counter'")
        con.execute("UPDATE decklist_lines SET quantity = 2 WHERE decklist_id = 2 AND oracle_id = 'ring'")
        con.execute("INSERT INTO decklist_lines (decklist_id, oracle_id, name, section, quantity) VALUES (2, 'weg', 'Unbekannt', 'deck', 2)")
    assert queries.read_decklist(db, "idee")["hinweise"][1:] == [
        "Fire // Ice passt nicht zur Farbidentität des Commanders.",
        "Mountain passt nicht zur Farbidentität des Commanders.",
        "Sol Ring ist 2x im Deck, erlaubt ist 1x.",
    ]


def test_ohne_commander_keine_pruefung_der_farben(db):
    assert queries.read_decklist(db, "idee")["hinweise"] == [
        "Das Deck hat 8 statt 100 Karten.", "Es ist noch kein Commander gesetzt.",
    ]


def test_nicht_erlaubte_karte():
    data = {"commander_legal": "banned", "type_line": "Artifact", "color_identity": []}
    assert queries.deck_problems([("Lotus", "deck", 1, data)]) == ["Lotus ist im Commander-Format nicht erlaubt."]
    assert queries.deck_problems([("Lotus", "kandidaten", 1, data)]) == []


@pytest.mark.parametrize("data,expected", [
    ({"type_line": "Creature"}, 1),
    ({"type_line": "Basic Snow Land — Forest"}, None),
    ({"type_line": "Creature", "oracle_text": "A deck can have any number of cards named Rat Colony."}, None),
    ({"type_line": "Creature", "oracle_text": "A deck can have up to seven cards named Seven Dwarves."}, 7),
])
def test_wie_oft_eine_karte_ins_deck_darf(data, expected):
    assert queries.allowed_copies(data) == expected


def test_kandidaten_zeigen_den_besitz(db):
    [ring] = queries.read_decklist(db, "zwerge")["kandidaten"]
    assert ring["besitz"]["frei"] == 1


def test_deck_wird_auch_unvollstaendig_gefunden(db):
    assert queries.read_decklist(db, "ide")["name"] == "idee"
    with pytest.raises(NotFound, match="blau, idee, zwerge"):
        queries.read_decklist(db, "e")


def test_protokoll_neuestes_zuerst(db):
    assert [c["was"] for c in queries.changelog(db, "zwerge")] == ["neu", "alt"]


# --- Auswertung ---


def test_auswertung_ohne_kandidaten(db, names):
    result = queries.analyse(db, names, "zwerge", [], [])
    assert (result["karten"], result["lands"], result["nichtlands"]) == (5, 4, 1)
    assert result["durchschnittlicher_manawert"] == 3
    assert result["farben"]["Rot"] == {"farbsymbole": 1, "lands": 4, "nichtland_quellen": []}
    assert result["kategorien"] == {"Lands": 4, "ohne Kategorie": 1}


def test_tausch_durchrechnen(db, names):
    result = queries.analyse(db, names, "zwerge", ["Mountain", "Mountain"], ["Sol Ring", "Fabled Passage"])
    assert (result["karten"], result["lands"]) == (5, 3)
    assert result["farben"]["Farblos"]["nichtland_quellen"] == ["Sol Ring"]
    assert result["lands_ohne_eigenes_mana"] == ["Fabled Passage"]
    assert queries.analyse(db, names, "zwerge", [], [])["lands"] == 4, "das Deck bleibt unverändert"


def test_mehr_herausnehmen_als_da_ist(db, names):
    with pytest.raises(BadRequest):
        queries.analyse(db, names, "zwerge", ["Dáin Ironfoot", "Dáin Ironfoot"], [])


def test_token(db, names):
    result = queries.analyse(db, names, "zwerge", [], ["Dwarf Maker"], with_tokens=True)
    assert result["token"] == [{
        "token": "Dwarf", "staerke": "1/1", "farben": "R", "typ": "Token Creature — Dwarf", "text": "",
        "karten": ["Dwarf Maker"],
    }]


@pytest.mark.parametrize("data,value,cost", [
    ({"cmc": 3.0, "mana_cost": "{X}{2}{R}"}, 3, "{X}{2}{R}"),
    ({"layout": "split", "cmc": 5, "faces": [{"mana_cost": "{1}{R}"}, {"mana_cost": "{2}{U}"}]}, 2, "{1}{R}{2}{U}"),
    ({"layout": "adventure", "cmc": 4, "faces": [{"mana_cost": "{3}{G}"}, {"mana_cost": "{G}"}]}, 4, "{3}{G}{G}"),
    ({"layout": "transform", "cmc": 2, "faces": [{"mana_cost": "{1}{B}"}, {"mana_cost": ""}]}, 2, "{1}{B}"),
])
def test_manawert_und_kosten(data, value, cost):
    assert (analysis.mana_value(data), analysis.mana_cost(data)) == (value, cost)


def test_farbsymbole():
    assert analysis.color_symbols("{2/W}{W/U}{B/P}{X}{3}{C}") == {"W": 2, "U": 1, "B": 1}


# --- Werkzeuge ---


READING = {
    "sammlung_suchen", "karte_lesen", "karten_suchen", "decklisten_auflisten", "deckliste_lesen", "auswertung",
    "aenderungsprotokoll", "buchungsprotokoll", "tausch_pruefen", "umsteck_liste",
}
WRITING = {
    "tauschen", "geplanten_tausch_abschliessen", "umstecken_abhaken", "kandidat_setzen", "kandidat_entfernen",
    "kategorie_setzen", "proxy_planen", "commander_setzen", "deckidee_anlegen", "deckliste_kopieren",
    "deckidee_loeschen", "deck_loeschen", "notizen_schreiben", "anzeigename_setzen",
}


def test_werkzeuge_sagen_ob_sie_schreiben_und_sind_fuer_claude_gueltig(server):
    listed = asyncio.run(server.list_tools())
    assert {tool.name for tool in listed} == READING | WRITING
    for tool in listed:
        assert tool.annotations.read_only_hint is (tool.name in READING), tool.name
        for key in (tool.name, *tool.input_schema["properties"]):
            assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", key), key


def test_werkzeuge_antworten(server):
    assert call(server, "sammlung_suchen", typ="Dwarf", farbidentitaet="R")["karten_gefunden"] == 1
    assert len(call(server, "decklisten_auflisten")) == 3
    assert call(server, "auswertung", deck="zwerge")["karten"] == 5
    assert call(server, "aenderungsprotokoll", deck="zwerge", limit=1)[0]["was"] == "neu"
    both = call(server, "karte_lesen", namen=["Sol Ring", "Gibtsnicht"])
    assert both[0]["name"] == "Sol Ring" and "nicht gefunden" in both[1]["fehler"]


def test_fehler_kommen_verstaendlich_an(server):
    with pytest.raises(ToolError, match="Es gibt: blau, idee, zwerge"):
        call(server, "deckliste_lesen", deck="weg")


def test_scryfall_suche_zeigt_den_besitz(server, monkeypatch):
    page = {"total_cards": 2, "data": [CARDS[4], CARDS[6]], "warnings": ["Achtung"]}
    monkeypatch.setattr(scryfall, "_get", lambda url: page)
    result = call(server, "karten_suchen", suche="t:artifact")
    assert result["gefunden"] == 2 and result["warnungen"] == ["Achtung"]
    assert [c["besitz"]["gesamt"] for c in result["karten"]] == [3, 0]


@pytest.mark.parametrize("ab,limit,names,weiter", [
    (0, 20, range(0, 20), 20),
    (170, 10, range(170, 180), 180),
    (395, 20, range(395, 400), None),
    (400, 20, [], None),
])
def test_scryfall_weiterblaettern(server, monkeypatch, ab, limit, names, weiter):
    def page(url):
        start = (int(re.search(r"page=(\d+)", url)[1]) - 1) * 175
        cards = [card(f"o{i}", f"Karte {i}") for i in range(start, min(start + 175, 400))]
        return {"total_cards": 400, "data": cards}

    monkeypatch.setattr(scryfall, "_get", page)
    result = call(server, "karten_suchen", suche="x", ab=ab, limit=limit)
    assert [c["name"] for c in result["karten"]] == [f"Karte {i}" for i in names]
    assert result.get("weiter_mit_ab") == weiter


def test_scryfall_nicht_erreichbar(server, monkeypatch):
    def offline(url):
        raise TimeoutError

    monkeypatch.setattr(scryfall, "_get", offline)
    with pytest.raises(ToolError, match="nicht erreichbar"):
        call(server, "karten_suchen", suche="x")
