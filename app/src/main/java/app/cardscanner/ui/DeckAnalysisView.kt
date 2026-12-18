package app.cardscanner.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import app.cardscanner.data.CardInfo
import app.cardscanner.data.Deck
import app.cardscanner.data.DeckLine
import app.cardscanner.data.Section
import java.util.Locale
import kotlin.math.cos
import kotlin.math.sin

// Farben der Diagramme. Kartenfarben in den Magic-Farben, Kartentypen wie üblich (Kreaturen rot, Lands grau).
private val CARD_COLORS = linkedMapOf(
    "W" to Color(0xFFF3E7B0),
    "U" to Color(0xFF6B8CFF),
    "B" to Color(0xFF9C8AB4),
    "R" to Color(0xFFFF6B6B),
    "G" to Color(0xFF7ED957),
    "C" to Color(0xFFD0D0D0),
    "M" to Color(0xFFD9B97A),
)
private val COLOR_LABELS = mapOf(
    "W" to "Weiß", "U" to "Blau", "B" to "Schwarz", "R" to "Rot", "G" to "Grün", "C" to "Farblos", "M" to "Mehrfarbig",
)
/** Namen der Farben in der Auswertung vom Server. */
private val SERVER_COLORS = mapOf(
    "Weiß" to "W", "Blau" to "U", "Schwarz" to "B", "Rot" to "R", "Grün" to "G", "Farblos" to "C",
)
private val GENERIC = "generisch"

internal val TYPE_COLORS = linkedMapOf(
    "Creature" to Color(0xFFFF6B6B),
    "Planeswalker" to Color(0xFFB388FF),
    "Battle" to Color(0xFFFFA94D),
    "Instant" to Color(0xFF6B8CFF),
    "Sorcery" to Color(0xFF7ED957),
    "Artifact" to Color(0xFFC8C8C8),
    "Enchantment" to Color(0xFFFFD966),
    "Other" to Color(0xFF4DD0C4),
    "Land" to Color(0xFF6A6A6A),
)

private enum class CurveBy(val label: String) { COLOR("Farbe"), TYPE("Kartentyp") }

/** Auswertung eines Decks, jede Auswertung auf einer eigenen Kachel. Kandidaten zählen nicht mit. */
@Composable
internal fun DeckAnalysisView(deck: Deck, cards: Map<String, CardInfo>, value: Double?) {
    val a = deck.analysis
    val inDeck = deck.lines.filter { it.section != Section.CANDIDATES }
    val nonlands = inDeck.filter { !it.land }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Panel(null) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                Stat("Karten", "${a.lands + a.nonlands}")
                Stat("Lands", "${a.lands}")
                Stat("Nichtlands", "${a.nonlands}")
                value?.let { Stat("Wert", euro(it)) }
            }
        }
        CurvePanel(nonlands, cards, a.averageManaValue)
        CostPanel(nonlands, a.colors.associate { (SERVER_COLORS[it.name] ?: it.name) to it.symbols })
        ProductionPanel(deck, a.colors.associate { (SERVER_COLORS[it.name] ?: it.name) to it.sources }, a.landsWithoutMana)
        Panel("Kartentypen") {
            val slices = a.types.map { (t, n) -> Slice(TYPE_LABELS[t] ?: t, n, TYPE_COLORS[t] ?: MaterialTheme.colorScheme.onSurfaceVariant) }
            Legend(slices)
            PieChart(slices)
        }
        SubtypePanel(inDeck)
        if (a.tokens.isNotEmpty()) TokenPanel(deck)
        a.notes.forEach {
            Text(
                it.replace("lands_ohne_eigenes_mana", "„Lands ohne eigenes Mana“"),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun Panel(title: String?, content: @Composable ColumnScope.() -> Unit) {
    Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp), color = MaterialTheme.colorScheme.surfaceContainer) {
        Column(Modifier.padding(16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            title?.let {
                Text(it, style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(8.dp))
            }
            content()
        }
    }
}

@Composable
private fun Stat(label: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(value, style = MaterialTheme.typography.titleLarge)
        Text(label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Farbe einer Karte für die Manakurve: eine Farbe, „M“ für mehrfarbig, „C“ für farblos. */
internal fun colorKey(line: DeckLine, card: CardInfo?): String {
    val colors = (card?.colors ?: ManaSymbols.symbols(line.cost).joinToString(""))
        .filter { it in "WUBRG" }.toSet()
    return when (colors.size) {
        0 -> "C"
        1 -> colors.first().toString()
        else -> "M"
    }
}

@Composable
private fun CurvePanel(nonlands: List<DeckLine>, cards: Map<String, CardInfo>, average: Double) {
    var by by rememberSaveable { mutableStateOf(CurveBy.COLOR) }
    Panel("Manakurve") {
        val key: (DeckLine) -> String =
            if (by == CurveBy.COLOR) ({ colorKey(it, cards[it.oracleId]) }) else ({ it.mainType })
        val colors = if (by == CurveBy.COLOR) CARD_COLORS else TYPE_COLORS
        val buckets = (0..7).associateWith { mv ->
            nonlands.filter { minOf(it.manaValue, 7) == mv }.groupBy(key).mapValues { (_, l) -> l.sumOf { it.quantity } }
        }
        val totals = colors.keys.associateWith { k -> buckets.values.sumOf { it[k] ?: 0 } }.filterValues { it > 0 }
        val labels = if (by == CurveBy.COLOR) COLOR_LABELS else TYPE_LABELS
        Legend(totals.map { (k, n) -> Slice(labels[k] ?: k, n, colors.getValue(k)) })
        StackedBars(buckets, colors.keys.reversed(), colors, labels)
        Row(Modifier.padding(top = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Box {
                var open by remember { mutableStateOf(false) }
                OutlinedButton(onClick = { open = true }) { Text("${by.label} ▾") }
                DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
                    CurveBy.entries.forEach {
                        DropdownMenuItem(text = { Text(it.label) }, onClick = { by = it; open = false })
                    }
                }
            }
            Spacer(Modifier.width(16.dp))
            Text("Ø ", color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(String.format(Locale.GERMANY, "%.2f", average), fontWeight = FontWeight.Bold)
        }
    }
}

/** Gestapelte Säulen je Manawert; [stack] von der Grundlinie nach oben. Tippen zeigt die Zahlen einer Säule. */
@Composable
private fun StackedBars(
    buckets: Map<Int, Map<String, Int>>,
    stack: List<String>,
    colors: Map<String, Color>,
    labels: Map<String, String>,
) {
    val max = buckets.values.maxOf { it.values.sum() }.coerceAtLeast(1)
    val chartHeight = 150.dp
    var picked by rememberSaveable { mutableStateOf<Int?>(null) }
    val gap = MaterialTheme.colorScheme.surfaceContainer
    Row(Modifier.fillMaxWidth().height(chartHeight + 72.dp), verticalAlignment = Alignment.Bottom) {
        buckets.forEach { (value, counts) ->
            val total = counts.values.sum()
            Column(
                Modifier.weight(1f).fillMaxHeight().clickable { picked = if (picked == value) null else value },
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Bottom,
            ) {
                if (total > 0) Text("$total", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Bold)
                val segments = stack.reversed().mapNotNull { k -> counts[k]?.let { k to it } }
                segments.forEachIndexed { i, (k, n) ->
                    val shape = if (i == 0) RoundedCornerShape(topStart = 4.dp, topEnd = 4.dp) else RoundedCornerShape(0.dp)
                    Box(
                        Modifier
                            .padding(horizontal = 5.dp)
                            .fillMaxWidth()
                            .height((chartHeight * n / max).coerceAtLeast(2.dp))
                            .clip(shape)
                            .background(colors[k] ?: MaterialTheme.colorScheme.onSurfaceVariant),
                    )
                    // 2 dp Abstand zwischen den Segmenten in der Farbe der Kachel.
                    if (i < segments.lastIndex) Box(Modifier.padding(horizontal = 5.dp).fillMaxWidth().height(2.dp).background(gap))
                }
                HorizontalDivider(color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    if (value == 7) "7+" else "$value",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = if (picked == value) FontWeight.Bold else FontWeight.Normal,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
        }
    }
    picked?.let { value ->
        val counts = buckets.getValue(value)
        Text(
            "Manawert ${if (value == 7) "7+" else value}: " +
                if (counts.isEmpty()) "keine Karten"
                else stack.reversed().filter { it in counts }.joinToString(", ") { "${counts.getValue(it)} ${labels[it] ?: it}" },
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}

/** Farbsymbole in den Manakosten, auf Wunsch mit generischem Mana. */
@Composable
private fun CostPanel(nonlands: List<DeckLine>, symbols: Map<String, Int>) {
    var generic by rememberSaveable { mutableStateOf(false) }
    Panel("Manakosten") {
        val genericCount = nonlands.sumOf { line ->
            ManaSymbols.symbols(line.cost).sumOf { it.toIntOrNull() ?: 0 } * line.quantity
        }
        val counts = CARD_COLORS.keys.mapNotNull { k -> symbols[k]?.takeIf { it > 0 }?.let { k to it } } +
            listOfNotNull((GENERIC to genericCount).takeIf { generic && genericCount > 0 })
        val slices = counts.map { (k, n) ->
            if (k == GENERIC) Slice("Generisch", n, Color(0xFF8A8A8A)) else Slice(COLOR_LABELS.getValue(k), n, CARD_COLORS.getValue(k))
        }
        Legend(slices)
        PieChart(slices)
        Toggle("Generisches Mana", generic) { generic = it }
    }
}

/** Manaquellen je Farbe: Lands (mit Anzahl) und andere Karten. */
@Composable
private fun ProductionPanel(deck: Deck, sources: Map<String, Int>, landsWithoutMana: List<String>) {
    var all by rememberSaveable { mutableStateOf(false) }
    Panel("Manaquellen") {
        val identity = deck.commanders.joinToString("") { it.colorIdentity }.filter { it in "WUBRG" }
        val shown = CARD_COLORS.keys.filter { k ->
            (sources[k] ?: 0) > 0 && (all || identity.isEmpty() || k == "C" || k in identity)
        }
        val slices = shown.map { Slice(COLOR_LABELS.getValue(it), sources.getValue(it), CARD_COLORS.getValue(it)) }
        Legend(slices)
        PieChart(slices)
        Toggle("Alle Farben", all) { all = it }
        if (landsWithoutMana.isNotEmpty()) {
            Text(
                "Lands ohne eigenes Mana: " + landsWithoutMana.joinToString(", "),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
private fun Toggle(label: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label)
        Spacer(Modifier.width(12.dp))
        Switch(checked = checked, onCheckedChange = onChange)
    }
}

/** Untertypen der Nichtlands (z. B. Elf, Warrior), die fünf häufigsten und der Rest. */
@Composable
private fun SubtypePanel(inDeck: List<DeckLine>) {
    val counts = inDeck.filter { !it.land }
        .flatMap { line -> subtypes(line.type).map { it to line.quantity } }
        .groupBy({ it.first }, { it.second }).mapValues { it.value.sum() }
        .entries.sortedWith(compareByDescending<Map.Entry<String, Int>> { it.value }.thenBy { it.key })
    if (counts.isEmpty()) return
    val top = counts.take(5).map { it.key to it.value } +
        listOfNotNull(counts.drop(5).sumOf { it.value }.takeIf { it > 0 }?.let { "Andere" to it })
    val max = top.maxOf { it.second }
    Panel("Untertypen") {
        top.forEach { (name, n) ->
            Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(name, Modifier.width(96.dp), textAlign = TextAlign.End, maxLines = 1)
                Spacer(Modifier.width(8.dp))
                Box(Modifier.weight(1f)) {
                    Box(
                        Modifier.fillMaxWidth(n.toFloat() / max).height(24.dp)
                            .clip(RoundedCornerShape(topEnd = 4.dp, bottomEnd = 4.dp))
                            .background(MaterialTheme.colorScheme.primary),
                    )
                }
                Text("$n", Modifier.width(32.dp), textAlign = TextAlign.End)
            }
        }
    }
}

/** „Legendary Creature — Human Warrior Ally // …“ → Human, Warrior, Ally (jeder Untertyp einmal je Karte). */
internal fun subtypes(type: String): List<String> =
    type.split(" // ").flatMap { face -> face.substringAfter(" — ", "").split(' ').filter { it.isNotBlank() } }.distinct()

@Composable
private fun TokenPanel(deck: Deck) {
    Panel("Token") {
        deck.analysis.tokens.forEach { t ->
            Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                CardThumb(t.image, t.name, width = 72.dp)
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(listOf(t.power, t.name).filter { it.isNotEmpty() }.joinToString(" "), fontWeight = FontWeight.Medium)
                    Text("Erzeugt von:", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(t.cards.joinToString(", "), style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
    }
}

internal data class Slice(val label: String, val value: Int, val color: Color)

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Legend(slices: List<Slice>) {
    FlowRow(
        Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterHorizontally),
    ) {
        slices.forEach { s ->
            Row(Modifier.padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(10.dp).clip(CircleShape).background(s.color))
                Spacer(Modifier.width(4.dp))
                Text("${s.label} ${s.value}", style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

/** Kreisdiagramm mit Beschriftung außen; winzige Stücke bleiben ohne Beschriftung (sie stehen in der Legende). */
@Composable
private fun PieChart(slices: List<Slice>) {
    val total = slices.sumOf { it.value }
    if (total == 0) {
        Text("Keine Daten.", color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(16.dp))
        return
    }
    val measurer = rememberTextMeasurer()
    val style = MaterialTheme.typography.bodyMedium.copy(color = MaterialTheme.colorScheme.onSurface)
    val gap = MaterialTheme.colorScheme.surfaceContainer
    Canvas(Modifier.fillMaxWidth().height(200.dp).padding(vertical = 8.dp)) {
        val radius = minOf(size.height / 2 - 8.dp.toPx(), size.width / 2 - 96.dp.toPx())
        val center = Offset(size.width / 2, size.height / 2)
        var start = -90f
        slices.forEach { s ->
            val sweep = 360f * s.value / total
            drawArc(s.color, start, sweep, useCenter = true, topLeft = center - Offset(radius, radius), size = Size(radius * 2, radius * 2))
            start += sweep
        }
        if (slices.size > 1) {
            start = -90f
            slices.forEach { s ->
                val a = Math.toRadians(start.toDouble())
                drawLine(gap, center, center + Offset(cos(a).toFloat(), sin(a).toFloat()) * radius, 2.dp.toPx())
                start += 360f * s.value / total
            }
        }
        // Beschriftungen außen; je Seite von oben nach unten so verschoben, dass sie sich nicht überlappen.
        class Label(val slice: Slice, val dir: Offset, val layout: TextLayoutResult, var y: Float)
        val labels = mutableListOf<Label>()
        start = -90f
        slices.forEach { s ->
            val sweep = 360f * s.value / total
            if (sweep >= 6f) {
                val mid = Math.toRadians((start + sweep / 2).toDouble())
                val dir = Offset(cos(mid).toFloat(), sin(mid).toFloat())
                labels += Label(s, dir, measurer.measure(s.label, style), (center + dir * (radius + 12.dp.toPx())).y)
            }
            start += sweep
        }
        labels.groupBy { it.dir.x >= 0 }.values.forEach { side ->
            var bottom = Float.NEGATIVE_INFINITY
            side.sortedBy { it.y }.forEach { label ->
                val half = label.layout.size.height / 2f
                label.y = maxOf(label.y, bottom + half)
                bottom = label.y + half
            }
        }
        labels.forEach { label ->
            val right = label.dir.x >= 0
            val p1 = center + label.dir * radius
            val p2 = Offset((center + label.dir * (radius + 12.dp.toPx())).x, label.y)
            val p3 = p2 + Offset(if (right) 10.dp.toPx() else -10.dp.toPx(), 0f)
            drawLine(label.slice.color, p1, p2, 1.dp.toPx())
            drawLine(label.slice.color, p2, p3, 1.dp.toPx())
            val x = (if (right) p3.x + 4.dp.toPx() else p3.x - 4.dp.toPx() - label.layout.size.width)
                .coerceIn(0f, size.width - label.layout.size.width)
            drawText(label.layout, topLeft = Offset(x, label.y - label.layout.size.height / 2))
        }
    }
}
