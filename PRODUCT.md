# Product

<!-- impeccable:product-schema 1 -->

## Platform

android

Dazu eine Weboberfläche für den Desktop (seit v4, siehe `docs/plan-v4.md`).

## Users

Ein einziger Nutzer (Sven), privat, auf einem Pixel 9. Er sammelt Magic-Karten (deutsche und englische gemischt) und spielt Commander. Hauptsituationen laut Nutzer:

- **Sammlung stöbern:** in Ruhe Karten, Filter und Preise ansehen.
- **Decks prüfen:** Deck-Detail, Auswertung, fehlende Karten, oft parallel zu Chats mit Claude, das die Decklisten pflegt.
- **Umstecken:** mit Kartenstapeln vor sich die Umsteck-Liste abarbeiten.
- **Aufräumen am Desktop:** viele verschiedene Karten auf einmal korrigieren, per Sammeländerung in der Weboberfläche.

Scannen in der Handy-Halterung gibt es weiterhin, ist aber nicht der Schwerpunkt dieser Überarbeitung.

## Product Purpose

Card Manager ist die App-Seite des *card-manager*: Sie zeigt, welche Exemplare der Nutzer besitzt und wo sie liegen (Lagerort: Deck oder Bulk), erfasst neue Karten per Scan und zeigt, was nach Tauschen physisch umzustecken ist. Führend ist der Server; Decklisten ändert Claude per MCP, die App ändert sie nur über Lagerort-Buchungen. Erfolg heißt: Der Nutzer findet jede Karte schnell, sieht auf einen Blick, wie es um ein Deck steht, und kann Umsteck-Aufgaben am Tisch ohne Nachdenken abhaken.

## Positioning

Kein allgemeiner Sammlungs-Tracker: Die App kennt den physischen Ort jedes Exemplars und hält Deckliste und Lagerort gebauter Decks synchron, während die Deckarbeit selbst im Gespräch mit Claude passiert.

## Operating Context

- App: Pixel 9, nur Hochformat-Telefon, keine Tablets.
- Weboberfläche: Desktop und Laptop mit Maus und Tastatur, nur online, ohne Scannen. Schmale Fenster bleiben benutzbar.
- Server (Python, SQLite) ist führend; Room ist lokale Kopie. Ansehen geht offline, Bearbeiten nur online.
- Kartendaten und Bilder von Scryfall (`art_crop` für Vorschauen, offizielle Mana-Symbole als SVG).
- Umstecken passiert am Tisch mit Karten in der Hand: kurze Blicke, große Ziele.

## Capabilities and Constraints

- Reiter: Sammlung, Decks, Scannen, Umstecken. Abläufe und Navigation dürfen bei dieser Überarbeitung neu gedacht werden, Funktionen bleiben.
- Sammlung: nach Karte gruppiert oder als Einträge, Filter (UND), Sortierung, Kartendetail mit Sprachwahl EN/DE.
- Decks: Kacheln mit Commander-Artwork, Decks und Deckideen getrennt; Detail mit Liste, Auswertung, Offen, Protokoll; Notizen nur lesen.
- Weboberfläche: Sammlung, Decks, Umstecken, Lagerorte, Buchungsprotokoll. Dazu Sammeländerung und Liste einfügen, die es nur dort gibt.
- Lagerort-Auswahl (App) im Vollbild mit Kacheln (Bulk zuerst, dann Decks).
- Begriffe aus `GLOSSARY.md` sind verbindlich (Exemplar, Druckversion, Lagerort, Deckliste, Anzeigename, Umsteck-Liste …).
- Stack: App mit Kotlin, Jetpack Compose, Material 3, Coil. Weboberfläche mit React, TypeScript, Vite.

## Brand Commitments

- Name *Card Manager*, App-Logo: offene Deckbox mit drei gefächerten Karten (v3).
- Oberfläche auf Deutsch.
- **Nur dunkles Theme.** Kein Hellmodus.
- **Kein Material You:** feste eigene Farben statt Farben aus dem Hintergrundbild.
- **Kartenbilder führen:** Das Artwork der Karten steht im Vordergrund.

## Evidence on Hand

Echte Sammlung (ca. 1.800 Exemplare) und Decklisten auf dem Server; Screenshots nur vom Gerät per `adb`.

## Product Principles

1. Der physische Ort jedes Exemplars ist immer klar.
2. Die Karten sind der Inhalt, die Oberfläche tritt zurück.
3. Am Tisch zählt Lesbarkeit auf einen Blick mehr als Informationsdichte.
4. Die App erklärt nichts, was Claude entscheidet; sie zeigt Zustand und Aufgaben.
