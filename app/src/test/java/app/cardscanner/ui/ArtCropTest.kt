package app.cardscanner.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ArtCropTest {
    @Test
    fun `Kartenbild wird zum Artwork`() {
        assertEquals(
            "https://cards.scryfall.io/art_crop/front/6/d/6da0.jpg?1562",
            artCrop("https://cards.scryfall.io/normal/front/6/d/6da0.jpg?1562"),
        )
        assertEquals(
            "https://cards.scryfall.io/art_crop/back/1/2/12.jpg?9",
            artCrop("https://cards.scryfall.io/png/back/1/2/12.png?9"),
        )
        assertNull(artCrop(null))
    }
}
