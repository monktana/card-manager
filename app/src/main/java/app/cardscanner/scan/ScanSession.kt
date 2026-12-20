package app.cardscanner.scan

import app.cardscanner.ScryfallCard
import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.CollectionRepository.ScanLine
import app.cardscanner.data.CollectionRepository.Target
import app.cardscanner.data.Container
import app.cardscanner.data.LocationKind
import app.cardscanner.data.ScanUpload
import app.cardscanner.data.objects
import app.cardscanner.data.optStringOrNull
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.Instant
import java.util.UUID
import kotlin.math.abs

/** Gescannte Exemplare einer Druckversion mit Foil und Proxy. */
data class ScannedCard(val card: ScryfallCard, val foil: Boolean, val proxy: Boolean, val count: Int) {
    val key get() = keyOf(card.id, foil, proxy)

    companion object {
        fun keyOf(scryfallId: String, foil: Boolean, proxy: Boolean) = "$scryfallId|$foil|$proxy"
    }
}

/** Wodurch die Anzahl sich geändert hat; [api] ist der Wert für den Server. */
enum class ScanSource(val api: String) { CAMERA("kamera"), PLUS("plus"), MINUS("minus") }

/** Ein einzelner Schritt der Sitzung, nur fürs Buchungsprotokoll. Gebucht werden die Summen. */
data class ScanStep(
    /** Uhrzeit in Millisekunden seit 1970. */
    val at: Long,
    val scryfallId: String,
    val name: String,
    val foil: Boolean,
    val proxy: Boolean,
    val source: ScanSource,
) {
    val key get() = ScannedCard.keyOf(scryfallId, foil, proxy)
}

/**
 * Eine laufende Scan-Sitzung. Sie zählt nur auf dem Handy; erst beim Beenden geht sie als Ganzes zum
 * Server. Wird nach jeder Änderung gespeichert, damit sie einen Absturz oder das Beenden der App übersteht.
 */
data class ScanSession(
    /** Ziel der Sitzung. */
    val target: Target,
    val locationLabel: String,
    val foil: Boolean,
    /** Proxy-Modus: alles in dieser Sitzung gilt als Proxy (fest an im Lagerort „Proxies“). */
    val proxy: Boolean = false,
    /** „Deck ersetzen“ (Inventur): Im Deck bleibt nur, was gescannt wurde. */
    val replaceDeck: Boolean,
    /** Gescannte Karten, die zuletzt gescannte zuerst. */
    val cards: List<ScannedCard> = emptyList(),
    /** Bei „Ersetzen“: Bulk für die Karten, die vorher im Deck waren und nicht mehr gescannt werden. */
    val rest: Target? = null,
    /** Anzeige von [rest]. */
    val restLabel: String? = null,
    /** Jeder Schritt in zeitlicher Reihenfolge. */
    val steps: List<ScanStep> = emptyList(),
) {
    val total get() = cards.sumOf { it.count }

    fun count(key: String) = cards.find { it.key == key }?.count ?: 0

    /** Zählt ein Exemplar dazu und holt die Karte nach oben. */
    fun add(card: ScryfallCard, foil: Boolean, proxy: Boolean, at: Long = System.currentTimeMillis()): ScanSession {
        val key = ScannedCard.keyOf(card.id, foil, proxy)
        val count = count(key) + 1
        val scanned = ScannedCard(card, foil, proxy, count)
        return copy(cards = listOf(scanned) + cards.filter { it.key != key }, steps = steps + scanned.step(at, ScanSource.CAMERA))
    }

    /** Ändert die Anzahl, ohne die Reihenfolge zu ändern. Bei 0 verschwindet die Karte aus der Sitzung. */
    fun change(key: String, delta: Int, at: Long = System.currentTimeMillis()): ScanSession {
        val old = cards.find { it.key == key } ?: return this
        val new = old.copy(count = maxOf(0, old.count + delta))
        val step = old.step(at, if (delta > 0) ScanSource.PLUS else ScanSource.MINUS)
        return copy(
            cards = cards.mapNotNull { if (it.key == key) new.takeIf { c -> c.count > 0 } else it },
            steps = steps + List(abs(new.count - old.count)) { step },
        )
    }

    /** Nimmt alle Exemplare der Karte wieder heraus. */
    fun discard(key: String, at: Long = System.currentTimeMillis()) = change(key, -count(key), at)

    fun toggleFoil(key: String) = rekey(key) { it.copy(foil = !it.foil) }

    fun toggleProxy(key: String) = rekey(key) { it.copy(proxy = !it.proxy) }

    /** Ändert Foil oder Proxy; gibt es die neue Variante schon, werden beide zusammengeführt. */
    private fun rekey(key: String, change: (ScannedCard) -> ScannedCard): ScanSession {
        val old = cards.find { it.key == key } ?: return this
        val new = change(old)
        val existing = cards.find { it.key == new.key }
        val merged = new.copy(count = new.count + (existing?.count ?: 0))
        return copy(
            cards = cards.filter { it.key != new.key }.map { if (it.key == key) merged else it },
            // Auch die Schritte, damit das Protokoll zu dem passt, was gebucht wird.
            steps = steps.map { if (it.key == key) it.copy(foil = new.foil, proxy = new.proxy) else it },
        )
    }

    private fun ScannedCard.step(at: Long, source: ScanSource) = ScanStep(at, card.id, card.name, foil, proxy, source)

    /** Die Sitzung für die Warteschlange. Die [id] macht wiederholtes Senden unschädlich. */
    fun toUpload(id: String): ScanUpload = ScanUpload(
        id = id,
        label = locationLabel,
        cards = total,
        body = CollectionRepository.scanBody(
            target, replaceDeck, cards.reversed().map { ScanLine(it.card, it.foil, it.proxy, it.count) }, rest,
        ).put("herkunft", "scan").put("scans", JSONArray(steps.takeLast(MAX_STEPS).map { it.toApi() })),
    )

    fun toJson(): String = JSONObject().apply {
        put("target", target.toSessionJson())
        put("rest", rest?.toSessionJson() ?: JSONObject.NULL)
        put("restLabel", restLabel ?: JSONObject.NULL)
        put("locationLabel", locationLabel)
        put("foil", foil)
        put("proxy", proxy)
        put("replaceDeck", replaceDeck)
        put("cards", JSONArray(cards.map { it.toJson() }))
        put("steps", JSONArray(steps.map { it.toJson() }))
    }.toString()

    companion object {
        /** Mehr einzelne Scans nimmt der Server je Buchung nicht an. Die gebuchten Summen betrifft das nicht. */
        private const val MAX_STEPS = 10_000

        fun fromJson(text: String): ScanSession {
            val json = JSONObject(text)
            val cards = json.getJSONArray("cards")
            return ScanSession(
                // Eine Sitzung ohne Lagerort (vor v3) lässt sich nicht übernehmen: getJSONObject wirft.
                target = targetFromJson(json.getJSONObject("target")),
                rest = json.optJSONObject("rest")?.let(::targetFromJson),
                restLabel = json.optStringOrNull("restLabel"),
                locationLabel = json.getString("locationLabel"),
                foil = json.getBoolean("foil"),
                proxy = json.optBoolean("proxy", false),
                replaceDeck = json.getBoolean("replaceDeck"),
                cards = List(cards.length()) { scannedFromJson(cards.getJSONObject(it)) },
                // Fehlt bei einer Sitzung, die noch mit einer App vor v4 begonnen wurde.
                steps = json.optJSONArray("steps")?.objects().orEmpty().map(::stepFromJson),
            )
        }

        private fun Target.toSessionJson() = JSONObject().put("kind", kind.name).put("name", name)
            .put("container", container?.name ?: JSONObject.NULL)

        private fun targetFromJson(json: JSONObject) = Target(
            LocationKind.valueOf(json.getString("kind")),
            json.getString("name"),
            json.optStringOrNull("container")?.let(Container::valueOf),
        )

        private fun ScanStep.toApi() = JSONObject().put("wann", Instant.ofEpochMilli(at).toString())
            .put("scryfall_id", scryfallId).put("name", name).put("foil", foil).put("proxy", proxy).put("quelle", source.api)

        private fun ScanStep.toJson() = JSONObject().put("at", at).put("id", scryfallId).put("name", name)
            .put("foil", foil).put("proxy", proxy).put("source", source.name)

        private fun stepFromJson(json: JSONObject) = ScanStep(
            json.getLong("at"), json.getString("id"), json.getString("name"),
            json.getBoolean("foil"), json.getBoolean("proxy"), ScanSource.valueOf(json.getString("source")),
        )

        private fun ScannedCard.toJson() = JSONObject()
            .put("foil", foil).put("proxy", proxy).put("count", count)
            .put("id", card.id).put("oracleId", card.oracleId ?: JSONObject.NULL).put("name", card.name)
            .put("printedName", card.printedName ?: JSONObject.NULL).put("setCode", card.setCode)
            .put("setName", card.setName).put("collectorNumber", card.collectorNumber).put("lang", card.lang)
            .put("imageUrl", card.imageUrl ?: JSONObject.NULL)

        private fun scannedFromJson(json: JSONObject) = ScannedCard(
            card = ScryfallCard(
                id = json.getString("id"),
                oracleId = json.optStringOrNull("oracleId"),
                name = json.getString("name"),
                printedName = json.optStringOrNull("printedName"),
                setCode = json.getString("setCode"),
                setName = json.getString("setName"),
                collectorNumber = json.getString("collectorNumber"),
                lang = json.getString("lang"),
                imageUrl = json.optStringOrNull("imageUrl"),
            ),
            foil = json.getBoolean("foil"),
            proxy = json.getBoolean("proxy"),
            count = json.getInt("count"),
        )
    }
}

class SessionStore(private val file: File) {
    fun load(): ScanSession? = try {
        file.takeIf { it.exists() }?.readText()?.let(ScanSession::fromJson)
    } catch (e: Exception) {
        // Eine Sitzung im alten Format (vor Phase 4) lässt sich nicht übernehmen.
        null
    }

    fun save(session: ScanSession?) {
        if (session == null) file.delete() else file.writeText(session.toJson())
    }
}

/**
 * Hält die laufende Sitzung, sichert jede Änderung im [store] und übergibt sie beim Beenden an die
 * Warteschlange. Ohne Android, damit es testbar ist. Alle Aufrufe kommen aus dem Main-Thread.
 */
class SessionHolder(
    private val store: SessionStore,
    private val scope: CoroutineScope,
    /** Legt die Sitzung dauerhaft in die Warteschlange. */
    private val enqueue: (ScanUpload) -> Unit,
    /** Sendet die Warteschlange; kann dauern. */
    private val send: suspend () -> Unit,
    private val onChange: (ScanSession?) -> Unit,
) {
    var current: ScanSession? = store.load()
        private set

    fun set(session: ScanSession?) {
        store.save(session)
        current = session
        onChange(session)
    }

    /**
     * Beendet die Sitzung: Sie kommt in die Warteschlange und ist sofort geschlossen, gesendet wird danach.
     * Dazwischen darf nichts warten. Sonst bleibt die Sitzung offen, und ein zweites „Beenden“ bucht alle
     * Karten noch einmal. Wirft, wenn die Warteschlange nicht schreibbar ist; die Sitzung bleibt dann offen.
     */
    fun finish() {
        val s = current ?: return
        val upload = if (s.cards.isNotEmpty() || s.replaceDeck) s.toUpload(UUID.randomUUID().toString()) else null
        upload?.let(enqueue)
        set(null)
        if (upload != null) scope.launch { runCatching { send() } }
    }
}
