package app.cardscanner.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CollectionQueryTest {

    private val deck = StorageLocation(1, LocationKind.DECK, "zwerge")
    private val box = StorageLocation(2, LocationKind.BULK, "Box 1")

    private fun card(oid: String, name: String, colors: String, identity: String = colors, type: String = "Instant", mv: Int = 2, de: String? = null) =
        CardInfo(oid, name, de, "", type, mv, colors, identity, "Instant", "Draw a card.", de?.let { "Ziehe eine Karte." })

    private fun item(
        id: Long, oid: String, name: String, card: CardInfo?, location: StorageLocation? = null, price: Double? = null,
        quantity: Int = 1, proxy: Boolean = false, foil: Boolean = false, lang: String = "en", set: String = "tst",
        number: String = "1", added: Long = id, rarity: String = "rare",
    ) = CollectionItem(
        CollectionEntry(
            id, "s$id", oid, name, null, set, "Test Set", number, lang, null, foil, proxy, location?.id, quantity,
            added, added, rarity, price,
        ),
        location, card,
    )

    private val boros = card("boros", "Boros Charm", "RW")
    private val ring = card("ring", "Sol Ring", "C", type = "Artifact", mv = 1)
    private val dain = card("dain", "Dáin Ironfoot", "R", type = "Legendary Creature — Dwarf Warrior", mv = 3, de = "Dáin Eisenfuß")
    private val signet = card("signet", "Boros Signet", "C", identity = "RW", type = "Artifact", mv = 2)

    private val items = listOf(
        item(1, "boros", "Boros Charm", boros, box, price = 1.0, foil = true, number = "10"),
        item(2, "ring", "Sol Ring", ring, deck, price = 1.5, quantity = 2, number = "2"),
        item(3, "ring", "Sol Ring", ring, null, price = 1.5, proxy = true, number = "2"),
        item(4, "dain", "Dáin Ironfoot", dain, deck, price = 2.5, lang = "de", rarity = "mythic"),
        item(5, "signet", "Boros Signet", signet, box, price = null),
    )

    private fun names(filter: CollectionFilter) = items.filter(filter::matches).map { it.entry.id }

    @Test
    fun `Schnellsuche findet deutsche Namen und Lagerorte`() {
        assertEquals(listOf(4L), names(CollectionFilter(text = "eisenfuß")))
        assertEquals(listOf(1L, 5L), names(CollectionFilter(text = "box")))
        assertEquals(listOf(1L, 5L), names(CollectionFilter(text = "boros box")))
    }

    @Test
    fun `Schnellsuche ignoriert Akzente und verzeiht Tippfehler nur auf Wunsch`() {
        assertEquals(listOf(4L), names(CollectionFilter(text = "Dain")))
        assertEquals(listOf(4L), names(CollectionFilter(text = "eisenfuss")))
        assertEquals(emptyList<Long>(), names(CollectionFilter(text = "Dian")))
        assertEquals(listOf(4L), names(CollectionFilter(text = "Dian", fuzzy = true)))
        assertEquals(listOf(2L, 3L), names(CollectionFilter(text = "sol rnig", fuzzy = true)))
    }

    @Test
    fun `Farben genau, enthaelt, hoechstens und Identitaet`() {
        assertEquals(listOf(1L), names(CollectionFilter(colors = setOf('R', 'W'), colorMode = ColorMode.EXACT)))
        assertEquals(listOf(1L, 4L), names(CollectionFilter(colors = setOf('R'), colorMode = ColorMode.INCLUDES)))
        assertEquals(listOf(2L, 3L, 4L, 5L), names(CollectionFilter(colors = setOf('R'), colorMode = ColorMode.AT_MOST)))
        assertEquals(listOf(2L, 3L, 5L), names(CollectionFilter(colors = setOf('C'))))
        assertEquals(listOf(1L, 5L), names(CollectionFilter(colors = setOf('R', 'W'), colorMode = ColorMode.EXACT, identity = true)))
    }

    @Test
    fun `Typ, Manawert, Text und Seltenheit`() {
        assertEquals(listOf(4L), names(CollectionFilter(type = "legendary dwarf")))
        assertEquals(listOf(1L, 4L, 5L), names(CollectionFilter(manaMin = 2)))
        assertEquals(listOf(2L, 3L), names(CollectionFilter(manaMax = 1)))
        assertEquals(listOf(4L), names(CollectionFilter(oracleText = "ziehe")))
        assertEquals(listOf(4L), names(CollectionFilter(rarities = setOf("mythic"))))
    }

    @Test
    fun `Lagerort, frei, Foil, Proxy, Sprache, Preis`() {
        assertEquals(listOf(3L), names(CollectionFilter(locations = setOf(CollectionFilter.NO_LOCATION))))
        assertEquals(listOf(1L, 3L, 5L), names(CollectionFilter(freeOnly = true)))
        assertEquals(listOf(1L), names(CollectionFilter(foil = TriState.YES)))
        assertEquals(listOf(1L, 2L, 4L, 5L), names(CollectionFilter(proxy = TriState.NO)))
        assertEquals(listOf(4L), names(CollectionFilter(languages = setOf("de"))))
        assertEquals(listOf(2L, 3L, 4L), names(CollectionFilter(priceMin = 1.5)))
        assertEquals(listOf(1L), names(CollectionFilter(priceMax = 1.2)))
    }

    @Test
    fun `alle Filter zusammen mit UND`() {
        val f = CollectionFilter(colors = setOf('C'), proxy = TriState.NO, freeOnly = true)
        assertEquals(listOf(5L), names(f))
        assertEquals(3, f.activeCount)
        assertTrue(CollectionFilter().matches(items[0]))
        assertFalse(CollectionFilter(type = "Artifact").matches(item(9, "x", "Unbekannt", null)))
    }

    @Test
    fun `Wert ohne Proxies`() {
        assertEquals(1.0 + 3.0 + 2.5, items.sumOf { it.value }, 0.001)
    }

    @Test
    fun `Sortierung nach Preis, Manawert und Set`() {
        assertEquals(listOf(4L, 2L, 3L, 1L, 5L), CollectionQuery.sortEntries(items, SortOrder.PRICE, true).map { it.entry.id })
        assertEquals(listOf(2L, 3L, 1L, 5L, 4L), CollectionQuery.sortEntries(items, SortOrder.MANA_VALUE, false).map { it.entry.id })
        val bySet = CollectionQuery.sortEntries(items, SortOrder.SET, false).map { it.entry.collectorNumber }
        assertEquals(listOf("1", "1", "2", "2", "10"), bySet)
    }

    @Test
    fun `nach Karte gruppiert`() {
        val groups = CollectionQuery.groups(items, SortOrder.NAME, false)
        assertEquals(listOf("Boros Charm", "Boros Signet", "Dáin Ironfoot", "Sol Ring"), groups.map { it.name })
        val ring = groups.last()
        assertEquals(3, ring.quantity)
        assertEquals(3.0, ring.value, 0.001)
        assertEquals(1, ring.freeQuantity)
        assertEquals("Dáin Eisenfuß", groups[2].nameDe)
        assertEquals("Boros Signet", CollectionQuery.groups(items, SortOrder.ADDED, true).first().name)
    }

    private fun deck(name: String, built: Boolean, vararg lines: Pair<String, Section>) = Deck(
        id = name.hashCode().toLong(), name = name, displayName = name, ownDisplayName = false, built = built, locationId = null, cardCount = 0, hints = emptyList(),
        notes = "", surplus = emptyList(), missing = emptyList(), plannedSwaps = emptyList(), moves = emptyList(), log = emptyList(),
        analysis = DeckAnalysis(0, 0, 0.0, emptyList(), emptyList(), emptyList(), emptyList(), emptyList()),
        lines = lines.map { (oid, section) ->
            DeckLine(oid, section, 1, null, oid == "bolt", oid.replaceFirstChar(Char::uppercase), "", "", 1, "R", "Instant", false, "https://example/$oid.jpg")
        },
    )

    private val decks = listOf(
        deck("zwerge", true, "dain" to Section.COMMANDER, "ring" to Section.DECK, "bolt" to Section.DECK),
        deck("idee", false, "ring" to Section.CANDIDATES),
    )
    private val cards = listOf(boros, ring, dain, signet).associateBy { it.oracleId }

    @Test
    fun `Kartendetail mit Exemplaren und Decklisten`() {
        val detail = CardDetail.of("ring", items, cards, decks)!!
        assertEquals("Sol Ring", detail.name)
        assertEquals(listOf(2L, 3L), detail.copies.map { it.entry.id })
        assertEquals(3, detail.quantity)
        assertEquals(1, detail.freeQuantity)
        assertEquals(listOf("idee" to Section.CANDIDATES, "zwerge" to Section.DECK), detail.decks.map { it.deck to it.section })
    }

    @Test
    fun `Kartendetail ueber den Namen, etwa aus der Umsteck-Liste`() {
        assertEquals("dain", CardDetail.of("Dáin Ironfoot", items, cards, decks)!!.oracleId)
    }

    @Test
    fun `Karte nur auf einer Deckliste und unbekannte Karte`() {
        val bolt = CardDetail.of("bolt", items, cards, decks)!!
        assertTrue(bolt.copies.isEmpty())
        assertEquals("https://example/bolt.jpg", bolt.image)
        assertTrue(bolt.decks.single().proxyPlanned)
        assertEquals(null, CardDetail.of("Unbekannt", items, cards, decks))
    }
}
