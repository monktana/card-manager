"""HTTP-API für die App. Ein fester Token, JSON hinein und hinaus.

Jede Änderung braucht den Kopf `Idempotency-Key` und antwortet mit Ergebnis und neuem Stand.
"""

import gzip
import hmac
import json
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.requests import Request
from starlette.responses import Response

from card_manager import bookings, catalog, decks
from card_manager.bookings import Booking, Printing, Rejected, ScanItem
from card_manager.db import Database

MAX_BODY = 2_000_000
Kind = Literal["deck", "bulk"]
Container = Literal["box", "ordner"]
Name = Annotated[str, Field(min_length=1, max_length=60)]
Count = Annotated[int, Field(ge=1, le=10_000)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Druck(Model):
    scryfall_id: Annotated[str, Field(min_length=1, max_length=64)]
    oracle_id: Annotated[str, Field(min_length=1, max_length=64)]
    name: Annotated[str, Field(min_length=1, max_length=200)]
    set_code: Annotated[str, Field(max_length=10)]
    set_name: Annotated[str, Field(max_length=200)]
    collector_number: Annotated[str, Field(max_length=20)]
    lang: Annotated[str, Field(max_length=5)]
    printed_name: Annotated[str | None, Field(max_length=200)] = None
    image_url: Annotated[str | None, Field(max_length=500)] = None

    def printing(self) -> Printing:
        return Printing(**self.model_dump())


class Lagerort(Model):
    art: Kind
    name: Name
    behaelter: Container | None = None

    def place(self) -> bookings.Place:
        return bookings.Place(self.art, self.name, self.behaelter)


class Commander(Model):
    oracle_id: Annotated[str, Field(min_length=1, max_length=64)]
    name: Annotated[str, Field(min_length=1, max_length=200)]


class LagerortAnlegen(Lagerort):
    commander: Annotated[list[Commander], Field(max_length=2)] = []


class Anzeigename(Model):
    deck_id: int
    anzeigename: Annotated[str | None, Field(max_length=60)] = None


class ScanKarte(Model):
    druck: Druck
    foil: bool = False
    proxy: bool = False
    anzahl: Count


class Scan(Model):
    lagerort: Lagerort
    ersetzen: bool = False
    rest_nach: Lagerort | None = None
    karten: Annotated[list[ScanKarte], Field(max_length=2000)]


class EintragAendern(Model):
    id: int
    anzahl: Annotated[int, Field(ge=0, le=10_000)]
    foil: bool
    proxy: bool
    lagerort_id: int
    druck: Druck | None = None


class Teil(Model):
    id: int
    anzahl: Count


class Verschieben(Model):
    eintraege: Annotated[list[Teil], Field(min_length=1, max_length=2000)]
    lagerort_id: int


class Ids(Model):
    ids: Annotated[list[int], Field(min_length=1, max_length=2000)]


class LagerortAendern(Model):
    id: int
    art: Kind
    name: Name
    zusammenfuehren: bool = False
    behaelter: Container | None = None


class LagerortLoeschen(Model):
    id: int
    ziel_id: int | None = None


def routes(db: Database, token: str | None) -> list[tuple[str, str, Callable[[Request], Awaitable[Response]]]]:
    """Pfad, Methode und Behandlung. Ohne Token ist die API abgeschaltet."""

    def change(model: type[Model], action: Callable[[Booking, Model], dict]):
        async def handle(request: Request) -> Response:
            if problem := _refused(request, token):
                return problem
            key = request.headers.get("idempotency-key", "")
            if not 8 <= len(key) <= 100:
                return _error("Der Kopf Idempotency-Key fehlt.", 400)
            body = await request.body()
            if len(body) > MAX_BODY:
                return _error("Die Anfrage ist zu groß.", 413)
            try:
                data = model.model_validate_json(body)
            except ValidationError as error:
                return _error("Ungültige Anfrage: " + error.errors()[0]["msg"], 400)
            try:
                return _json(request, bookings.run(db, key, lambda booking: action(booking, data)))
            except Rejected as error:
                return _error(str(error), error.status)

        return handle

    async def state(request: Request) -> Response:
        if problem := _refused(request, token):
            return problem
        return _json(request, {"stand": bookings.state(db)})

    async def all_decks(request: Request) -> Response:
        if problem := _refused(request, token):
            return problem
        return _json(request, {"decks": decks.all_decks(db)})

    async def cards(request: Request) -> Response:
        if problem := _refused(request, token):
            return problem
        return _json(request, {"karten": catalog.known_cards(db)})

    def scan(b: Booking, d: Scan) -> dict:
        items = [ScanItem(k.druck.printing(), k.foil, k.proxy, k.anzahl) for k in d.karten]
        rest = d.rest_nach.place() if d.rest_nach else None
        return bookings.scan(b, d.lagerort.place(), d.ersetzen, items, rest)

    def entry(b: Booking, d: EintragAendern) -> dict:
        printing = d.druck.printing() if d.druck else None
        return bookings.change_entry(b, d.id, d.anzahl, d.foil, d.proxy, d.lagerort_id, printing)

    return [
        ("/api/stand", "GET", state),
        ("/api/decks", "GET", all_decks),
        ("/api/karten", "GET", cards),
        ("/api/scan", "POST", change(Scan, scan)),
        ("/api/eintrag/aendern", "POST", change(EintragAendern, entry)),
        ("/api/verschieben", "POST", change(
            Verschieben, lambda b, d: bookings.move(b, [(t.id, t.anzahl) for t in d.eintraege], d.lagerort_id)
        )),
        ("/api/loeschen", "POST", change(Ids, lambda b, d: bookings.delete(b, d.ids))),
        ("/api/lagerort/anlegen", "POST", change(LagerortAnlegen, lambda b, d: bookings.create_location(
            b, d.place(), [(c.oracle_id, _card_name(b, c)) for c in d.commander]
        ))),
        ("/api/lagerort/aendern", "POST", change(
            LagerortAendern,
            lambda b, d: bookings.rename_location(b, d.id, d.art, d.name, d.zusammenfuehren, d.behaelter),
        )),
        ("/api/deck/anzeigename", "POST", change(
            Anzeigename, lambda b, d: bookings.set_display_name(b, d.deck_id, d.anzeigename)
        )),
        ("/api/lagerort/loeschen", "POST", change(
            LagerortLoeschen, lambda b, d: bookings.delete_location(b, d.id, d.ziel_id)
        )),
        ("/api/umstecken/abhaken", "POST", change(Ids, lambda b, d: bookings.check_off(b, d.ids))),
    ]


def _card_name(booking: Booking, commander: Commander) -> str:
    """Der englische Name aus den Kartendaten, falls die Karte dort schon steht."""
    row = booking.con.execute("SELECT name FROM cards.cards WHERE oracle_id = ?", (commander.oracle_id,)).fetchone()
    return row[0] if row else commander.name


def _refused(request: Request, token: str | None) -> Response | None:
    if not token:
        return _error("Die API ist abgeschaltet, weil APP_TOKEN fehlt.", 503)
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), token.encode()):
        return _error("Falscher oder fehlender Token.", 401)
    return None


def _json(request: Request, data: dict) -> Response:
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    headers = {"Cache-Control": "no-store"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        body = gzip.compress(body, 5)
        headers["Content-Encoding"] = "gzip"
    return Response(body, 200, headers, "application/json")


def _error(message: str, status: int) -> Response:
    return Response(json.dumps({"fehler": message}, ensure_ascii=False), status, media_type="application/json")
