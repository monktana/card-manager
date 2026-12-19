package app.cardscanner.scan

import app.cardscanner.ScryfallCard
import app.cardscanner.data.CollectionRepository.Target
import app.cardscanner.data.LocationKind
import app.cardscanner.data.Outbox
import app.cardscanner.data.ScanUpload
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.yield
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException

class SessionHolderTest {

    @get:Rule
    val folder = TemporaryFolder()

    private val card = ScryfallCard("a", "o-a", "Land Tax", null, "soc", "Test", "153", "en", null)
    private val session = ScanSession(Target(LocationKind.BULK, "Box 1"), "Bulk: Box 1", foil = false, replaceDeck = false)
        .add(card, foil = false, proxy = false)

    private val store by lazy { SessionStore(File(folder.root, "session.json")) }
    private val outbox by lazy { Outbox(File(folder.root, "outbox.json")) }

    /** Bucht wie der Server: dieselbe ID nur einmal. */
    private val booked = mutableMapOf<String, Int>()
    private val answer = CompletableDeferred<Unit>()
    private val sending = Mutex()

    private fun holder(scope: CoroutineScope, enqueue: (ScanUpload) -> Unit = outbox::add) = SessionHolder(
        store, scope, enqueue,
        send = {
            sending.withLock {
                outbox.sendAll {
                    answer.await()
                    booked.putIfAbsent(it.id, it.cards)
                }
            }
        },
        onChange = {},
    )

    @Test
    fun `mehrfach Beenden waehrend des Sendens bucht die Karten nur einmal`() = runBlocking {
        val job = Job()
        val holder = holder(CoroutineScope(coroutineContext + job))
        holder.set(session)
        holder.finish()
        yield() // Der Server antwortet noch nicht, der Nutzer tippt noch einmal.
        holder.finish()
        yield()
        answer.complete(Unit)
        job.complete()
        job.join()
        assertEquals(1, booked.values.sum())
        assertNull(holder.current)
    }

    @Test
    fun `App beendet waehrend des Sendens - die Sitzung liegt nur noch in der Warteschlange`() = runBlocking {
        val job = Job()
        val holder = holder(CoroutineScope(coroutineContext + job))
        holder.set(session)
        holder.finish()
        yield()
        // So sieht ein Neustart die Dateien, während die Antwort noch aussteht.
        assertNull(store.load())
        assertEquals(1, outbox.all().size)
        job.cancelAndJoin()
    }

    @Test
    fun `Warteschlange nicht schreibbar - die Sitzung bleibt offen`() = runBlocking {
        val holder = holder(this, enqueue = { throw IOException("Speicher voll") })
        holder.set(session)
        assertThrows(IOException::class.java) { holder.finish() }
        assertEquals(session, holder.current)
        assertEquals(session, store.load())
    }
}
