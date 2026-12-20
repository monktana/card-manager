package app.cardscanner.data

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject

/** Eine Deckliste, wie der Server sie unter `/api/decks` liefert. Die App ändert daran nichts. */
data class Deck(
    val id: Long,
    /** Technischer Name, z. B. „vivi-ornitier“. */
    val name: String,
    /** Wie das Deck in der App heißt: selbst gesetzt oder der Commander. */
    val displayName: String,
    /** Der Anzeigename ist selbst gesetzt, nicht vom Commander abgeleitet. */
    val ownDisplayName: Boolean,
    /** Mit einem Lagerort verknüpft; sonst eine Deckidee. */
    val built: Boolean,
    /** Lagerort eines gebauten Decks. */
    val locationId: Long?,
    /** Karten in Commander und Deck, ohne Kandidaten. */
    val cardCount: Int,
    val hints: List<String>,
    val notes: String,
    val lines: List<DeckLine>,
    val missing: List<MissingCard>,
    val surplus: List<Pair<String, Int>>,
    val plannedSwaps: List<PlannedSwap>,
    val moves: List<DeckMove>,
    val analysis: DeckAnalysis,
    val log: List<LogEntry>,
) {
    val commanders: List<DeckLine> get() = lines.filter { it.section == Section.COMMANDER }

    /** Nichtlands in Commander und Deck, nach Manawert (7 steht für 7+) und Haupttyp. */
    val curve: Map<Int, Map<String, Int>>
        get() = lines.filter { it.section != Section.CANDIDATES && !it.land }
            .groupBy { minOf(it.manaValue, 7) }
            .toSortedMap()
            .mapValues { (_, group) -> group.groupBy { it.mainType }.mapValues { (_, l) -> l.sumOf { it.quantity } } }

    /** Was noch zu beschaffen ist, über alle fehlenden Karten. */
    val toBuy: Int get() = missing.sumOf { it.toBuy }

    companion object {
        fun parse(json: JSONObject) = Deck(
            id = json.getLong("id"),
            name = json.getString("name"),
            displayName = json.optString("anzeigename").ifEmpty { json.getString("name") },
            ownDisplayName = json.optBoolean("eigener_anzeigename"),
            built = json.getBoolean("gebaut"),
            locationId = if (json.isNull("lagerort_id")) null else json.getLong("lagerort_id"),
            cardCount = json.getInt("karten"),
            hints = json.getJSONArray("hinweise").strings(),
            notes = json.optString("notizen", ""),
            lines = json.getJSONArray("zeilen").objects().map(DeckLine::parse),
            missing = json.getJSONArray("fehlende_karten").objects().map(MissingCard::parse),
            surplus = json.getJSONArray("ueberzaehlig_im_lagerort").objects()
                .map { it.getString("name") to it.getInt("anzahl") },
            plannedSwaps = json.getJSONArray("geplante_tausche").objects().map(PlannedSwap::parse),
            moves = json.getJSONArray("umstecken").objects().map(DeckMove::parse),
            analysis = DeckAnalysis.parse(json.getJSONObject("auswertung")),
            log = json.getJSONArray("protokoll").objects()
                .map { LogEntry(it.getString("wann"), it.getString("wer"), it.getString("was")) },
        )

        /** Für die lokale Kopie: Was die App nicht versteht, wird ausgelassen statt abzustürzen. */
        fun parseOrNull(text: String): Deck? = try {
            parse(JSONObject(text))
        } catch (e: JSONException) {
            null
        }
    }
}

enum class Section(val label: String) {
    COMMANDER("Commander"), DECK("Deck"), CANDIDATES("Kandidaten");

    companion object {
        fun of(value: String) = when (value) {
            "commander" -> COMMANDER
            "kandidaten" -> CANDIDATES
            else -> DECK
        }
    }
}

data class DeckLine(
    val oracleId: String,
    val section: Section,
    val quantity: Int,
    val category: String?,
    val proxyPlanned: Boolean,
    val name: String,
    val cost: String,
    val type: String,
    val manaValue: Int,
    val colorIdentity: String,
    /** Land, Creature, Planeswalker, Battle, Instant, Sorcery, Artifact, Enchantment oder Other. */
    val mainType: String,
    val land: Boolean,
    val image: String?,
) {
    companion object {
        fun parse(json: JSONObject) = DeckLine(
            oracleId = json.getString("oracle_id"),
            section = Section.of(json.getString("bereich")),
            quantity = json.getInt("anzahl"),
            category = json.stringOrNull("kategorie"),
            proxyPlanned = json.optBoolean("als_proxy_geplant"),
            name = json.getString("name"),
            cost = json.optString("kosten", ""),
            type = json.optString("typ", ""),
            manaValue = json.getInt("manawert"),
            colorIdentity = json.optString("farbidentitaet", "C"),
            mainType = json.getString("haupttyp"),
            land = json.getBoolean("land"),
            image = json.stringOrNull("bild"),
        )
    }
}

data class MissingCard(
    val name: String,
    val missing: Int,
    /** Frei vorhanden, muss nur umgesteckt werden. */
    val toMove: Int,
    /** Lagerorte der freien Exemplare, jeder einmal, z. B. „Bulk: Box 1“. */
    val lying: List<String>,
    val toBuy: Int,
    /** Lagerorte mit technischem Namen, z. B. „Deck: aang“; zum Anzeigen [otherDeckNames]. */
    val onlyInOtherDecks: List<String>,
) {
    /** Anzeigenamen der Decks, in denen die Karte steckt. */
    fun otherDeckNames(decks: List<Deck>): List<String> = onlyInOtherDecks.map { label ->
        val name = label.removePrefix("Deck: ")
        decks.find { it.name == name }?.displayName ?: name
    }

    companion object {
        fun parse(json: JSONObject) = MissingCard(
            name = json.getString("name"),
            missing = json.getInt("fehlt"),
            toMove = json.optInt("umzustecken"),
            lying = json.optJSONArray("liegt_in")?.objects().orEmpty().map { it.getString("lagerort") }.distinct(),
            toBuy = json.optInt("zu_beschaffen"),
            onlyInOtherDecks = json.optJSONArray("nur_in_anderen_decks")?.strings().orEmpty(),
        )
    }
}

data class PlannedSwap(
    val number: Long,
    val out: String?,
    val into: String?,
    val quantity: Int,
    val reason: String?,
    val possibleNow: Boolean,
    val toBuy: Int,
    val proxyPlanned: Boolean,
) {
    companion object {
        fun parse(json: JSONObject) = PlannedSwap(
            number = json.getLong("nummer"),
            out = json.stringOrNull("raus"),
            into = json.stringOrNull("rein"),
            quantity = json.getInt("anzahl"),
            reason = json.stringOrNull("grund"),
            possibleNow = json.optBoolean("jetzt_möglich"),
            toBuy = json.optInt("zu_beschaffen"),
            proxyPlanned = json.optBoolean("als_proxy_geplant"),
        )
    }
}

data class DeckMove(
    val card: String,
    val quantity: Int,
    val printing: String,
    val source: String,
    val target: String,
    val foil: Boolean,
    val proxy: Boolean,
) {
    companion object {
        fun parse(json: JSONObject) = DeckMove(
            card = json.getString("karte"),
            quantity = json.getInt("anzahl"),
            printing = json.optString("druck", ""),
            source = json.optString("von", ""),
            target = json.optString("nach", ""),
            foil = json.optBoolean("foil"),
            proxy = json.optBoolean("proxy"),
        )
    }
}

data class LogEntry(val at: String, val author: String, val text: String)

data class ColorStats(val name: String, val symbols: Int, val lands: Int, val nonlandSources: List<String>) {
    /** Wie viele Quellen dieses Mana erzeugen: Lands (mit Anzahl) und andere Karten. */
    val sources: Int get() = lands + nonlandSources.size
}

/** Ein Token, das Karten des Decks erzeugen. [power] ist „1/1“ oder leer. */
data class DeckToken(
    val name: String,
    val power: String,
    val colors: String,
    val type: String,
    val text: String,
    val cards: List<String>,
    val image: String?,
)

/** Die Auswertung vom Server (wie das Werkzeug `auswertung` bei Claude), ohne Kandidaten. */
data class DeckAnalysis(
    val lands: Int,
    val nonlands: Int,
    val averageManaValue: Double,
    val types: List<Pair<String, Int>>,
    val colors: List<ColorStats>,
    val landsWithoutMana: List<String>,
    val notes: List<String>,
    val tokens: List<DeckToken> = emptyList(),
) {
    companion object {
        fun parse(json: JSONObject) = DeckAnalysis(
            lands = json.getInt("lands"),
            nonlands = json.getInt("nichtlands"),
            averageManaValue = json.getDouble("durchschnittlicher_manawert"),
            types = json.getJSONObject("kartentypen").counts(),
            colors = json.getJSONObject("farben").let { colors ->
                colors.keys().asSequence().map { name ->
                    val c = colors.getJSONObject(name)
                    ColorStats(name, c.getInt("farbsymbole"), c.getInt("lands"), c.getJSONArray("nichtland_quellen").strings())
                }.sortedBy { COLOR_ORDER.indexOf(it.name).let { i -> if (i < 0) COLOR_ORDER.size else i } }.toList()
            },
            landsWithoutMana = json.optJSONArray("lands_ohne_eigenes_mana")?.strings().orEmpty(),
            notes = json.optJSONArray("hinweise")?.strings().orEmpty(),
            tokens = json.optJSONArray("token")?.let { array ->
                (0 until array.length()).map { i ->
                    val t = array.getJSONObject(i)
                    DeckToken(
                        name = t.getString("token"),
                        power = t.optString("staerke", ""),
                        colors = t.optString("farben", ""),
                        type = t.optString("typ", ""),
                        text = t.optString("text", ""),
                        cards = t.getJSONArray("karten").strings(),
                        image = t.stringOrNull("bild"),
                    )
                }
            }.orEmpty(),
        )
    }
}

private fun JSONArray.strings(): List<String> = (0 until length()).map { getString(it) }

/** Nach Anzahl absteigend. */
private fun JSONObject.counts(): List<Pair<String, Int>> =
    keys().asSequence().map { it to getInt(it) }.sortedByDescending { it.second }.toList()

private val COLOR_ORDER = listOf("Weiß", "Blau", "Schwarz", "Rot", "Grün", "Farblos")

private fun JSONObject.stringOrNull(key: String): String? = if (isNull(key)) null else getString(key)
