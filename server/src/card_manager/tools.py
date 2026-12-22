"""Die Werkzeuge, die Claude sieht."""

import functools
import json
from collections.abc import Callable
from typing import Annotated, Literal

import anyio.to_thread
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from card_manager import changes, journal, queries, scryfall
from card_manager.db import Database
from card_manager.names import CardNames, CardsMissing, UnknownCard
from card_manager.queries import BadRequest, ColorMode, NotFound, Sort

INSTRUCTIONS = """Magic-Sammlung und Commander-Decks des Nutzers. Diese Daten sind aktueller als hochgeladene Dateien.

Begriffe:
- Karte: unabhängig vom Druck („Sol Ring“). Druckversion: Karte in einem bestimmten Set. Exemplar: ein physisches Stück.
- Lagerort: wo Exemplare liegen, Art Deck oder Bulk (Box oder Ordner). Jedes Exemplar hat einen.
- Frei ist, was in keinem Deck steckt. Karten in anderen Decks stehen nicht zur Verfügung.
- Deckliste: was zu einem Deck gehört, mit den Bereichen Commander, Deck und Kandidaten (in Frage kommende Karten, nicht
  im Deck). Ist sie mit einem Lagerort verknüpft, ist das Deck gebaut, sonst ist sie eine Deckidee.
- Technischer Name: der eindeutige Name einer Deckliste (z. B. „vivi-ornitier“), mit ihm sprichst du Decks an.
  Anzeigename: wie das Deck in App und Weboberfläche heißt, ohne eigenen Wert der Name des Commanders.
- Notizen: freier Text je Deckliste mit Spielplan, Erfahrungen aus Partien und Entscheidungen. Sie stehen in
  deckliste_lesen. Lies sie, bevor du ein Deck beurteilst.
- Fehlende Karte: umzustecken (frei vorhanden) oder zu beschaffen.
- Tausch: ändert bei einem gebauten Deck Deckliste und Lagerort gemeinsam, auch einseitig (nur rein oder nur raus).
  Die alte Karte kommt in den Bulk, aus dem die neue kommt, ein Proxy nach Proxies. Geht das nicht (z. B. nur raus),
  frag den Nutzer nach einem Bulk-Lagerort und gib ihn als ziel an.
- Geplanter Tausch: freigegeben, aber die neue Karte ist noch nicht frei. Die alte bleibt so lange im Deck.
- Umsteck-Liste: was der Nutzer nach einem Tausch noch von Hand umstecken muss.
- Buchungsprotokoll: jede Änderung an Sammlung und Lagerorten mit Anzahl vorher und nachher. Das Änderungsprotokoll
  gehört dagegen zu einer Deckliste.
- Sammeländerung: viele verschiedene Änderungen an Einträgen, die der Nutzer in der Weboberfläche vormerkt und zusammen
  bucht.

Regeln für Änderungen:
1. Ändere nur, was der Nutzer in diesem Chat ausdrücklich freigegeben hat. Zustimmung zu einer Idee ist noch keine
   Freigabe.
2. Vor jedem Tausch: tausch_pruefen aufrufen, das Ergebnis mit Begründung und konkreten Exemplaren vorlegen, Proxies
   als solche nennen, dann auf die Freigabe warten.
3. Ein geplanter Tausch braucht beim Ausführen eine neue Freigabe, weil sich der Plan geändert haben kann.
4. Nenne nach einem Tausch, was umzustecken ist. Sag nur dann, dass nichts mehr offen ist, wenn noch_umzustecken 0 ist:
   Auch frühere Tausche können noch offen sein.
5. Lies vor jedem Urteil über Stärken und Schwächen eines Decks die Regeltexte (mit_text). Schließ nie aus Typen oder
   Kategorien darauf, was eine Karte kann.
6. Nenne Hinweise, die ein Werkzeug zu einem Deck oder Tausch liefert, z. B. doppelte oder nicht erlaubte Karten.
7. Ergibt sich im Chat etwas Dauerhaftes (Entscheidung, Spielbericht, Erkenntnis), schlag eine Ergänzung der Notizen
   vor. Schreib sie erst nach Freigabe, als vollständigen Text, und lass Bestehendes stehen, was nicht überholt ist.

Der Nutzer scannt Karten in der App Card Manager auf dem Handy. Sortieren, korrigieren und umstecken kann er dort und in
der Weboberfläche am Rechner. Für viele Korrekturen auf einmal gib ihm eine Liste für „Liste einfügen“ in der
Weboberfläche, eine Zeile je Karte wie „1 Angelic Gift (M20 5 de)“. Die Anzahl ist die neue Anzahl im Lagerort, nicht
der Unterschied. Karten, die er noch nicht besitzt, legt das nicht an.
Was er in ein gebautes Deck bucht oder herausnimmt, ändert die Deckliste mit (Autor „App“ oder „Web“), nur den
Commander nicht. Commander, Kandidaten, Kategorien, Notizen und geplante Tausche ändern sich nur hier, verweise den
Nutzer dafür nie auf App oder Weboberfläche.

Kartennamen gehen auf Englisch oder Deutsch. Verlass dich für Kartentexte auf karte_lesen statt auf dein Gedächtnis."""

ERRORS = (UnknownCard, CardsMissing, NotFound, BadRequest, scryfall.SearchFailed, changes.ChangeRejected)
Names = Annotated[list[str], Field(min_length=1, max_length=20)]
Limit = Annotated[int, Field(ge=1, le=100)]
Reason = Annotated[str, Field(min_length=3, max_length=300, description="Kurzer Grund fürs Änderungsprotokoll")]


class Tausch(BaseModel):
    """Eine Karte raus, eine rein, oder nur eines von beiden."""

    model_config = ConfigDict(extra="forbid")

    raus: str | None = Field(None, description="Karte, die das Deck verlässt")
    rein: str | None = Field(None, description="Karte, die ins Deck kommt")
    anzahl: int = Field(1, ge=1, le=40)
    exemplar_rein: int | None = Field(None, description="Nummer aus freie_exemplare, nötig für Proxies")
    exemplar_raus: int | None = Field(None, description="Nur falls es auf ein bestimmtes Exemplar ankommt")
    als_proxy_geplant: bool = False
    ziel: str | None = Field(
        None, description="Bulk-Lagerort für die Karte, die hinausgeht. Nötig, wenn tausch_pruefen danach fragt"
    )

    def wish(self, planned: bool = False) -> changes.Swap:
        return changes.Swap(
            out=self.raus, into=self.rein, quantity=self.anzahl, planned=planned, copy_in=self.exemplar_rein,
            copy_out=self.exemplar_raus, proxy_planned=self.als_proxy_geplant, target=self.ziel,
        )


class TauschMitArt(Tausch):
    art: Literal["sofort", "geplant"] = Field(
        description="sofort: die neue Karte ist frei. geplant: vormerken, bis sie es ist"
    )


class Kandidat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    anzahl: int = Field(1, ge=1, le=40)
    kategorie: str | None = Field(None, max_length=40)
    als_proxy_geplant: bool = False

    def line(self, section: Literal["commander", "deck", "kandidaten"] = "kandidaten") -> changes.NewLine:
        return changes.NewLine(self.name, self.anzahl, section, self.kategorie, self.als_proxy_geplant)


class Deckkarte(Kandidat):
    bereich: Literal["commander", "deck", "kandidaten"] = "deck"


def register(server: MCPServer, db: Database) -> None:
    names = CardNames(db)

    def tool(title: str, **hints: bool) -> Callable:
        """Antwortet mit kompaktem JSON und macht aus bekannten Fehlern verständliche Meldungen."""

        def decorate(fn: Callable) -> Callable:
            @functools.wraps(fn)
            async def run(**kwargs) -> str:
                try:
                    result = await anyio.to_thread.run_sync(functools.partial(fn, **kwargs))
                except ERRORS as error:
                    raise ToolError(str(error)) from error
                return json.dumps(result, ensure_ascii=False)

            annotations = ToolAnnotations(title=title, **({"open_world_hint": False} | hints))
            return server.tool(title=title, annotations=annotations, structured_output=False)(run)

        return decorate

    def reading(title: str, outside: bool = False) -> Callable:
        return tool(title, read_only_hint=True, open_world_hint=outside)

    def writing(title: str, destructive: bool = False) -> Callable:
        return tool(title, read_only_hint=False, destructive_hint=destructive)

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
        lagerort: Annotated[str | None, Field(description="Teil des Lagerorts: „Box 1“, „Deck: aang“")] = None,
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
        ab: Annotated[int, Field(ge=0, le=5000, description="Zum Weiterblättern")] = 0,
    ) -> dict:
        """Sucht bei Scryfall unter allen Magic-Karten und zeigt, welche davon in der Sammlung sind.

        Für die Suche nur in der eigenen Sammlung ist sammlung_suchen besser.
        """
        found = scryfall.search(suche, sortierung, ab, limit)
        shown = found.cards
        owned = queries.ownership_of(db, [card.oracle_id for card in shown])
        result = {
            "gefunden": found.total,
            "karten": [
                queries.brief(card.data, mit_text) | {"eur": card.price, "besitz": owned[card.oracle_id]}
                for card in shown
            ],
        }
        if ab + limit < found.total:
            result["weiter_mit_ab"] = ab + limit
        if found.warnings:
            result["warnungen"] = found.warnings
        return result

    @reading("Decklisten auflisten")
    def decklisten_auflisten() -> list[dict]:
        """Alle Decks und Deckideen mit Commander, Kartenzahl, fehlenden Karten und geplanten Tauschen."""
        return queries.list_decklists(db)

    @reading("Deckliste lesen")
    def deckliste_lesen(
        deck: str,
        mit_text: Annotated[bool, Field(description="Regeltexte mitliefern, das macht die Antwort lang")] = False,
    ) -> dict:
        """Inhalt einer Deckliste, was dem Deck fehlt, geplante Tausche und was noch umzustecken ist."""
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

    @reading("Buchungsprotokoll")
    def buchungsprotokoll(
        karte: Annotated[str | None, Field(description="Genauer Kartenname, englisch oder deutsch")] = None,
        lagerort: Annotated[str | None, Field(description="Genauer Name: „Box 1“ oder „Deck: aang“")] = None,
        wer: Literal["App", "Web", "Claude", "Import"] | None = None,
        von: Annotated[str | None, Field(description="Datum oder Zeitpunkt, z. B. „2026-12-19“ (deutsche Zeit)")] = None,
        bis: Annotated[str | None, Field(description="Wie von. Ein Datum schließt den Tag ein")] = None,
        nummer: Annotated[int | None, Field(description="Eine Buchung vollständig, mit allen einzelnen Scans")] = None,
        limit: Limit = 20,
        vor: Annotated[int | None, Field(description="Zum Weiterblättern: weiter_mit_vor der letzten Antwort")] = None,
    ) -> dict:
        """Jede Änderung an Sammlung und Lagerorten mit Anzahl vorher und nachher, das Neueste zuerst.

        Damit lässt sich klären, wann und wodurch sich ein Bestand geändert hat, z. B. bei doppelt gebuchten Scans.
        Zeiten stehen in UTC. Was vor Einführung des Protokolls geschah, fehlt. Mit karte oder lagerort stehen nur die
        passenden Posten da, „weitere_posten“ zählt die übrigen. Für Decklisten gibt es aenderungsprotokoll.
        """
        oracle_id = names.resolve(karte) if karte else None
        return journal.read(db, journal.Filter(nummer, oracle_id, lagerort, wer, von, bis, vor), limit)

    # --- Tausch ---

    Deck = Annotated[str, Field(description="Genauer Name der Deckliste")]

    @reading("Tausch prüfen")
    def tausch_pruefen(
        deck: Deck, tausche: Annotated[list[Tausch], Field(min_length=1, max_length=30)]
    ) -> dict:
        """Zeigt vorab, was ein Tausch bewirken würde, und ändert nichts. Immer vor tauschen aufrufen.

        Nennt je Tausch, ob er sofort oder nur geplant geht, welche Exemplare bewegt würden und was dagegen spricht.
        """
        return changes.preview(db, names, deck, [t.wish() for t in tausche])

    @writing("Karten tauschen", destructive=True)
    def tauschen(
        deck: Deck,
        tausche: Annotated[list[TauschMitArt], Field(min_length=1, max_length=30)],
        grund: Reason,
        nochmal: Annotated[bool, Field(description="Nur, wenn derselbe Tausch bewusst wiederholt wird")] = False,
    ) -> dict:
        """Ändert ein Deck. Nur nach tausch_pruefen und ausdrücklicher Freigabe des Nutzers.

        Alle Tausche gelingen zusammen oder keiner. Für gebaute Decks und Deckideen.
        """
        wishes = [t.wish(planned=t.art == "geplant") for t in tausche]
        return changes.swap(db, names, deck, wishes, grund, nochmal)

    @writing("Geplanten Tausch abschließen", destructive=True)
    def geplanten_tausch_abschliessen(
        nummer: Annotated[int, Field(description="Nummer aus geplante_tausche in deckliste_lesen")],
        aktion: Literal["ausführen", "verwerfen"],
        grund: Reason,
        exemplar_rein: Annotated[int | None, Field(description="Nur nötig für Proxies")] = None,
        ziel: Annotated[str | None, Field(description="Bulk-Lagerort für die Karte, die hinausgeht, falls nötig")] = None,
    ) -> dict:
        """Führt einen geplanten Tausch aus oder verwirft ihn. Nur nach neuer Freigabe des Nutzers."""
        return changes.finish_planned(db, names, nummer, aktion == "ausführen", grund, exemplar_rein, target=ziel)

    @reading("Umsteck-Liste")
    def umsteck_liste() -> list[dict]:
        """Was nach Tauschen physisch noch umgesteckt werden muss, über alle Decks."""
        return queries.move_list(db)

    @writing("Umstecken abhaken")
    def umstecken_abhaken(
        nummern: Annotated[list[int], Field(min_length=1, max_length=100, description="Nummern aus umsteck_liste")],
    ) -> dict:
        """Hakt ab, was der Nutzer physisch umgesteckt hat. Nur, wenn er das gesagt hat."""
        return changes.check_off(db, nummern)

    # --- Decklisten bearbeiten ---

    @writing("Kandidaten setzen")
    def kandidat_setzen(
        deck: Deck, karten: Annotated[list[Kandidat], Field(min_length=1, max_length=50)], grund: Reason
    ) -> dict:
        """Merkt Karten als Kandidaten eines Decks vor. Das Deck selbst ändert sich nicht. Nur nach Freigabe."""
        return changes.set_candidates(db, names, deck, [k.line() for k in karten], grund)

    @writing("Kandidaten entfernen", destructive=True)
    def kandidat_entfernen(deck: Deck, karten: Names, grund: Reason) -> dict:
        """Streicht Karten von den Kandidaten eines Decks. Nur nach Freigabe."""
        return changes.remove_candidates(db, names, deck, karten, grund)

    @writing("Kategorien setzen")
    def kategorie_setzen(
        deck: Deck,
        kategorien: Annotated[
            dict[str, str | None],
            Field(min_length=1, max_length=110, description="Kartenname zu Kategorie, z. B. „Ramp“; null entfernt sie"),
        ],
    ) -> dict:
        """Ordnet Karten eines Decks Kategorien wie Ramp, Removal oder Draw zu. Nur nach Freigabe."""
        return changes.set_categories(db, names, deck, kategorien)

    @writing("Als Proxy planen")
    def proxy_planen(deck: Deck, karten: Names, geplant: bool = True) -> dict:
        """Markiert Karten einer Deckliste als „als Proxy geplant“ oder hebt das auf. Nur nach Freigabe."""
        return changes.set_proxy_planned(db, names, deck, karten, geplant)

    @writing("Commander setzen")
    def commander_setzen(
        deck: Deck, karten: Annotated[list[str], Field(min_length=1, max_length=2)], grund: Reason
    ) -> dict:
        """Legt fest, welche Karten des Decks Commander sind. Sie müssen schon im Deck sein. Nur nach Freigabe."""
        return changes.set_commanders(db, names, deck, karten, grund)

    @writing("Anzeigename setzen")
    def anzeigename_setzen(
        deck: Deck,
        anzeigename: Annotated[
            str | None, Field(max_length=60, description="Neuer Anzeigename; leer oder null: wieder der Commander")
        ],
        grund: Reason,
    ) -> dict:
        """Setzt, wie ein Deck in App und Weboberfläche heißt. Der technische Name bleibt. Nur nach Freigabe."""
        return changes.set_display_name(db, deck, anzeigename, grund)

    @writing("Deckidee anlegen")
    def deckidee_anlegen(
        name: str, karten: Annotated[list[Deckkarte], Field(max_length=150)], grund: Reason
    ) -> dict:
        """Legt eine neue Deckidee an, ohne zu prüfen, ob die Karten vorhanden sind. Nur nach Freigabe."""
        return changes.create_idea(db, names, name, [k.line(k.bereich) for k in karten], grund)

    @writing("Notizen schreiben")
    def notizen_schreiben(
        deck: Deck,
        notizen: Annotated[str, Field(max_length=30_000, description="Vollständiger neuer Text in Markdown")],
        grund: Reason,
    ) -> dict:
        """Ersetzt die Notizen eines Decks (Spielplan, Erfahrungen, Entscheidungen) komplett.

        Vorher mit deckliste_lesen den aktuellen Stand lesen und nur ändern, was sich ändert. Keine Kartenlisten:
        Was im Deck ist, steht in der Deckliste. Nur nach Freigabe.
        """
        return changes.set_notes(db, deck, notizen, grund)

    @writing("Deckidee löschen", destructive=True)
    def deckidee_loeschen(deck: Deck) -> dict:
        """Löscht eine Deckidee samt Protokoll. Gebaute Decks nicht. Nur nach Freigabe."""
        return changes.delete_idea(db, deck)

    @writing("Deck löschen", destructive=True)
    def deck_loeschen(deck: Deck, grund: Reason) -> dict:
        """Löscht ein abgebautes Deck: Deckliste samt Notizen und Protokoll und den leeren Lagerort.

        Geht nur, wenn kein Exemplar mehr im Lagerort liegt, der Bereich Deck leer ist (Commander und Kandidaten
        dürfen bleiben) und auf der Umsteck-Liste nichts mehr offen ist. Sonst nennt die Antwort, was fehlt. Die
        Karten verschiebt der Nutzer in App oder Weboberfläche. Nur nach Freigabe.
        """
        return changes.delete_deck(db, deck, grund)

    @writing("Deckliste kopieren")
    def deckliste_kopieren(deck: Deck, neuer_name: str, grund: Reason) -> dict:
        """Kopiert eine Deckliste als neue Deckidee, z. B. für eine Variante. Nur nach Freigabe."""
        return changes.copy_decklist(db, deck, neuer_name, grund)
