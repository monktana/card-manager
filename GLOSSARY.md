# Glossar

Begriffe für Code, Doku und Oberfläche. Namen-Datei und Gruppe kommen aus `../scripts/GLOSSARY.md` und bedeuten hier dasselbe.

**Sammlung**:
Alle Karten, die der Nutzer physisch besitzt.
_Vermeiden_: Bestand, Kollektion

**Karte**:
Eine Magic-Karte unabhängig von Druck, Sprache und Ausstattung (Scryfall: „Oracle-Karte“). „Sol Ring“ ist eine Karte, die es in vielen Druckversionen gibt.

**Druckversion**:
Eine Karte in einem bestimmten Set mit bestimmter Sammlernummer (Scryfall: „printing“).
_Vermeiden_: Edition, Version

**Exemplar**:
Ein physisches Stück einer Druckversion. Die Anzahl zählt Exemplare.

**Lagerort**:
Wo Exemplare physisch liegen. Hat eine Art (Deck oder Bulk) und einen Namen. Im Export wird er zur Gruppe (`#! Deck: vivi-ornitier`).

**Ohne Lagerort**:
Zustand von Exemplaren, die noch nicht einsortiert sind, etwa weil sie gerade aus einem Deck gekommen sind. Sie bleiben dort, bis der Nutzer sie einem Bulk-Lagerort zuordnet.
_Vermeiden_: Aus Decks, Eingang

**Deck**:
Lagerort-Art für ein gebautes Deck. Sagt nur, wo Exemplare liegen, nicht, welche Karten zum Deck gehören (das ist die Deckliste).

**Deckliste**:
Welche Karten zu einem Deck gehören sollen, unabhängig davon, ob der Nutzer sie besitzt. Kann mit einem Lagerort der Art Deck verknüpft sein. Was in der Deckliste steht, aber nicht im Lagerort liegt, fehlt noch.
_Vermeiden_: Deck (für diese Bedeutung), Aufbau

**Deckidee**:
Eine Deckliste ohne verknüpften Lagerort. Sie wird zum gebauten Deck, sobald ihre Karten als Lagerort der Art Deck gescannt sind.

**Bereich**:
Fester Abschnitt einer Deckliste: Commander, Deck oder Kandidaten. Nur Commander und Deck entsprechen bei einem gebauten Deck dem Inhalt des Lagerorts.
_Vermeiden_: Board, Kartenpool

**Kandidaten**:
Bereich einer Deckliste für Karten, die in Frage kommen, aber nicht im Deck sind.
_Vermeiden_: Maybeboard, Kartenpool, Pool

**Kategorie**:
Freie Bezeichnung der Funktion einer Karte in einer Deckliste, z. B. Ramp oder Removal.
_Vermeiden_: Gruppe (für diese Bedeutung)

**Tausch**:
Eine Änderung an einem gebauten Deck, bei der eine Karte hinausgeht, eine hineinkommt oder beides. Deckliste und Lagerort ändern sich dabei gemeinsam; das neue Exemplar kommt aus Bulk oder ohne Lagerort, nie aus einem anderen Deck.

**Geplanter Tausch**:
Ein freigegebener Tausch, dessen neue Karte noch nicht frei in der Sammlung liegt. Geht dafür eine Karte hinaus, bleibt sie bis zur erneuten Freigabe im Deck.

**Umsteck-Liste**:
Die Liste der Exemplare, die nach einem Tausch physisch noch bewegt werden müssen.

**Fehlende Karte**:
Eine Karte, die ein Deck oder eine Deckidee braucht, für die dort aber noch kein Exemplar liegt. Sie ist entweder _zu beschaffen_ (nirgends frei in der Sammlung) oder _umzustecken_ (frei in einem anderen Lagerort).
_Vermeiden_: Wantlist (als gespeicherte Liste)

**Änderungsprotokoll**:
Die Aufzeichnung aller Änderungen an einer Deckliste mit Zeitpunkt, Urheber und Grund.

**Bulk**:
Lagerort-Art für lose Karten, z. B. eine Box oder ein Ordner.
_Vermeiden_: Lose, Vorrat, Aus Decks

**Eintrag**:
Eine Zeile der Sammlung: Druckversion + Foil + Proxy + Lagerort, dazu die Anzahl der Exemplare.

**Proxy**:
Ein Nachdruck statt einer echten Karte. Markierung am Eintrag, die beim Verschieben erhalten bleibt. „Proxies“ ist zugleich der feste Bulk-Lagerort, in dem gescannte Karten automatisch als Proxy gelten.
_Vermeiden_: Fake, Kopie

**Scan-Sitzung**:
Ein Dauerscan-Durchlauf mit einem festen Lagerort. Eine Deck-Sitzung kann ein vorhandenes Deck ersetzen (Inventur) oder ergänzen. Nach einer Inventur übernimmt die Deckliste den gescannten Inhalt.

**Namen-Datei**:
Eine Liste von Kartennamen, eine Karte pro Zeile (`1 Name (SET) Nr`), optional mit `#! Gruppe`. `sammlung.txt` ist eine Namen-Datei.

**Gruppe**:
Eine benannte Teilmenge der Karten in einer Namen-Datei.
