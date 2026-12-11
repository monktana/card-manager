# Server

MCP-Connector für Claude, später auch die API der App. In Phase 0 gibt es nur das Testwerkzeug `ping`.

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

## Einstellungen

| Variable | Bedeutung |
|---|---|
| `PUBLIC_URL` | Öffentliche Adresse ohne Pfad, z. B. `https://cards.example.com`. Die einzige Stelle, an der die Domain steht. |
| `LOGIN_PASSWORD` | Passwort, mit dem die Verbindung in Claude bestätigt wird, mindestens 16 Zeichen |
| `DB_PATH` | Pfad der SQLite-Datei, im Container `/data/card-manager.db` |

## Deployment mit Coolify

1. **DNS:** A-Eintrag der Subdomain auf die IP des App-Servers (nicht des Coolify-Servers).
2. **Anwendung anlegen:** Repo auswählen, Build Pack *Dockerfile*, Base Directory `/server`, Port `8000`.
3. **Domain:** die Adresse mit `https://` eintragen.
4. **Umgebungsvariablen:** `PUBLIC_URL` und `LOGIN_PASSWORD`, beide nur zur Laufzeit, nicht als Build-Variable.
5. **Speicher:** *Volume Mount* mit Ziel `/data`. Kein Bind Mount, sonst darf der Dienst dort nicht schreiben (er läuft nicht als root).
6. **Deployen** und `https://<domain>/health` öffnen. Dort muss `{"status":"ok"}` stehen.

## In Claude verbinden

Unter *Einstellungen → Connectors* einen eigenen Connector mit `https://<domain>/mcp` anlegen, verbinden und das Passwort eingeben. Danach Claude bitten, den Card Manager anzupingen. `starts` zählt die Serverstarts: Steigt die Zahl nach einem neuen Deployment, statt wieder bei 1 anzufangen, liegen die Daten richtig auf dem Volume.

**Domain wechseln:** DNS, Domain in Coolify und `PUBLIC_URL` ändern, neu deployen, den Connector in Claude neu anlegen.
