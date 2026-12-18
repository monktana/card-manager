---
version: 1
slug: "app-src-main-java-app-cardscanner-mainactivity-kt"
primary_target: "app/src/main/java/app/cardscanner/MainActivity.kt"
related_targets: []
---

## Scope

Ganze App (Android, Compose): Theme, gemeinsame Bausteine, dann Deck-Detail, Decks, Umstecken, Sammlung, Kartendetail, Dialoge/Sheets. Scannen nur Theme.

## Mode

Operate.

## Job

Sammlung stöbern, Decks prüfen, Umstecken am Tisch. Ziel laut Nutzer: sieht nach Magic aus, schneller Blick, ruhiger, weniger Tippen. Nicht: verspielt, zu dicht, zu leer.

## Constraints

Nur dunkel, kein Material You, Kartenbilder führen. Material 3 bleibt das Gerüst (Top-App-Bar, Tabs, Navigation Bar, Sheets). Begriffe aus GLOSSARY.md.

## Direction contract

- **THESIS:** Gewohnte Android-Bedienung, aber jede Liste ordnet sich wie ein ausgefüllter Decklistenbogen: Anzahl vorne in fester Spalte, Summen oben, Spalten, die sich nie verschieben. Abgelehnt wird die Kategorie-Standardzeile „Name, darunter graue Punkt-Zeile“.
- **OWN-WORLD:** Tinten-Blauschwarz #121419 als Grund, Flächen #1C1F27, Text in Papierweiß #ECE6D8, Kanariengelb #E9C46A (Durchschlag-Gelb) für Summen, Auswahl und Primäraktion, Lachsrot #F08A72 nur für fehlend/Fehler. Roboto Flex als einzige Familie, schmalere Breite für Titel, Tabellenziffern überall. Haarlinien statt Karten-Schatten. Mana-Farben nur als Daten.
- **STORY:** Der Nutzer öffnet ein Deck, liest in einer Sekunde 96/100 und „4 fehlen“, tippt den Chip und sieht genau diese Karten. Am Tisch arbeitet er die Umsteck-Liste mit Bild und „Von → Nach“ ab. In der Sammlung findet er Karten über Suche und Filter-Chips direkt über der Liste.
- **FIRST VIEWPORT:** Deck-Detail: Commander-Artwork 250 dp hoch hinter transparenter Top-App-Bar, Anzeigename 24 sp und Farbidentität unten im Bild, darunter Summenzeile (gelber Gesamtkasten 96/100, Chips fehlen/Proxies/umstecken, tippbar als Filter), Tabs, Liste mit Anzahl-Zelle (voll = da, hell gerahmt mit leichter Tönung = umzustecken oder Proxy, roter Rahmen = fehlt; Artwork läuft hinter die Statusleiste), 56×41-Artwork, Name, Typzeile, Manakosten rechts. Navigation Bar mit gelber Pille.
- **FORM:** Grounded-Lineup der Safer-Runde, Wunschmischung des Nutzers aus Richtung 1 (Decklisten-Bogen) und Standard; seed:0911d538e2ee4140.
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

## Open decisions

- Screenshots nur, wenn das Pixel per adb verbunden ist.
