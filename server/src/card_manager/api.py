"""HTTP-API für App und Weboberfläche, JSON hinein und hinaus.

Die App meldet sich mit einem festen Token an, der Browser mit einem Sitzungs-Cookie (`sessions.py`). Daran
erkennt der Server den Urheber einer Buchung.

Jede Änderung braucht den Kopf `Idempotency-Key` und antwortet mit Ergebnis und neuem Stand.
"""

import gzip
import hmac
import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from starlette.requests import Request
from starlette.responses import Response

from card_manager import bookings, card_search, catalog, decks, export, journal
from card_manager.auth import LoginLocked, WrongPassword
from card_manager.bookings import Author, Booking, Printing, Rejected, ScanItem
from card_manager.db import Database
from card_manager.names import CardNames, CardsMissing
from card_manager.queries import BadRequest, NotFound
from card_manager.sessions import WebSessions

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


class EinzelnerScan(Model):
    """Ein Schritt der Sitzung, nur fürs Buchungsprotokoll. Gebucht werden die Summen in `karten`."""

    wann: AwareDatetime
    scryfall_id: Annotated[str, Field(min_length=1, max_length=64)]
    name: Annotated[str, Field(min_length=1, max_length=200)]
    foil: bool = False
    proxy: bool = False
    quelle: Literal["kamera", "plus", "minus"]

    def single(self) -> journal.SingleScan:
        at = self.wann.astimezone(UTC).isoformat(timespec="milliseconds")
        return journal.SingleScan(at, self.scryfall_id, self.name, self.foil, self.proxy, self.quelle)


class Scan(Model):
    lagerort: Lagerort
    ersetzen: bool = False
    rest_nach: Lagerort | None = None
    karten: Annotated[list[ScanKarte], Field(max_length=2000)]
    # Fehlt bei App-Versionen vor v4. Dann ist offen, ob gescannt oder von Hand hinzugefügt wurde.
    herkunft: Literal["scan", "manuell"] | None = None
    scans: Annotated[list[EinzelnerScan], Field(max_length=10_000)] = []

    def booking_kind(self) -> str:
        if self.ersetzen:
            return bookings.INVENTORY
        return {"scan": "Scan", "manuell": "Manuell hinzugefügt", None: "Hinzugefügt"}[self.herkunft]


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


class Gesehen(Model):
    scryfall_id: Annotated[str, Field(min_length=1, max_length=64)]
    foil: bool
    proxy: bool
    lagerort_id: int
    anzahl: Count


class Ziel(Model):
    anzahl: Count
    foil: bool
    proxy: bool
    lagerort_id: int
    scryfall_id: Annotated[str, Field(min_length=1, max_length=64)]


class SammelZeile(Model):
    id: int
    gesehen: Gesehen
    # Leer heißt löschen. Mehrere Ziele teilen den Eintrag auf.
    ziele: Annotated[list[Ziel], Field(max_length=5)]

    def entry_change(self) -> bookings.EntryChange:
        g = self.gesehen
        return bookings.EntryChange(
            self.id, bookings.Seen(g.scryfall_id, g.foil, g.proxy, g.lagerort_id, g.anzahl),
            [bookings.Portion(z.anzahl, z.foil, z.proxy, z.lagerort_id, z.scryfall_id) for z in self.ziele],
        )


class Sammelaenderung(Model):
    zeilen: Annotated[list[SammelZeile], Field(min_length=1, max_length=2000)]


class Uebersetzen(Model):
    sprache: Literal["de", "en"]
    scryfall_ids: Annotated[list[str], Field(max_length=2000)]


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


class BuchungenFilter(Model):
    nummer: int | None = None
    oracle_id: str | None = None
    lagerort: str | None = None
    wer: str | None = None
    von: str | None = None
    bis: str | None = None
    vor: int | None = None
    limit: Annotated[int, Field(ge=1, le=200)] = 50


class Anmeldung(Model):
    passwort: Annotated[str, Field(max_length=500)]


Handler = Callable[[Request], Awaitable[Response]]


def routes(db: Database, token: str | None, sessions: WebSessions) -> list[tuple[str, str, Handler]]:
    """Pfad, Methode und Behandlung. Ohne Token ist die API für die App abgeschaltet."""
    names = CardNames(db)

    def protected(handle: Callable[[Request, Author], Awaitable[Response]]) -> Handler:
        async def checked(request: Request) -> Response:
            if "authorization" in request.headers:
                return _refused(request, token) or await handle(request, "App")
            if not sessions.valid(request):
                return _error("Nicht angemeldet.", 401)
            if request.method != "GET" and not sessions.same_origin(request):
                return _error("Die Anfrage kommt von einer fremden Seite.", 403)
            response = await handle(request, "Web")
            sessions.renew(request, response)
            return response

        return checked

    async def log_in(request: Request) -> Response:
        if not sessions.same_origin(request):
            return _error("Die Anfrage kommt von einer fremden Seite.", 403)
        body = await request.body()
        if len(body) > 2_000:
            return _error("Die Anfrage ist zu groß.", 413)
        response = Response(status_code=204, headers={"Cache-Control": "no-store"})
        try:
            sessions.log_in(Anmeldung.model_validate_json(body).passwort, response)
        except ValidationError:
            return _error("Ungültige Anfrage.", 400)
        except WrongPassword:
            return _error("Das Passwort stimmt nicht.", 401)
        except LoginLocked:
            return _error("Zu viele Fehlversuche. Warte 15 Minuten.", 429)
        return response

    async def log_out(request: Request) -> Response:
        if not sessions.same_origin(request):
            return _error("Die Anfrage kommt von einer fremden Seite.", 403)
        response = Response(status_code=204, headers={"Cache-Control": "no-store"})
        sessions.log_out(request, response)
        return response

    def change(model: type[Model], kind: str | None, action: Callable[[Booking, Model], dict]):
        """`kind` ist die Art im Buchungsprotokoll. Nur ein Scan bestimmt sie selbst."""

        async def handle(request: Request, author: Author) -> Response:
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
                return _json(request, bookings.run(
                    db, key, kind or data.booking_kind(), lambda booking: action(booking, data),
                    [s.single() for s in getattr(data, "scans", [])], author,
                ))
            except Rejected as error:
                return _error(str(error), error.status)

        return protected(handle)

    async def state(request: Request, _: Author) -> Response:
        return _json(request, {"stand": bookings.state(db)})

    async def all_decks(request: Request, _: Author) -> Response:
        return _json(request, {"decks": decks.all_decks(db)})

    async def cards(request: Request, _: Author) -> Response:
        return _json(request, {"karten": catalog.known_cards(db)})

    def search(only_commanders: bool):
        async def handle(request: Request, _: Author) -> Response:
            text = request.query_params.get("name", "")
            if len(text) > 200:
                return _error("Der Name ist zu lang.", 400)
            try:
                return _json(request, card_search.by_name(db, names, text, only_commanders))
            except CardsMissing as error:
                return _error(str(error), 503)

        return protected(handle)

    async def printings(request: Request, _: Author) -> Response:
        return _json(request, {"drucke": card_search.printings(db, request.query_params.get("oracle_id", ""))})

    async def translate(request: Request, _: Author) -> Response:
        body = await request.body()
        if len(body) > MAX_BODY:
            return _error("Die Anfrage ist zu groß.", 413)
        try:
            wanted = Uebersetzen.model_validate_json(body)
        except ValidationError as error:
            return _error("Ungültige Anfrage: " + error.errors()[0]["msg"], 400)
        return _json(request, {"drucke": card_search.translations(db, wanted.scryfall_ids, wanted.sprache)})

    async def journal_entries(request: Request, _: Author) -> Response:
        try:
            q = BuchungenFilter.model_validate(dict(request.query_params))
            wanted = journal.Filter(q.nummer, q.oracle_id, q.lagerort, q.wer, q.von, q.bis, q.vor)
            return _json(request, journal.read(db, wanted, q.limit, line_limit=200, with_ids=True))
        except ValidationError as error:
            return _error("Ungültige Anfrage: " + error.errors()[0]["msg"], 400)
        except (BadRequest, NotFound) as error:
            return _error(str(error), 404 if isinstance(error, NotFound) else 400)

    async def names_file(_: Request, __: Author) -> Response:
        return _download("sammlung.txt", "text/plain", export.names_file(db, datetime.now(ZoneInfo(journal.LOCAL)).date()))

    async def csv_file(_: Request, __: Author) -> Response:
        return _download("sammlung.csv", "text/csv", export.csv_file(db))

    def scan(b: Booking, d: Scan) -> dict:
        items = [ScanItem(k.druck.printing(), k.foil, k.proxy, k.anzahl) for k in d.karten]
        rest = d.rest_nach.place() if d.rest_nach else None
        return bookings.scan(b, d.lagerort.place(), d.ersetzen, items, rest)

    def entry(b: Booking, d: EintragAendern) -> dict:
        printing = d.druck.printing() if d.druck else None
        return bookings.change_entry(b, d.id, d.anzahl, d.foil, d.proxy, d.lagerort_id, printing)

    return [
        ("/api/anmelden", "POST", log_in),
        ("/api/abmelden", "POST", log_out),
        ("/api/stand", "GET", protected(state)),
        ("/api/decks", "GET", protected(all_decks)),
        ("/api/karten", "GET", protected(cards)),
        ("/api/buchungen", "GET", protected(journal_entries)),
        ("/api/suche/karten", "GET", search(only_commanders=False)),
        ("/api/suche/commander", "GET", search(only_commanders=True)),
        ("/api/suche/drucke", "GET", protected(printings)),
        ("/api/suche/uebersetzungen", "POST", protected(translate)),
        ("/api/export/sammlung.txt", "GET", protected(names_file)),
        ("/api/export/sammlung.csv", "GET", protected(csv_file)),
        ("/api/scan", "POST", change(Scan, None, scan)),
        ("/api/eintrag/aendern", "POST", change(EintragAendern, "Bearbeitet", entry)),
        ("/api/verschieben", "POST", change(
            Verschieben, "Verschoben", lambda b, d: bookings.move(b, [(t.id, t.anzahl) for t in d.eintraege], d.lagerort_id)
        )),
        ("/api/sammelaenderung", "POST", change(
            Sammelaenderung, "Sammeländerung", lambda b, d: bookings.change_many(b, [z.entry_change() for z in d.zeilen])
        )),
        ("/api/loeschen", "POST", change(Ids, "Gelöscht", lambda b, d: bookings.delete(b, d.ids))),
        ("/api/lagerort/anlegen", "POST", change(LagerortAnlegen, "Lagerort angelegt", lambda b, d: bookings.create_location(
            b, d.place(), [(c.oracle_id, _card_name(b, c)) for c in d.commander]
        ))),
        ("/api/lagerort/aendern", "POST", change(
            LagerortAendern, "Lagerort geändert",
            lambda b, d: bookings.rename_location(b, d.id, d.art, d.name, d.zusammenfuehren, d.behaelter),
        )),
        ("/api/deck/anzeigename", "POST", change(
            Anzeigename, "Anzeigename", lambda b, d: bookings.set_display_name(b, d.deck_id, d.anzeigename)
        )),
        ("/api/lagerort/loeschen", "POST", change(
            LagerortLoeschen, "Lagerort gelöscht", lambda b, d: bookings.delete_location(b, d.id, d.ziel_id)
        )),
        ("/api/umstecken/abhaken", "POST", change(Ids, "Umgesteckt", lambda b, d: bookings.check_off(b, d.ids))),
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


def _download(name: str, media_type: str, text: str) -> Response:
    headers = {"Cache-Control": "no-store", "Content-Disposition": f'attachment; filename="{name}"'}
    return Response(text.encode(), 200, headers, media_type)


def _error(message: str, status: int) -> Response:
    return Response(json.dumps({"fehler": message}, ensure_ascii=False), status, media_type="application/json")
