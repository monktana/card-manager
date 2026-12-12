# Plan v1: gemeinsame Datengrundlage

Stand 11.12.2026. Ziel: Claude-Projekt und App arbeiten auf derselben Datenbank. Was entschieden ist, steht in der [CLAUDE.md](../CLAUDE.md), die Begründung im [ADR 0001](adr/0001-server-ist-fuehrend-claude-per-mcp.md), die Begriffe im [GLOSSARY.md](../GLOSSARY.md).

**Grundregel:** Bis zur Umstellung (Phase 5) bleibt die App führend. Der Server arbeitet bis dahin mit einer Kopie, die sich jederzeit neu importieren lässt. So gibt es nie zwei führende Datenstände.

## Was die Prüfung ergeben hat

- **Sammlung vom 10.12.:** 1.681 Karten, davon 608 deutsche. Sechs Deck-Lagerorte: *aang*, *azula*, *food-and-fellowship* und *multiverse-reforged* mit je 100 Karten, *eriette* mit 99, *dain* mit 22.
- **Scryfall-Bulk:** Deutsche Drucke haben eigene Scryfall-IDs, also braucht der Server `all_cards` (rund 400 MB komprimiert) statt `default_cards`. Die Datei wird gestreamt, gespeichert werden nur Englisch und Deutsch plus jede Druckversion, die in der Sammlung vorkommt.
- **Preise (v2):** Deutsche Drucke haben bei Scryfall keine Preise (Stichprobe: 5 von 5). Der Preis kommt dann vom englischen Druck mit gleichem Set und gleicher Nummer.
- **Scan-Sitzung:** Sie verweist auf lokale Eintrags-IDs und bucht jeden Treffer sofort. Beides geht nicht mehr, wenn der Server führt (siehe Phase 4).

## Phase 0: Durchstich (abgeschlossen 11.12.2026)

Das größte Risiko zuerst: Kommt claude.ai per OAuth an einen Dienst auf dem Hetzner-Server?

- `server/` mit MCP-SDK und Dockerfile anlegen (FastAPI kommt erst mit der App-API in Phase 4 dazu)
- OAuth für einen Nutzer, ein einziges Werkzeug `ping`
- In Coolify mit Domain und persistentem Volume deployen

**Fertig, wenn** Claude `ping` im Browser und in der Handy-App aufruft, der Aufruf ohne Anmeldung scheitert und eine Testdatei auf dem Volume ein neues Deployment übersteht.

## Phase 1: Datenbank und Import (abgeschlossen 11.12.2026)

- Schema mit Migrationen: Lagerorte, Einträge, Decklisten, Änderungsprotokoll. Tausche und Umsteck-Liste kommen in Phase 3 dazu.
- Kartendaten in einer eigenen Datei `cards.db`, die bei jedem Abruf neu gebaut und ausgetauscht wird
- Täglicher Scryfall-Import, der bei einem Fehler den alten Stand behält
- CSV-Import, beliebig oft wiederholbar: *Aus Decks* wird zu „ohne Lagerort“, die Deck-Lagerorte werden zu Decklisten
- Nächtliches Backup auf die Serverplatte, 14 Tage

**Fertig, wenn** der Import 1.681 Karten ergibt, die Zahlen je Lagerort mit der CSV übereinstimmen und sich ein Backup wiederherstellen lässt.

## Phase 2: Claude liest (abgeschlossen 11.12.2026)

- Werkzeuge `sammlung_suchen`, `karte_lesen`, `karten_suchen`, `decklisten_auflisten`, `deckliste_lesen`, `auswertung`, `aenderungsprotokoll`
- Mana- und Token-Auswertung aus `kartentexte.py` übernehmen

**Fertig, wenn** ein Fachchat ohne hochgeladene Dateien auskommt und die Auswertung für *multiverse-reforged* dasselbe ergibt wie `kartentexte.py`.

## Phase 3: Claude schreibt (abgeschlossen 11.12.2026)

Testgetrieben, weil hier Fehler die Sammlung verfälschen. Geübt wird auf der Kopie, der nächste Import verwirft alles wieder.

- `tausch_pruefen` (Vorschau, ändert nichts), `tauschen` (sofort oder geplant, alles in einer Transaktion), `geplanten_tausch_abschliessen` (ausführen oder verwerfen)
- `umsteck_liste`, `umstecken_abhaken`, `proxy_planen`
- `kandidat_setzen`, `kandidat_entfernen`, `kategorie_setzen`, `commander_setzen`, `deckidee_anlegen`, `deckliste_kopieren`

**Fertig, wenn** Tests diese Fälle abdecken:
- Die neue Karte liegt in Bulk oder ohne Lagerort, in einem anderen Deck oder gar nicht vor
- Die neue Karte liegt in mehreren Druckversionen vor
- Die Karte kommt mehrfach vor (Standardländer)
- Ein geplanter Tausch wird möglich, aber nicht von selbst ausgeführt
- Derselbe Aufruf kommt zweimal an

## Phase 4: App als Client (abgeschlossen 12.12.2026)

**4a Server-API**
- `/api` mit festem Token (`APP_TOKEN`) für Sammlung, Lagerorte, Scan-Sitzungen und Umsteck-Liste. Jede Antwort auf eine Änderung enthält den neuen Stand, die App ersetzt damit ihre Kopie.
- Jede Änderung trägt eine eigene ID (`Idempotency-Key`). Kommt sie zweimal an, gilt die erste Antwort.
- **Deckliste folgt dem Lagerort:** Was die App in ein gebautes Deck bucht oder herausnimmt (Scan, Verschieben, Bearbeiten, Löschen), ändert die Deckliste mit, protokolliert mit „App“. Ein neuer Deck-Lagerort bekommt gleich eine Deckliste. Kandidaten und geplante Tausche bleiben unberührt.
- Kartendaten neuer Druckversionen schickt die App mit, bis der tägliche Scryfall-Abruf sie liefert.

**4b App**
- Die neue App heißt *Card Manager* und läuft bis zur Umstellung als zweite App neben der alten Scanner-App (eigene Paket-ID). So bleibt die alte führend.
- Room wird zur lokalen Kopie, bearbeitet wird nur online
- **Scan-Sitzung umbauen:** Sie sammelt Druckversionen lokal und schickt sie beim Abschließen als Ganzes, mit eigener ID. Wiederholtes Senden bucht nicht doppelt. Die Karten erscheinen dadurch erst nach dem Abschließen in der Sammlung.
- Inventur: abgehende Karten gehen nach „ohne Lagerort“ statt nach *Aus Decks*. Offene Umsteck-Einträge des Decks gelten danach als erledigt.
- Umsteck-Liste zum Abhaken, Mehrfachauswahl zum Verschieben

**Fertig, wenn** eine im Flugmodus abgeschlossene Sitzung nach dem Verbinden genau einmal auf dem Server ankommt.

## Phase 5: Umstellung (abgeschlossen 12.12.2026)

Geändert: Kein Neu-Import. Der Server stimmte nach dem Abgleich schon mit der alten App überein (bis auf *Aus Decks*, jetzt „ohne Lagerort“) und enthielt zusätzlich echte Buchungen aus dem Praxistest von Phase 4. Die Testideen wurden mit `deckidee_loeschen` entfernt. *dain* bleibt ohne Commander, bis es mit „Ersetzen“ neu gescannt ist. Alle Schritte erledigt. Dazugekommen: Notizen je Deckliste (Server 0.6.0, Werkzeug `notizen_schreiben`). Spielpläne, Erfahrungen und Entscheidungen aus der alten Wissensbasis stehen jetzt dort, im Claude-Projekt bleiben nur die Dateien, die für alle Decks gelten. Projektanweisungen: `docs/projektanweisungen.md`.

1. App-Daten vom Pixel sichern und frisch exportieren, ab jetzt nicht mehr scannen
2. Server leeren, Export importieren, Zahlen vergleichen
3. Commander je Deck setzen
4. Alte Scanner-App deinstallieren, ab jetzt ist der Server führend
5. Schreibende Werkzeuge in claude.ai auf „Immer fragen“ (nicht „Genehmigung erforderlich“, das überspringt der Auto-Modus) stellen
6. Den Hinweis auf die Übungsphase aus den Anweisungen des Servers (`tools.py`) entfernen, neue Projektanweisungen einsetzen, alte Projektdateien und Managementchat entfernen
7. `scripts/scryfall` archivieren, Hetzner-Backups einschalten

**Zurück geht es** mit der alten App-Version und der Sicherung aus Schritt 1, solange noch nichts Neues gescannt oder getauscht wurde.

## Geklärt am 11.12.2026

- **Name:** *card-manager*.
- **Domain:** Sie steht nur in der Konfiguration (Umgebungsvariable), nie im Code, damit sie sich später ändern lässt. Nach einer Änderung muss der Connector in claude.ai neu angelegt und die Adresse in der App angepasst werden.
- **Unvollständige Decks:** Ein Tausch darf einseitig sein, also nur rein oder nur raus. *dain* und *eriette* werden mit importiert.
- **Proxies:** Ein Tausch darf Exemplare aus *Bulk: Proxies* verwenden, im Vorschlag als Proxy gekennzeichnet.
