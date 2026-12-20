package app.cardscanner.data

import androidx.room.withTransaction
import app.cardscanner.ScryfallCard
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.util.UUID

/** Wie aktuell die lokale Kopie ist und was noch zum Server muss. */
data class SyncStatus(
    /** Zeitpunkt des letzten Stands vom Server, null: noch nie geladen. */
    val loadedAt: Long? = null,
    val pending: List<ScanUpload> = emptyList(),
    /** Letzter Fehler beim Laden oder Senden. */
    val problem: String? = null,
)

/**
 * Die Sammlung. Führend ist der Server: Jede Änderung geht dorthin, die Antwort ersetzt die lokale Kopie.
 * Ohne Netz lässt sich die Kopie ansehen, aber nicht ändern. Scan-Sitzungen warten in der [outbox].
 */
class CollectionRepository(
    private val db: AppDatabase,
    private val server: ServerApi,
    private val outbox: Outbox,
    private val clock: () -> Long = System::currentTimeMillis,
    private val newKey: () -> String = { UUID.randomUUID().toString() },
) {
    private val dao = db.collectionDao()
    private val sending = Mutex()

    val entries: Flow<List<EntryWithLocation>> = dao.observeEntries()
    val locations: Flow<List<StorageLocation>> = dao.observeLocations()
    val locationStats: Flow<List<LocationStats>> = dao.observeLocationStats()
    val moves: Flow<List<OpenMove>> = dao.observeMoves()
    val cards: Flow<List<CardInfo>> = dao.observeCards()
    val decks: Flow<List<Deck>> = dao.observeDecks().map { records -> records.mapNotNull { Deck.parseOrNull(it.json) } }

    private val _status = MutableStateFlow(SyncStatus(pending = outbox.all()))
    val status: StateFlow<SyncStatus> = _status

    /** Schickt wartende Scans und holt den aktuellen Stand. */
    suspend fun refresh() {
        flush()
        try {
            apply(server.state())
            loadCards()
            loadDecks()
        } catch (e: ServerException) {
            _status.update { it.copy(problem = e.message) }
            throw e
        }
    }

    // --- Scans ---

    /** Legt eine abgeschlossene Sitzung in die Warteschlange. Gesendet wird sie mit [flush]. */
    fun enqueueScan(upload: ScanUpload) {
        outbox.add(upload)
        _status.update { it.copy(pending = outbox.all()) }
    }

    /**
     * Sendet die Warteschlange der Reihe nach. Ohne Netz bleibt alles liegen. Lehnt der Server eine
     * Sitzung ab, wird sie markiert und blockiert die übrigen nicht.
     */
    suspend fun flush() = sending.withLock {
        var sent = false
        val problem = outbox.sendAll { upload ->
            val response = server.change("/api/scan", upload.body, upload.id)
            apply(response.optJSONObject("stand") ?: throw ServerException("Antwort ohne Stand."))
            sent = true
            _status.update { it.copy(pending = outbox.all()) }
        }
        _status.update { it.copy(pending = outbox.all(), problem = problem ?: it.problem) }
        // Scans in ein gebautes Deck ändern die Deckliste mit.
        if (sent) reloadAfterChange()
    }

    /** Eine abgelehnte Sitzung noch einmal senden (z. B. nach einem Fix am Server). */
    suspend fun retry(upload: ScanUpload) {
        outbox.update(upload.copy(error = null))
        flush()
    }

    fun discard(upload: ScanUpload) {
        outbox.remove(upload.id)
        _status.update { it.copy(pending = outbox.all()) }
    }

    /** Von Hand hinzufügen: wie eine kleine Scan-Sitzung, die sofort gesendet wird, im Protokoll als „manuell“. */
    suspend fun addCopies(card: ScryfallCard, foil: Boolean, target: Target, count: Int, proxy: Boolean) {
        val body = scanBody(target, replace = false, listOf(ScanLine(card, foil, proxy, count))).put("herkunft", "manuell")
        change("/api/scan", body)
    }

    // --- Bearbeiten ---

    /** @param card neue Druckversion bei geänderter Sprache, sonst null */
    suspend fun saveEntry(entryId: Long, quantity: Int, foil: Boolean, proxy: Boolean, locationId: Long, card: ScryfallCard?) {
        val body = JSONObject()
            .put("id", entryId).put("anzahl", quantity).put("foil", foil).put("proxy", proxy)
            .put("lagerort_id", locationId)
        card?.let { body.put("druck", printing(it)) }
        change("/api/eintrag/aendern", body)
    }

    /** Verschiebt Exemplare mehrerer Einträge in einen Lagerort. Foil und Proxy bleiben. */
    suspend fun move(parts: Map<Long, Int>, locationId: Long) {
        val items = JSONArray(parts.map { (id, count) -> JSONObject().put("id", id).put("anzahl", count) })
        change("/api/verschieben", JSONObject().put("eintraege", items).put("lagerort_id", locationId))
    }

    suspend fun delete(entryIds: Collection<Long>) {
        change("/api/loeschen", JSONObject().put("ids", JSONArray(entryIds.toList())))
    }

    suspend fun checkOff(moveIds: Collection<Long>) {
        change("/api/umstecken/abhaken", JSONObject().put("ids", JSONArray(moveIds.toList())))
    }

    // --- Lagerorte ---

    sealed interface RenameResult {
        data object Done : RenameResult
        /** Es gibt schon einen Lagerort mit Art und Name; mit merge = true zusammenführen. */
        data class Conflict(val existing: StorageLocation) : RenameResult
        /** Der feste Lagerort „Proxies“ lässt sich weder umbenennen noch als Ziel verwenden. */
        data object Reserved : RenameResult
    }

    /** Bulk-Lagerort zu Name und Behälter; wird bei Bedarf auf dem Server angelegt. */
    suspend fun location(kind: LocationKind, name: String, container: Container? = null): Long {
        val trimmed = name.trim()
        locations.first().find { it.kind == kind && it.name == trimmed }?.let { return it.id }
        val body = JSONObject().put("art", Snapshot.artOf(kind)).put("name", trimmed)
        container?.let { body.put("behaelter", it.api) }
        return change("/api/lagerort/anlegen", body).getLong("lagerort_id")
    }

    /** Legt ein neues Deck mit einem oder zwei Commandern an. Gibt den neuen Lagerort zurück. */
    suspend fun createDeck(name: String, commanders: List<ScryfallCard>): StorageLocation {
        val list = JSONArray(
            commanders.map {
                JSONObject().put("oracle_id", it.oracleId ?: throw ServerException("${it.name} hat keine Oracle-ID."))
                    .put("name", it.name)
            },
        )
        val body = JSONObject().put("art", "deck").put("name", name.trim()).put("commander", list)
        val id = change("/api/lagerort/anlegen", body).getLong("lagerort_id")
        return locations.first().first { it.id == id }
    }

    /** Anzeigename eines Decks; leer oder null: wieder vom Commander. */
    suspend fun setDisplayName(deckId: Long, name: String?) {
        val value = name?.trim()?.ifEmpty { null }
        change("/api/deck/anzeigename", JSONObject().put("deck_id", deckId).put("anzeigename", value ?: JSONObject.NULL))
    }

    suspend fun renameLocation(
        id: Long, kind: LocationKind, name: String, merge: Boolean = false, container: Container? = null,
    ): RenameResult {
        val trimmed = name.trim()
        require(trimmed.isNotEmpty())
        val all = locations.first()
        val current = all.find { it.id == id }
        val proxiesOnlyContainer = current?.isProxies == true && kind == LocationKind.BULK && trimmed == PROXIES
        if (!proxiesOnlyContainer) {
            if (StorageLocation(kind = kind, name = trimmed).isProxies) return RenameResult.Reserved
            if (current?.isProxies == true) return RenameResult.Reserved
        }
        val other = all.find { it.kind == kind && it.name == trimmed && it.id != id }
        if (other != null && !merge) return RenameResult.Conflict(other)
        val body = JSONObject().put("id", id).put("art", Snapshot.artOf(kind)).put("name", trimmed)
            .put("zusammenfuehren", merge)
        if (kind == LocationKind.BULK) body.put("behaelter", (container ?: Container.BOX).api)
        change("/api/lagerort/aendern", body)
        return RenameResult.Done
    }

    /** Löscht einen Lagerort; seine Karten wandern nach [targetLocationId] (null nur, wenn er leer ist). */
    suspend fun deleteLocation(id: Long, targetLocationId: Long?) {
        change("/api/lagerort/loeschen", JSONObject().put("id", id).put("ziel_id", targetLocationId ?: JSONObject.NULL))
    }

    suspend fun entryCount(): Int = dao.allEntries().size

    // --- Intern ---

    /** Sendet eine Änderung und übernimmt den neuen Stand. Gibt das Ergebnis zurück. */
    private suspend fun change(path: String, body: JSONObject): JSONObject {
        val response = server.change(path, body, newKey())
        apply(response.optJSONObject("stand") ?: throw ServerException("Antwort ohne Stand."))
        reloadAfterChange()
        return response.optJSONObject("ergebnis") ?: JSONObject()
    }

    /** Holt die Decklisten und ersetzt die lokale Kopie. */
    private suspend fun loadDecks() {
        val array = server.decks()
        val records = try {
            (0 until array.length()).map { i ->
                val json = array.getJSONObject(i)
                Deck.parse(json) // Prüft, ob die App die Antwort versteht.
                DeckRecord(json.getLong("id"), json.getString("name"), json.toString())
            }
        } catch (e: JSONException) {
            throw ServerException("Unerwartete Antwort vom Server: ${e.message}")
        }
        db.withTransaction {
            dao.deleteAllDecks()
            dao.insertDecks(records)
        }
    }

    /** Holt die Kartendaten zur Sammlung und ersetzt die lokale Kopie. */
    private suspend fun loadCards() {
        val array = server.cards()
        val cards = try {
            (0 until array.length()).map { Snapshot.card(array.getJSONObject(it)) }
        } catch (e: JSONException) {
            throw ServerException("Unerwartete Antwort vom Server: ${e.message}")
        }
        db.withTransaction {
            dao.deleteAllCards()
            dao.insertCards(cards)
        }
    }

    /**
     * Nach einer Änderung: Die ist schon gebucht, ein Fehler hier wird nur gemeldet. Kartendaten nur, wenn eine
     * neue Karte dazugekommen ist; sie ändern sich sonst nur mit den Scryfall-Daten.
     */
    private suspend fun reloadAfterChange() {
        try {
            val known = dao.cardIds().toSet()
            if (dao.allEntries().any { it.oracleId != null && it.oracleId !in known }) loadCards()
            loadDecks()
        } catch (e: ServerException) {
            _status.update { it.copy(problem = "Decks oder Kartendaten nicht aktualisiert: ${e.message}") }
        }
    }

    private suspend fun apply(stand: JSONObject) {
        val snapshot = try {
            Snapshot.parse(stand)
        } catch (e: JSONException) {
            throw ServerException("Unerwartete Antwort vom Server: ${e.message}")
        }
        db.withTransaction {
            dao.deleteAllEntries()
            dao.deleteAllMoves()
            dao.deleteAllLocations()
            dao.insertLocations(snapshot.locations)
            dao.insertEntries(snapshot.entries)
            dao.insertMoves(snapshot.moves)
        }
        _status.update { it.copy(loadedAt = clock(), problem = null) }
    }

    /** Ziel einer Buchung, mit Art und Name, damit neue Bulk-Lagerorte erst auf dem Server entstehen. */
    data class Target(val kind: LocationKind, val name: String, val container: Container? = null) {
        fun toJson(): JSONObject = JSONObject().put("art", Snapshot.artOf(kind)).put("name", name.trim())
            .apply { container?.let { put("behaelter", it.api) } }
    }

    data class ScanLine(val card: ScryfallCard, val foil: Boolean, val proxy: Boolean, val count: Int)

    companion object {
        /** Bulk-Lagerort, in dem alles als Proxy gilt. Legt der Server beim ersten Scan dorthin an. */
        const val PROXIES = "Proxies"

        /** @param rest Bulk für die übrigen Karten einer Inventur ([replace]). */
        fun scanBody(target: Target, replace: Boolean, lines: List<ScanLine>, rest: Target? = null): JSONObject = JSONObject()
            .put("lagerort", target.toJson())
            .put("ersetzen", replace)
            .apply { rest?.let { put("rest_nach", it.toJson()) } }
            .put(
                "karten",
                JSONArray(
                    lines.map {
                        JSONObject().put("druck", printing(it.card)).put("foil", it.foil).put("proxy", it.proxy).put("anzahl", it.count)
                    },
                ),
            )

        fun printing(card: ScryfallCard): JSONObject = JSONObject()
            .put("scryfall_id", card.id)
            .put("oracle_id", card.oracleId ?: throw ServerException("${card.name} hat keine Oracle-ID."))
            .put("name", card.name)
            .put("set_code", card.setCode)
            .put("set_name", card.setName)
            .put("collector_number", card.collectorNumber)
            .put("lang", card.lang)
            .put("printed_name", card.printedName ?: JSONObject.NULL)
            .put("image_url", card.imageUrl ?: JSONObject.NULL)
    }
}
