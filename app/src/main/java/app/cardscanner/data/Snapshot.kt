package app.cardscanner.data

import org.json.JSONObject
import java.time.OffsetDateTime

/** Der Stand des Servers, umgesetzt in die Tabellen der lokalen Kopie. */
data class Snapshot(
    val locations: List<StorageLocation>,
    val entries: List<CollectionEntry>,
    val moves: List<OpenMove>,
) {
    companion object {
        fun parse(stand: JSONObject): Snapshot {
            val locations = stand.getJSONArray("lagerorte").objects().map {
                StorageLocation(
                    id = it.getLong("id"),
                    kind = kindOf(it.getString("art")),
                    name = it.getString("name"),
                    container = Container.of(it.optStringOrNull("behaelter")),
                    displayName = it.optStringOrNull("anzeigename"),
                    images = it.optJSONArray("bilder")?.let { a -> List(a.length()) { i -> a.optString(i) }.joinToString("\n") },
                )
            }
            val entries = stand.getJSONArray("eintraege").objects().map {
                val added = parseTime(it.optString("hinzugefuegt"))
                CollectionEntry(
                    id = it.getLong("id"),
                    scryfallId = it.getString("scryfall_id"),
                    oracleId = it.optStringOrNull("oracle_id"),
                    name = it.getString("name"),
                    printedName = it.optStringOrNull("printed_name"),
                    setCode = it.optString("set_code"),
                    setName = it.optString("set_name"),
                    collectorNumber = it.optString("collector_number"),
                    lang = it.optString("lang"),
                    imageUrl = it.optStringOrNull("image_url"),
                    foil = it.getBoolean("foil"),
                    proxy = it.getBoolean("proxy"),
                    locationId = if (it.isNull("lagerort_id")) null else it.getLong("lagerort_id"),
                    quantity = it.getInt("anzahl"),
                    addedAt = added,
                    updatedAt = added,
                    rarity = it.optStringOrNull("seltenheit"),
                    price = if (it.isNull("preis")) null else it.optDouble("preis").takeUnless(Double::isNaN),
                )
            }
            val moves = stand.getJSONArray("umstecken").objects().map {
                OpenMove(
                    id = it.getLong("nummer"),
                    deck = it.getString("deck"),
                    card = it.getString("karte"),
                    quantity = it.getInt("anzahl"),
                    printing = it.getString("druck"),
                    source = it.getString("von"),
                    target = it.getString("nach"),
                    foil = it.optBoolean("foil"),
                    proxy = it.optBoolean("proxy"),
                )
            }
            return Snapshot(locations, entries, moves)
        }

        /** Eine Karte aus `/api/karten`. */
        fun card(json: JSONObject) = CardInfo(
            oracleId = json.getString("oracle_id"),
            name = json.getString("name"),
            nameDe = json.optStringOrNull("name_de"),
            cost = json.optString("kosten"),
            type = json.optString("typ"),
            manaValue = json.optInt("manawert"),
            colors = json.optString("farben", "C"),
            colorIdentity = json.optString("farbidentitaet", "C"),
            mainType = json.optString("haupttyp", "Other"),
            text = json.optString("text"),
            textDe = json.optStringOrNull("text_de"),
            stats = json.optStringOrNull("werte"),
            image = json.optStringOrNull("bild"),
            priceFrom = if (json.isNull("preis_ab")) null else json.optDouble("preis_ab").takeUnless(Double::isNaN),
        )

        fun kindOf(art: String) = if (art == "deck") LocationKind.DECK else LocationKind.BULK

        fun artOf(kind: LocationKind) = if (kind == LocationKind.DECK) "deck" else "bulk"

        private fun parseTime(text: String): Long =
            runCatching { OffsetDateTime.parse(text).toInstant().toEpochMilli() }.getOrDefault(0L)
    }
}

internal fun org.json.JSONArray.objects(): List<JSONObject> = List(length()) { getJSONObject(it) }

internal fun JSONObject.optStringOrNull(key: String): String? = if (isNull(key)) null else optString(key).ifEmpty { null }
