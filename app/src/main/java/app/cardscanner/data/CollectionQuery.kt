package app.cardscanner.data

/** Ein Eintrag mit Lagerort und Kartendaten, so wie die Sammlung ihn filtert und anzeigt. */
data class CollectionItem(
    val entry: CollectionEntry,
    val location: StorageLocation?,
    val card: CardInfo?,
) {
    /** Frei ist, was in keinem Deck steckt. */
    val free: Boolean get() = location?.kind != LocationKind.DECK

    /** Wert ohne Proxies; ohne Preis 0. */
    val value: Double get() = if (entry.proxy) 0.0 else (entry.price ?: 0.0) * entry.quantity

    val groupKey: String get() = entry.oracleId ?: entry.name
}

/** Alle Einträge einer Karte, für die Ansicht „nach Karte“. */
data class CardGroup(val key: String, val items: List<CollectionItem>) {
    val first get() = items.first()
    val card get() = first.card
    val name get() = card?.name ?: first.entry.name
    val nameDe get() = card?.nameDe ?: items.firstNotNullOfOrNull { it.entry.printedName }
    val quantity get() = items.sumOf { it.entry.quantity }
    val value get() = items.sumOf { it.value }
    val freeQuantity get() = items.filter { it.free }.sumOf { it.entry.quantity }
}

enum class ColorMode(val label: String) { EXACT("genau"), INCLUDES("enthält"), AT_MOST("höchstens") }

enum class TriState(val label: String) { ANY("egal"), YES("ja"), NO("nein") }

enum class SortOrder(val label: String, val descendingByDefault: Boolean) {
    NAME("Name", false),
    MANA_VALUE("Manawert", false),
    PRICE("Preis", true),
    ADDED("Zuletzt hinzugefügt", true),
    SET("Set", false),
}

/** Seltenheiten in der Reihenfolge von Scryfall, mit Anzeigenamen. */
val RARITIES = linkedMapOf(
    "common" to "Common", "uncommon" to "Uncommon", "rare" to "Rare", "mythic" to "Mythic",
    "special" to "Special", "bonus" to "Bonus",
)

/** Alle Filter werden mit UND verknüpft. Leere Felder filtern nicht. */
data class CollectionFilter(
    /** Schnellsuche: Name EN/DE, Set, Lagerort; jedes Wort muss vorkommen. */
    val text: String = "",
    val oracleText: String = "",
    /** Aus W, U, B, R, G; „C“ allein heißt farblos. */
    val colors: Set<Char> = emptySet(),
    val colorMode: ColorMode = ColorMode.INCLUDES,
    /** Farbidentität statt Farbe. */
    val identity: Boolean = false,
    /** Typzeile (englisch), z. B. „Legendary Dwarf“; jedes Wort muss vorkommen. */
    val type: String = "",
    val manaMin: Int? = null,
    val manaMax: Int? = null,
    val rarities: Set<String> = emptySet(),
    /** Set-Code oder Teil des Set-Namens. */
    val set: String = "",
    /** Lagerort-IDs; [NO_LOCATION] steht für „ohne Lagerort“. */
    val locations: Set<Long> = emptySet(),
    val freeOnly: Boolean = false,
    val foil: TriState = TriState.ANY,
    val proxy: TriState = TriState.ANY,
    val languages: Set<String> = emptySet(),
    val priceMin: Double? = null,
    val priceMax: Double? = null,
) {
    /** Wie viele Filter außer der Schnellsuche gesetzt sind. */
    val activeCount: Int
        get() = listOf(
            oracleText.isNotBlank(), colors.isNotEmpty(), type.isNotBlank(), manaMin != null || manaMax != null,
            rarities.isNotEmpty(), set.isNotBlank(), locations.isNotEmpty(), freeOnly, foil != TriState.ANY,
            proxy != TriState.ANY, languages.isNotEmpty(), priceMin != null || priceMax != null,
        ).count { it }

    fun matches(item: CollectionItem): Boolean {
        val e = item.entry
        val card = item.card
        if (!words(text).all { w -> listOfNotNull(e.name, e.printedName, card?.nameDe, e.setCode, e.setName, item.location?.name).any { it.contains(w, true) } }) return false
        if (oracleText.isNotBlank() && card == null) return false
        if (oracleText.isNotBlank() && listOfNotNull(card!!.text, card.textDe).none { it.contains(oracleText.trim(), true) }) return false
        if (colors.isNotEmpty() && (card == null || !colorsMatch(if (identity) card.colorIdentity else card.colors))) return false
        if (type.isNotBlank() && (card == null || !words(type).all { card.type.contains(it, true) })) return false
        if (manaMin != null && (card == null || card.manaValue < manaMin)) return false
        if (manaMax != null && (card == null || card.manaValue > manaMax)) return false
        if (rarities.isNotEmpty() && e.rarity !in rarities) return false
        if (set.isNotBlank() && !e.setCode.equals(set.trim(), true) && !e.setName.contains(set.trim(), true)) return false
        if (locations.isNotEmpty() && (e.locationId ?: NO_LOCATION) !in locations) return false
        if (freeOnly && !item.free) return false
        if (!foil.allows(e.foil) || !proxy.allows(e.proxy)) return false
        if (languages.isNotEmpty() && e.lang !in languages) return false
        if (priceMin != null && (e.price == null || e.price < priceMin)) return false
        if (priceMax != null && (e.price == null || e.price > priceMax)) return false
        return true
    }

    private fun colorsMatch(cardColors: String): Boolean {
        val have = cardColors.filter { it in "WUBRG" }.toSet()
        if (colors == setOf('C')) return have.isEmpty()
        val want = colors - 'C'
        return when (colorMode) {
            ColorMode.EXACT -> have == want
            ColorMode.INCLUDES -> have.containsAll(want)
            ColorMode.AT_MOST -> want.containsAll(have)
        }
    }

    companion object {
        const val NO_LOCATION = -1L

        private fun words(text: String) = text.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }

        private fun TriState.allows(value: Boolean) = this == TriState.ANY || (this == TriState.YES) == value
    }
}

object CollectionQuery {

    fun items(entries: List<EntryWithLocation>, cards: Map<String, CardInfo>): List<CollectionItem> =
        entries.map { CollectionItem(it.entry, it.location, it.entry.oracleId?.let(cards::get)) }

    fun sortEntries(items: List<CollectionItem>, order: SortOrder, descending: Boolean): List<CollectionItem> {
        val comparator: Comparator<CollectionItem> = when (order) {
            SortOrder.NAME -> compareBy(String.CASE_INSENSITIVE_ORDER) { it.entry.name }
            SortOrder.MANA_VALUE -> compareBy { it.card?.manaValue ?: Int.MAX_VALUE }
            SortOrder.PRICE -> compareBy { it.entry.price ?: -1.0 }
            SortOrder.ADDED -> compareBy { it.entry.addedAt }
            SortOrder.SET -> compareBy<CollectionItem> { it.entry.setCode }.thenBy(NUMBER) { it.entry.collectorNumber }
        }
        return items.sortedWith(direction(comparator, descending).thenBy(String.CASE_INSENSITIVE_ORDER) { it.entry.name })
    }

    /** Nach Karte gruppiert. Preis: teuerstes Exemplar; zuletzt hinzugefügt: neuestes Exemplar. */
    fun groups(items: List<CollectionItem>, order: SortOrder, descending: Boolean): List<CardGroup> {
        val groups = items.groupBy { it.groupKey }.map { (key, list) -> CardGroup(key, sortEntries(list, SortOrder.SET, false)) }
        val comparator: Comparator<CardGroup> = when (order) {
            SortOrder.NAME -> compareBy(String.CASE_INSENSITIVE_ORDER) { it.name }
            SortOrder.MANA_VALUE -> compareBy { it.card?.manaValue ?: Int.MAX_VALUE }
            SortOrder.PRICE -> compareBy { g -> g.items.maxOf { it.entry.price ?: -1.0 } }
            SortOrder.ADDED -> compareBy { g -> g.items.maxOf { it.entry.addedAt } }
            SortOrder.SET -> compareBy<CardGroup> { it.first.entry.setCode }.thenBy(NUMBER) { it.first.entry.collectorNumber }
        }
        return groups.sortedWith(direction(comparator, descending).thenBy(String.CASE_INSENSITIVE_ORDER) { it.name })
    }

    private fun <T> direction(c: Comparator<T>, descending: Boolean) = if (descending) c.reversed() else c

    /** Sammlernummern wie „12“, „12a“, „★3“ in natürlicher Reihenfolge. */
    private val NUMBER = Comparator<String> { a, b ->
        val na = a.takeWhile(Char::isDigit).toIntOrNull()
        val nb = b.takeWhile(Char::isDigit).toIntOrNull()
        if (na != null && nb != null && na != nb) na.compareTo(nb) else a.compareTo(b)
    }
}
