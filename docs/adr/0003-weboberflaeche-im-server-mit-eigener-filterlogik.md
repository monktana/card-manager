# Weboberfläche im Server-Dienst, mit eigener Filterlogik im Browser

Zur Android-App kommt eine Weboberfläche für den Desktop. Sie ist eine Browser-Anwendung (React, TypeScript, Vite), die der bestehende Server-Dienst unter derselben Domain ausliefert. Wie die App lädt sie den ganzen Stand und filtert, gruppiert und sortiert selbst. Die Regeln dafür gibt es damit zweimal, in Kotlin und in TypeScript. Das nehmen wir in Kauf, weil die vorhandene API so fast unverändert reicht und Filter sofort reagieren.

## Considered Options

- **Vom Server gerenderte Seiten (Python, z. B. htmx):** Es gäbe keinen Node-Build, aber jeder Filterklick ginge zum Server. Die Filterlogik entstünde trotzdem ein zweites Mal, in Python, und das Vormerken vieler Änderungen wäre umständlicher.
- **Filter auf dem Server für App und Web:** Die Logik gäbe es nur einmal, aber die App könnte offline nicht mehr filtern.
- **Eigene Anwendung mit eigener Subdomain:** Das bräuchte CORS und ein zweites Deployment, und Web und API könnten auseinanderlaufen.

## Consequences

- Ändert sich eine Filter- oder Suchregel, müssen App und Web angepasst werden. Beide werden mit denselben Testfällen geprüft.
- Der Docker-Build braucht Node und Zugriff auf `web/` und `server/`.
- Der Dienst hat drei Anmeldungen: OAuth für Claude, `APP_TOKEN` für die App, Sitzungs-Cookie für den Browser. An ihnen erkennt der Server den Urheber einer Buchung.
