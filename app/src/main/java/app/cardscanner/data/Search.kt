package app.cardscanner.data

import java.text.Normalizer

/** Suche, die Akzente, Groß-/Kleinschreibung und Satzzeichen ignoriert und auf Wunsch Tippfehler verzeiht. */
object Search {

    private val MARKS = Regex("\\p{Mn}+")
    private val NOT_ALNUM = Regex("[^\\p{L}\\p{N}]+")

    /** „Dáin's Forge“ → „dains forge“, „Straße“ → „strasse“, „Æther“ → „aether“. */
    fun normalize(text: String): String {
        val replaced = text.lowercase()
            .replace("ß", "ss").replace("æ", "ae").replace("œ", "oe").replace("ø", "o")
            // Apostrophe verbinden („Aang's“ → „aangs“), andere Zeichen trennen Wörter.
            .replace("'", "").replace("’", "")
        return Normalizer.normalize(replaced, Normalizer.Form.NFD).replace(MARKS, "")
            .replace(NOT_ALNUM, " ").trim()
    }

    fun words(text: String): List<String> = normalize(text).split(' ').filter { it.isNotEmpty() }

    /** Kommt [word] (normalisiert) in einem der [texts] vor? */
    fun contains(texts: List<String>, word: String): Boolean = texts.any { normalize(it).contains(word) }

    /**
     * Wie [contains], aber mit Tippfehlern: Ein Wort des Textes (oder sein Anfang) darf sich um wenige Buchstaben
     * unterscheiden. Kurze Wörter bis 3 Buchstaben müssen stimmen, bis 7 Buchstaben ist ein Fehler erlaubt, darüber zwei.
     */
    fun similar(texts: List<String>, word: String): Boolean {
        if (contains(texts, word)) return true
        val allowed = when {
            word.length <= 3 -> return false
            word.length <= 7 -> 1
            else -> 2
        }
        return texts.any { text ->
            words(text).any { w ->
                distance(word, w) <= allowed ||
                    (w.length > word.length && distance(word, w.take(word.length)) <= allowed)
            }
        }
    }

    /** Editierdistanz mit Vertauschen benachbarter Buchstaben („Dian“ ↔ „Dain“ ist 1). */
    fun distance(a: String, b: String): Int {
        if (a == b) return 0
        val d = Array(a.length + 1) { IntArray(b.length + 1) }
        for (i in 0..a.length) d[i][0] = i
        for (j in 0..b.length) d[0][j] = j
        for (i in 1..a.length) {
            for (j in 1..b.length) {
                val cost = if (a[i - 1] == b[j - 1]) 0 else 1
                d[i][j] = minOf(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
                if (i > 1 && j > 1 && a[i - 1] == b[j - 2] && a[i - 2] == b[j - 1]) {
                    d[i][j] = minOf(d[i][j], d[i - 2][j - 2] + 1)
                }
            }
        }
        return d[a.length][b.length]
    }
}
