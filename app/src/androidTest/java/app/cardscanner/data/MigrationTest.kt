package app.cardscanner.data

import androidx.room.Room
import androidx.room.testing.MigrationTestHelper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MigrationTest {

    private val dbName = "migration-test.db"

    @get:Rule
    val helper = MigrationTestHelper(InstrumentationRegistry.getInstrumentation(), AppDatabase::class.java)

    @Test
    fun version1Nach2BehaeltAlleKartenAlsEcht() = runTest {
        helper.createDatabase(dbName, 1).apply {
            execSQL("INSERT INTO locations (id, kind, name) VALUES (1, 'DECK', 'vivi-ornitier')")
            execSQL(
                """
                INSERT INTO entries (id, scryfallId, oracleId, name, printedName, setCode, setName, collectorNumber,
                    lang, imageUrl, foil, locationId, quantity, addedAt, updatedAt)
                VALUES (1, 'sol', 'o-sol', 'Sol Ring', 'Sonnenring', 'frc', 'Reality Fracture Commander', '21',
                    'de', 'https://example/sol.jpg', 0, 1, 2, 1000, 1000)
                """.trimIndent(),
            )
            close()
        }

        // Prüft das Schema gegen 2.json, inklusive neuem Index.
        helper.runMigrationsAndValidate(dbName, 2, true, AppDatabase.MIGRATION_1_2).close()

        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val db = Room.databaseBuilder(context, AppDatabase::class.java, dbName)
            .addMigrations(AppDatabase.MIGRATION_1_2, AppDatabase.MIGRATION_2_3, AppDatabase.MIGRATION_3_4, AppDatabase.MIGRATION_4_5, AppDatabase.MIGRATION_5_6)
            .build()
        try {
            val entry = db.collectionDao().observeEntries().first().single()
            assertEquals("Sonnenring", entry.entry.printedName)
            assertEquals(2, entry.entry.quantity)
            assertEquals("vivi-ornitier", entry.location?.name)
            assertFalse(entry.entry.proxy)
        } finally {
            db.close()
        }
    }

    @Test
    fun version2Nach3LegtDieUmsteckListeAn() {
        helper.createDatabase(dbName, 2).close()
        // Prüft das Schema gegen 3.json.
        helper.runMigrationsAndValidate(dbName, 3, true, AppDatabase.MIGRATION_2_3).close()
    }

    @Test
    fun version3Nach4LegtDieDecksAn() {
        helper.createDatabase(dbName, 3).close()
        // Prüft das Schema gegen 4.json.
        helper.runMigrationsAndValidate(dbName, 4, true, AppDatabase.MIGRATION_3_4).close()
    }

    @Test
    fun version4Nach5LegtPreiseUndKartendatenAn() {
        helper.createDatabase(dbName, 4).close()
        // Prüft das Schema gegen 5.json.
        helper.runMigrationsAndValidate(dbName, 5, true, AppDatabase.MIGRATION_4_5).close()
    }

    @Test
    fun version5Nach6ErgaenztKartendaten() {
        helper.createDatabase(dbName, 5).close()
        // Prüft das Schema gegen 6.json.
        helper.runMigrationsAndValidate(dbName, 6, true, AppDatabase.MIGRATION_5_6).close()
    }
}
