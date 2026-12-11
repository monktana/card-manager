"""Die Werkzeuge, die Claude sieht."""

import functools
import json
from collections.abc import Callable
from typing import Annotated, Literal

import anyio.to_thread
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from card_manager import queries, scryfall
from card_manager.db import Database
from card_manager.names import CardNames, CardsMissing, UnknownCard
from card_manager.queries import BadRequest, ColorMode, NotFound, Sort

INSTRUCTIONS = """Magic-Sammlung und Commander-Decks des Nutzers. Diese Daten sind aktueller als hochgeladene Dateien.

Begriffe:
- Karte: unabhängig vom Druck („Sol Ring“). Druckversion: Karte in einem bestimmten Set. Exemplar: ein physisches Stück.
- Lagerort: wo Exemplare liegen, Art Deck oder Bulk. „Ohne Lagerort“ heißt: noch nicht einsortiert.
- Frei ist, was in keinem Deck steckt. Karten in anderen Decks stehen nicht zur Verfügung.
- Deckliste: was zu einem Deck gehört, mit den Bereichen Commander, Deck und Kandidaten (in Frage kommende Karten, nicht
  im Deck). Ist sie mit einem Lagerort verknüpft, ist das Deck gebaut, sonst ist sie eine Deckidee.
- Fehlende Karte: umzustecken (frei vorhanden) oder zu beschaffen.

Kartennamen gehen auf Englisch oder Deutsch. Verlass dich für Kartentexte auf karte_lesen statt auf dein Gedächtnis."""

ERRORS = (UnknownCard, CardsMissing, NotFound, BadRequest, scryfall.SearchFailed)
Names = Annotated[list[str], Field(min_length=1, max_length=20)]
Limit = Annotated[int, Field(ge=1, le=100)]


def register(server: MCPServer, db: Database) -> None:
    names = CardNames(db)

    def reading(title: str, outside: bool = False) -> Callable:
        """Ein Werkzeug, das nichts ändert. Antwortet mit kompaktem JSON."""

        def decorate(fn: Callable) -> Callable:
            @functools.wraps(fn)
            async def run(**kwargs) -> str:
                try:
                    result = await anyio.to_thread.run_sync(functools.partial(fn, **kwargs))
                except ERRORS as error:
                    raise ToolError(str(error)) from error
                return json.dumps(result, ensure_ascii=False)

            annotations = ToolAnnotations(title=title, read_only_hint=True, open_world_hint=outside)
            return server.tool(title=title, annotations=annotations, structured_output=False)(run)

        return decorate

    @reading("Sammlung durchsuchen")
    def sammlung_suchen(
        name: Annotated[str | None, Field(description="Teil des Namens, englisch oder deutsch")] = None,
        text: Annotated[str | None, Field(description="Teil des englischen Regeltexts, z. B. „draw a card“")] = None,
        typ: Annotated[str | None, Field(description="Englische Typen, alle müssen passen, z. B. „Dwarf Creature“")] = None,
        farbidentitaet: Annotated[str | None, Field(description="z. B. „WR“, farblos ist „C“")] = None,
        farbidentitaet_modus: Annotated[
            ColorMode, Field(description="„höchstens“ findet, was in einen Commander dieser Farben passt")
        ] = "höchstens",
        farben: Annotated[str | None, Field(description="Farben der Karte selbst, z. B. „U“")] = None,
        farben_modus: ColorMode = "enthält",
        manawert_min: int | None = None,
        manawert_max: int | None = None,
        seltenheit: Literal["common", "uncommon", "rare", "mythic", "special", "bonus"] | None = None,
        set: Annotated[str | None, Field(description="Set-Code, z. B. „ltr“")] = None,
        lagerort: Annotated[str | None, Field(description="Teil des Lagerorts: „Box 1“, „Deck: aang“, „Ohne Lagerort“")] = None,
        nur_frei: Annotated[bool, Field(description="Nur Exemplare, die in keinem Deck stecken")] = False,
        foil: bool | None = None,
        proxy: Annotated[bool | None, Field(description="true: nur Proxies, false: nur echte Karten")] = None,
        sprache: Annotated[str | None, Field(description="„de“ oder „en“")] = None,
        preis_min: Annotated[float | None, Field(description="EUR je Exemplar")] = None,
        preis_max: float | None = None,
        sortierung: Sort = "name",
        mit_text: Annotated[bool, Field(description="Regeltexte mitliefern")] = False,
        limit: Limit = 50,
        ab: Annotated[int, Field(ge=0, description="Zum Weiterblättern")] = 0,
    ) -> dict:
        """Durchsucht die eigenen Karten. Alle Filter gelten gleichzeitig.

        „exemplare“ nennt nur die passenden Exemplare, „besitz“ zählt alle der Karte.
        """
        filter = queries.Filter(
            name=name, text=text, type=typ, identity=farbidentitaet, identity_mode=farbidentitaet_modus, colors=farben,
            colors_mode=farben_modus, min_value=manawert_min, max_value=manawert_max, rarity=seltenheit, set_code=set,
            location=lagerort, only_free=nur_frei, foil=foil, proxy=proxy, lang=sprache, min_price=preis_min,
            max_price=preis_max,
        )
        return queries.search_collection(db, filter, sortierung, mit_text, limit, ab)

    @reading("Karten nachschlagen")
    def karte_lesen(
        namen: Annotated[Names, Field(description="Bis zu 20 Kartennamen, englisch oder deutsch")],
        mit_rulings: bool = False,
    ) -> list[dict]:
        """Regeltext, Preis, eigene Exemplare und Decklisten zu Karten, auch zu nicht besessenen.

        Maßgeblich ist der englische Text, der deutsche kann veraltet sein.
        """
        result = []
        for name in namen:
            try:
                result.append(queries.read_card(db, names, name, mit_rulings))
            except UnknownCard as error:
                result.append({"fehler": str(error)})
        return result

    @reading("Alle Magic-Karten durchsuchen", outside=True)
    def karten_suchen(
        suche: Annotated[str, Field(description="Scryfall-Suchsyntax, z. B. „t:dwarf id<=rw cmc<=3 legal:commander“")],
        sortierung: Annotated[
            Literal["edhrec", "name", "cmc", "eur", "released"], Field(description="edhrec: beliebteste zuerst")
        ] = "edhrec",
        mit_text: bool = True,
        limit: Limit = 20,
    ) -> dict:
        """Sucht bei Scryfall unter allen Magic-Karten und zeigt, welche davon in der Sammlung sind.

        Für die Suche nur in der eigenen Sammlung ist sammlung_suchen besser.
        """
        found = scryfall.search(suche, sortierung)
        shown = found.cards[:limit]
        owned = queries.ownership_of(db, [card.oracle_id for card in shown])
        result = {
            "gefunden": found.total,
            "karten": [
                queries.brief(card.data, mit_text) | {"eur": card.price, "besitz": owned[card.oracle_id]}
                for card in shown
            ],
        }
        if found.warnings:
            result["warnungen"] = found.warnings
        return result

    @reading("Decklisten auflisten")
    def decklisten_auflisten() -> list[dict]:
        """Alle Decks und Deckideen mit Commander, Kartenzahl und Zahl der fehlenden Karten."""
        return queries.list_decklists(db)

    @reading("Deckliste lesen")
    def deckliste_lesen(
        deck: str,
        mit_text: Annotated[bool, Field(description="Regeltexte mitliefern, das macht die Antwort lang")] = False,
    ) -> dict:
        """Der Inhalt einer Deckliste und was dem Deck noch fehlt."""
        return queries.read_decklist(db, deck, mit_text)

    @reading("Deck auswerten")
    def auswertung(
        deck: str,
        ohne: Annotated[list[str], Field(description="Karten probeweise herausnehmen, je Nennung ein Exemplar")] = [],
        dazu: Annotated[list[str], Field(description="Karten probeweise ergänzen")] = [],
        mit_token: Annotated[bool, Field(description="Auch auflisten, welche Karten welche Token erzeugen")] = False,
    ) -> dict:
        """Manakurve, Farben, Farbquellen, Kartentypen und Kategorien eines Decks. Ändert nichts am Deck.

        Mit „ohne“ und „dazu“ lässt sich ein Tausch vorab durchrechnen. Kandidaten zählen nicht mit.
        """
        return queries.analyse(db, names, deck, ohne, dazu, mit_token)

    @reading("Änderungsprotokoll")
    def aenderungsprotokoll(deck: str, limit: Limit = 20) -> list[dict]:
        """Was an einer Deckliste geändert wurde, das Neueste zuerst."""
        return queries.changelog(db, deck, limit)
