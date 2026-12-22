# Card Scanner

Android-App (nur Pixel 9, nur privat) zum Scannen von Magic-Karten in einer Handy-Halterung. Dazu gehören der Server, der Sammlung und Decklisten hält, und die Weboberfläche für den Desktop. Decks und Wantlists entstehen im Gespräch mit Claude. Begriffe stehen im `GLOSSARY.md`.

## Entscheidungen (16.11.2026)

- **Stack:** Native Kotlin, CameraX, Google ML Kit Text Recognition (on-device). Lokale Datenbank mit Room.
- **Erkennung:** Set-Code + Sammlernummer per OCR (unten links), Abgleich über Scryfall `/cards/{set}/{nr}`. Set-Codes werden gegen die Scryfall-Setliste geprüft. Karten, die die OCR nicht liest (alt, verknickt, Foil), kommen über eine manuelle Suche dazu: Name auf Englisch oder Deutsch eingeben (Scryfall `lang:any`), Druckversion aus einer Liste mit Bildern wählen. Foil und Sprache von Hand, kein Zustand.
- **Sprache:** Deutsche und englische Karten gemischt; Abgleich sprachunabhängig über Set + Nummer.
- **Dauerscan:** Ein Exemplar zählt erst, wenn zwischendurch keine Karte erkannt wurde. Liste der letzten Scans mit +/−.
- **Scryfall:** Live-API mit lokalem Cache, eigener `User-Agent`, Pause zwischen Abfragen (max. ~10/s). Bulk-Daten nur, falls der Dauerscan zu langsam wird.
- **Sammlung:** Startet leer, kein Import der Namen-Dateien. Flach, mit optionalem Lagerort pro Scan-Sitzung. Kein Wantlist-Abgleich in der App.
- **Export:** `sammlung.txt` im Namen-Datei-Format (`1 Lightning Bolt (M11) 149`, englischer Oracle-Name, doppelseitige Karten `A // B`, `#! Lagerort` als Gruppen) und `sammlung.csv` mit allen Feldern (Scryfall-ID, Name EN/DE, Set, Nummer, Sprache, Foil, Anzahl, Lagerort, Scan-Datum). Die CSV ist wieder importierbar. Weg: Android-Teilen-Menü → `scripts/scryfall/sammlung/` und Claude-Projekt.

## MVP-Entscheidungen (23.11.2026)

- **Aufbau:** Zwei Reiter, Scannen und Sammlung. Die Sammlung ist eine durchsuchbare Liste mit Bearbeiten, Verschieben und Löschen. Das Menü enthält Exportieren und Import (CSV), die +-Schaltfläche startet die manuelle Suche.
- **Sprache** kommt automatisch von der Karte (gedrucktes `DE`/`EN`) und ist am Eintrag korrigierbar.
- **Foil:** Schalter „Foil-Modus“ pro Scan-Sitzung, zusätzlich pro Eintrag in der Liste der letzten Scans umschaltbar.
- **Rückmeldung:** Vibration + Ton bei Treffer. Ist eine Karte nach etwa 3 s nicht erkannt, gibt es ein eigenes Signal und einen roten Hinweis „Nicht erkannt – beiseitelegen“.
- **Eintrag** = Druckversion (Scryfall-ID, je Sprache verschieden) + Foil + Lagerort, dazu die Anzahl. Die Kartendaten (Name EN/DE, Set, Nummer, Bild-URL) werden beim Hinzufügen gespeichert, damit Liste und Export offline funktionieren.
- **Lagerort** hat eine Art, *Deck* oder *Bulk*, und einen Namen (Freitext mit Vorschlägen). Decknamen sind per Konvention die Ordnernamen aus `scripts/scryfall` (z. B. `multiverse-reforged`). Die App kennt keine Decklisten, nur den Ort der Karten.
- **Deck neu scannen:** Gibt es den Decknamen schon, fragt die App „Ersetzen“ oder „Ergänzen“. Beim Ersetzen werden die alten Einträge erst beim Abschließen der Sitzung entfernt. Karten, die nicht mehr im Deck sind, landen im Bulk-Lagerort „Aus Decks“.
- **Verschieben** am Eintrag, mit Anzahl und Ziel-Lagerort.
- **Export:** Feste Dateinamen `sammlung.txt` und `sammlung.csv`, beide zusammen über das Teilen-Menü. Die Gruppen heißen `#! Deck: <name>`, `#! Bulk: <name>` und `#! Ohne Lagerort`. Die CSV hat die zusätzliche Spalte `art`.
- **Export-Format (umgesetzt):** In `sammlung.txt` steht keine Foil-Markierung, weil `kartentexte.py` sonst `(SET) Nr` nicht abschneidet. Gleiche Druckversionen innerhalb eines Lagerorts (DE/EN, Foil) werden zu einer Zeile zusammengefasst. Achtung: `kartentexte.py` addiert eine Karte über alle Gruppen und ordnet sie der ersten Gruppe zu. Das Skript braucht die Sammlung nur als Namensliste, die Aufteilung nach Lagerort liest Claude direkt aus der Datei. Die CSV nutzt `;` als Trenner, UTF-8, Foil `ja`/`nein`, Art `Deck`/`Bulk`/leer. Import: „Ersetzen“ (Wiederherstellen) oder „Ergänzen“, alles oder nichts.
- **Diagnose-Ansicht** (ausgeblendet, langes Drücken auf den Lagerort-Namen in der laufenden Scan-Sitzung): Rohtext, „Nicht erkannt: Bild speichern“, `treffer.csv`. Werkzeug zum Verbessern des Parsers.

- **Scan-Sitzung:** Startbildschirm (Lagerort, Foil-Modus, bei vorhandenem Deck Ergänzen/Ersetzen), dann erst die Kamera. Jeder Treffer wird sofort gespeichert. Die Sitzung liegt in `session.json` und übersteht einen Neustart der App. „Nicht erkannt“ kommt nach 3 s mit Text (mindestens 4 Zeilen) ohne Set und Nummer. Eine Statusleiste über der Kamera zeigt immer, was der Scanner tut.
- **Proxies (29.11.2026):** „Proxy“ gehört wie Foil zur Identität eines Eintrags; echte Karte und Proxy derselben Druckversion werden nie zusammengeführt. Setzen lässt es sich überall wie Foil (Proxy-Modus beim Scan-Start, Chip in den letzten Scans, Bearbeiten, manuelles Hinzufügen). Der feste Lagerort *Bulk: Proxies* wird automatisch angelegt und lässt sich weder umbenennen noch löschen. Was dort gescannt wird, ist automatisch Proxy. Beim Verschieben bleibt Proxy erhalten. Eine echte Karte, die nach *Proxies* soll, bleibt echt, und die App zeigt dazu einen Hinweis. Export: CSV-Spalte `proxy`, in der `.txt` eigene Gruppen `#! <Lagerort> (Proxies)` bzw. in *Proxies* `(echte Karten)`. Datenbankversion 2 mit Migration, alle vorhandenen Karten gelten als echt.
- **Gleiche Karte hintereinander:** Karten werden in der Halterung auf einen Stapel geschoben, das Fach ist erst leer, wenn der Stapel entnommen wird. Dieselbe Druckversion zählt automatisch erst nach leerem Fach erneut. Für eine nachgeschobene gleiche Karte gibt es „+1“ in der grünen Statusleiste. Bewusst keine Bewegungserkennung, weil sie unbemerkt doppelt zählen könnte.

## Umbau zum card-manager (beschlossen 11.12.2026, umgestellt 12.12.2026)

Dieses Repo ist das Monorepo *card-manager* mit `app/`, `server/` und `web/`. Seit der Umstellung ist der Server führend, bei Widersprüchen zu den Abschnitten oben geht dieser Abschnitt vor. `scripts/scryfall` liegt archiviert unter `../scripts/archiv/scryfall`. Reihenfolge: `docs/plan-v1.md`. Begründung: `docs/adr/0001-server-ist-fuehrend-claude-per-mcp.md`.

- **Führend ist der Server:** Python (Starlette, MCP-SDK) mit SQLite, per Coolify auf dem Hetzner-App-Server, eigener Ein-Nutzer-OAuth-Flow. Die Domain kommt aus der Konfiguration, nie aus dem Code. Das Claude-Projekt greift per Remote-MCP-Connector zu, die App per API-Token.
- **App als Client:** Room ist nur noch lokale Kopie. Ansehen geht offline, Bearbeiten nur online. Die Scan-Erkennung fragt weiter direkt bei Scryfall an, Scans warten bei fehlendem Netz in einer Warteschlange.
- **Kartendaten** kommen täglich aus den Scryfall-Bulk-Daten auf dem Server, nicht mehr vom Eintrag.
- **Decklisten** verweisen auf Karten (Oracle), nicht auf Druckversionen. Bereiche: Commander, Deck, Kandidaten. Dazu je Zeile eine freie Kategorie und „als Proxy geplant“. Varianten sind Kopien.
- **Tausch:** Bei gebauten Decks ändern sich Deckliste und Lagerort gemeinsam. Das neue Exemplar kommt nur aus Bulk oder „ohne Lagerort“, nie aus einem anderen Deck. Proxies sind erlaubt und im Vorschlag gekennzeichnet. Ein Tausch darf auch einseitig sein (nur rein oder nur raus), z. B. bei unvollständigen Decks. Die alte Karte geht in den Bulk, aus dem die neue kommt, ein Proxy nach *Proxies*, sonst in ein Ziel, nach dem Claude fragt (seit v3, siehe unten). Die Datenbank ändert sich sofort, die Umsteck-Liste in der App zeigt, was physisch noch zu tun ist.
- **Geplanter Tausch:** Ist die neue Karte nicht frei, bleibt die alte im Deck. Er wird nie automatisch ausgeführt.
- **Freigabe:** Claude schreibt erst nach Zustimmung des Nutzers im Chat. Zusätzlich stehen die schreibenden Werkzeuge in claude.ai auf „Immer fragen“ (nicht „Genehmigung erforderlich“, das überspringt der Auto-Modus). Claude ändert Lagerorte nur über einen Tausch, außer beim Löschen eines abgebauten Decks.
- **Inventur** (Deck mit „Ersetzen“ neu scannen): Der Scan gewinnt, die Deckliste wird angepasst und die Änderung protokolliert. Kandidaten und geplante Tausche bleiben.
- **Deckliste folgt dem Lagerort (12.12.2026):** Auch Ergänzen, Verschieben und Bearbeiten in der App ändern die Deckliste eines gebauten Decks mit. Deckliste und Lagerort stimmen so immer überein.
- **Wantlists** werden abgeleitet, nicht gespeichert.
- **Notizen (12.12.2026):** Jede Deckliste hat freien Markdown-Text für Spielplan, Erfahrungen und Entscheidungen. Claude pflegt ihn mit `notizen_schreiben` (nach Freigabe, immer der ganze Text). Der vorige Stand bleibt in `note_versions`. Die App zeigt sie seit v2 im Deck-Detail, nur zum Lesen.
- **Backup:** nächtliche Sicherung auf die Serverplatte (14 Tage) plus Hetzner-Server-Backups. Nicht auf ein angehängtes Volume, denn das ist in den Hetzner-Backups nicht enthalten.
- **Deployment (19.12.2026):** Ein Push auf `main` deployt über Coolify sofort. Deshalb auf Branches entwickeln und erst nach Freigabe des Nutzers übernehmen. Vor einer Datenbankänderung sichert der Server beim Start selbst (ab 0.13.1), ohne Sicherung stellt er nicht um.
- **Deck löschen (22.12.2026):** Ein gebautes Deck löscht nur Claude mit `deck_loeschen`, nach Freigabe. Voraussetzung: kein Exemplar mehr im Lagerort, keine Karte im Bereich Deck (Commander und Kandidaten dürfen bleiben) und nichts offen auf der Umsteck-Liste. Deckliste, Notizen, Protokoll und der leere Lagerort gehen mit, im Buchungsprotokoll steht „Deck gelöscht“.
- **Unter Vorbehalt:** Tausch-Logik, Varianten und Änderungsprotokoll werden in der Praxis getestet und angepasst.

**v1:** Server, Import, MCP-Werkzeuge (lesen und schreiben), App als Client, Umsteck-Liste, Mehrfach-Verschieben, neue Projektanweisungen. Der Managementchat entfällt. Decklisten ändert Claude, die App nur über den Lagerort (siehe oben).

**v2 (Übersicht in der App, abgeschlossen 14.12.2026, siehe `docs/plan-v2.md`):**
- **Sammlung:** nach Karte gruppiert, umschaltbar auf Einträge. Filter (mit UND kombiniert): Name EN/DE, Oracle-Text, Farbe und Farbidentität (genau/enthält/höchstens), Typ und Untertyp, Manawert, Seltenheit, Set, Lagerort, frei verfügbar, Foil, Proxy, Sprache, Preis. Sortierung: Name, Manawert, Preis, zuletzt hinzugefügt, Set.
- **Preise:** aktueller EUR-Preis, Sammlungs- und Deckwert ohne Proxies. Proxies haben keinen Preis (14.12.2026).
- **Decks:** Übersicht mit Kacheln, Decks und Deckideen getrennt. Detail mit Liste, Auswertung, Offen, Protokoll.
- **Auswertung:** jede Auswertung auf einer eigenen Kachel: Kennzahlen mit Deckwert, Manakurve nach Farbe oder Kartentyp mit Ø-Manawert, Manakosten (Farbsymbole, wahlweise mit generischem Mana), Manaquellen (Farben der Farbidentität, wahlweise alle), Kartentypen, Untertypen, Token mit „Erzeugt von“. Kategorien zeigt die App vorerst nicht (14.12.2026). Die Reiter im Deck-Detail lassen sich wischen.
- **Kartendetail:** Bild, Text EN/DE, Preis, eigene Exemplare mit Lagerort, Decklisten.
- **Anpassungen (14.12.2026):** Reiter Sammlung, Decks, Scannen, Umstecken. Kartenvorschauen zeigen nur das Artwork (Scryfall `art_crop`). Deck-Kacheln mit Commander-Artwork, Name oben, Farbidentität unten rechts. Kartendetail mit Sprachwahl English/Deutsch für Name und Text (bleibt gespeichert). Die Schnellsuche ignoriert Akzente und sucht ohne genaue Treffer ähnliche Namen. Manakosten, Farbidentität und Symbole im Kartentext als offizielle Scryfall-Symbole (SVG, vorab in den Bild-Cache geladen), nur Zahlen und X, Y, Z zeichnen App und Web selbst in Roboto Flex (20.12.2026). Schriftgrößen: Titel `titleLarge`, Überschrift `titleMedium`, Text `bodyLarge`, Nebeninfo `bodyMedium`, Klein `bodySmall`; keine festen `sp`-Werte.

**v3 (beschlossen 15.12.2026, siehe `docs/plan-v3.md`):**
- **Jedes Exemplar hat einen Lagerort** (`docs/adr/0002-jedes-exemplar-hat-einen-lagerort.md`). „Ohne Lagerort“ gibt es nur noch als Altbestand, der einsortiert wird. Inventur fragt nach einem Bulk für die übrigen Karten, Löschen eines vollen Lagerorts braucht ein Ziel, Scan-Start einen Lagerort.
- **Anzeigename** je Deckliste, ohne eigenen Wert der Commander (englisch, Partner „A + B“). Die App zeigt ihn überall statt des technischen Namens, Export und MCP bleiben technisch. Ändern in der App (Stift im Deck-Detail, langes Drücken auf die Kachel) und per `anzeigename_setzen`.
- **Behälter** (Box/Ordner) je Bulk-Lagerort.
- **Lagerort-Auswahl** im Vollbild mit Suche und Kacheln, erst Bulk, dann Decks. Bilder: Commander-Artwork, sonst Platzhalter Box oder Ordner. Ein neues Deck entsteht in der App nur mit Commander.
- **Commander-Zeile geschützt:** Buchungen der App nehmen nie den Commander aus der Deckliste, ein fehlendes Exemplar ist dann eine fehlende Karte.
- **Neues App-Logo:** offene Deckbox mit drei gefächerten Karten.

**v4 (abgeschlossen 20.12.2026, siehe `docs/plan-v4.md`):**
- **Weboberfläche** für den Desktop (`docs/adr/0003-weboberflaeche-im-server-mit-eigener-filterlogik.md`): React, TypeScript und Vite, vom bestehenden Server ausgeliefert. Sie kann alles, was die App kann, außer Scan-Sitzungen, Inventur und Diagnose. Decklisten ändert weiter nur Claude. Anmeldung mit `LOGIN_PASSWORD` und Sitzungs-Cookie, kein Offline-Betrieb.
- **Filterregeln doppelt:** Filter, Suche und Sortierung gibt es in Kotlin und TypeScript. Änderungen immer an beiden, mit denselben Testfällen.
- **Sammeländerung** nur im Web: viele verschiedene Änderungen vormerken, prüfen und zusammen buchen, alles oder nichts. Einträge lassen sich auch über eine eingefügte Liste markieren.
- **Buchungsprotokoll:** Jede Änderung an Sammlung und Lagerorten wird mit Urheber (App, Web, Claude, Import) und Anzahl vorher → nachher protokolliert, unbegrenzt. Kein „Rückgängig“. Die App schickt zu Scan-Sitzungen jeden einzelnen Scan mit Uhrzeit und Quelle mit. Code, der Einträge oder Lagerorte ändert, muss in `journal.booking` laufen.

**Stand und offene Punkte:** `docs/plan-v4.md`, Server 0.17.0. v1 bis v4 sind fertig, was danach noch offen ist, steht am Ende des Plans.

**Nicht geplant:** Preisverlauf, Combos, Bracket-Prüfung, Starthand-Simulation, Handel, mehrere Nutzer, Zustand von Karten.

## Reihenfolge

1. **Spike (abgeschlossen 23.11.2026):** Kamera-Vorschau mit Live-OCR, Anzeige von gelesenem Wert und Scryfall-Treffer, ohne Speichern. Ergebnis: Der OCR-Ansatz trägt. Zweiter Lauf 14 von 15 erkannt (DE/EN, 9 Sets, Basic Lands), 0,8–1,5 s von der ersten Erkennung bis zum Treffer. Die eine Ausnahme ist eine alte Karte ohne Set-Code (Prophecy, 2000). In der Sammlung gibt es nur diese eine alte Karte.
2. **MVP (fertig 23.11.2026):** Dauerscan, Bestätigung, Room-Datenbank, Liste, Bearbeiten, Lagerort, manuelle Suche, Export und CSV-Import, Verschieben mit Anzahl. Dazugekommen sind Mehrfachauswahl zum Löschen und die Lagerort-Verwaltung (Umbenennen und Zusammenführen, Löschen mit Verschieben der Karten).
3. **Danach:** Cache-Optimierung. Ein OCR-Rückfall für alte Karten ohne Set-Code wird nicht gebaut, weil es kaum solche Karten gibt. Falls doch nötig: Nummer aus `45/143` (OCR liest den Schrägstrich auch als Punkt) und Scryfall-Suche `cn:45 lang:de`, dazu lokal den OCR-Namen mit `printed_name` vergleichen. `/cards/named?fuzzy=` findet keine deutschen Namen.

## Bauen

**Seit Phase 4** heißt die App *Card Manager* und hat die Paket-ID `app.cardmanager`. Die alte Scanner-App (`app.cardscanner`) ist seit der Umstellung deinstalliert, ihre Daten sind außerhalb des Repos gesichert. Room ist nur noch eine Kopie des Servers. Beim ersten Start fragt die App nach Serveradresse und Token (`APP_TOKEN`). Die Abschnitte unten beschreiben die alte App.

Android Studio installiert der Nutzer selbst. Gebaut wird per Gradle auf der Kommandozeile, installiert per `adb install` über Wireless-Debugging aufs Pixel 9.

Datenbankänderungen brauchen eine Migration (`AppDatabase`) und einen Test in `MigrationTest`. Vor dem Installieren einer Version mit neuer Datenbankversion die App-Daten vom Pixel sichern (`adb exec-out "run-as app.cardscanner tar -cf - databases files"`).

Debug-Builds werden mit `app/debug.keystore` aus dem Repo signiert, damit Builds vom Mac und von Windows einander per `adb install -r` ersetzen können. Den Schlüssel nicht ersetzen, sonst muss die App deinstalliert werden und ihre Daten gehen verloren.
