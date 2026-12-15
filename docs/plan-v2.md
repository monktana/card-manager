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

## Phase 7: Sammlung (abgeschlossen 14.12.2026)

**7a Server**
- Stand je Eintrag um Seltenheit und EUR-Preis erweitert. Preis deutscher Drucke vom englischen Druck mit gleichem Set und gleicher Nummer. Fehlt die passende Ausführung (Foil oder nicht), gilt die andere. Proxies haben keinen Preis.
- Kartendaten (Name und Text EN/DE, Typzeile, Haupttyp, Manawert, Farben, Farbidentität) kommen über `GET /api/karten`, nicht im Stand: Der Stand kommt nach jeder Buchung zurück, die Kartendaten ändern sich nur mit Scryfall. Die App holt sie beim Aktualisieren und nach einer Buchung, wenn eine neue Karte dazugekommen ist.

**7b App**
- Room-Version 5: Spalten `rarity` und `price` in `entries`, Tabelle `cards`.
- Sammlung nach Karte gruppiert (Tippen klappt die Einträge auf), umschaltbar auf Einträge. Filter und Sortierung wie in `CLAUDE.md`, alle mit UND. Farbe: „Farblos“ schließt Farben aus. Typ nur englisch. Sortierung nach Karte: Preis des teuersten Exemplars, zuletzt hinzugefügt nach dem neuesten.
- Wert der gefilterten Karten ohne Proxies in der Summenzeile, Deckwert in Kachel und Detail.

**Fertig, wenn** die Summe aller Preise auf dem Pixel zur Probe auf dem Server passt und die Filter auf echten Daten sinnvolle Treffer liefern.

**Ergebnis (14.12.2026):** Server 0.8.0 live. Auf dem Pixel haben alle 1.327 echten Einträge einen Preis (auch alle 539 deutschen), die 28 Proxy-Einträge keinen. Sammlungswert 1.277,17 €, Deckwerte und die fünf teuersten Karten wie in der App-Datenbank. Filterprobe (Mythic, Creature, Weiß): 16 Karten, 14 verschiedene, 51,70 €, wie per SQL. Nachgebessert: Die Liste springt nach neuer Sortierung oder neuen Filtern nach oben; eine Fehlermeldung verschwindet nach erfolgreichem Neuladen.

## Phase 8: Kartendetail (abgeschlossen 14.12.2026)

- Bild, Text EN/DE, Preis, eigene Exemplare mit Lagerort, Decklisten mit der Karte. Erreichbar aus Sammlung, Deckliste und Umsteck-Liste.
- Bilder werden online geladen und zwischengespeichert. Ohne Netz zeigt die App den Text.

**8a Server:** `/api/karten` liefert jede Karte aus Sammlung *und* Decklisten (auch noch zu beschaffende), dazu Werte (Stärke/Widerstand, Loyalität, Verteidigung), das Bild des neuesten englischen Drucks und „Preis ab“ (günstigster englischer Druck ohne Foil). Server 0.9.0.

**8b App:** Room-Version 6 (Spalten `stats`, `image`, `priceFrom` in `cards`). Das Detail liegt über dem aktuellen Reiter, damit ein geöffnetes Deck erhalten bleibt. Aufruf: Sammlung nach Karte durch Tippen auf die Zeile (die Anzahl rechts klappt die Einträge auf), Einträge durch Tippen aufs Bild, Deckliste durch Tippen auf die Zeile, Umsteck-Liste über ⓘ (dort über den englischen Namen). Ein eigenes Exemplar im Detail öffnet das Bearbeiten.

**Fertig, wenn** das Detail auf dem Pixel aus allen drei Stellen aufgeht, mit Text EN/DE, Preis, Exemplaren und Decklisten, und im Flugmodus der Text erscheint.

**Ergebnis (14.12.2026):** Server 0.9.0 live. Auf dem Pixel aus der Sammlung (The Theorist: Loyalität, Text EN/DE, ab 34,84 €, drei Exemplare, der Proxy ohne Preis) und aus der Deckliste (Badgermole, zurück ins offene Deck) geprüft, im Flugmodus mit Text, Preisen, Exemplaren, Decklisten und zwischengespeicherten Bildern. Die Umsteck-Liste war leer; der Weg über den englischen Namen ist per Unit-Test abgedeckt.

**v2 ist damit abgeschlossen (14.12.2026).**

## Nach v2: Anpassungen (14.12.2026)

Nach Vorlage von ManaBox-Screenshots des Nutzers, Einzelheiten in `CLAUDE.md` unter „Anpassungen“ und „Auswertung“.

- **Suche:** `data/Search.kt` normalisiert (Akzente, ß, Sonderzeichen) und sucht ohne genaue Treffer ähnliche Namen (Damerau-Levenshtein, Hinweis „Keine genauen Treffer, ähnliche Namen:“).
- **Oberfläche:** Reiter Sammlung, Decks, Scannen, Umstecken (Start in Sammlung). Artwork statt Kartenbild (`artCrop` in `ui/Common.kt`), Deck-Kacheln mit Commander-Artwork, Sprachwahl im Kartendetail, offizielle Mana-Symbole (`ui/ManaSymbols.kt`, `coil-svg`), fünf Schriftrollen.
- **Auswertung:** `ui/DeckAnalysisView.kt`, eine Kachel je Auswertung, Kreisdiagramme mit Beschriftung außen. Reiter im Deck-Detail per `HorizontalPager` wischbar. Kategorien ausgeblendet, das Feld bleibt auf dem Server.
- **Server 0.10.0:** `/api/decks` liefert in der Auswertung die Token mit Bild (`bild`), die MCP-Ausgabe von `auswertung` bleibt unverändert.
- Room bleibt bei Version 6.

**Geprüft auf dem Pixel:** Suche („Dain Iron“, „Rhystik Studz“), Deck-Kacheln, Kartendetail mit Symbolen, Auswertung von aang (Kurve, Farben, Manakosten, Manaquellen, Kartentypen, Untertypen wie `auswertung`), Wischen.

**Offen:**
- Token-Kachel auf dem Pixel noch nicht angesehen (braucht Server 0.10.0, live seit 15.12.2026; in der App einmal ↻ in Decks).
- Idee, nicht beschlossen: In der Schnellsuche Treffer im Kartennamen vor Treffern im Lagerort sortieren („Dain“ findet auch alle 88 Einträge im Lagerort „dain“).
- Kategorien: keine automatische Logik, nur von Hand per `kategorie_setzen`. Vorerst zurückgestellt.
- Beim Nutzer: Deck dain mit „Ersetzen“ neu scannen und Commander setzen; bei eriette fehlt eine Karte.
- Die App wird jetzt im Alltag benutzt; Rückmeldungen daraus sind der nächste Schritt.
