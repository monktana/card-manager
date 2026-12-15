package app.cardscanner.data

import androidx.room.ColumnInfo
import androidx.room.Embedded
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Relation

enum class LocationKind(val label: String) {
    DECK("Deck"),
    BULK("Bulk"),
}

/** Behälter eines Bulk-Lagerorts. [api] ist der Wert beim Server. */
enum class Container(val label: String, val api: String) {
    BOX("Box", "box"),
    FOLDER("Ordner", "ordner"),
    ;

    companion object {
        fun of(api: String?): Container? = entries.find { it.api == api }
    }
}

/**
 * Wo Exemplare physisch liegen: ein gebautes Deck oder ein Bulk-Lagerort (Box oder Ordner).
 * [name] ist der technische Name; bei Decks zeigt die App den [displayName] der Deckliste.
 */
@Entity(
    tableName = "locations",
    indices = [Index(value = ["kind", "name"], unique = true)],
)
data class StorageLocation(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val kind: LocationKind,
    val name: String,
    /** Nur bei Bulk: Box oder Ordner (seit Datenbankversion 7). */
    val container: Container? = null,
    /** Nur bei Decks: Anzeigename der Deckliste. */
    val displayName: String? = null,
    /** Nur bei Decks: Bilder der Commander, durch Zeilenumbruch getrennt. */
    val images: String? = null,
) {
    /** Wie der Lagerort in der App heißt: bei Decks der Anzeigename. */
    val shownName get() = displayName ?: name

    val label get() = "${kind.label}: $shownName"

    /** Mit technischem Namen, wie im Export und in Texten vom Server („Deck: vivi-ornitier“). */
    val technicalLabel get() = "${kind.label}: $name"

    val imageList get() = images?.split("\n").orEmpty().filter { it.isNotBlank() }

    /** Der feste Lagerort „Bulk: Proxies“. */
    val isProxies get() = kind == LocationKind.BULK && name == CollectionRepository.PROXIES
}

/**
 * Ein Eintrag der Sammlung: Druckversion + Foil + Proxy + Lagerort, dazu die Anzahl.
 * Die Kartendaten werden beim Hinzufügen mitgespeichert, damit Liste und Export offline gehen.
 */
@Entity(
    tableName = "entries",
    foreignKeys = [
        ForeignKey(
            entity = StorageLocation::class,
            parentColumns = ["id"],
            childColumns = ["locationId"],
            onDelete = ForeignKey.SET_NULL,
        ),
    ],
    indices = [Index("locationId"), Index(value = ["scryfallId", "foil", "proxy", "locationId"])],
)
data class CollectionEntry(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val scryfallId: String,
    val oracleId: String?,
    val name: String,
    val printedName: String?,
    val setCode: String,
    val setName: String,
    val collectorNumber: String,
    val lang: String,
    val imageUrl: String?,
    val foil: Boolean,
    /** Nachdruck statt echter Karte. Bleibt beim Verschieben erhalten (seit Datenbankversion 2). */
    @ColumnInfo(defaultValue = "0") val proxy: Boolean = false,
    val locationId: Long?,
    val quantity: Int,
    val addedAt: Long,
    val updatedAt: Long,
    /** common, uncommon, rare, mythic, … (seit Datenbankversion 5, vom Server). */
    val rarity: String? = null,
    /** EUR je Exemplar, passend zu Foil; deutsche Drucke mit dem Preis des englischen Drucks. */
    val price: Double? = null,
)

/** Kartendaten unabhängig vom Druck, vom Server (`/api/karten`): Karten aus Sammlung und Decklisten. */
@Entity(tableName = "cards")
data class CardInfo(
    @PrimaryKey val oracleId: String,
    val name: String,
    val nameDe: String?,
    val cost: String,
    val type: String,
    val manaValue: Int,
    /** Farben aus WUBRG, „C“ für farblos. */
    val colors: String,
    val colorIdentity: String,
    val mainType: String,
    val text: String,
    val textDe: String?,
    /** „3/4“, „Loyalität 4“ oder „Verteidigung 5“ (seit Datenbankversion 6). */
    val stats: String? = null,
    /** Bild des neuesten englischen Drucks. */
    val image: String? = null,
    /** Günstigster englischer Druck ohne Foil, in EUR. */
    val priceFrom: Double? = null,
)

/** Lagerort mit der Zahl seiner Einträge und Karten, für die Verwaltung. */
data class LocationStats(
    @Embedded val location: StorageLocation,
    val entryCount: Int,
    val cardCount: Int,
)

data class EntryWithLocation(
    @Embedded val entry: CollectionEntry,
    @Relation(parentColumn = "locationId", entityColumn = "id")
    val location: StorageLocation?,
)

/** Was nach einem Tausch durch Claude noch von Hand umzustecken ist. Kommt nur vom Server. */
@Entity(tableName = "moves")
data class OpenMove(
    @PrimaryKey val id: Long,
    val deck: String,
    val card: String,
    val quantity: Int,
    val printing: String,
    val source: String,
    val target: String,
    val foil: Boolean,
    val proxy: Boolean,
)

/** Ansicht einer Deckliste vom Server (`/api/decks`), unverändert als JSON. Nur zum Ansehen. */
@Entity(tableName = "decks")
data class DeckRecord(
    @PrimaryKey val id: Long,
    val name: String,
    val json: String,
)
