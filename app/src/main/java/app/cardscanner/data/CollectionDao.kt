package app.cardscanner.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

/** Lesen aus der lokalen Kopie. Geschrieben wird nur als Ganzes, mit dem Stand vom Server. */
@Dao
interface CollectionDao {

    @Transaction
    @Query("SELECT * FROM entries ORDER BY name COLLATE NOCASE, setCode, collectorNumber")
    fun observeEntries(): Flow<List<EntryWithLocation>>

    @Query("SELECT * FROM locations ORDER BY kind, name COLLATE NOCASE")
    fun observeLocations(): Flow<List<StorageLocation>>

    @Query("SELECT * FROM moves ORDER BY deck COLLATE NOCASE, id")
    fun observeMoves(): Flow<List<OpenMove>>

    @Query("SELECT * FROM cards")
    fun observeCards(): Flow<List<CardInfo>>

    @Query("SELECT oracleId FROM cards")
    suspend fun cardIds(): List<String>

    @Query("DELETE FROM cards")
    suspend fun deleteAllCards()

    @Insert
    suspend fun insertCards(cards: List<CardInfo>)

    @Query("SELECT * FROM decks ORDER BY name COLLATE NOCASE")
    fun observeDecks(): Flow<List<DeckRecord>>

    @Query("DELETE FROM decks")
    suspend fun deleteAllDecks()

    @Insert
    suspend fun insertDecks(decks: List<DeckRecord>)

    @Query("SELECT * FROM entries")
    suspend fun allEntries(): List<CollectionEntry>

    @Query(
        """
        SELECT l.*, COUNT(e.id) AS entryCount, COALESCE(SUM(e.quantity), 0) AS cardCount
        FROM locations l LEFT JOIN entries e ON e.locationId = l.id
        GROUP BY l.id
        ORDER BY l.kind, l.name COLLATE NOCASE
        """,
    )
    fun observeLocationStats(): Flow<List<LocationStats>>

    @Query("DELETE FROM entries")
    suspend fun deleteAllEntries()

    @Query("DELETE FROM locations")
    suspend fun deleteAllLocations()

    @Query("DELETE FROM moves")
    suspend fun deleteAllMoves()

    @Insert
    suspend fun insertLocations(locations: List<StorageLocation>)

    @Insert
    suspend fun insertEntries(entries: List<CollectionEntry>)

    @Insert
    suspend fun insertMoves(moves: List<OpenMove>)
}
