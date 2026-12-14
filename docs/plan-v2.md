# Plan v2: Übersicht in der App

Umfang: siehe `CLAUDE.md`, Abschnitt „v2“. Entschieden am 14.12.2026: **Decks zuerst**, danach Sammlung und Kartendetail. Decks sind in der App **nur zum Ansehen**. Decklisten, Notizen, Kandidaten und Tausche ändert weiter nur Claude, die App wie bisher nur Lagerorte und Exemplare.

**Grundregel wie in v1:** Der Server rechnet, die App zeigt an. Was der Server schon für Claude auswertet (fehlende Karten, Hinweise, Farbquellen), rechnet die App nicht nach. Alles ist offline lesbar aus der lokalen Kopie.

## Phase 6: Decks (abgeschlossen 14.12.2026)

**6a Server**
- `GET /api/decks` liefert alle Decklisten mit allem, was die App anzeigt: Zeilen mit Kartendaten (Kosten, Typ, Haupttyp, Manawert, Farbidentität, Bild), Notizen, Hinweise, fehlende und überzählige Karten, geplante Tausche, offene Umsteck-Einträge, Auswertung (wie `auswertung`) und die letzten 100 Einträge des Protokolls.
- Eigener Endpunkt statt im Stand: Der Stand kommt nach jeder Buchung zurück und soll klein bleiben. Die App holt die Decks beim Aktualisieren und nach jeder Buchung.

**6b App**
- Neuer Reiter *Decks* (Reihenfolge: Scannen, Sammlung, Decks, Umstecken).
- Übersicht mit Kacheln, getrennt nach Decks und Deckideen: Commander-Bild, Name, Karten (x/100), fehlende Karten, offenes Umstecken.
- Detail mit Reitern **Liste** (nach Haupttyp gruppiert, Bereiche Commander, Deck, Kandidaten), **Auswertung** (Manakurve nach Kartentyp, Ø-Manawert, Kartentypen, Farbsymbole und Farbquellen, Kategorien), **Offen** (fehlend, überzählig, geplante Tausche, Umstecken), **Notizen** (Markdown, nur lesen) und **Protokoll**.
- Room-Version 4: Decks werden als JSON je Deck gespeichert, nicht in Tabellen zerlegt. Die App fragt sie nur als Ganzes ab.

**Fertig, wenn** alle sechs Decks auf dem Pixel mit denselben Zahlen erscheinen, die Claude über `deckliste_lesen` und `auswertung` bekommt, auch im Flugmodus.

**Ergebnis (14.12.2026):** Server 0.7.0 live. Auf dem Pixel stimmen bei allen sechs Decks Karten, Lands, Nichtlands und Ø-Manawert mit `auswertung` überein, bei aang zusätzlich Manakurve, Kartentypen, Farben und Kategorien, bei eriette die Hinweise. Im Flugmodus sind alle Decks mit Bildern lesbar. Nachgebessert: Markdown-Tabellen in den Notizen (bis 3 Spalten als Raster, breiter als „Spalte: Wert“), Hybridkosten als „(W/B)“. Die Farben der Manakurve stehen fest je Haupttyp.

## Phase 7: Sammlung

- Stand um Kartendaten je Karte (Oracle-Text, Typen, Farben, Manawert, Seltenheit) und Preis je Eintrag erweitern. Preis deutscher Drucke vom englischen Druck mit gleichem Set und gleicher Nummer.
- Sammlung nach Karte gruppiert, umschaltbar auf Einträge. Filter und Sortierung wie in `CLAUDE.md`.
- Sammlungs- und Deckwert ohne Proxies.

## Phase 8: Kartendetail

- Bild, Text EN/DE, Preis, eigene Exemplare mit Lagerort, Decklisten mit der Karte. Erreichbar aus Sammlung, Deckliste und Umsteck-Liste.
- Bilder werden online geladen und zwischengespeichert. Ohne Netz zeigt die App den Text.
