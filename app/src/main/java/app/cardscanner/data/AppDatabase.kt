package app.cardscanner.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(entities = [StorageLocation::class, CollectionEntry::class, OpenMove::class, DeckRecord::class, CardInfo::class], version = 7)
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

        /** Version 3: Umsteck-Liste vom Server. */
        val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    "CREATE TABLE IF NOT EXISTS moves (id INTEGER NOT NULL, deck TEXT NOT NULL, card TEXT NOT NULL, " +
                        "quantity INTEGER NOT NULL, printing TEXT NOT NULL, source TEXT NOT NULL, target TEXT NOT NULL, " +
                        "foil INTEGER NOT NULL, proxy INTEGER NOT NULL, PRIMARY KEY(id))",
                )
            }
        }

        /** Version 4: Decklisten vom Server zum Ansehen, je Deck als JSON. */
        val MIGRATION_3_4 = object : Migration(3, 4) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    "CREATE TABLE IF NOT EXISTS decks (id INTEGER NOT NULL, name TEXT NOT NULL, json TEXT NOT NULL, " +
                        "PRIMARY KEY(id))",
                )
            }
        }

        /** Version 5: Seltenheit und Preis je Eintrag, Kartendaten für Filter. */
        val MIGRATION_4_5 = object : Migration(4, 5) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE entries ADD COLUMN rarity TEXT")
                db.execSQL("ALTER TABLE entries ADD COLUMN price REAL")
                db.execSQL(
                    "CREATE TABLE IF NOT EXISTS cards (oracleId TEXT NOT NULL, name TEXT NOT NULL, nameDe TEXT, " +
                        "cost TEXT NOT NULL, type TEXT NOT NULL, manaValue INTEGER NOT NULL, colors TEXT NOT NULL, " +
                        "colorIdentity TEXT NOT NULL, mainType TEXT NOT NULL, text TEXT NOT NULL, textDe TEXT, " +
                        "PRIMARY KEY(oracleId))",
                )
            }
        }

        /** Version 6: Werte, Bild und Preis ab je Karte, für das Kartendetail. */
        val MIGRATION_5_6 = object : Migration(5, 6) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE cards ADD COLUMN stats TEXT")
                db.execSQL("ALTER TABLE cards ADD COLUMN image TEXT")
                db.execSQL("ALTER TABLE cards ADD COLUMN priceFrom REAL")
            }
        }

        /** Version 7: Behälter, Anzeigename und Commander-Bilder je Lagerort, für die Lagerort-Auswahl. */
        val MIGRATION_6_7 = object : Migration(6, 7) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE locations ADD COLUMN container TEXT")
                db.execSQL("ALTER TABLE locations ADD COLUMN displayName TEXT")
                db.execSQL("ALTER TABLE locations ADD COLUMN images TEXT")
            }
        }

        // Seit Phase 4 ist das nur eine Kopie des Servers. Migrationen trotzdem, damit die App offline
        // nach einem Update nicht leer dasteht.
        fun open(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "sammlung.db")
                .addMigrations(MIGRATION_1_2, MIGRATION_2_3, MIGRATION_3_4, MIGRATION_4_5, MIGRATION_5_6, MIGRATION_6_7)
                .build()
    }
}
