# Weboberfläche

React, TypeScript und Vite. Der Server liefert die gebauten Dateien aus (`docs/adr/0003-weboberflaeche-im-server-mit-eigener-filterlogik.md`).

## Entwickeln

Server und Vite laufen nebeneinander. `PUBLIC_URL` muss die Adresse im Browser sein, sonst lehnt der Server die Anmeldung ab.

```bash
cd server && PUBLIC_URL=http://localhost:5173 LOGIN_PASSWORD=mindestens-16-zeichen \
  uv run uvicorn card_manager.app:from_env --factory
cd web && npm ci && npm run dev
```

`npm test` prüft die Regeln, `npm run build` prüft die Typen und baut nach `dist/`. Mit `WEB_DIR=../web/dist` liefert der Server das Ergebnis selbst aus, wie im Container.

## Aufbau

- `src/domain/`: Regeln ohne Oberfläche. `collection.ts` und `search.ts` entsprechen `CollectionQuery.kt` und `Search.kt` der App. Änderungen immer an beiden, mit denselben Testfällen.
- `src/store.tsx`: lädt den ganzen Bestand in den Browser. Gefiltert wird dort. `useBooking` schickt Änderungen: Bleibt eine Antwort aus, behält dieselbe Anfrage ihren Schlüssel und wird auch beim zweiten Klick nur einmal gebucht.
- `src/staging.tsx`, `src/domain/staging.ts`: Auswahl und Vorgemerktes der Sammeländerung. `src/domain/cardList.ts` liest eingefügte Listen.
- `src/dialogs/`: alles, was bucht (Einträge, manuelle Suche, Lagerorte, neues Deck, Anzeigename).
- `src/pages/`, `src/ui/`: Seiten und Bausteine. Das Aussehen steht in `DESIGN.md`, der Stil in `src/styles.css`.

Die Content-Security-Policy des Servers (`server/src/card_manager/website.py`) erlaubt nur eigene Dateien und Bilder von Scryfall. Was sonst geladen werden soll, muss dort eingetragen werden.
