# Jedes Exemplar hat einen Lagerort

Bisher war „ohne Lagerort“ das Standardziel für Karten aus Tausch, Inventur und gelöschten Lagerorten, als Zwischenablage bis zum Einsortieren. In der Praxis blieben die Karten dort liegen, und niemand wusste, wo sie physisch waren. Deshalb hat jetzt jedes Exemplar einen Lagerort. Bei einem Tausch geht die alte Karte in den Bulk-Lagerort, aus dem die neue kommt (beim Tausch werden die beiden physisch vertauscht). Ohne einen solchen Lagerort nennt Claude ein Bulk-Ziel, nachdem es den Nutzer gefragt hat. Bei Inventur, Löschen eines Lagerorts, Scan und Import ist ein Ziel Pflicht.

## Considered Options

- **Fester Bulk-Lagerort „Unsortiert“:** Damit gäbe es denselben Zustand nur unter neuem Namen.
- **Alte Karte bleibt bis zum Abhaken im Deck:** Dann stimmen Deckliste und Lagerort nicht mehr überein, und genau das soll der Tausch verhindern.

## Consequences

- Der Server nimmt keine neuen Einträge ohne Lagerort mehr an. Die Spalte `location_id` wird erst auf `NOT NULL` umgestellt, wenn der Altbestand einsortiert ist. Bis dahin zeigen App und MCP diese Einträge weiter als „Ohne Lagerort“.
- Ein Deck-Lagerort entsteht in der App nur zusammen mit einem Commander, damit jede Deck-Kachel ein Bild hat.
