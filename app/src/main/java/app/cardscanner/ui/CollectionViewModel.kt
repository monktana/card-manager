package app.cardscanner.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.cardscanner.ScryfallClient
import app.cardscanner.data.CollectionExport
import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.EntryWithLocation
import app.cardscanner.data.LocationKind
import app.cardscanner.data.ScanUpload
import app.cardscanner.data.StorageLocation
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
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

    val query = MutableStateFlow("")

    val entries: StateFlow<List<EntryWithLocation>> =
        combine(repository.entries, query) { all, q -> all.filter { it.matches(q) } }
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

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

    fun refresh() = act(onError = { notice.value = it }) { repository.refresh() }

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

    fun createLocation(kind: LocationKind, name: String) {
        if (name.isBlank()) return
        act(onError = { notice.value = it }) { repository.location(kind, name) }
    }

    /** Benennt um; gibt es den Namen schon, kommt [onConflict], erst mit merge = true wird zusammengeführt. */
    fun renameLocation(
        id: Long,
        kind: LocationKind,
        name: String,
        merge: Boolean,
        onConflict: (StorageLocation) -> Unit,
        onReserved: () -> Unit,
        onDone: () -> Unit,
    ) {
        if (name.isBlank()) return
        act(onError = { notice.value = it; onDone() }) {
            when (val result = repository.renameLocation(id, kind, name, merge)) {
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

    private fun EntryWithLocation.matches(q: String): Boolean {
        if (q.isBlank()) return true
        val e = entry
        return q.trim().split(Regex("\\s+")).all { word ->
            listOfNotNull(e.name, e.printedName, e.setCode, e.setName, location?.name)
                .any { it.contains(word, ignoreCase = true) }
        }
    }
}
