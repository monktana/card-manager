package app.cardscanner.data

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface CollectionDao {

    @Transaction
    @Query("SELECT * FROM entries ORDER BY name COLLATE NOCASE, setCode, collectorNumber")
    fun observeEntries(): Flow<List<EntryWithLocation>>

    @Query("SELECT * FROM locations ORDER BY kind, name COLLATE NOCASE")
    fun observeLocations(): Flow<List<StorageLocation>>

    @Query("SELECT * FROM entries WHERE id = :id")
    suspend fun entry(id: Long): CollectionEntry?

    @Query("SELECT * FROM entries WHERE id IN (:ids)")
    fun observeEntries(ids: List<Long>): Flow<List<CollectionEntry>>

    @Query("SELECT * FROM entries WHERE locationId = :locationId")
    suspend fun entriesIn(locationId: Long): List<CollectionEntry>

    // "IS" statt "=", damit auch "ohne Lagerort" (NULL) passt.
    @Query(
        "SELECT * FROM entries WHERE scryfallId = :scryfallId AND foil = :foil AND proxy = :proxy " +
            "AND locationId IS :locationId LIMIT 1",
    )
    suspend fun findSame(scryfallId: String, foil: Boolean, proxy: Boolean, locationId: Long?): CollectionEntry?

    @Query("SELECT * FROM entries")
    suspend fun allEntries(): List<CollectionEntry>

    @Query("DELETE FROM entries")
    suspend fun deleteAllEntries()

    @Query("DELETE FROM entries WHERE id IN (:ids)")
    suspend fun deleteEntries(ids: List<Long>)

    @Insert
    suspend fun insert(entry: CollectionEntry): Long

    @Update
    suspend fun update(entry: CollectionEntry)

    @Delete
    suspend fun delete(entry: CollectionEntry)

    @Query("SELECT * FROM locations WHERE kind = :kind AND name = :name")
    suspend fun findLocation(kind: LocationKind, name: String): StorageLocation?

    @Insert
    suspend fun insertLocation(location: StorageLocation): Long

    @Query(
        """
        SELECT l.*, COUNT(e.id) AS entryCount, COALESCE(SUM(e.quantity), 0) AS cardCount
        FROM locations l LEFT JOIN entries e ON e.locationId = l.id
        GROUP BY l.id
        ORDER BY l.kind, l.name COLLATE NOCASE
        """,
    )
    fun observeLocationStats(): Flow<List<LocationStats>>

    @Query("SELECT * FROM locations WHERE id = :id")
    suspend fun locationById(id: Long): StorageLocation?

    @Update
    suspend fun updateLocation(location: StorageLocation)

    @Delete
    suspend fun deleteLocation(location: StorageLocation)
}
