# Server mit SQLite ist führend, Claude greift per MCP-Connector zu

Bisher war die Android-App der einzige Ort der Sammlung, und Claude bekam Exporte, die von Hand ins Claude-Projekt geladen wurden. Damit Claude Decklisten und Lagerorte selbst ändern kann (nach Freigabe), liegt die Sammlung jetzt in einem Python-Dienst mit SQLite auf dem Hetzner-App-Server, deployt über Coolify. Derselbe Dienst stellt eine API für die App und einen Remote-MCP-Server bereit, den das Claude-Projekt als Custom Connector nutzt. Die App ist ein Client mit lokaler Kopie zum Ansehen und einer Warteschlange für Scan-Treffer.

## Considered Options

- **App bleibt Master, Server spiegelt nur:** Claude könnte dann nur lesen, und schreibende Änderungen bräuchten einen beidseitigen Sync.
- **Synchronisierte SQLite-Datei ohne Server:** Das Claude-Projekt in claude.ai kommt nicht an eine lokale Datei.
- **PostgreSQL:** Bei einem Nutzer und wenigen tausend Einträgen bringt es keinen Vorteil, kostet aber einen weiteren Container und mehr Aufwand beim Backup.
- **Kotlin (Ktor) oder TypeScript:** Die Mana-Auswertung gibt es schon in Python, und das MCP-SDK für Python reicht aus.

## Consequences

- Ein claude.ai-Connector wird aus Anthropics Cloud aufgerufen. Der Dienst braucht deshalb öffentliches HTTPS (Traefik über Coolify) und einen eigenen Ein-Nutzer-OAuth-Flow, weil es keinen Identity-Provider gibt.
- Coolify sichert die SQLite-Datei nicht. Eine nächtliche Sicherung auf die Serverplatte plus die Hetzner-Server-Backups übernehmen das. Angehängte Volumes sind in den Hetzner-Backups nicht enthalten.
- Kartendaten kommen aus den Scryfall-Bulk-Daten auf dem Server und werden nicht mehr am Eintrag gespeichert.
