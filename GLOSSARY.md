# Glossar

Begriffe für Code, Doku und Oberfläche. Namen-Datei und Gruppe kommen aus `../scripts/GLOSSARY.md` und bedeuten hier dasselbe.

**App**:
Die Android-App auf dem Handy. Nur sie kann scannen.
_Vermeiden_: App (für die Weboberfläche)

**Weboberfläche**:
Die Oberfläche im Browser, vor allem für den Desktop. Sie kann alles, was die App kann, außer Scan-Sitzungen. Dazu kommt die Sammeländerung.
_Vermeiden_: Web-App, Webseite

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
Gibt es nicht: Jedes Exemplar hat einen Lagerort. Den früheren Altbestand ohne Lagerort hat der Nutzer bis zum 15.12.2026 einsortiert.
_Vermeiden_: Aus Decks, Eingang, Unsortiert

**Deck**:
Lagerort-Art für ein gebautes Deck. Sagt nur, wo Exemplare liegen, nicht, welche Karten zum Deck gehören (das ist die Deckliste).

**Deckliste**:
Welche Karten zu einem Deck gehören sollen, unabhängig davon, ob der Nutzer sie besitzt. Kann mit einem Lagerort der Art Deck verknüpft sein. Was in der Deckliste steht, aber nicht im Lagerort liegt, fehlt noch.
_Vermeiden_: Deck (für diese Bedeutung), Aufbau

**Technischer Name**:
Eindeutiger Name einer Deckliste in Kleinbuchstaben mit Bindestrichen (`vivi-ornitier`). Bei einem gebauten Deck ist er zugleich der Name des Lagerorts. Claude und der Export sprechen ein Deck über ihn an.
_Vermeiden_: Ordnername, Slug, ID

**Anzeigename**:
Der Name, unter dem eine Deckliste in App und Weboberfläche erscheint. Solange der Nutzer keinen eigenen setzt, ist es der englische Name des Commanders (bei zwei Commandern „A + B“), ohne Commander der technische Name.
_Vermeiden_: Titel, Deckname (mehrdeutig)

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
Eine Änderung an einem gebauten Deck, bei der eine Karte hinausgeht, eine hineinkommt oder beides. Deckliste und Lagerort ändern sich dabei gemeinsam; das neue Exemplar kommt aus Bulk, nie aus einem anderen Deck. Die alte Karte geht in den Bulk-Lagerort, aus dem die neue kommt, sonst in ein ausdrücklich genanntes Bulk-Ziel.

**Geplanter Tausch**:
Ein freigegebener Tausch, dessen neue Karte noch nicht frei in der Sammlung liegt. Geht dafür eine Karte hinaus, bleibt sie bis zur erneuten Freigabe im Deck.

**Umsteck-Liste**:
Die Liste der Exemplare, die nach einem Tausch physisch noch bewegt werden müssen.

**Fehlende Karte**:
Eine Karte, die ein Deck oder eine Deckidee braucht, für die dort aber noch kein Exemplar liegt. Sie ist entweder _zu beschaffen_ (nirgends frei in der Sammlung) oder _umzustecken_ (frei in einem anderen Lagerort).
_Vermeiden_: Wantlist (als gespeicherte Liste)

**Änderungsprotokoll**:
Die Aufzeichnung aller Änderungen an einer Deckliste mit Zeitpunkt, Urheber und Grund.

**Buchung**:
Eine abgeschlossene Änderung an der Sammlung oder ihren Lagerorten, z. B. eine Scan-Sitzung, ein Tausch oder eine Sammeländerung. Sie gilt ganz oder gar nicht.
_Vermeiden_: Transaktion, Vorgang

**Buchungsprotokoll**:
Die Aufzeichnung aller Buchungen mit Zeitpunkt, Urheber (App, Web, Claude oder Import) und der Anzahl jedes betroffenen Eintrags vorher und nachher. Was sich an einer Deckliste ändert, steht im Änderungsprotokoll.
_Vermeiden_: Log, Verlauf, Historie

**Bulk**:
Lagerort-Art für lose Karten, z. B. eine Box oder ein Ordner.
_Vermeiden_: Lose, Vorrat, Aus Decks

**Behälter**:
Bei einem Bulk-Lagerort die Form der Aufbewahrung: Box oder Ordner.
_Vermeiden_: Typ, Art (Art ist Deck oder Bulk)

**Eintrag**:
Eine Zeile der Sammlung: Druckversion + Foil + Proxy + Lagerort, dazu die Anzahl der Exemplare.

**Sammeländerung**:
Mehrere verschiedene Änderungen an Einträgen, die der Nutzer zuerst vormerkt und dann gemeinsam bucht. Entweder gelten alle oder keine.
_Vermeiden_: Massenbearbeitung, Batch, Korrekturliste

**Proxy**:
Ein Nachdruck statt einer echten Karte. Markierung am Eintrag, die beim Verschieben erhalten bleibt. „Proxies“ ist zugleich der feste Bulk-Lagerort, in dem gescannte Karten automatisch als Proxy gelten.
_Vermeiden_: Fake, Kopie

**Scan-Sitzung**:
Ein Dauerscan-Durchlauf mit einem festen Lagerort. Eine Deck-Sitzung kann ein vorhandenes Deck ersetzen (Inventur) oder ergänzen. Nach einer Inventur übernimmt die Deckliste den gescannten Inhalt.

**Namen-Datei**:
Eine Liste von Kartennamen, eine Karte pro Zeile (`1 Name (SET) Nr`), optional mit `#! Gruppe`. `sammlung.txt` ist eine Namen-Datei.

**Gruppe**:
Eine benannte Teilmenge der Karten in einer Namen-Datei.
