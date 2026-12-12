package app.cardscanner.scan

import app.cardscanner.ScryfallCard
import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.CollectionRepository.ScanLine
import app.cardscanner.data.CollectionRepository.Target
import app.cardscanner.data.LocationKind
import app.cardscanner.data.ScanUpload
import app.cardscanner.data.optStringOrNull
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Gescannte Exemplare einer Druckversion mit Foil und Proxy. */
data class ScannedCard(val card: ScryfallCard, val foil: Boolean, val proxy: Boolean, val count: Int) {
    val key get() = keyOf(card.id, foil, proxy)

    companion object {
        fun keyOf(scryfallId: String, foil: Boolean, proxy: Boolean) = "$scryfallId|$foil|$proxy"
    }
}

/**
 * Eine laufende Scan-Sitzung. Sie zählt nur auf dem Handy; erst beim Beenden geht sie als Ganzes zum
 * Server. Wird nach jeder Änderung gespeichert, damit sie einen Absturz oder das Beenden der App übersteht.
 */
data class ScanSession(
    /** Ziel der Sitzung, null: ohne Lagerort. */
    val target: Target?,
    val locationLabel: String,
    val foil: Boolean,
    /** Proxy-Modus: alles in dieser Sitzung gilt als Proxy (fest an im Lagerort „Proxies“). */
    val proxy: Boolean = false,
    /** „Deck ersetzen“ (Inventur): Im Deck bleibt nur, was gescannt wurde. */
    val replaceDeck: Boolean,
    /** Gescannte Karten, die zuletzt gescannte zuerst. */
    val cards: List<ScannedCard> = emptyList(),
) {
    val total get() = cards.sumOf { it.count }

    fun count(key: String) = cards.find { it.key == key }?.count ?: 0

    /** Zählt ein Exemplar dazu und holt die Karte nach oben. */
    fun add(card: ScryfallCard, foil: Boolean, proxy: Boolean): ScanSession {
        val key = ScannedCard.keyOf(card.id, foil, proxy)
        val count = count(key) + 1
        return copy(cards = listOf(ScannedCard(card, foil, proxy, count)) + cards.filter { it.key != key })
    }

    /** Ändert die Anzahl, ohne die Reihenfolge zu ändern. Bei 0 verschwindet die Karte aus der Sitzung. */
    fun change(key: String, delta: Int): ScanSession = copy(
        cards = cards.mapNotNull { if (it.key == key) it.copy(count = it.count + delta).takeIf { c -> c.count > 0 } else it },
    )

    fun discard(key: String) = copy(cards = cards.filter { it.key != key })

    fun toggleFoil(key: String) = rekey(key) { it.copy(foil = !it.foil) }

    fun toggleProxy(key: String) = rekey(key) { it.copy(proxy = !it.proxy) }

    /** Ändert Foil oder Proxy; gibt es die neue Variante schon, werden beide zusammengeführt. */
    private fun rekey(key: String, change: (ScannedCard) -> ScannedCard): ScanSession {
        val old = cards.find { it.key == key } ?: return this
        val new = change(old)
        val existing = cards.find { it.key == new.key }
        val merged = new.copy(count = new.count + (existing?.count ?: 0))
        return copy(cards = cards.filter { it.key != new.key }.map { if (it.key == key) merged else it })
    }

    /** Die Sitzung für die Warteschlange. Die [id] macht wiederholtes Senden unschädlich. */
    fun toUpload(id: String): ScanUpload = ScanUpload(
        id = id,
        label = locationLabel,
        cards = total,
        body = CollectionRepository.scanBody(target, replaceDeck, cards.reversed().map { ScanLine(it.card, it.foil, it.proxy, it.count) }),
    )

    fun toJson(): String = JSONObject().apply {
        put("target", target?.let { JSONObject().put("kind", it.kind.name).put("name", it.name) } ?: JSONObject.NULL)
        put("locationLabel", locationLabel)
        put("foil", foil)
        put("proxy", proxy)
        put("replaceDeck", replaceDeck)
        put("cards", JSONArray(cards.map { it.toJson() }))
    }.toString()

    companion object {
        fun fromJson(text: String): ScanSession {
            val json = JSONObject(text)
            val target = json.optJSONObject("target")
            val cards = json.getJSONArray("cards")
            return ScanSession(
                target = target?.let { Target(LocationKind.valueOf(it.getString("kind")), it.getString("name")) },
                locationLabel = json.getString("locationLabel"),
                foil = json.getBoolean("foil"),
                proxy = json.optBoolean("proxy", false),
                replaceDeck = json.getBoolean("replaceDeck"),
                cards = List(cards.length()) { scannedFromJson(cards.getJSONObject(it)) },
            )
        }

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
