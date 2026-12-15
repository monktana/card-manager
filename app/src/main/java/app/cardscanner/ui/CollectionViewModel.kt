package app.cardscanner.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.cardscanner.ScryfallClient
import app.cardscanner.data.CardDetail
import app.cardscanner.data.CardInfo
import app.cardscanner.data.CardGroup
import app.cardscanner.data.CollectionExport
import app.cardscanner.data.CollectionFilter
import app.cardscanner.data.CollectionItem
import app.cardscanner.data.CollectionQuery
import app.cardscanner.data.SortOrder
import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.Container
import app.cardscanner.data.EntryWithLocation
import app.cardscanner.data.LocationKind
import app.cardscanner.data.ScanUpload
import app.cardscanner.data.StorageLocation
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.time.LocalDate

/** Sammlung, Lagerorte und Umsteck-Liste. Ändern geht nur mit Verbindung zum Server. */
class CollectionViewModel(
    private val repository: CollectionRepository,
    private val scryfall: ScryfallClient,
) : ViewModel() {

    /** Schnellsuche über der Liste; die übrigen Filter stehen in [filter]. */
    val query = MutableStateFlow("")
    val filter = MutableStateFlow(CollectionFilter())
    val sort = MutableStateFlow(SortOrder.NAME)
    val descending = MutableStateFlow(false)
    /** Nach Karte gruppiert (true) oder einzelne Einträge. */
    val grouped = MutableStateFlow(true)

    private val allItems: Flow<List<CollectionItem>> =
        combine(repository.entries, repository.cards) { entries, cards ->
            CollectionQuery.items(entries, cards.associateBy { it.oracleId })
        }.flowOn(Dispatchers.Default)

    /** Kartendaten nach Oracle-ID, z. B. für die Farben in der Deck-Auswertung. */
    val cardInfo: StateFlow<Map<String, CardInfo>> = repository.cards.map { cards -> cards.associateBy { it.oracleId } }
        .flowOn(Dispatchers.Default)
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyMap())

    /** Ergebnis der Schnellsuche; [approximate], wenn es keine genauen Treffer gab und ähnliche Namen gezeigt werden. */
    private data class Result(val items: List<CollectionItem>, val approximate: Boolean)

    private val result: StateFlow<Result> =
        combine(allItems, query, filter, sort, descending) { all, q, f, order, desc ->
            val exact = all.filter(f.copy(text = q)::matches)
            val fallback = if (exact.isEmpty() && q.isNotBlank()) all.filter(f.copy(text = q, fuzzy = true)::matches) else emptyList()
            Result(CollectionQuery.sortEntries(exact.ifEmpty { fallback }, order, desc), fallback.isNotEmpty())
        }.flowOn(Dispatchers.Default)
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), Result(emptyList(), false))

    /** Gefiltert und sortiert. */
    val items: StateFlow<List<CollectionItem>> = result.map { it.items }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val approximate: StateFlow<Boolean> = result.map { it.approximate }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), false)

    val groups: StateFlow<List<CardGroup>> =
        combine(items, sort, descending) { list, order, desc -> CollectionQuery.groups(list, order, desc) }
            .flowOn(Dispatchers.Default)
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    /** Gefilterte Einträge mit Lagerort, für Auswahl, Verschieben und Löschen. */
    val entries: StateFlow<List<EntryWithLocation>> =
        items.map { list -> list.map { EntryWithLocation(it.entry, it.location) } }
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    /** Wert je Lagerort ohne Proxies, für die Decks. */
    val valueByLocation: StateFlow<Map<Long, Double>> =
        allItems.map { all -> all.filter { it.entry.locationId != null }.groupBy { it.entry.locationId!! }.mapValues { (_, l) -> l.sumOf { it.value } } }
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyMap())

    /** Alles zu einer Karte; [key] ist die Oracle-ID oder der englische Name. */
    fun detail(key: String): Flow<CardDetail?> =
        combine(allItems, repository.cards, repository.decks) { items, cards, decks ->
            CardDetail.of(key, items, cards.associateBy { it.oracleId }, decks)
        }.flowOn(Dispatchers.Default)

    fun sortBy(order: SortOrder) {
        if (sort.value == order) {
            descending.value = !descending.value
        } else {
            sort.value = order
            descending.value = order.descendingByDefault
        }
    }

    val locations = repository.locations
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val moves = repository.moves
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val decks = repository.decks
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val status = repository.status

    /** Läuft gerade eine Anfrage an den Server? Dann sind Knöpfe gesperrt. */
    val busy = MutableStateFlow(false)

    /** Fehlermeldung im Bearbeiten-Dialog, z. B. ohne Verbindung. */
    val error = MutableStateFlow<String?>(null)

    /** Meldung über der Liste, z. B. nach Export oder Verschieben. */
    val notice = MutableStateFlow<String?>(null)

    fun refresh() = act(onError = { notice.value = it }) {
        repository.refresh()
        // Eine Fehlermeldung vom vorigen Versuch ist jetzt überholt.
        notice.value = null
    }

    fun save(
        item: EntryWithLocation,
        quantity: Int,
        foil: Boolean,
        proxy: Boolean,
        lang: String,
        location: LocationChoice,
        onDone: () -> Unit,
    ) = act(onError = { error.value = it }) {
        val entry = item.entry
        val card = if (lang != entry.lang) {
            scryfall.inLanguage(entry.setCode, entry.collectorNumber, lang)
                ?: throw IOException("Scryfall kennt ${entry.setCode.uppercase()} ${entry.collectorNumber} nicht auf ${lang.uppercase()}.")
        } else {
            null
        }
        repository.saveEntry(entry.id, quantity, foil, proxy, repository.resolve(location), card)
        error.value = null
        onDone()
    }

    /** Verschiebt [count] Exemplare in einen anderen Lagerort; Foil und Proxy bleiben, wie sie sind. */
    fun move(item: EntryWithLocation, count: Int, target: LocationChoice, onDone: () -> Unit) =
        act(onError = { error.value = it }) {
            val e = item.entry
            val targetId = repository.resolve(target)
            if (targetId != e.locationId) {
                repository.move(mapOf(e.id to count), targetId)
                notice.value = "$count × ${e.printedName ?: e.name} nach „${target.label}“ verschoben."
            }
            onDone()
        }

    fun delete(item: EntryWithLocation, onDone: () -> Unit) = act(onError = { error.value = it }) {
        repository.delete(listOf(item.entry.id))
        onDone()
    }

    // --- Lagerorte verwalten -------------------------------------------------------------

    val locationStats = repository.locationStats
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    fun createBulk(name: String, container: Container) {
        if (name.isBlank()) return
        act(onError = { notice.value = it }) { repository.location(LocationKind.BULK, name, container) }
    }

    /** Benennt um; gibt es den Namen schon, kommt [onConflict], erst mit merge = true wird zusammengeführt. */
    fun renameLocation(
        id: Long,
        kind: LocationKind,
        name: String,
        merge: Boolean,
        container: Container?,
        onConflict: (StorageLocation) -> Unit,
        onReserved: () -> Unit,
        onDone: () -> Unit,
    ) {
        if (name.isBlank()) return
        act(onError = { notice.value = it; onDone() }) {
            when (val result = repository.renameLocation(id, kind, name, merge, container)) {
                CollectionRepository.RenameResult.Done -> onDone()
                is CollectionRepository.RenameResult.Conflict -> onConflict(result.existing)
                CollectionRepository.RenameResult.Reserved -> onReserved()
            }
        }
    }

    fun deleteLocation(id: Long, target: StorageLocation?, onDone: () -> Unit) =
        act(onError = { notice.value = it; onDone() }) {
            repository.deleteLocation(id, target?.id)
            onDone()
        }

    /** Anzeigename eines Decks; leer: wieder vom Commander. */
    fun setDisplayName(deckId: Long, name: String, onDone: () -> Unit) =
        act(onError = { notice.value = it; onDone() }) {
            repository.setDisplayName(deckId, name)
            onDone()
        }

    // --- Mehrfachauswahl ----------------------------------------------------------------

    /** Ausgewählte Einträge; leer heißt: keine Auswahl aktiv. */
    val selected = MutableStateFlow<Set<Long>>(emptySet())

    fun toggleSelected(entryId: Long) {
        selected.value = selected.value.let { if (entryId in it) it - entryId else it + entryId }
    }

    /** Wählt alle gerade angezeigten (gefilterten) Einträge; sind schon alle gewählt, hebt es die Auswahl auf. */
    fun selectAllVisible() {
        val visible = entries.value.map { it.entry.id }.toSet()
        selected.value = if (selected.value.containsAll(visible)) emptySet() else visible
    }

    fun clearSelection() {
        selected.value = emptySet()
    }

    fun deleteSelected() {
        val ids = selected.value
        if (ids.isEmpty()) return
        val cards = entries.value.filter { it.entry.id in ids }.sumOf { it.entry.quantity }
        act(onError = { notice.value = it }) {
            repository.delete(ids)
            selected.value = emptySet()
            notice.value = "${ids.size} Einträge ($cards Karten) gelöscht."
        }
    }

    /** Verschiebt alle Exemplare der ausgewählten Einträge, z. B. einen Stapel aus „ohne Lagerort“ in eine Box. */
    fun moveSelected(target: LocationChoice) {
        val chosen = entries.value.filter { it.entry.id in selected.value }
        if (chosen.isEmpty()) return
        act(onError = { notice.value = it }) {
            val targetId = repository.resolve(target)
            val parts = chosen.filter { it.entry.locationId != targetId }.associate { it.entry.id to it.entry.quantity }
            if (parts.isNotEmpty()) repository.move(parts, targetId)
            selected.value = emptySet()
            notice.value = "${parts.values.sum()} Karten nach „${target.label}“ verschoben."
        }
    }

    // --- Umsteck-Liste ------------------------------------------------------------------

    fun checkOff(ids: Set<Long>, onDone: () -> Unit) = act(onError = { notice.value = it }) {
        repository.checkOff(ids)
        onDone()
    }

    // --- Warteschlange ------------------------------------------------------------------

    fun retry(upload: ScanUpload) = act(onError = { notice.value = it }) { repository.retry(upload) }

    fun discard(upload: ScanUpload) = repository.discard(upload)

    // --- Export ---------------------------------------------------------------------------

    /** Schreibt sammlung.txt und sammlung.csv nach [dir] und gibt beide Dateien zurück. */
    suspend fun writeExport(dir: File): List<File> {
        val all = repository.entries.first()
        return withContext(Dispatchers.IO) {
            dir.mkdirs()
            listOf(
                File(dir, "sammlung.txt").apply { writeText(CollectionExport.namesFile(all, LocalDate.now())) },
                File(dir, "sammlung.csv").apply { writeText(CollectionExport.csv(all)) },
            )
        }
    }

    /** Führt eine Änderung aus; Fehler (meist: kein Netz) landen in [onError], nichts wird halb geändert. */
    private fun act(onError: (String) -> Unit, block: suspend () -> Unit) {
        if (busy.value) return
        busy.value = true
        viewModelScope.launch {
            try {
                block()
            } catch (e: IOException) {
                onError(e.message ?: "Fehler beim Speichern.")
            } finally {
                busy.value = false
            }
        }
    }

}
