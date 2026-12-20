---
name: Card Manager
description: Magic-Sammlung und Commander-Decks auf dem Pixel 9 und am Desktop, geordnet wie ein ausgefüllter Decklistenbogen.
colors:
  ground: "#121419"
  surface-lowest: "#0E1014"
  surface-1: "#171A20"
  surface-2: "#1C1F27"
  surface-3: "#22262F"
  surface-4: "#2A2E38"
  surface-bright: "#30343F"
  hairline: "#262A33"
  outline: "#3A3F4A"
  paper: "#ECE6D8"
  paper-muted: "#A8A294"
  paper-secondary: "#C9C2B3"
  canary: "#E9C46A"
  on-canary: "#1B1606"
  canary-container: "#3B3424"
  on-canary-container: "#F3DC9A"
  salmon: "#F08A72"
  salmon-soft: "#F7B4A3"
  salmon-container: "#45231B"
  sky: "#9DBAD9"
  sky-container: "#233142"
  amber: "#E8A85C"
typography:
  headlineSmall:
    fontFamily: "Roboto Flex"
    fontSize: "24sp"
    fontWeight: 650
    lineHeight: "30sp"
    letterSpacing: "-0.01em"
    fontFeature: "tnum"
    fontVariation: "'wdth' 90"
  titleLarge:
    fontFamily: "Roboto Flex"
    fontSize: "22sp"
    fontWeight: 600
    lineHeight: "28sp"
    letterSpacing: "-0.005em"
    fontFeature: "tnum"
    fontVariation: "'wdth' 90"
  titleMedium:
    fontFamily: "Roboto Flex"
    fontSize: "16sp"
    fontWeight: 600
    lineHeight: "22sp"
    letterSpacing: "0em"
    fontFeature: "tnum"
  bodyLarge:
    fontFamily: "Roboto Flex"
    fontSize: "16sp"
    fontWeight: 400
    lineHeight: "22sp"
    letterSpacing: "0em"
    fontFeature: "tnum"
  bodyMedium:
    fontFamily: "Roboto Flex"
    fontSize: "14sp"
    fontWeight: 400
    lineHeight: "20sp"
    letterSpacing: "0em"
    fontFeature: "tnum"
  bodySmall:
    fontFamily: "Roboto Flex"
    fontSize: "12sp"
    fontWeight: 400
    lineHeight: "16sp"
    letterSpacing: "0.01em"
    fontFeature: "tnum"
  labelLarge:
    fontFamily: "Roboto Flex"
    fontSize: "14sp"
    fontWeight: 600
    lineHeight: "20sp"
    letterSpacing: "0em"
    fontFeature: "tnum"
  labelSmall:
    fontFamily: "Roboto Flex"
    fontSize: "11sp"
    fontWeight: 600
    lineHeight: "16sp"
    letterSpacing: "0.02em"
    fontFeature: "tnum"
rounded:
  extraSmall: "6dp"
  small: "8dp"
  medium: "12dp"
  large: "16dp"
  extraLarge: "24dp"
spacing:
  hairline-gap: "2dp"
  xs: "4dp"
  sm: "8dp"
  md: "12dp"
  inset: "16dp"
  section-top: "20dp"
  list-end: "24dp"
components:
  count-cell-present:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ground}"
    typography: "{typography.labelLarge}"
    rounded: "{rounded.extraSmall}"
    size: "28dp"
  count-cell-partial:
    backgroundColor: "rgba(236, 230, 216, 0.22)"
    textColor: "{colors.paper}"
    typography: "{typography.labelLarge}"
    rounded: "{rounded.extraSmall}"
    size: "28dp"
  count-cell-missing:
    backgroundColor: "transparent"
    textColor: "{colors.salmon}"
    typography: "{typography.labelLarge}"
    rounded: "{rounded.extraSmall}"
    size: "28dp"
  total-box:
    backgroundColor: "{colors.canary}"
    textColor: "{colors.on-canary}"
    typography: "{typography.titleMedium}"
    rounded: "{rounded.small}"
    padding: "0 12dp"
    height: "36dp"
  stat-chip-selected:
    backgroundColor: "{colors.canary-container}"
    textColor: "{colors.canary}"
    rounded: "{rounded.small}"
  stat-chip-alert-selected:
    backgroundColor: "{colors.salmon-container}"
    textColor: "{colors.salmon-soft}"
    rounded: "{rounded.small}"
  tag:
    textColor: "{colors.canary}"
    typography: "{typography.labelSmall}"
    padding: "0 0 0 6dp"
  nav-item-selected:
    backgroundColor: "{colors.canary-container}"
    textColor: "{colors.paper}"
  fab:
    backgroundColor: "{colors.canary}"
    textColor: "{colors.on-canary}"
    rounded: "{rounded.large}"
  card-thumb:
    rounded: "{rounded.extraSmall}"
    width: "56dp"
  deck-tile:
    backgroundColor: "{colors.surface-2}"
    rounded: "{rounded.medium}"
---

# Design System: Card Manager

## Overview

**Creative North Star: "Der ausgefüllte Decklistenbogen"**

Card Manager bleibt gewohnte Android-Bedienung (Material 3 als Gerüst: Navigation Bar, Tabs, Sheets, Top-App-Bar), aber jede Liste ordnet sich wie ein Turnier-Decklistenbogen, auf dem schon geschrieben wurde: Anzahl vorne in einer festen Spalte, Summen in Kästen, Haarlinien zwischen den Zeilen, Spalten, die sich nie verschieben. Der Grund ist Tinten-Blauschwarz, der Text Papierweiß, und das einzige laute Signal ist das Kanariengelb eines Durchschlags: Es markiert Summen, Auswahl und die Hauptaktion. Lachsrot bedeutet ausschließlich „fehlt“ oder „Fehler“.

Die Weboberfläche für den Desktop folgt demselben System. Wo sie abweicht, steht es im Abschnitt *Weboberfläche*. Maße in dp und sp gelten für die App.

Die Karten sind der Inhalt. Artwork (Scryfall `art_crop`) führt überall: als Hero hinter der Statusleiste im Deck-Detail, als Kachelbild in der Deck-Übersicht, als kleines Vorschaubild vor jedem Namen. Die Oberfläche tritt zurück, sie ist flach und tonal geschichtet, ohne Schatten auf Inhalten. Mana-Farben gehören den Daten (Symbole, Farbidentität, Diagramme), nie der Oberfläche.

Abgelehnt ist die Kategorie-Standardzeile „Name, darunter graue Punkt-Zeile“ ohne feste Anzahl-Spalte, Material You (Farben aus dem Hintergrundbild) und jeder Hellmodus.

**Key Characteristics:**
- Nur dunkel, feste eigene Farben.
- Anzahl als Kästchen in fester 30-dp-Spalte vor jeder Kartenzeile.
- Kanariengelb nur für Summe, Auswahl, Hauptaktion; Lachsrot nur für Fehlendes.
- Eine Schriftfamilie (Roboto Flex), Titel schmaler, Tabellenziffern überall.
- Haarlinien statt Karten-Schatten.

## Colors

Ein tintiges, leicht bläuliches Schwarz mit warmem Papierweiß, ein einziger Akzent in Durchschlag-Gelb und ein reserviertes Signalrot.

### Primary
- **Kanariengelb** (#E9C46A): Summenkasten, Abschnittssummen, gewählte Chips (auf Kanarien-Container #3B3424), Icon in der Navigation Bar, Pfeil „→“ in der Umsteck-Liste, FAB, Markierung PROXY. Text darauf in Durchschlag-Schwarz (#1B1606).

### Secondary
- **Lachsrot** (#F08A72): nur fehlend und Fehler. Rahmen der fehlenden Anzahl-Zelle, Rahmen eines unvollständigen Summenkastens, Zähler „fehlen“, destruktive Schaltflächen. Weiche Stufe (#F7B4A3) für Hinweistext, Container (#45231B) für gewählte Alarm-Chips.

### Tertiary
- **Himmelblau** (#9DBAD9): Hinweise, die kein Fehler sind („jetzt möglich“), Markierung FOIL, im Web Vorgemerktes („2 → 1“).
- **Bernstein** (#E8A85C): Warnung, die nichts kaputt macht (abgelehnte Scans, Sync-Probleme, Proxy-Hinweis).

### Neutral
- **Tintengrund** (#121419): Hintergrund und `surface`; der Grund, auf dem Listen direkt liegen.
- **Flächenstufen** (#171A20, #1C1F27, #22262F, #2A2E38): M3-`surfaceContainer`-Stufen von niedrig bis höchste; Sheets, Kacheln, Platzhalter für fehlendes Artwork (#22262F).
- **Haarlinie** (#262A33): `outlineVariant`, Linien zwischen Zeilen. **Kontur** (#3A3F4A): `outline`, Chip-Rahmen.
- **Papierweiß** (#ECE6D8): Text und die gefüllte Anzahl-Zelle. **Gedämpftes Papier** (#A8A294): Typzeilen, Nebeninfo, Herkunft „Von“.

### Named Rules
**The Durchschlag Rule.** Kanariengelb steht nur auf Summen, Auswahl und der einen Hauptaktion eines Bildschirms. Ein gelbes Element, das nichts zählt, nichts gewählt hat und nichts auslöst, ist falsch.

**The Rot-heißt-fehlt Rule.** Lachsrot erscheint nur, wenn etwas fehlt oder fehlschlägt. Warnungen ohne Schaden sind Bernstein, Hinweise Himmelblau.

**The Mana-gehört-den-Daten Rule.** WUBRG-Farben kommen nur über Scryfall-Symbole und Auswertungsdiagramme ins Bild, nie als Flächen-, Text- oder Akzentfarbe der Oberfläche.

## Typography

**Einzige Familie:** Roboto Flex (variabel, OFL, `res/font/roboto_flex.ttf`). Titel laufen mit Breitenachse 90, damit lange Karten- und Decknamen passen; Fließtext und Labels mit Breite 100. Jeder Stil setzt `tnum`, damit Anzahlen, Preise und Summen in festen Spalten stehen.

### Hierarchy
- **Headline Small** (650, 24/30 sp, −0.01 em, Breite 90): Anzeigename eines Decks im Hero.
- **Title Large** (600, 22/28 sp, Breite 90): Bildschirmtitel, Wert im Mengen-Stepper.
- **Title Medium** (600, 16/22 sp): Kartennamen in Listen, Abschnittsköpfe mit Summe, Summenkasten.
- **Body Large / Medium / Small** (400, 16/22, 14/20, 12/16 sp): Text, Typzeile und Nebeninfo, Kleines.
- **Label Large** (600, 14/20 sp, in der Anzahl-Zelle fett): Ziffer der Anzahl-Zelle, Schaltflächen.
- **Label Small** (600, 11/16 sp, +0.02 em, Großbuchstaben): Markierungen hinter dem Namen (PROXY, FOIL).

Display- und größere Headline-Stile sind definiert (57/45/36/32/28 sp, Breite 90), werden aber nicht benutzt. Feste `sp`-Werte an Texten gibt es nicht, nur Theme-Stile.

## Layout

Die App läuft nur auf Hochformat-Telefonen (Desktop: Abschnitt *Weboberfläche*). Seitlicher Rand 16 dp überall; Zeilen-Innenabstände 8 bis 12 dp vertikal, Lücke Anzahl → Bild → Name je 12 dp. Kartenzeilen mindestens 56 bis 60 dp hoch (Ziele für den Tisch). Abschnittsköpfe 20 dp oben, 6 dp unten. Listen enden mit 24 dp, über einem FAB mit 96 dp.

- **Anzahl-Spalte:** 30 dp breit (`COUNT_COLUMN`), Zelle 28 dp, in jeder Liste gleich.
- **Vorschaubilder:** Seitenverhältnis 1,37 (`art_crop`), 56 dp breit im Deck-Detail, 72 dp in der Umsteck-Liste, sonst 64 dp.
- **Deck-Übersicht:** adaptives Raster mit Spaltenmindestbreite 170 dp, 12 dp Abstand.
- **Deck-Hero:** Artwork 210 dp plus Statusleisten-Höhe, klappt beim Scrollen auf die 64-dp-Leiste zusammen; der Verlauf zum Grund wird dabei deckend. Nur das Deck-Detail läuft hinter die Statusleiste, alle anderen Bildschirme beginnen darunter.
- **Summenzeile** direkt unter dem Hero: Summenkasten, dann Zustands-Chips mit 8 dp Abstand, horizontal scrollbar.

## Elevation & Depth

Flach mit tonaler Schichtung. Tiefe entsteht durch die Flächenstufen (#121419 bis #2A2E38), nicht durch Schatten. Zeilen trennt eine 1-dp-Haarlinie (#262A33), mit 16 dp Einzug. Einzige Verlaufsfläche ist der Scrim über dem Hero-Artwork (Grund von 55 % oben über 10 bis 15 % in der Mitte bis deckend unten), damit Titel und Statusleiste auf jedem Bild lesbar bleiben.

**The Haarlinie-statt-Schatten Rule.** Listen, Kacheln und Kästen tragen keinen Schatten. Was sich abheben soll, bekommt eine höhere Flächenstufe oder einen Rahmen.

## Shapes

Sanfte, kleine Radien, die zur Spielkarte passen: 6 dp für Anzahl-Zelle und Vorschaubild, 8 dp für Summenkasten und Chips, 12 dp für Deck-Kacheln, 16 dp für FAB, 24 dp für Sheets. Rahmen sind 1,5 dp (Anzahl-Zelle) oder 2 dp (Summenkasten im Fehlerzustand). Zahlen und X, Y, Z in Manakosten stehen in Roboto Flex auf grauem Kreis (#CAC5C0), alle anderen Symbole kommen von Scryfall. Farbidentitäts-Symbole sind kreisrund mit 1 dp halbtransparent schwarzem Rand.

Icons der Hauptnavigation und eigene Symbole (Umstecken, Deckbox, Scannen, Sammlung, Filter, Minus) sind Strich-Icons: 24-dp-Raster, 2 dp Strich, runde Enden, keine Füllung.

## Components

### Anzahl-Zelle (Signatur)
Die Anzahl als Kästchen, dessen Füllung den Zustand trägt, damit die Zeile keinen Text dafür braucht. 28 × 28 dp, Radius 6 dp, Ziffer Label Large fett.
- **Da:** Papierweiß gefüllt, Ziffer in Tintengrund.
- **Teilweise** (umzustecken, Proxy, in der Umsteck-Liste noch nicht abgehakt): Papierweiß zu 22 % getönt, 1,5 dp Papierweiß-Rahmen, Ziffer Papierweiß.
- **Fehlt:** leer, 1,5 dp Lachsrot-Rahmen, Ziffer Lachsrot.
- Barrierefreiheit: `contentDescription` „n Stück[, umzustecken | , fehlt]“.

### Summenkasten
„96/100“ in Kanariengelb: 36 dp hoch, 12 dp seitlich, Radius 8 dp. Ist-Wert fett, „/Soll“ in Durchschlag-Schwarz zu 70 %. Stimmt die Summe nicht, 2 dp Lachsrot-Rahmen.

### Zustands-Chip
M3-FilterChip „4 fehlen“, Zahl fett. Tippen filtert die Liste darunter. Gewählt: Kanarien-Container mit gelber Schrift; Alarm-Variante (fehlen) mit Lachsrot-Schrift, 55-%-Lachsrot-Rahmen und, gewählt, Lachs-Container. Bei 0 verschwindet der Chip, außer er ist als Filter gewählt; dann bleibt er gedämpft.

### Abschnittskopf
Titel in Title Medium links, Summe in Kanariengelb rechts, optional Nebeninfo in gedämpftem Papier davor. Darunter beginnt die erste Haarlinie.

### Kartenzeile
Anzahl-Zelle, Vorschaubild, Name (Title Medium) mit Markierung, Typzeile (Body Medium, gedämpft), Manakosten rechts (16-dp-Symbole). Haarlinie davor mit 16 dp Einzug. In der Umsteck-Liste ersetzt „Von → Nach“ die Typzeile: Herkunft gedämpft, Pfeil fett in Kanariengelb, Ziel Papierweiß.

### Markierung
PROXY in Kanariengelb, FOIL in Himmelblau; Label Small in Großbuchstaben, 6 dp Abstand hinter dem Namen.

### Deck-Kachel
Radius 12 dp, Commander-Artwork (ohne Commander: Fläche #22262F mit Deckbox-Icon 40 dp), Farbidentität unten rechts 18 dp. Darunter Name und Kartenzahl, Kanariengelb wenn vollständig, sonst Lachsrot; Status in Lachs-weich.

### Navigation
M3-Navigation-Bar mit vier Reitern (Sammlung, Decks, Scannen, Umstecken) und Strich-Icons. Gewählt: Icon Kanariengelb, Pille Kanarien-Container, Beschriftung Papierweiß.

### FAB
Kanariengelb mit Durchschlag-Schwarz; erweitert in der Umsteck-Liste, rund in Sammlung und Lagerorten.

## Weboberfläche

Gleiche Farben, gleiche Schrift, gleiche Regeln für Kanariengelb und Lachsrot. Am Desktop zählen Übersicht und viele Zeilen auf einmal, deshalb ist alles dichter und für Maus und Tastatur gebaut. Werte und Klassen stehen in `web/src/styles.css`.

### Rahmen
- **Navigation** links, 196 px: Sammlung, Decks, Umstecken, Lagerorte, Protokoll. Gewählt wie in der App: Kanarien-Container mit gelbem Icon.
- **Sammlung** füllt die ganze Breite: Filterleiste (252 px, ausblendbar), Tabelle, Kartendetail als Seitenleiste rechts (380 px). Die Tabelle bleibt neben dem Kartendetail bedienbar.
- **Andere Seiten** stehen mittig mit höchstens 1.180 px, reine Listen 900 px, die Deck-Übersicht 1.500 px.

### Breiten
Die Seite richtet sich nach dem Fenster, Tabelle und Auswertung nach ihrem eigenen Platz (Container Queries), weil Filter und Kartendetail ihn verändern.

| Fenster bis | Änderung |
|---|---|
| 1.360 px | Navigation nur mit Icons (64 px), Kartendetail 350 px, Deckliste einspaltig |
| 1.100 px | Kartendetail liegt über der Seite |
| 860 px | Filter über der Tabelle, Suchfeld über die ganze Breite |
| 620 px | Navigation unten, Tabelle mit Anzahl, Bild, Name und Preis |

Die Tabelle lässt bei wenig Platz Spalten weg, statt sie zu quetschen. Anzahl, Bild, Name, Preis und Stift bleiben immer. Die Auswertung zeigt drei, zwei oder eine Kachel je Zeile.

### Schrift
Grundgröße 15 px statt 16, Nebeninfo 0,84 rem. Größen stehen in `rem`, damit die Schriftgröße des Browsers gilt. Titel auch hier mit Breite 90 %, Tabellenziffern überall.

### Tabelle
Zeilen 44 px hoch mit Haarlinien, Kopfzeile bleibt beim Scrollen stehen, die sortierte Spalte ist Kanariengelb. Vorne steht das Auswahlkästchen, dann die Anzahl-Zelle in fester Spalte. Ausgewählte Zeilen liegen auf dem Kanarien-Container. Der Name öffnet das Kartendetail und gilt als Ziel für die ganze Zeile, der Stift bearbeitet. Wird es eng, kürzt die Zeile den Namen und nie das Vorgemerkte.

### Dialoge
Bearbeiten geschieht im Dialog, 440 px breit, mit Suche oder Liste 680 px. Radius 16 px, Rahmen in Konturfarbe, abgedunkelter Hintergrund, kein Schatten. Unten steht rechts die eine Hauptaktion in Kanariengelb, links das Löschen als Textknopf in Lachsrot. Eine gefüllte lachsrote Schaltfläche gibt es nur in der Rückfrage vor dem Löschen oder Verwerfen. Fehler stehen über den Schaltflächen, der Dialog bleibt offen.

### Vorgemerktes
Himmelblau, weil noch nichts gebucht ist. Solange etwas vorgemerkt ist, steht unten eine Leiste mit der Zahl in Kanariengelb und „Übersicht und buchen …“. In der Übersicht stehen Zeilen mit Problem zuerst, mit Grund in Lachsrot und der Lösung daneben.

### Maus und Tastatur
- Hover hebt um eine Flächenstufe an, ohne Schatten oder Bewegung.
- Der Tastaturfokus ist ein 2 px breiter Rahmen in Kanariengelb und immer sichtbar.
- Nichts ist nur per Hover erreichbar. Die Manakurve zeigt ihre Werte auch bei Tastaturfokus, das Kreisdiagramm in der Legende.
- Reine Icon-Schaltflächen haben immer eine Beschriftung (`aria-label`).

## Do's and Don'ts

### Do:
- **Do** jede Kartenliste mit der Anzahl-Zelle in der 30-dp-Spalte beginnen, auch wenn die Anzahl 1 ist.
- **Do** Zustand über die Füllung der Anzahl-Zelle zeigen (voll, getönt gerahmt, rot gerahmt) statt über Text.
- **Do** Kanariengelb (#E9C46A) für Summen, Auswahl und die eine Hauptaktion verwenden.
- **Do** Zeilen mit 1-dp-Haarlinien (#262A33) trennen und Tiefe über Flächenstufen zeigen.
- **Do** Artwork als `art_crop` im Verhältnis 1,37 mit 6 dp Radius zeigen.
- **Do** im Web dieselben Farbwerte wie die App verwenden, als Variablen in `styles.css`.
- **Do** nur Theme-Schriftstile nutzen; Tabellenziffern sind darin schon gesetzt.

### Don't:
- **Don't** Lachsrot (#F08A72) für etwas anderes als Fehlendes oder Fehler verwenden.
- **Don't** Mana-Farben als Oberflächen- oder Akzentfarbe einsetzen.
- **Don't** Schatten auf Listen, Kacheln oder Kästen legen.
- **Don't** die Standardzeile „Name, darunter graue Punkt-Zeile“ ohne Anzahl-Spalte bauen.
- **Don't** einen Hellmodus oder dynamische Farben (Material You) einführen.
- **Don't** feste `sp`-Werte oder eine zweite Schriftfamilie einführen.
- **Don't** gefüllte oder fremde Icon-Sets neben die Strich-Icons stellen, wo es ein eigenes Symbol gibt.
