package app.cardscanner.ui

import app.cardscanner.data.CardInfo
import app.cardscanner.data.DeckLine
import app.cardscanner.data.Section
import org.junit.Assert.assertEquals
import org.junit.Test

class DeckAnalysisTest {

    private fun line(cost: String) = DeckLine("o", Section.DECK, 1, null, false, "X", cost, "", 2, "WU", "Creature", false, null)

    private fun card(colors: String) = CardInfo("o", "X", null, "", "", 2, colors, colors, "Creature", "", null)

    @Test
    fun `Farbe einer Karte fuer die Manakurve`() {
        assertEquals("U", colorKey(line("{1}{U}"), card("U")))
        assertEquals("M", colorKey(line("{W}{U}"), card("WU")))
        assertEquals("C", colorKey(line("{3}"), card("C")))
        // Ohne Kartendaten aus den Kosten, Hybrid zählt für beide Farben.
        assertEquals("M", colorKey(line("{1}{G/W}"), null))
        assertEquals("R", colorKey(line("{R}"), null))
    }

    @Test
    fun `Untertypen beider Seiten, jeder einmal`() {
        assertEquals(listOf("Human", "Warrior", "Ally"), subtypes("Legendary Creature — Human Warrior Ally"))
        assertEquals(listOf("Human", "Avatar", "Ally"), subtypes("Legendary Creature — Human Avatar Ally // Legendary Creature — Avatar Ally"))
        assertEquals(emptyList<String>(), subtypes("Instant"))
    }
}
