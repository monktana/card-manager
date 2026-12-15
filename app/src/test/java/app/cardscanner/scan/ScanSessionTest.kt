package app.cardscanner.scan

import app.cardscanner.ScryfallCard
import app.cardscanner.data.CollectionRepository.Target
import app.cardscanner.data.Container
import app.cardscanner.data.LocationKind
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ScanSessionTest {

    private fun card(id: String) = ScryfallCard(id, "o-$id", "Karte $id", null, "tst", "Test", "1", "en", null)

    private val a = card("a")
    private val b = card("b")
    private val empty = ScanSession(Target(LocationKind.BULK, "Box 1"), "Bulk: Box 1", foil = false, replaceDeck = false)

    private fun ScanSession.counts() = cards.map { it.key to it.count }

    @Test
    fun `neuer Scan kommt nach oben`() {
        val s = empty.add(a, false, false).add(b, false, false).add(a, false, false)
        assertEquals(listOf("a|false|false" to 2, "b|false|false" to 1), s.counts())
        assertEquals(3, s.total)
    }

    @Test
    fun `plus und minus aendern die Reihenfolge nicht, bei null verschwindet die Karte`() {
        val s = empty.add(a, false, false).add(b, false, false)
        assertEquals(listOf("b|false|false" to 1, "a|false|false" to 2), s.change("a|false|false", 1).counts())
        assertEquals(listOf("a|false|false" to 1), s.change("b|false|false", -1).counts())
    }

    @Test
    fun `Foil umschalten behaelt die Position`() {
        val s = empty.add(a, false, false).add(a, false, false).add(b, false, false).toggleFoil("a|false|false")
        assertEquals(listOf("b|false|false" to 1, "a|true|false" to 2), s.counts())
    }

    @Test
    fun `Foil umschalten in eine schon gescannte Variante fuehrt zusammen`() {
        val s = empty.add(a, true, false).add(a, false, false).toggleFoil("a|false|false")
        assertEquals(listOf("a|true|false" to 2), s.counts())
    }

    @Test
    fun `Sitzung uebersteht Speichern und Laden`() {
        val s = empty.copy(proxy = true, replaceDeck = true).add(a, false, true).add(b, true, false)
        assertEquals(s, ScanSession.fromJson(s.toJson()))
        val inventory = empty.copy(
            target = Target(LocationKind.DECK, "aang"), replaceDeck = true,
            rest = Target(LocationKind.BULK, "Ordner 2", Container.FOLDER), restLabel = "Bulk: Ordner 2",
        ).add(a, false, false)
        assertEquals(inventory, ScanSession.fromJson(inventory.toJson()))
    }

    @Test
    fun `Sitzung ohne Lagerort aus alter Version wird nicht uebernommen`() {
        val old = empty.toJson().replace(Regex("\"target\":\\{[^}]*\\}"), "\"target\":null")
        assertTrue(runCatching { ScanSession.fromJson(old) }.isFailure)
    }

    @Test
    fun `Upload enthaelt Ziel, Inventur und Karten in Scan-Reihenfolge`() {
        val s = empty.copy(
            target = Target(LocationKind.DECK, "aang"), replaceDeck = true, rest = Target(LocationKind.BULK, "Box 1", Container.BOX),
        ).add(a, false, false).add(b, true, false).add(a, false, false)
        val upload = s.toUpload("id-1")
        assertEquals("id-1", upload.id)
        assertEquals(3, upload.cards)
        val body = upload.body
        assertEquals("deck", body.getJSONObject("lagerort").getString("art"))
        assertEquals(true, body.getBoolean("ersetzen"))
        assertEquals("box", body.getJSONObject("rest_nach").getString("behaelter"))
        val cards = body.getJSONArray("karten")
        assertEquals("b", cards.getJSONObject(0).getJSONObject("druck").getString("scryfall_id"))
        assertEquals(2, cards.getJSONObject(1).getInt("anzahl"))
        assertEquals("o-a", cards.getJSONObject(1).getJSONObject("druck").getString("oracle_id"))
    }
}
