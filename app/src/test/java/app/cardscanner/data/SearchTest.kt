package app.cardscanner.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SearchTest {

    @Test
    fun `normalisiert Akzente, Apostrophe und Sonderzeichen`() {
        assertEquals("dain ironfoot", Search.normalize("Dáin Ironfoot"))
        assertEquals("aangs journey", Search.normalize("Aang's Journey"))
        assertEquals("aether vial", Search.normalize("Æther Vial"))
        assertEquals("eisenfuss", Search.normalize("Eisenfuß"))
        assertEquals("fire ice", Search.normalize("Fire // Ice"))
        assertEquals(listOf("aangs", "journey"), Search.words("  aang’s   Journey "))
    }

    @Test
    fun `Editierdistanz zaehlt Vertauschen als einen Fehler`() {
        assertEquals(0, Search.distance("dain", "dain"))
        assertEquals(1, Search.distance("dian", "dain"))
        assertEquals(1, Search.distance("rhystik", "rhystic"))
        assertEquals(1, Search.distance("smotering", "smothering"))
    }

    @Test
    fun `aehnliche Namen`() {
        val texts = listOf("Rhystic Study", "Smothering Tithe")
        assertTrue(Search.similar(texts, "rhystik"))
        assertTrue(Search.similar(texts, "smotering"))
        assertTrue(Search.similar(texts, "rhys"))       // Anfang genau
        assertTrue(Search.similar(texts, "rhyz"))       // Anfang mit einem Fehler
        assertFalse(Search.similar(texts, "sol"))       // kurze Wörter müssen stimmen
        assertFalse(Search.similar(texts, "counterspell"))
    }
}
