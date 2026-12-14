package app.cardscanner.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.PrimaryScrollableTabRow
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.coerceAtLeast
import androidx.compose.ui.unit.dp
import app.cardscanner.data.Deck
import app.cardscanner.data.DeckLine
import app.cardscanner.data.Section
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

/** Decks und Deckideen zum Ansehen. Geändert werden Decklisten nur von Claude. */
@Composable
fun DecksScreen(viewModel: CollectionViewModel, onShowCard: (String) -> Unit) {
    val decks by viewModel.decks.collectAsState()
    val values by viewModel.valueByLocation.collectAsState()
    val notice by viewModel.notice.collectAsState()
    var selected by rememberSaveable { mutableStateOf<Long?>(null) }

    val deck = decks.find { it.id == selected }
    if (deck != null) {
        BackHandler { selected = null }
        DeckDetail(deck, deck.locationId?.let { values[it] }, onBack = { selected = null }, onShowCard = onShowCard)
        return
    }

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Decks", style = MaterialTheme.typography.titleLarge)
                Text("Ändern geht nur über Claude", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            }
            TextButton(onClick = viewModel::refresh) { Text("↻") }
        }
        notice?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(horizontal = 16.dp)) }
        if (decks.isEmpty()) {
            Text("Noch keine Decks geladen. Mit Verbindung zum Server ↻ tippen.", Modifier.padding(24.dp))
        }
        val (built, ideas) = decks.partition { it.built }
        LazyVerticalGrid(
            columns = GridCells.Adaptive(160.dp),
            modifier = Modifier.fillMaxSize(),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(12.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            listOf("Decks" to built, "Deckideen" to ideas).forEach { (title, group) ->
                if (group.isEmpty()) return@forEach
                item(key = "titel-$title", span = { GridItemSpan(maxLineSpan) }) {
                    Text(title, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 4.dp))
                }
                items(group, key = { it.id }) { DeckTile(it, it.locationId?.let { id -> values[id] }, onClick = { selected = it.id }) }
            }
        }
    }
}

@Composable
private fun DeckTile(deck: Deck, value: Double?, onClick: () -> Unit) {
    val commanders = deck.commanders
    Box(
        Modifier.fillMaxWidth().aspectRatio(1.2f).clip(RoundedCornerShape(16.dp))
            .background(Color(0xFF2A2A2A)).clickable(onClick = onClick),
    ) {
        // Artwork der Commander als Hintergrund, bei Partnern nebeneinander.
        Row(Modifier.fillMaxSize()) {
            commanders.forEach { ArtImage(it.image, it.name, Modifier.weight(1f).fillMaxHeight()) }
        }
        Column(Modifier.fillMaxWidth().background(Color.Black.copy(alpha = 0.55f)).padding(horizontal = 10.dp, vertical = 6.dp)) {
            Text(
                deck.name, color = Color.White, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleSmall,
                maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
            Text(
                commanders.joinToString(" + ") { it.name }.ifEmpty { "kein Commander" },
                color = Color.White.copy(alpha = 0.8f), style = MaterialTheme.typography.bodySmall,
                maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
        }
        Row(
            Modifier.align(Alignment.BottomStart).fillMaxWidth()
                .background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = 0.75f))))
                .padding(start = 10.dp, end = 8.dp, top = 16.dp, bottom = 8.dp),
            verticalAlignment = Alignment.Bottom,
        ) {
            Column(Modifier.weight(1f)) {
                val toMove = deck.missing.sumOf { it.toMove }
                val status = listOfNotNull(
                    "${deck.toBuy} zu beschaffen".takeIf { deck.toBuy > 0 },
                    "$toMove umzustecken".takeIf { toMove > 0 },
                    "${deck.moves.size} offen".takeIf { deck.moves.isNotEmpty() },
                )
                if (status.isNotEmpty()) {
                    Text(
                        status.joinToString(" · "), color = Color(0xFFFFCC80), style = MaterialTheme.typography.labelSmall,
                        maxLines = 1, overflow = TextOverflow.Ellipsis,
                    )
                }
                Text(
                    "${deck.cardCount}/100", color = if (deck.cardCount == 100) Color.White else Color(0xFFFF8A80),
                    style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold, maxLines = 1, softWrap = false,
                )
                value?.let {
                    Text(
                        euro(it), color = Color.White.copy(alpha = 0.8f), style = MaterialTheme.typography.labelSmall,
                        maxLines = 1, softWrap = false,
                    )
                }
            }
            if (commanders.isNotEmpty()) ColorPips(identity(commanders))
        }
    }
}

/** Farbidentität aller Commander in WUBRG-Reihenfolge, „C“ für farblos. */
private fun identity(commanders: List<DeckLine>): String {
    val all = commanders.joinToString("") { it.colorIdentity }
    return "WUBRG".filter { it in all }.ifEmpty { "C" }
}

private val MANA_COLORS = mapOf(
    'W' to Color(0xFFF8F6D8), 'U' to Color(0xFFC1D7E9), 'B' to Color(0xFFBAB1AB),
    'R' to Color(0xFFE49977), 'G' to Color(0xFFA3C095), 'C' to Color(0xFFCAC5C0),
)

@Composable
private fun ColorPips(colors: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(2.dp)) {
        colors.forEach { c ->
            Box(
                Modifier.size(19.dp).clip(CircleShape).background(MANA_COLORS[c] ?: Color.Gray)
                    .border(1.dp, Color.Black.copy(alpha = 0.6f), CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                Text("$c", color = Color(0xFF1A1A1A), fontSize = 10.sp, fontWeight = FontWeight.Bold)
            }
        }
    }
}

private enum class DeckTab(val label: String) { LIST("Liste"), ANALYSIS("Auswertung"), OPEN("Offen"), NOTES("Notizen"), LOG("Protokoll") }

@Composable
private fun DeckDetail(deck: Deck, value: Double?, onBack: () -> Unit, onShowCard: (String) -> Unit) {
    var tab by rememberSaveable { mutableStateOf(DeckTab.LIST) }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.padding(end = 16.dp, top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = onBack) { Text("←") }
            Column(Modifier.weight(1f)) {
                Text(deck.name, style = MaterialTheme.typography.titleLarge)
                Text(
                    listOfNotNull(
                        if (deck.built) "Gebautes Deck" else "Deckidee",
                        "${deck.cardCount}/100",
                        value?.let { "Wert ${euro(it)} ohne Proxies" },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray,
                )
            }
        }
        PrimaryScrollableTabRow(selectedTabIndex = tab.ordinal, edgePadding = 8.dp) {
            DeckTab.entries.forEach { t ->
                val count = when (t) {
                    DeckTab.OPEN -> deck.missing.size + deck.surplus.size + deck.plannedSwaps.size + deck.moves.size
                    else -> 0
                }
                Tab(selected = tab == t, onClick = { tab = t }, text = { Text(if (count > 0) "${t.label} ($count)" else t.label) })
            }
        }
        when (tab) {
            DeckTab.LIST -> DeckList(deck, onShowCard)
            DeckTab.ANALYSIS -> DeckAnalysisView(deck)
            DeckTab.OPEN -> DeckOpen(deck)
            DeckTab.NOTES -> Notes(deck.notes)
            DeckTab.LOG -> DeckLog(deck)
        }
    }
}

// --- Liste ---

/** Reihenfolge und deutsche Namen der Haupttypen, wie der Server sie liefert. */
internal val TYPE_LABELS = linkedMapOf(
    "Creature" to "Kreaturen",
    "Planeswalker" to "Planeswalker",
    "Battle" to "Schlachten",
    "Instant" to "Spontanzauber",
    "Sorcery" to "Hexereien",
    "Artifact" to "Artefakte",
    "Enchantment" to "Verzauberungen",
    "Other" to "Sonstige",
    "Land" to "Lands",
)

@Composable
private fun DeckList(deck: Deck, onShowCard: (String) -> Unit) {
    LazyColumn(Modifier.fillMaxSize()) {
        if (deck.hints.isNotEmpty()) {
            item("hinweise") {
                Column(Modifier.padding(16.dp)) {
                    deck.hints.forEach { Text("• $it", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium) }
                }
            }
        }
        lineGroup("Commander", deck.lines.filter { it.section == Section.COMMANDER }, onShowCard)
        val main = deck.lines.filter { it.section == Section.DECK }
        TYPE_LABELS.forEach { (type, label) -> lineGroup(label, main.filter { it.mainType == type }, onShowCard) }
        lineGroup("Weitere", main.filter { it.mainType !in TYPE_LABELS }, onShowCard)
        lineGroup("Kandidaten", deck.lines.filter { it.section == Section.CANDIDATES }, onShowCard)
    }
}

private fun LazyListScope.lineGroup(title: String, lines: List<DeckLine>, onShowCard: (String) -> Unit) {
    if (lines.isEmpty()) return
    item(key = "gruppe-$title") {
        Text(
            "$title (${lines.sumOf { it.quantity }})",
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(start = 16.dp, top = 16.dp, bottom = 4.dp),
        )
    }
    items(lines.sortedBy { it.name }, key = { "$title-${it.oracleId}" }) { line ->
        Row(
            Modifier.fillMaxWidth().clickable { onShowCard(line.oracleId) }.padding(horizontal = 16.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            CardThumb(line.image, line.name, width = 56.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text((if (line.quantity > 1) "${line.quantity}× " else "") + line.name, fontWeight = FontWeight.Medium)
                Text(
                    listOfNotNull(
                        line.type.ifEmpty { null },
                        line.category,
                        "Proxy geplant".takeIf { line.proxyPlanned },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray, maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
            }
            Text(cost(line.cost), style = MaterialTheme.typography.bodyMedium)
        }
    }
}

private fun cost(raw: String) = cardCost(raw)

// --- Auswertung ---

/** Feste Farbe je Haupttyp (geprüfte Palette für dunklen Hintergrund, Reihenfolge nie verändern). */
private val TYPE_COLORS = mapOf(
    "Creature" to Color(0xFF338CED),
    "Planeswalker" to Color(0xFFE76624),
    "Battle" to Color(0xFF00A888),
    "Instant" to Color(0xFFD28E05),
    "Sorcery" to Color(0xFFE24D8B),
    "Artifact" to Color(0xFF0AAC23),
    "Enchantment" to Color(0xFF9887EF),
    "Other" to Color(0xFFEB6263),
)

@Composable
private fun DeckAnalysisView(deck: Deck) {
    val a = deck.analysis
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Stat("Karten", "${a.lands + a.nonlands}")
            Stat("Lands", "${a.lands}")
            Stat("Nichtlands", "${a.nonlands}")
            Stat("Ø Manawert", String.format(Locale.GERMANY, "%.2f", a.averageManaValue))
        }
        Heading("Manakurve (ohne Lands)")
        ManaCurve(deck.curve)
        Heading("Kartentypen")
        a.types.forEach { (type, n) -> CountRow(TYPE_LABELS[type] ?: type, n) }
        Heading("Farben")
        Row(Modifier.fillMaxWidth()) {
            Text("", Modifier.weight(1f))
            Text("Symbole", Modifier.width(72.dp), style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            Text("Lands", Modifier.width(56.dp), style = MaterialTheme.typography.bodySmall, color = Color.Gray)
            Text("andere", Modifier.width(56.dp), style = MaterialTheme.typography.bodySmall, color = Color.Gray)
        }
        a.colors.filter { it.symbols > 0 || it.lands > 0 || it.nonlandSources.isNotEmpty() }.forEach { c ->
            var open by rememberSaveable(c.name) { mutableStateOf(false) }
            Column(Modifier.fillMaxWidth().clickable(enabled = c.nonlandSources.isNotEmpty()) { open = !open }.padding(vertical = 4.dp)) {
                Row {
                    Text(c.name, Modifier.weight(1f))
                    Text("${c.symbols}", Modifier.width(72.dp))
                    Text("${c.lands}", Modifier.width(56.dp))
                    Text("${c.nonlandSources.size}" + if (c.nonlandSources.isEmpty()) "" else if (open) " ▴" else " ▾", Modifier.width(56.dp))
                }
                if (open) {
                    Text(c.nonlandSources.joinToString(", "), style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                }
            }
        }
        if (a.landsWithoutMana.isNotEmpty()) {
            Text(
                "Lands ohne eigenes Mana: " + a.landsWithoutMana.joinToString(", "),
                style = MaterialTheme.typography.bodySmall, color = Color.Gray, modifier = Modifier.padding(top = 4.dp),
            )
        }
        Heading("Kategorien")
        a.categories.forEach { (name, n) -> CountRow(name, n) }
        Spacer(Modifier.height(16.dp))
        a.notes.forEach { Text(it.replace("lands_ohne_eigenes_mana", "„Lands ohne eigenes Mana“"), style = MaterialTheme.typography.bodySmall, color = Color.Gray, modifier = Modifier.padding(bottom = 4.dp)) }
    }
}

@Composable
private fun Stat(label: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(value, style = MaterialTheme.typography.headlineSmall)
        Text(label, style = MaterialTheme.typography.bodySmall, color = Color.Gray)
    }
}

@Composable
private fun Heading(title: String) {
    Text(title, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 20.dp, bottom = 8.dp))
}

@Composable
private fun CountRow(label: String, count: Int) {
    Row(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
        Text(label, Modifier.weight(1f))
        Text("$count")
    }
}

/** Gestapelte Säulen je Manawert, Segmente nach Haupttyp. Tippen zeigt die Zahlen einer Säule. */
@Composable
private fun ManaCurve(curve: Map<Int, Map<String, Int>>) {
    if (curve.isEmpty()) {
        Text("Keine Nichtlands.", color = Color.Gray)
        return
    }
    val buckets = (0..7).associateWith { curve[it].orEmpty() }
    val max = buckets.values.maxOf { it.values.sum() }.coerceAtLeast(1)
    val chartHeight = 140.dp
    var picked by rememberSaveable { mutableStateOf<Int?>(null) }
    Row(Modifier.fillMaxWidth().height(chartHeight + 36.dp), verticalAlignment = Alignment.Bottom) {
        buckets.forEach { (value, types) ->
            val total = types.values.sum()
            Column(
                Modifier.weight(1f).fillMaxSize().clickable { picked = if (picked == value) null else value },
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Bottom,
            ) {
                if (total > 0) Text("$total", style = MaterialTheme.typography.bodySmall)
                // Von oben nach unten: umgekehrte Typ-Reihenfolge, damit Kreaturen an der Grundlinie stehen.
                val segments = TYPE_COLORS.keys.reversed().mapNotNull { t -> types[t]?.let { t to it } } +
                    types.filterKeys { it !in TYPE_COLORS }.toList()
                segments.forEachIndexed { i, (type, n) ->
                    val shape = if (i == 0) RoundedCornerShape(topStart = 4.dp, topEnd = 4.dp) else RoundedCornerShape(0.dp)
                    Box(
                        Modifier
                            .padding(horizontal = 5.dp)
                            .padding(top = if (i == 0) 0.dp else 2.dp)
                            .fillMaxWidth()
                            .height((chartHeight * n / max - if (i == 0) 0.dp else 2.dp).coerceAtLeast(1.dp))
                            .clip(shape)
                            .background(TYPE_COLORS[type] ?: Color.Gray),
                    )
                }
                HorizontalDivider(color = Color.Gray)
                Text(
                    if (value == 7) "7+" else "$value",
                    style = MaterialTheme.typography.bodySmall,
                    fontWeight = if (picked == value) FontWeight.Bold else FontWeight.Normal,
                )
            }
        }
    }
    // Legende: nur Typen, die vorkommen, in fester Reihenfolge.
    val present = TYPE_COLORS.keys.filter { t -> curve.values.any { (it[t] ?: 0) > 0 } }
    Column(Modifier.padding(top = 8.dp)) {
        present.chunked(3).forEach { row ->
            Row {
                row.forEach { t ->
                    Row(Modifier.weight(1f).padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(10.dp).clip(RoundedCornerShape(2.dp)).background(TYPE_COLORS.getValue(t)))
                        Spacer(Modifier.width(6.dp))
                        Text(TYPE_LABELS[t] ?: t, style = MaterialTheme.typography.bodySmall)
                    }
                }
                repeat(3 - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
    }
    picked?.let { value ->
        val types = buckets.getValue(value)
        Text(
            "Manawert ${if (value == 7) "7+" else value}: " +
                if (types.isEmpty()) "keine Karten"
                else TYPE_COLORS.keys.filter { it in types }.plus(types.keys.filter { it !in TYPE_COLORS })
                    .joinToString(", ") { "${types.getValue(it)} ${TYPE_LABELS[it] ?: it}" },
            style = MaterialTheme.typography.bodyMedium,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}

// --- Offen ---

@Composable
private fun DeckOpen(deck: Deck) {
    val nothing = deck.missing.isEmpty() && deck.surplus.isEmpty() && deck.plannedSwaps.isEmpty() && deck.moves.isEmpty()
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
        if (nothing) Text("Nichts offen.")
        if (deck.missing.isNotEmpty()) {
            Heading(if (deck.built) "Fehlt im Lagerort" else "Fehlt (frei verfügbar oder zu beschaffen)")
            deck.missing.forEach { m ->
                Column(Modifier.padding(bottom = 8.dp)) {
                    Text((if (m.missing > 1) "${m.missing}× " else "") + m.name, fontWeight = FontWeight.Medium)
                    if (m.toMove > 0) Text("${m.toMove} umzustecken aus: ${m.lying.joinToString(", ")}", style = MaterialTheme.typography.bodySmall)
                    if (m.toBuy > 0) {
                        Text(
                            "${m.toBuy} zu beschaffen" +
                                if (m.onlyInOtherDecks.isNotEmpty()) " (steckt in ${m.onlyInOtherDecks.joinToString(", ")})" else "",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.tertiary,
                        )
                    }
                }
            }
        }
        if (deck.surplus.isNotEmpty()) {
            Heading("Im Lagerort, aber nicht auf der Liste")
            deck.surplus.forEach { (name, n) -> Text((if (n > 1) "$n× " else "") + name) }
        }
        if (deck.plannedSwaps.isNotEmpty()) {
            Heading("Geplante Tausche")
            deck.plannedSwaps.forEach { s ->
                Column(Modifier.padding(bottom = 8.dp)) {
                    Text("${s.out ?: "–"}  →  ${s.into ?: "–"}" + if (s.quantity > 1) " (${s.quantity}×)" else "", fontWeight = FontWeight.Medium)
                    Text(
                        listOfNotNull(
                            if (s.possibleNow) "jetzt möglich, Claude fragen" else "${s.toBuy} zu beschaffen",
                            "als Proxy geplant".takeIf { s.proxyPlanned },
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall,
                        color = if (s.possibleNow) MaterialTheme.colorScheme.tertiary else Color.Gray,
                    )
                    s.reason?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = Color.Gray) }
                }
            }
        }
        if (deck.moves.isNotEmpty()) {
            Heading("Umstecken (abhaken im Reiter Umstecken)")
            deck.moves.forEach { m ->
                Column(Modifier.padding(bottom = 8.dp)) {
                    Text((if (m.quantity > 1) "${m.quantity}× " else "") + m.card, fontWeight = FontWeight.Medium)
                    Text(
                        listOfNotNull(m.printing.ifEmpty { null }, "Foil".takeIf { m.foil }, "Proxy".takeIf { m.proxy }).joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall, color = Color.Gray,
                    )
                    Text("${m.source}  →  ${m.target}", style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
    }
}

// --- Notizen ---

/** Einfaches Markdown: Überschriften, Listen, **fett**, *kursiv*. Was nicht passt, bleibt Text. */
@Composable
private fun Notes(text: String) {
    if (text.isBlank()) {
        Text("Noch keine Notizen. Claude legt sie im Chat an.", Modifier.padding(16.dp))
        return
    }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
        val all = text.lines()
        var i = 0
        while (i < all.size) {
            if (all[i].trimStart().startsWith("|")) {
                val start = i
                while (i < all.size && all[i].trimStart().startsWith("|")) i++
                MarkdownTable(all.subList(start, i))
                continue
            }
            val line = all[i++].trimEnd()
            val heading = Regex("^(#{1,6})\\s+(.*)").find(line)
            val bullet = Regex("^(\\s*)[-*+]\\s+(.*)").find(line)
            val numbered = Regex("^(\\s*)(\\d+[.)])\\s+(.*)").find(line)
            when {
                line.isBlank() -> Spacer(Modifier.height(8.dp))
                heading != null -> {
                    val level = heading.groupValues[1].length
                    Text(
                        inline(heading.groupValues[2]),
                        style = when (level) {
                            1 -> MaterialTheme.typography.titleLarge
                            2 -> MaterialTheme.typography.titleMedium
                            else -> MaterialTheme.typography.titleSmall
                        },
                        modifier = Modifier.padding(top = 12.dp, bottom = 4.dp),
                    )
                }
                line.matches(Regex("^\\s*([-*_])\\s*\\1\\s*\\1[\\s\\-*_]*$")) -> HorizontalDivider(Modifier.padding(vertical = 8.dp))
                bullet != null -> ListLine("•", bullet.groupValues[1].length, bullet.groupValues[2])
                numbered != null -> ListLine(numbered.groupValues[2], numbered.groupValues[1].length, numbered.groupValues[3])
                else -> Text(inline(line), style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

/** Zeile einer Markdown-Tabelle in Zellen zerlegen. */
private fun cells(line: String) = line.trim().removePrefix("|").removeSuffix("|").split("|").map { it.trim() }

/** Bis 3 Spalten als Raster, breitere Tabellen je Zeile als „Spalte: Wert“, weil das Handy schmal ist. */
@Composable
private fun MarkdownTable(lines: List<String>) {
    val rows = lines.map(::cells).filterNot { row -> row.all { it.matches(Regex(":?-{2,}:?")) } }
    if (rows.isEmpty()) return
    val header = rows.first()
    val body = rows.drop(1)
    Column(Modifier.padding(vertical = 4.dp)) {
        if (header.size <= 3) {
            (listOf(header) + body).forEachIndexed { index, row ->
                Row(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
                    row.forEach { cell ->
                        Text(
                            inline(cell),
                            Modifier.weight(1f).padding(end = 8.dp),
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = if (index == 0) FontWeight.Bold else null,
                        )
                    }
                }
                if (index == 0) HorizontalDivider()
            }
        } else {
            body.forEach { row ->
                Column(Modifier.padding(vertical = 4.dp)) {
                    row.forEachIndexed { c, cell ->
                        Text(
                            buildAnnotatedString {
                                header.getOrNull(c)?.takeIf { it.isNotEmpty() }?.let {
                                    withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("$it: ") }
                                }
                                append(inline(cell))
                            },
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(bottom = 2.dp),
                        )
                    }
                }
                HorizontalDivider()
            }
        }
    }
}

@Composable
private fun ListLine(marker: String, indent: Int, text: String) {
    Row(Modifier.padding(start = (indent / 2 * 16).dp, bottom = 2.dp)) {
        Text(marker, Modifier.width(24.dp), style = MaterialTheme.typography.bodyMedium)
        Text(inline(text), style = MaterialTheme.typography.bodyMedium)
    }
}

private val INLINE = Regex("\\*\\*(.+?)\\*\\*|__(.+?)__|(?<![*\\w])\\*(?!\\s)(.+?)(?<!\\s)\\*(?![*\\w])|`(.+?)`")

/** **fett**, *kursiv* und `Code`. */
private fun inline(text: String): AnnotatedString = buildAnnotatedString {
    var last = 0
    for (match in INLINE.findAll(text)) {
        append(text.substring(last, match.range.first))
        val (bold, bold2, italic, code) = match.destructured
        when {
            bold.isNotEmpty() || bold2.isNotEmpty() -> withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(bold.ifEmpty { bold2 }) }
            italic.isNotEmpty() -> withStyle(SpanStyle(fontStyle = FontStyle.Italic)) { append(italic) }
            else -> withStyle(SpanStyle(background = Color(0xFF333333))) { append(code) }
        }
        last = match.range.last + 1
    }
    append(text.substring(last))
}

// --- Protokoll ---

private val TIME = DateTimeFormatter.ofPattern("dd.MM.yyyy HH:mm")

@Composable
private fun DeckLog(deck: Deck) {
    if (deck.log.isEmpty()) {
        Text("Noch keine Änderungen.", Modifier.padding(16.dp))
        return
    }
    LazyColumn(Modifier.fillMaxSize()) {
        items(deck.log) { entry ->
            Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
                val time = runCatching {
                    OffsetDateTime.parse(entry.at).atZoneSameInstant(ZoneId.systemDefault()).format(TIME)
                }.getOrDefault(entry.at)
                Text("$time · ${entry.author}", style = MaterialTheme.typography.bodySmall, color = Color.Gray)
                Text(entry.text, style = MaterialTheme.typography.bodyMedium)
            }
            HorizontalDivider()
        }
    }
}
