package app.cardscanner.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(entities = [StorageLocation::class, CollectionEntry::class], version = 2)
abstract class AppDatabase : RoomDatabase() {

    abstract fun collectionDao(): CollectionDao

    companion object {
        /** Version 2: Spalte `proxy`; alle vorhandenen Karten gelten als echt. */
        val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE entries ADD COLUMN proxy INTEGER NOT NULL DEFAULT 0")
                db.execSQL("DROP INDEX IF EXISTS index_entries_scryfallId_foil_locationId")
                db.execSQL(
                    "CREATE INDEX IF NOT EXISTS index_entries_scryfallId_foil_proxy_locationId " +
                        "ON entries (scryfallId, foil, proxy, locationId)",
                )
            }
        }

        // Die Sammlung existiert nur hier. Schemaänderungen brauchen eine Migration,
        // nie fallbackToDestructiveMigration.
        fun open(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "sammlung.db")
                .addMigrations(MIGRATION_1_2)
                .build()
    }
}
