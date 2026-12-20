package app.cardscanner.data

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DeckTest {

    private fun line(name: String, bereich: String, anzahl: Int, mv: Int, haupttyp: String, land: Boolean = false, kategorie: String? = null) =
        JSONObject()
            .put("oracle_id", "o-$name").put("bereich", bereich).put("anzahl", anzahl)
            .put("kategorie", kategorie ?: JSONObject.NULL).put("als_proxy_geplant", false)
            .put("name", name).put("kosten", "").put("typ", haupttyp).put("manawert", mv)
            .put("farbidentitaet", "G").put("haupttyp", haupttyp).put("land", land)
            .put("bild", if (land) JSONObject.NULL else "https://example/$name.jpg")

    private val json = JSONObject(
        """
        {"id": 3, "name": "aang", "gebaut": true, "lagerort_id": 7, "karten": 98,
         "hinweise": ["Das Deck hat 98 statt 100 Karten."], "notizen": "## Spielplan\nRampen.",
         "zeilen": [],
         "fehlende_karten": [{"name": "Sol Ring", "fehlt": 2, "umzustecken": 1,
                              "liegt_in": [{"anzahl": 1, "lagerort": "Bulk: Box 1", "druck": "C21 263 en", "eur": 1.2},
                                           {"anzahl": 1, "lagerort": "Bulk: Box 1", "druck": "C20 252 en", "foil": true},
                                           {"anzahl": 1, "lagerort": "Bulk: Ordner 1", "druck": "LTC 284 en"}], "zu_beschaffen": 1,
                              "nur_in_anderen_decks": ["Deck: azula", "Deck: neu"]}],
         "ueberzaehlig_im_lagerort": [{"name": "Forest", "anzahl": 1}],
         "geplante_tausche": [{"nummer": 5, "raus": "Opt", "rein": "Ponder", "anzahl": 1, "grund": null,
                               "jetzt_möglich": false, "zu_beschaffen": 1}],
         "umstecken": [{"nummer": 1, "deck": "aang", "karte": "Forest", "anzahl": 1, "druck": "FDN 280 en",
                        "von": "Bulk: Box 1", "nach": "Deck: aang", "proxy": true}],
         "auswertung": {"karten": 98, "lands": 37, "nichtlands": 61, "durchschnittlicher_manawert": 3.1,
                        "manakurve": {}, "kartentypen": {"Instant": 10, "Land": 37, "Creature": 30},
                        "kategorien": {"ohne Kategorie": 98},
                        "farben": {"Farblos": {"farbsymbole": 0, "lands": 3, "nichtland_quellen": []},
                                   "Weiß": {"farbsymbole": 12, "lands": 14, "nichtland_quellen": ["Arcane Signet"]}},
                        "lands_ohne_eigenes_mana": [], "mehrseitige_karten": [], "hinweise": ["Manawert: …"],
                        "token": [{"token": "Elf Warrior", "staerke": "1/1", "farben": "G", "typ": "Token Creature — Elf Warrior",
                                   "text": "", "karten": ["Llanowar Elves"], "bild": "https://example/elf.jpg"}]},
         "protokoll": [{"wann": "2026-12-12T10:00:00+00:00", "wer": "App", "was": "Forest rein."}]}
        """,
    ).apply {
        put(
            "zeilen",
            org.json.JSONArray()
                .put(line("Aang", "commander", 1, 5, "Creature"))
                .put(line("Forest", "deck", 30, 0, "Land", land = true))
                .put(line("Sol Ring", "deck", 1, 1, "Artifact", kategorie = "Ramp"))
                .put(line("Llanowar Elves", "deck", 1, 1, "Creature"))
                .put(line("Craterhoof Behemoth", "deck", 1, 8, "Creature"))
                .put(line("Opt", "kandidaten", 1, 1, "Instant")),
        )
    }

    @Test
    fun `Token und Manaquellen`() {
        val a = Deck.parse(json).analysis
        assertEquals(listOf(DeckToken("Elf Warrior", "1/1", "G", "Token Creature — Elf Warrior", "", listOf("Llanowar Elves"), "https://example/elf.jpg")), a.tokens)
        assertEquals(15, a.colors.first { it.name == "Weiß" }.sources)
    }

    @Test
    fun `Antwort des Servers wird gelesen`() {
        val deck = Deck.parse(json)
        assertEquals("aang", deck.name)
        assertTrue(deck.built)
        assertEquals(98, deck.cardCount)
        assertEquals("## Spielplan\nRampen.", deck.notes)
        assertEquals(listOf("Aang"), deck.commanders.map { it.name })
        assertEquals(Section.CANDIDATES, deck.lines.last().section)
        assertNull(deck.lines[0].category)
        assertEquals("Ramp", deck.lines[2].category)
        assertNull(deck.lines[1].image)

        val missing = deck.missing.single()
        assertEquals(1, missing.toMove)
        assertEquals(listOf("Bulk: Box 1", "Bulk: Ordner 1"), missing.lying)
        assertEquals(listOf("Fire Lord Azula", "neu"), missing.otherDeckNames(listOf(deck, deck.copy(name = "azula", displayName = "Fire Lord Azula"))))
        assertEquals(1, deck.toBuy)
        assertEquals(listOf("Forest" to 1), deck.surplus)
        assertFalse(deck.plannedSwaps.single().possibleNow)
        assertNull(deck.plannedSwaps.single().reason)
        assertTrue(deck.moves.single().proxy)
        assertEquals("App", deck.log.single().author)
    }

    @Test
    fun `Auswertung sortiert Kartentypen nach Anzahl und Farben fest`() {
        val analysis = Deck.parse(json).analysis
        assertEquals(listOf("Land", "Creature", "Instant"), analysis.types.map { it.first })
        assertEquals(listOf("Weiß", "Farblos"), analysis.colors.map { it.name })
        assertEquals(listOf("Arcane Signet"), analysis.colors[0].nonlandSources)
        assertEquals(3.1, analysis.averageManaValue, 0.0)
    }

    @Test
    fun `Manakurve ohne Lands und Kandidaten, ab 7 zusammengefasst`() {
        val curve = Deck.parse(json).curve
        assertEquals(listOf(1, 5, 7), curve.keys.toList())
        assertEquals(mapOf("Artifact" to 1, "Creature" to 1), curve[1])
        assertEquals(mapOf("Creature" to 1), curve[7])
    }

    @Test
    fun `unverstaendliche Kopie wird ausgelassen`() {
        assertNull(Deck.parseOrNull("""{"id": 1}"""))
        assertEquals("aang", Deck.parseOrNull(json.toString())?.name)
    }
}
