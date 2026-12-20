package app.cardscanner.ui

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ManaSymbolsTest {

    @Test
    fun `nur Zahlen und Variablen werden selbst gezeichnet`() {
        listOf("0", "1", "16", "X", "Y", "Z").forEach { assertTrue(it, ManaSymbols.isDrawn(it)) }
        listOf("W", "C", "T", "2/W", "W/P", "½", "∞", "100", "CHAOS").forEach { assertFalse(it, ManaSymbols.isDrawn(it)) }
    }
}
