# Server

MCP-Connector für Claude, API der App und Weboberfläche (gebaut aus `../web`). Claude kann Sammlung, Karten und Decklisten lesen und nach Freigabe Decks ändern (tauschen, Kandidaten, Kategorien, Commander, Deckideen, abgebaute Decks löschen).

## Entwickeln

```powershell
uv sync
uv run pytest
```

Lokal starten:

```powershell
$env:PUBLIC_URL = "http://localhost:8000"; $env:LOGIN_PASSWORD = "mindestens-16-zeichen"
uv run uvicorn card_manager.app:from_env --factory
```

Den Container wie in Coolify bauen, aus dem Hauptordner des Repos: `docker build -t card-manager .` Das Dockerfile baut zuerst mit Node die Weboberfläche und legt sie in den Server.

Ohne `WEB_DIR` läuft der Server ohne Weboberfläche. Wie man beides zusammen startet, steht in `../web/README.md`.

## Einstellungen

| Variable | Bedeutung |
|---|---|
| `PUBLIC_URL` | Öffentliche Adresse ohne Pfad, z. B. `https://cards.example.com`. Die einzige Stelle, an der die Domain steht. |
| `LOGIN_PASSWORD` | Passwort für die Verbindung in Claude und die Anmeldung im Web, mindestens 16 Zeichen. Ein neues Passwort beendet alle Web-Sitzungen. |
| `DB_PATH` | Pfad der SQLite-Datei, im Container `/data/card-manager.db` |
| `BACKUP_DIR` | Ordner für Sicherungen, sonst `backups` neben der Datenbank |
| `APP_TOKEN` | Token, mit dem sich die App anmeldet, mindestens 32 Zeichen. Ohne ihn ist `/api` für die App abgeschaltet. |
| `WEB_DIR` | Ordner mit der gebauten Weboberfläche, im Container `/app/web` |

## Deployment mit Coolify

1. **DNS:** A-Eintrag der Subdomain auf die IP des App-Servers (nicht des Coolify-Servers).
2. **Ordner anlegen**, per SSH auf dem App-Server. Der Dienst läuft als Nutzer 10001, nicht als root:

   ```bash
   sudo mkdir -p /mnt/app-data/card-manager /var/backups/card-manager
   sudo chown 10001:10001 /mnt/app-data/card-manager /var/backups/card-manager
   ```
3. **Anwendung anlegen:** Build Pack *Dockerfile*, Base Directory `/` (bis 0.13.1 `/server`), Dockerfile Location `/Dockerfile`, Port `8000`.
4. **Domain:** die Adresse mit `https://` eintragen.
5. **Umgebungsvariablen:** `PUBLIC_URL`, `LOGIN_PASSWORD`, `APP_TOKEN` und `BACKUP_DIR=/backups`. Im Passwort nur Buchstaben und Ziffern, weil Coolify ein `$` als Variable deutet.
6. **Speicher:** zwei *Directory Mounts*, `/mnt/app-data/card-manager` auf `/data` und `/var/backups/card-manager` auf `/backups`. Die Sicherungen liegen auf der Serverplatte, weil Hetzner-Backups angehängte Volumes nicht enthalten.
7. **Deployen** und `https://<domain>/health` öffnen. Dort muss `{"status":"ok"}` stehen.

## Weboberfläche

Die Weboberfläche liegt unter derselben Adresse wie der Server. `POST /api/anmelden` mit `{"passwort": …}` setzt ein Sitzungs-Cookie (90 Tage, verlängert sich bei Nutzung), `POST /api/abmelden` beendet die Sitzung. Fünf falsche Passwörter sperren die Web-Anmeldung für 15 Minuten, die Verbindung von Claude bleibt davon unberührt.

Alle Pfade unter `/api` gehen mit Token (Urheber „App“) oder Sitzung (Urheber „Web“). Schreibende Anfragen mit Sitzung müssen den `Origin` der eigenen Seite tragen. `GET /api/export/sammlung.txt` und `GET /api/export/sammlung.csv` liefern den Export im Format der App.

## API

App und Weboberfläche nutzen dieselben Pfade. Die App meldet sich mit `Authorization: Bearer <APP_TOKEN>` an, das Web mit seiner Sitzung.

Beide laden den ganzen Bestand und filtern selbst: `GET /api/stand` liefert Lagerorte, Einträge und die offene Umsteck-Liste, `GET /api/decks` alle Decklisten mit Auswertung und fehlenden Karten, `GET /api/karten` die Kartendaten zur Sammlung.

Änderungen sind `POST` mit JSON und dem Kopf `Idempotency-Key`. Sie antworten mit `ergebnis` und dem neuen `stand`, und dieselbe ID wird nur einmal gebucht: `scan`, `eintrag/aendern`, `verschieben`, `loeschen`, `sammelaenderung`, `lagerort/anlegen`, `lagerort/aendern`, `lagerort/loeschen`, `umstecken/abhaken`, `deck/anzeigename`. Was App oder Web in ein gebautes Deck buchen oder herausnehmen, ändert dessen Deckliste mit, nur den Commander nicht. Jede Buchung braucht einen Lagerort, eine Inventur zusätzlich `rest_nach` (Bulk), ein neues Deck einen oder zwei Commander. Der Server lehnt unbekannte Felder ab. Bekommt eine Anfrage ein neues Feld, muss er deshalb vor der App live sein. Die Modelle stehen in `src/card_manager/api.py`.

`GET /api/suche/karten?name=` und `GET /api/suche/commander?name=` suchen Karten nach englischem oder deutschem Namen in den eigenen Scryfall-Daten, höchstens 60 Treffer (`mehr` zeigt, ob es weitere gibt). `GET /api/suche/drucke?oracle_id=` liefert die deutschen und englischen Druckversionen einer Karte, die unverändert als `druck` in eine Buchung passen. Wer Commander sein kann, leitet `card_search.py` aus Typ, Text und Legalität ab.

`POST /api/sammelaenderung` nimmt bis zu 2.000 `zeilen` mit `id`, `gesehen` (Stand beim Vormerken) und `ziele` (was daraus wird, leer heißt löschen, zwei Ziele teilen auf). Weicht ein Eintrag vom gesehenen Stand ab, kommt 409 und nichts ist gebucht. `POST /api/suche/uebersetzungen` ändert nichts und liefert zu Scryfall-IDs dieselbe Druckversion auf Deutsch oder Englisch.

`GET /api/buchungen` liest das Buchungsprotokoll, die neueste Buchung zuerst. Filter: `oracle_id`, `lagerort` (genauer Name), `wer`, `von`, `bis`, `nummer` (eine Buchung vollständig), `limit` und `vor` zum Blättern. `scan` nimmt dafür optional `herkunft` (`scan` oder `manuell`) und `scans` an, die einzelnen Schritte der Sitzung mit `wann`, `scryfall_id`, `name`, `foil`, `proxy` und `quelle` (`kamera`, `plus`, `minus`).

## Buchungsprotokoll

Jede Änderung an Einträgen und Lagerorten läuft in `journal.booking(...)` (`src/card_manager/journal.py`). Es vergleicht die Sammlung vorher und nachher und schreibt den Unterschied in derselben Transaktion. Neuer Code, der `entries` oder `locations` ändert, muss ebenfalls darin laufen.

## Sammlung importieren

`sammlung.csv` aus der App nach `/mnt/app-data/card-manager/` auf den Server kopieren, dann in Coolify im *Terminal* der Anwendung:

```bash
card-manager import /data/sammlung.csv
```

Ein weiterer Import braucht `--ersetzen` und verwirft Sammlung und Decklisten auf dem Server. Vorher wird gesichert. `card-manager status` zeigt den aktuellen Stand.

Kartendaten (täglich) und Sicherung (nachts) laufen von selbst. Von Hand: `card-manager scryfall` und `card-manager backup`.

Ein Push auf `main` deployt über Coolify sofort. Bringt die neue Version eine Datenbankänderung mit, sichert der Server beim Start zuerst nach `BACKUP_DIR` und stellt erst dann um. Scheitert die Sicherung, startet er nicht und die Daten bleiben unverändert.

## Sicherung wiederherstellen

In Coolify die Anwendung stoppen, dann auf dem App-Server:

```bash
cd /mnt/app-data/card-manager
sudo mv card-manager.db card-manager.db.alt
sudo rm -f card-manager.db-wal card-manager.db-shm
sudo cp /var/backups/card-manager/card-manager-<Datum>.db card-manager.db
sudo chown 10001:10001 card-manager.db
```

Danach die Anwendung wieder starten und mit `ping` prüfen. `cards.db` muss nicht gesichert werden, sie wird neu geladen.

## In Claude verbinden

Unter *Einstellungen → Connectors* einen eigenen Connector mit `https://<domain>/mcp` anlegen, verbinden und das Passwort eingeben. Danach Claude bitten, den Card Manager anzupingen. `starts` zählt die Serverstarts: Steigt die Zahl nach einem neuen Deployment, statt wieder bei 1 anzufangen, liegen die Daten richtig auf dem Volume.

Alle schreibenden Werkzeuge in den Einstellungen des Connectors auf „Immer fragen“ (nicht „Genehmigung erforderlich“, das überspringt der Auto-Modus) stellen. Ältere Chats behalten ihre alte Werkzeugliste, nach neuen Werkzeugen also einen neuen Chat beginnen.

**Domain wechseln:** DNS, Domain in Coolify und `PUBLIC_URL` ändern, neu deployen, den Connector in Claude neu anlegen.
