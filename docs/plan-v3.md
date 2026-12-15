# Plan v3: Anzeigename, Lagerort-Auswahl, jedes Exemplar hat einen Ort

Entschieden am 15.12.2026 (Grilling). Begriffe: `GLOSSARY.md` (Anzeigename, Technischer Name, Behälter, Ohne Lagerort, Tausch). Begründung für den Wegfall von „ohne Lagerort“: `docs/adr/0002-jedes-exemplar-hat-einen-lagerort.md`.

## Entscheidungen

- **Anzeigename** gehört zur Deckliste (auch Deckideen). Gespeichert wird er nur, wenn er gesetzt ist. Sonst wird er abgeleitet: der englische Commander-Name, bei Partnern „A + B“, ohne Commander der technische Name. Ein leerer Wert stellt den Standard wieder her.
- Der Anzeigename ersetzt in der App überall den technischen Namen (Kacheln, Detail, Lagerort-Dialog, Filter, Einträge, Umsteck-Liste, Scan-Start). Der technische Name steht klein im Deck-Detail und in der Lagerort-Verwaltung. Export, MCP-Parameter und Lagerort-Name bleiben technisch.
- Bearbeiten in der App mit dem Stift im Deck-Detail oder per langem Druck auf die Kachel, nur online, mit Protokolleintrag (Autor „App“). MCP: `anzeigename_setzen(deck, name, grund)` (schreibend, nach Freigabe). `decklisten_auflisten` und `deckliste_lesen` liefern `anzeigename`.
- **Behälter** (Box/Ordner) als neues Merkmal bei Bulk-Lagerorten, Standard Box, *Proxies* ist eine Box. Er wird beim Anlegen und in der Lagerort-Verwaltung gesetzt.
- **Lagerort-Dialog** im Vollbild, überall dieselbe Komponente (Verschieben, Bearbeiten, Mehrfach-Verschieben, Scan-Start, manuelle Suche). Oben ein Suchfeld (Anzeigename und technischer Name), darunter die Gruppen Bulk und Deck. Drei Kacheln pro Zeile, Bild etwa 4:3, darunter Name (höchstens zwei Zeilen) und Anzahl der Exemplare. Die Auswahl hat einen Rahmen und ein Häkchen. Bulk ist alphabetisch sortiert, *Proxies* steht am Ende, Decks alphabetisch nach Anzeigename. Bilder: Commander-Artwork (bei zwei Commandern geteilt), Platzhalter Box bzw. Ordner. Am Ende jeder Gruppe eine „+ Neu“-Kachel: Bulk mit Name und Behälter, Deck mit technischem Namen und Commander (Kartensuche).
- **Kein „ohne Lagerort“ mehr:**
  - Tausch: Die alte Karte geht in den Bulk, aus dem die neue kommt. Ohne einen solchen Bulk (nur raus, neue aus *Proxies* oder aus Altbestand ohne Lagerort) ist `ziel` Pflicht, und Claude fragt danach.
  - Inventur: Bei „Ersetzen“ wählt man auf dem Startbildschirm einen Bulk als Ziel für die übrigen Karten.
  - Lagerort löschen: Ein Ziel ist Pflicht, außer der Lagerort ist leer.
  - Scan-Start: Ein Lagerort ist Pflicht. Die manuelle Suche merkt sich den letzten Lagerort.
  - Server und Import: Neue Einträge ohne Lagerort werden abgelehnt. Der Altbestand bleibt sichtbar und filterbar, bis er einsortiert ist. Danach kommt eine Migration auf `NOT NULL` und das Aufräumen von Filter, Export-Gruppe und MCP-Hinweis.
- **Commander-Zeile geschützt:** Buchungen der App (Inventur, Verschieben, Bearbeiten, Löschen) nehmen nie eine Karte aus dem Bereich Commander. Fehlt ihr Exemplar, ist sie eine fehlende Karte. Wechseln kann sie nur `commander_setzen`.
- **App-Logo:** Varianten offene Deckbox mit herausragenden Karten und Bulk-Box von oben, als adaptives Icon mit Monochrom-Version. PNG-Vorschau zur Auswahl vor dem Einbau.

## Phase 9: Server 0.11.0

- Migration: `decklists.display_name` (NULL = abgeleitet), `locations.container` (`box`/`ordner`, nur bei Bulk).
- Anzeigename in API und MCP, Werkzeug `anzeigename_setzen`, App-Endpunkt zum Setzen.
- Behälter in API, beim Anlegen und Bearbeiten.
- Lagerort-Pflicht in Buchungen, beim Löschen und im Import. `tauschen` und `geplanten_tausch_abschliessen` mit Ziel, Inventur mit Ziel.
- Neues Deck mit Commander (App-Buchung legt Lagerort, Deckliste und Commander-Zeile an).
- Geschützte Commander-Zeile.
- Tests für alles.

## Phase 10: App

- Room-Migration für Anzeigename und Behälter, mit Test in `MigrationTest`.
- Kachel-Dialog, Anzeigename mit Bearbeiten, Behälter in der Lagerort-Verwaltung, „Ohne Lagerort“ als Wahl entfernen, „+ Neu“ mit Commander-Suche, Inventur-Ziel.

## Phase 11: Logo

- Zwei Varianten als Vorschau, Auswahl, Einbau.

## Phase 12: Doku

- CLAUDE.md, Projektanweisungen, MCP-Instruktionen (`tools.py`), dieser Plan mit Ergebnissen.

## Stand (15.12.2026)

- **Phase 9 Server 0.11.0:** fertig, 240 Tests grün, live seit 15.12.2026. Zusätzlich liefert der Stand je Deck-Lagerort Anzeigename und Commander-Bilder (`bilder`), damit die Lagerort-Auswahl ohne `/api/decks` auskommt. Der Import per CLI (`collection_import.py`) bleibt unverändert: Er ist das Werkzeug von der Umstellung und ersetzt alles.
- **Phase 10 App:** auf dem Pixel installiert (15.12.2026), Unit-Tests grün, alle 6 Migrationstests auf dem Gerät grün. App-Daten vorher gesichert. Alle Bulk-Lagerorte stehen nach der Migration auf Box; „Ordner 1“ muss in der Lagerort-Verwaltung auf Ordner umgestellt werden.
- **Phase 11 Logo:** Deckbox gewählt, Karten mit hellem Rand, dunklem Rahmen und farbigem Bild (in Creme sahen sie aus wie Finger). Die Platzhalter im Dialog nutzen dieselben Kartenfarben.
- **Phase 12 Doku:** CLAUDE.md, Glossar, ADR 0002, Server-README und MCP-Instruktionen angepasst. Die Projektanweisungen brauchen nichts Neues, die Regel zum Tauschziel kommt vom Server.
- **Daten:** Commander von `dain` auf Dáin of the Ancient Halls gesetzt (15.12.2026). Danach gibt es kein gebautes Deck ohne Commander mehr.

## Phase 13: „Ohne Lagerort“ abschaffen (15.12.2026)

Der Nutzer hat den Altbestand einsortiert (laut `sammlung_suchen` 0 Exemplare ohne Lagerort).

- **Server 0.12.0:** Migration 7 baut `entries` mit `location_id NOT NULL` neu und bricht ab, wenn noch ein Eintrag ohne Lagerort existiert. Tausch, Suche, MCP-Beschreibung und Import kennen „Ohne Lagerort“ nicht mehr; der Import lehnt Zeilen ohne Lagerort ab. 244 Tests grün.
- **App:** Filter „ohne Lagerort“ und die Export-Gruppe `#! Ohne Lagerort` entfernt. Room bleibt bei Version 7, die Spalte bleibt dort nullable. Fehlt ein Lagerort in der lokalen Kopie, zeigt die App „Lagerort unbekannt“.
