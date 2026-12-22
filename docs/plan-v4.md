# Plan v4: Weboberfläche, Sammeländerung, Buchungsprotokoll

Entschieden am 19.12.2026 (Grilling). Begriffe: `GLOSSARY.md` (App, Weboberfläche, Sammeländerung, Buchung, Buchungsprotokoll). Begründung für den Aufbau: `docs/adr/0003-weboberflaeche-im-server-mit-eigener-filterlogik.md`.

## Entscheidungen

### Weboberfläche

- **Zweck:** vor allem für Desktop und Laptop, schmale Fenster bleiben benutzbar. Sie kann alles, was die App kann, außer Scan-Sitzungen (mit Foil-/Proxy-Modus und Warteschlange), Inventur und Diagnose. Die manuelle Suche gehört dazu.
- **Regeln wie in der App:** Decklisten, Kandidaten, Kategorien, Notizen und geplante Tausche ändert nur Claude.
- **Betrieb:** im bestehenden Server-Dienst, gleiche Domain, gleicher Container, ein Deployment. Das Dockerfile bekommt einen Node-Schritt, der die Dateien baut.
- **Technik:** React, TypeScript und Vite. Der Browser lädt wie die App den ganzen Stand und filtert, gruppiert und sortiert selbst.
- **Anmeldung:** Login-Seite mit `LOGIN_PASSWORD`, danach ein Sitzungs-Cookie für 90 Tage, das sich bei Nutzung verlängert, mit Abmelden. Der `APP_TOKEN` bleibt allein der App. Fehlversuche im Web zählen getrennt von der Anmeldung von Claude.
- **Suche nach Karten:** manuelle Suche, Commander-Suche und Sprachwechsel beantwortet der Server aus seinen Scryfall-Daten. Von Scryfall direkt kommen nur Bilder und Symbole. Ganz neue Karten erscheinen erst nach dem täglichen Abruf.
- **Aktualität:** Neu geladen wird, wenn der Tab wieder in den Vordergrund kommt, nach jeder Buchung und per Schaltfläche. Keine Live-Verbindung, kein Offline-Betrieb. Ohne Verbindung kommt eine klare Meldung.
- **Export:** `sammlung.txt` und `sammlung.csv` als Download, vom Server im Format der App erzeugt. Kein Import.
- **Aussehen:** Erscheinungsbild der App (`DESIGN.md`), nur dunkel. Navigation links (Sammlung, Decks, Umstecken, Lagerorte, Protokoll), Sammlung als dichte Tabelle mit dauerhaft sichtbaren Filtern, Kartendetail als Seitenleiste. Decks, Karten und Filter haben eigene Adressen.
- **Urheber:** Buchungen aus dem Web stehen in beiden Protokollen als „Web“.

### Sammeländerung (nur im Web)

- **Ablauf:** Änderungen je Zeile oder für die ganze Auswahl vormerken, Übersicht prüfen, zusammen buchen. Auswahl und Vorgemerktes bleiben beim Filtern, Suchen und Neuladen erhalten. Vorgemerktes liegt lokal im Browser, mit Zähler und „Alles verwerfen“.
- **Änderungen:** Anzahl setzen oder um n ändern, verschieben (auch nur einen Teil der Exemplare), Foil, Proxy, Sprache, löschen. Gibt es eine Druckversion nicht in der gewählten Sprache, ist die Zeile vor dem Buchen als Problem markiert.
- **Übersicht vor dem Buchen:** vorher → nachher je Eintrag, Summe der Exemplare, betroffene Decks mit dem, was hinein- und hinausgeht.
- **Alles oder nichts:** Jede Änderung nennt den Stand, den der Nutzer gesehen hat. Weicht ein Eintrag ab, bucht der Server nichts und nennt die betroffenen Zeilen.
- **Gebaute Decks** sind erlaubt, die Deckliste folgt wie sonst, die Commander-Zeile bleibt geschützt.
- **Liste einfügen:** Zeilen wie `Angelic Gift (M20 5 de)` oder `1 Lightning Bolt (M11) 149` markieren die passenden Einträge, auf Wunsch nur in einem Lagerort. Nicht gefundene und mehrdeutige Zeilen werden gezeigt. Die Anzahl aus der Liste lässt sich wahlweise als neue Anzahl vormerken. Karten, die es in der Sammlung nicht gibt, werden nicht angelegt (nach der ersten Nutzung neu entscheiden).

### Buchungsprotokoll

- **Inhalt je Buchung:** Zeitpunkt, Urheber (App, Web, Claude, Import), Art (z. B. Scan, manuell hinzugefügt, Inventur, Verschieben, Tausch, Sammeländerung), bei Claude der Grund. Je betroffenem Eintrag Druckversion, Foil, Proxy, Lagerort und Anzahl vorher → nachher.
- **Lagerorte:** Anlegen, Umbenennen, Ändern, Zusammenführen und Löschen stehen ebenfalls darin.
- **Namen** werden gespeichert, wie sie zum Zeitpunkt der Buchung waren.
- **Aufbewahrung:** unbegrenzt. Es beginnt leer mit dem Deployment, Früheres wird nicht nachgetragen.
- **Einzelne Scans:** Die App schickt je Scan die Uhrzeit und ob er per Kamera oder „+1“ kam, und meldet manuelles Hinzufügen als solches.
- **Anzeige:** im Web als Seite mit Filtern (Karte, Lagerort, Urheber, Zeitraum) und als Verlauf im Kartendetail, für Claude als lesendes MCP-Werkzeug. Nicht in der App. Kein „Rückgängig“.

## Arbeitsweise

- Ein Push auf `main` deployt über Coolify sofort. Jede Phase entsteht auf einem eigenen Branch und kommt erst nach Freigabe des Nutzers auf `main`.
- Vor einer Datenbankänderung sichert der Server beim Start selbst (ab 0.13.1).
- **Vor dem Übernehmen von Phase 15** muss der Nutzer in Coolify das Base Directory von `/server` auf `/` umstellen, sonst scheitert der Build. Dockerfile Location bleibt `/Dockerfile`. Scheitert er, läuft die alte Version weiter.

## Phase 14: Buchungsprotokoll auf dem Server

Zuerst und einzeln live, weil jede Buchung davor verloren ist.

- Migration mit Tabellen für Buchungen und ihre Posten.
- Schreiben in derselben Transaktion wie die Änderung. Die Sammlung ändern nur drei Stellen: `bookings.py`, `changes.py` (Tausch) und `collection_import.py`.
- Eine wiederholte Anfrage (gleicher `Idempotency-Key`) erzeugt keine zweite Buchung im Protokoll.
- Scan-Anfragen nehmen optional die einzelnen Scans und die Art „manuell“ an. Die installierte App-Version funktioniert ohne sie weiter. Der Server muss vor der App live sein, weil er unbekannte Felder ablehnt.
- Lesender API-Endpunkt und MCP-Werkzeug.
- Tests je Buchungsart: Die Posten ergeben zusammen genau die Änderung der Sammlung.

## Phase 15: Login, Grundgerüst, Ansichten

- Web-Anmeldung mit Cookie (`HttpOnly`, `Secure`, `SameSite`), Schutz gegen fremde Anfragen, getrennte Sperre nach Fehlversuchen. `/api` nimmt Token (Urheber App) oder Sitzung (Urheber Web).
- Projekt `web/` im Repo. Der Docker-Build braucht Zugriff auf `web/` und `server/`, deshalb ändert sich in Coolify das Base Directory (bisher `/server`).
- Sammlung, Kartendetail, Decks mit Auswertung, Offen, Notizen und Protokoll, Umsteck-Liste, Lagerorte, Buchungsprotokoll, Export.
- Filter, Suche und Sortierung mit denselben Testfällen wie `CollectionQueryTest` und `SearchTest` der App. Export mit denen aus `CollectionExportTest`.

## Phase 16: Bearbeiten im Umfang der App

- Eintrag bearbeiten, verschieben, löschen, Mehrfachauswahl, manuelle Suche mit Hinzufügen, Umstecken abhaken, Lagerorte verwalten, neues Deck mit Commander, Anzeigename.
- Server-Endpunkte für Karten-, Druckversions- und Commander-Suche. Ob eine Karte Commander sein kann, steht nicht in den gespeicherten Daten und muss aus Typ, Text und Legalität abgeleitet werden.

## Phase 17: Sammeländerung

- Endpunkt für eine Sammeländerung mit gesehenem Stand je Eintrag.
- Vormerken, Übersicht, Liste einfügen.
- **Erster Test:** `docs/korrekturen-2026-12-19.md` (47 sichere Korrekturen, 26 Verdachtsfälle).

## Phase 18: App

- Einzelne Scans mit Uhrzeit und Herkunft mitschicken, manuelles Hinzufügen kennzeichnen.
- Fehler beheben: Bei fehlenden Karten zeigt die App unter „Umstecken aus“ und „frei in“ Rohdaten (JSON) statt der Lagerorte, weil `Deck.kt` die Objekte in `liegt_in` als Text liest.

## Phase 19: Doku

- README des Servers (Build, Deployment, Endpunkte), `DESIGN.md` um die Desktop-Regeln ergänzen, MCP-Instruktionen, dieser Plan mit Ergebnissen.

## Stand

- **Phase 14 Server 0.13.0:** fertig, 264 Tests grün, live seit 19.12.2026. Das Protokoll beginnt an diesem Tag. Statt an jeder Schreibstelle zu protokollieren, vergleicht `journal.py` die Sammlung vor und nach der Buchung. Ein Test spielt alle Posten nach und erhält genau den Bestand.
  - Die App vor Phase 18 schickte nicht mit, ob gescannt oder von Hand hinzugefügt wurde. Beides steht bis dahin als „Hinzugefügt“ im Protokoll, eine Inventur ist erkennbar.
  - Abhaken der Umsteck-Liste und Anzeigenamen ändern die Sammlung nicht und stehen nicht darin. Das Abhaken hat seinen Zeitpunkt schon an der Umsteck-Liste, der Anzeigename steht im Änderungsprotokoll.
- **Server 0.13.1:** Sicherung vor jeder Datenbankumstellung.
- **Phase 15 Server 0.14.0:** fertig, live seit 20.12.2026. 286 Tests auf dem Server, 26 im Web. Im Browser mit einem Demobestand von 1.800 Einträgen geprüft, in breiten und schmalen Fenstern.
  - Filter und Ansicht stehen in der Adresse, die geöffnete Karte als `?karte=`.
  - Ein neues `LOGIN_PASSWORD` beendet alle Web-Sitzungen.
  - **0.14.1 nach dem ersten Test:** Filterleiste ein- und ausblendbar (das Fenster merkt es sich), Auswertung mit drei, zwei und einer Kachel je Zeile, Zahlen in Manakosten in der Schrift der Oberfläche (auch in der App).
- **Phase 16 Server 0.15.0:** fertig, live seit 20.12.2026. 310 Tests auf dem Server, 31 im Web, dazu alle Abläufe im Browser mit dem Demobestand.
  - Die Commander-Regel wurde am 20.12.2026 mit Scryfalls `is:commander legal:commander` verglichen: 3.763 Karten, keine Abweichung. Hintergründe gehören dazu.
  - Auswahl über Kästchen in der Tabelle, sie bleibt beim Filtern und Neuladen erhalten, seit Phase 17 auch beim Wechsel der Seite.
  - Ein neuer Bulk aus der Lagerort-Auswahl wird erst beim Speichern angelegt, ein neues Deck sofort (wie in der App). Gibt es schon eine Deckidee mit dem Namen, wird sie gebaut und behält ihren Commander.
  - Bei *Proxies* lässt sich im Web der Behälter ändern.
  - Bleibt die Antwort auf eine Buchung aus, darf man den Knopf noch einmal drücken. Gebucht wird nur einmal.
- **Phase 17 Server 0.16.0:** fertig, live seit 20.12.2026. 319 Tests auf dem Server, 45 im Web, dazu alle Abläufe im Browser mit dem Demobestand.
  - Vorgemerkt wird aus der Auswahl, aus dem Bearbeiten-Dialog oder mit der Anzahl aus einer eingefügten Liste. Es liegt im `localStorage` und übersteht einen Neustart des Browsers, die Auswahl gilt je Tab.
  - Eine Vormerkung speichert nur, was sich ändert, dazu den gesehenen Stand. Hat sich der Eintrag geändert, lässt sie sich auf den neuen Stand anwenden.
  - Foil, Proxy und Sprache gelten für alle Exemplare eines Eintrags, auch wenn nur ein Teil verschoben wird.
  - Ein neuer Bulk als Ziel wird schon beim Vormerken angelegt. Alles andere ändert sich erst beim Buchen.
  - Höchstens 2.000 Einträge auf einmal.
  - Wer nur die Anzahl eines Eintrags ändert, behält jetzt dessen ID. Vorher bekam er eine neue, und das Vorgemerkte fand ihn nicht wieder.
  - Alle 73 Zeilen aus `docs/korrekturen-2026-12-19.md` werden richtig gelesen. Die 47 sicheren Korrekturen sind am 20.12.2026 gebucht, die 26 Verdachtsfälle sind offen.
- **Phase 18 App und Server 0.16.1:** fertig, live und auf dem Pixel seit 20.12.2026. 84 Tests in der App, 319 auf dem Server, 46 im Web. Eine von der App erzeugte Buchung kommt im Servercode richtig im Protokoll an.
  - Die Sitzung merkt sich jeden Schritt mit Uhrzeit und Quelle (Kamera, +, −). Verwerfen zählt als − je Exemplar.
  - Wird Foil oder Proxy nachträglich umgeschaltet, ändern sich die Schritte mit. Das Protokoll passt so immer zu dem, was gebucht wird.
  - Eine Sitzung aus der vorigen App-Version lässt sich weiterführen, ihre bisherigen Scans fehlen nur einzeln im Protokoll.
  - Freie Exemplare fehlender Karten nennen den Lagerort, jeden einmal.
  - Nebenbei behoben, in App und Web: „steckt in …“ zeigte `Deck: <technischer Name>` statt des Anzeigenamens.
- **Phase 19 Server 0.16.2:** fertig, live seit 20.12.2026. README des Servers, `DESIGN.md` mit dem Abschnitt *Weboberfläche*, `PRODUCT.md`, `CLAUDE.md` und die MCP-Instruktionen. Claude kennt jetzt die Weboberfläche und gibt für viele Korrekturen eine Liste zum Einfügen aus.

- **Server 0.17.0 (22.12.2026):** Werkzeug `deck_loeschen` für abgebaute Decks, siehe `CLAUDE.md`.

## Danach offen

- 26 Verdachtsfälle aus `docs/korrekturen-2026-12-19.md`, der Nutzer prüft sie an den echten Karten.
- Soll „Liste einfügen“ auch Karten anlegen, die es in der Sammlung noch nicht gibt? Nach der ersten Nutzung entscheiden.
