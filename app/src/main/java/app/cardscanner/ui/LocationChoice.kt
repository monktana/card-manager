package app.cardscanner.ui

import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.Container
import app.cardscanner.data.LocationKind
import app.cardscanner.data.StorageLocation

/**
 * Auswahl im Lagerort-Dialog. Jedes Exemplar hat einen Lagerort, „ohne Lagerort“ gibt es nicht mehr.
 * Neue Bulk-Lagerorte werden erst beim Speichern angelegt, neue Decks sofort (mit Commander).
 */
sealed interface LocationChoice {
    val label: String

    /** Der feste Lagerort „Bulk: Proxies“ (vorhanden oder gerade neu getippt). */
    val isProxies: Boolean
        get() = when (this) {
            is Existing -> location.isProxies
            is New -> StorageLocation(kind = LocationKind.BULK, name = name.trim()).isProxies
        }

    data class Existing(val location: StorageLocation) : LocationChoice {
        override val label get() = location.label
    }

    /** Ein neuer Bulk-Lagerort. */
    data class New(val name: String, val container: Container) : LocationChoice {
        override val label get() = "${LocationKind.BULK.label}: ${name.trim()}"
    }

    companion object {
        /** Kennt die lokale Kopie den Lagerort nicht, gibt es keine Auswahl. */
        fun of(location: StorageLocation?): LocationChoice? = location?.let(::Existing)
    }
}

/** ID des Lagerorts; ein neuer wird dafür auf dem Server angelegt. */
suspend fun CollectionRepository.resolve(choice: LocationChoice): Long = when (choice) {
    is LocationChoice.Existing -> choice.location.id
    is LocationChoice.New -> location(LocationKind.BULK, choice.name, choice.container)
}

/** Ziel für eine Buchung, ohne den Lagerort vorher anzulegen. */
val LocationChoice.target: CollectionRepository.Target
    get() = when (this) {
        is LocationChoice.Existing -> CollectionRepository.Target(location.kind, location.name)
        is LocationChoice.New -> CollectionRepository.Target(LocationKind.BULK, name.trim(), container)
    }
