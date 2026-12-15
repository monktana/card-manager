package app.cardscanner.ui

import androidx.compose.runtime.remember
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.IconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.AlertDialog
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.Icons
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.combinedClickable
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.graphics.Brush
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
import app.cardscanner.data.CardInfo
import app.cardscanner.data.Deck
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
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
    var renaming by remember { mutableStateOf<Deck?>(null) }

    val deck = decks.find { it.id == selected }
    if (deck != null) {
        BackHandler { selected = null }
        val cards by viewModel.cardInfo.collectAsState()
        DeckDetail(
            deck, deck.locationId?.let { values[it] }, cards, onBack = { selected = null }, onShowCard = onShowCard,
            onRename = { renaming = deck },
        )
        renaming?.let { RenameDeckDialog(it, viewModel) { renaming = null } }
        return
    }

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Decks", style = MaterialTheme.typography.titleLarge)
                Text(
                    "Ändern geht über Claude, den Namen ändert langes Drücken",
                    style = MaterialTheme.typography.bodyMedium, color = Color.Gray,
                )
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
                    Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 4.dp))
                }
                items(group, key = { it.id }) {
                    DeckTile(it, it.locationId?.let { id -> values[id] }, onClick = { selected = it.id }, onLongClick = { renaming = it })
                }
            }
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun DeckTile(deck: Deck, value: Double?, onClick: () -> Unit, onLongClick: () -> Unit) {
    val commanders = deck.commanders
    Box(
        Modifier.fillMaxWidth().aspectRatio(1.2f).clip(RoundedCornerShape(16.dp))
            .background(Color(0xFF2A2A2A)).combinedClickable(onClick = onClick, onLongClick = onLongClick),
    ) {
        // Artwork der Commander als Hintergrund, bei Partnern nebeneinander.
        Row(Modifier.fillMaxSize()) {
            commanders.forEach { ArtImage(it.image, it.name, Modifier.weight(1f).fillMaxHeight()) }
        }
        Column(Modifier.fillMaxWidth().background(Color.Black.copy(alpha = 0.55f)).padding(horizontal = 10.dp, vertical = 6.dp)) {
            Text(
                deck.displayName, color = Color.White, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium,
                maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
            Text(
                if (commanders.isEmpty()) "${deck.name} · kein Commander" else deck.name,
                color = Color.White.copy(alpha = 0.8f), style = MaterialTheme.typography.bodyMedium,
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
                        status.joinToString(" · "), color = Color(0xFFFFCC80), style = MaterialTheme.typography.bodySmall,
                        maxLines = 1, overflow = TextOverflow.Ellipsis,
                    )
                }
                Text(
                    "${deck.cardCount}/100", color = if (deck.cardCount == 100) Color.White else Color(0xFFFF8A80),
                    style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Bold, maxLines = 1, softWrap = false,
                )
                value?.let {
                    Text(
                        euro(it), color = Color.White.copy(alpha = 0.8f), style = MaterialTheme.typography.bodySmall,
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

/** Farbidentität mit den offiziellen Symbolen. */
@Composable
private fun ColorPips(colors: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        colors.forEach { ManaSymbol("$it", Modifier.size(20.dp).border(1.dp, Color.Black.copy(alpha = 0.5f), CircleShape)) }
    }
}

private enum class DeckTab(val label: String) { LIST("Liste"), ANALYSIS("Auswertung"), OPEN("Offen"), NOTES("Notizen"), LOG("Protokoll") }

@Composable
private fun DeckDetail(
    deck: Deck,
    value: Double?,
    cards: Map<String, CardInfo>,
    onBack: () -> Unit,
    onShowCard: (String) -> Unit,
    onRename: () -> Unit,
) {
    // Reiter lassen sich antippen oder seitlich durchwischen.
    val pager = rememberPagerState { DeckTab.entries.size }
    val scope = rememberCoroutineScope()
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.padding(end = 16.dp, top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = onBack) { Text("←") }
            Column(Modifier.weight(1f)) {
                Text(deck.displayName, style = MaterialTheme.typography.titleLarge)
                Text(
                    listOfNotNull(
                        deck.name,
                        if (deck.built) "Gebautes Deck" else "Deckidee",
                        "${deck.cardCount}/100",
                        value?.let { "Wert ${euro(it)} ohne Proxies" },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodyMedium, color = Color.Gray,
                )
            }
            IconButton(onClick = onRename) { Icon(Icons.Filled.Edit, "Anzeigename ändern") }
        }
        PrimaryScrollableTabRow(selectedTabIndex = pager.currentPage, edgePadding = 8.dp) {
            DeckTab.entries.forEach { t ->
                val count = when (t) {
                    DeckTab.OPEN -> deck.missing.size + deck.surplus.size + deck.plannedSwaps.size + deck.moves.size
                    else -> 0
                }
                Tab(selected = pager.currentPage == t.ordinal, onClick = { scope.launch { pager.animateScrollToPage(t.ordinal) } }, text = { Text(if (count > 0) "${t.label} ($count)" else t.label) })
            }
        }
        HorizontalPager(pager, Modifier.fillMaxSize(), verticalAlignment = Alignment.Top) { page ->
            when (DeckTab.entries[page]) {
                DeckTab.LIST -> DeckList(deck, onShowCard)
                DeckTab.ANALYSIS -> DeckAnalysisView(deck, cards, value)
                DeckTab.OPEN -> DeckOpen(deck)
                DeckTab.NOTES -> Notes(deck.notes)
                DeckTab.LOG -> DeckLog(deck)
            }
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
                    deck.hints.forEach { Text("• $it", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyLarge) }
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
            style = MaterialTheme.typography.titleMedium,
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
                        "Proxy geplant".takeIf { line.proxyPlanned },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodyMedium, color = Color.Gray, maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
            }
            ManaCost(line.cost, size = 16.dp)
        }
    }
}


// --- Auswertung ---

/** Feste Farbe je Haupttyp (geprüfte Palette für dunklen Hintergrund, Reihenfolge nie verändern). */
// --- Offen ---

@Composable
private fun Heading(title: String) {
    Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 20.dp, bottom = 8.dp))
}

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
                    if (m.toMove > 0) Text("${m.toMove} umzustecken aus: ${m.lying.joinToString(", ")}", style = MaterialTheme.typography.bodyMedium)
                    if (m.toBuy > 0) {
                        Text(
                            "${m.toBuy} zu beschaffen" +
                                if (m.onlyInOtherDecks.isNotEmpty()) " (steckt in ${m.onlyInOtherDecks.joinToString(", ")})" else "",
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.tertiary,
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
                        style = MaterialTheme.typography.bodyMedium,
                        color = if (s.possibleNow) MaterialTheme.colorScheme.tertiary else Color.Gray,
                    )
                    s.reason?.let { Text(it, style = MaterialTheme.typography.bodyMedium, color = Color.Gray) }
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
                        style = MaterialTheme.typography.bodyMedium, color = Color.Gray,
                    )
                    Text("${m.source}  →  ${m.target}", style = MaterialTheme.typography.bodyLarge)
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
                            1 -> MaterialTheme.typography.titleMedium
                            2 -> MaterialTheme.typography.bodyLarge
                            else -> MaterialTheme.typography.bodyLarge
                        },
                        modifier = Modifier.padding(top = 12.dp, bottom = 4.dp),
                    )
                }
                line.matches(Regex("^\\s*([-*_])\\s*\\1\\s*\\1[\\s\\-*_]*$")) -> HorizontalDivider(Modifier.padding(vertical = 8.dp))
                bullet != null -> ListLine("•", bullet.groupValues[1].length, bullet.groupValues[2])
                numbered != null -> ListLine(numbered.groupValues[2], numbered.groupValues[1].length, numbered.groupValues[3])
                else -> Text(inline(line), style = MaterialTheme.typography.bodyLarge)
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
                            style = MaterialTheme.typography.bodyLarge,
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
                            style = MaterialTheme.typography.bodyLarge,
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
        Text(marker, Modifier.width(24.dp), style = MaterialTheme.typography.bodyLarge)
        Text(inline(text), style = MaterialTheme.typography.bodyLarge)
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
                Text(entry.text, style = MaterialTheme.typography.bodyLarge)
            }
            HorizontalDivider()
        }
    }
}


/** Anzeigename ändern; leer heißt: wieder der Name des Commanders. Nur online. */
@Composable
private fun RenameDeckDialog(deck: Deck, viewModel: CollectionViewModel, onDismiss: () -> Unit) {
    var name by remember { mutableStateOf(if (deck.ownDisplayName) deck.displayName else "") }
    val default = deck.commanders.joinToString(" + ") { it.name }.ifEmpty { deck.name }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Anzeigename") },
        text = {
            Column {
                OutlinedTextField(
                    value = name, onValueChange = { name = it }, singleLine = true,
                    label = { Text("Anzeigename") }, placeholder = { Text(default) },
                    modifier = Modifier.fillMaxWidth(),
                )
                Text(
                    "Leer lassen für „$default“. Der technische Name „${deck.name}“ bleibt.",
                    style = MaterialTheme.typography.bodySmall, color = Color.Gray,
                )
            }
        },
        confirmButton = {
            TextButton(enabled = name.trim().length <= 60, onClick = { viewModel.setDisplayName(deck.id, name, onDismiss) }) {
                Text("Speichern")
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Abbrechen") } },
    )
}
