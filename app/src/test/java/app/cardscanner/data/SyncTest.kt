package app.cardscanner.data

import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class SyncTest {

    @get:Rule
    val folder = TemporaryFolder()

    private fun upload(id: String) = ScanUpload(id, "Bulk: Box 1", 1, JSONObject().put("karten", id))

    @Test
    fun `Flugmodus - die Sitzung wartet und kommt danach genau einmal an`() = runBlocking {
        val outbox = Outbox(folder.newFile("outbox.json").also { it.delete() })
        outbox.add(upload("s1"))
        val sent = mutableListOf<String>()
        var online = false
        val send: suspend (ScanUpload) -> Unit = {
            if (!online) throw ServerException("Keine Verbindung zum Server.", offline = true)
            sent += it.id
        }
        assertEquals("Keine Verbindung zum Server.", outbox.sendAll(send))
        assertEquals(listOf("s1"), outbox.all().map { it.id })
        online = true
        assertNull(outbox.sendAll(send))
        assertNull(outbox.sendAll(send))
        assertEquals(listOf("s1"), sent)
        assertEquals(emptyList<ScanUpload>(), outbox.all())
    }

    @Test
    fun `abgelehnte Sitzung blockiert die naechste nicht`() = runBlocking {
        val outbox = Outbox(folder.newFile("outbox.json").also { it.delete() })
        outbox.add(upload("kaputt"))
        outbox.add(upload("gut"))
        val sent = mutableListOf<String>()
        outbox.sendAll {
            if (it.id == "kaputt") throw ServerException("Ersetzen geht nur bei einem Deck.", status = 400)
            sent += it.id
        }
        assertEquals(listOf("gut"), sent)
        assertEquals(listOf("kaputt" to "Ersetzen geht nur bei einem Deck."), outbox.all().map { it.id to it.error })
        outbox.sendAll { sent += it.id }
        assertEquals(listOf("gut"), sent)
    }

    @Test
    fun `Warteschlange uebersteht einen Neustart`() {
        val file = folder.newFile("outbox.json").also { it.delete() }
        Outbox(file).add(upload("s1"))
        assertEquals(upload("s1").toJson().toString(), Outbox(file).all().single().toJson().toString())
    }

    @Test
    fun `kaputte Warteschlange wird beiseitegelegt statt geleert`() {
        val file = folder.newFile("outbox.json").apply { writeText("{kaputt") }
        assertEquals(emptyList<ScanUpload>(), Outbox(file).all())
        assertEquals(1, folder.root.listFiles()!!.count { it.name.startsWith("outbox.json.kaputt") })
    }

    @Test
    fun `Stand vom Server wird zur lokalen Kopie`() {
        val stand = JSONObject(
            """
            {"lagerorte": [{"id": 4, "art": "deck", "name": "aang", "behaelter": null, "anzeigename": "Aang, at the Crossroads",
                            "bilder": ["https://img/a.jpg", "https://img/b.jpg"]},
                           {"id": 5, "art": "bulk", "name": "Ordner 1", "behaelter": "ordner"}],
             "eintraege": [{"id": 9, "scryfall_id": "s", "oracle_id": "o", "name": "Forest", "printed_name": null,
                            "set_code": "fdn", "set_name": "Foundations", "collector_number": "280", "lang": "en",
                            "image_url": null, "foil": false, "proxy": true, "lagerort_id": 4, "anzahl": 3,
                            "hinzugefuegt": "2026-11-29T13:33:11.351Z"},
                           {"id": 10, "scryfall_id": "t", "oracle_id": "o", "name": "Forest", "printed_name": "Wald",
                            "set_code": "fdn", "set_name": "Foundations", "collector_number": "281", "lang": "de",
                            "image_url": "u", "foil": true, "proxy": false, "lagerort_id": null, "anzahl": 1,
                            "hinzugefuegt": "2026-12-12T10:00:00+00:00"}],
             "umstecken": [{"nummer": 1, "deck": "aang", "karte": "Forest", "anzahl": 2, "druck": "FDN 280 en",
                            "von": "Bulk: Box 1", "nach": "Deck: aang", "foil": true}]}
            """,
        )
        val snapshot = Snapshot.parse(stand)
        val (deck, folder) = snapshot.locations
        assertEquals(
            StorageLocation(4, LocationKind.DECK, "aang", null, "Aang, at the Crossroads", "https://img/a.jpg\nhttps://img/b.jpg"),
            deck,
        )
        assertEquals(listOf("https://img/a.jpg", "https://img/b.jpg"), deck.imageList)
        assertEquals(listOf("Deck: Aang, at the Crossroads", "Deck: aang"), listOf(deck.label, deck.technicalLabel))
        assertEquals(StorageLocation(5, LocationKind.BULK, "Ordner 1", Container.FOLDER), folder)
        val (first, second) = snapshot.entries
        assertEquals(listOf(9L, 4L, 3, true), listOf(first.id, first.locationId, first.quantity, first.proxy))
        assertEquals(java.time.Instant.parse("2026-11-29T13:33:11.351Z").toEpochMilli(), first.addedAt)
        assertEquals(listOf(null, "Wald", "u"), listOf(second.locationId, second.printedName, second.imageUrl))
        assertNull(first.printedName)
        assertEquals(OpenMove(1, "aang", "Forest", 2, "FDN 280 en", "Bulk: Box 1", "Deck: aang", foil = true, proxy = false), snapshot.moves.single())
    }
}
