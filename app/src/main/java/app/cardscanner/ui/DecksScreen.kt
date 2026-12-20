package app.cardscanner.ui

import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.statusBarsPadding

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.heightIn
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.nestedscroll.NestedScrollConnection
import androidx.compose.ui.input.nestedscroll.NestedScrollSource
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.platform.LocalDensity
import app.cardscanner.data.MissingCard

import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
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
            decks = decks,
            deck, deck.locationId?.let { values[it] }, cards, onBack = { selected = null }, onShowCard = onShowCard,
            onRename = { renaming = deck },
        )
        renaming?.let { RenameDeckDialog(it, viewModel) { renaming = null } }
        return
    }

    Column(Modifier.fillMaxSize().statusBarsPadding()) {
        Row(Modifier.padding(start = 16.dp, end = 4.dp, top = 8.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Decks", style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
            IconButton(onClick = viewModel::refresh) { Icon(Icons.Filled.Refresh, contentDescription = "Neu laden") }
        }
        notice?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(horizontal = 16.dp)) }
        if (decks.isEmpty()) {
            Text(
                "Noch keine Decks geladen. Mit Verbindung zum Server oben rechts neu laden.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(24.dp),
            )
        }
        val (built, ideas) = decks.partition { it.built }
        LazyVerticalGrid(
            columns = GridCells.Adaptive(170.dp),
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            listOf("Gebaut" to built, "Deckideen" to ideas).forEach { (title, group) ->
                if (group.isEmpty()) return@forEach
                item(key = "titel-$title", span = { GridItemSpan(maxLineSpan) }) {
                    Row(Modifier.padding(top = 12.dp), verticalAlignment = Alignment.Bottom) {
                        Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                        Text("${group.size}", style = MaterialTheme.typography.titleMedium, color = Ink.Canary)
                    }
                }
                items(group, key = { it.id }) {
                    DeckTile(it, it.locationId?.let { id -> values[id] }, onClick = { selected = it.id }, onLongClick = { renaming = it })
                }
            }
            if (decks.isNotEmpty()) {
                item(key = "fuss", span = { GridItemSpan(maxLineSpan) }) {
                    Text(
                        "Decklisten ändert Claude. Langes Drücken auf ein Deck ändert seinen Anzeigenamen.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 8.dp),
                    )
                }
            }
        }
    }
}

/** Was an einem Deck offen ist, in einer Zeile. Leer, wenn alles stimmt. */
private fun Deck.statusLine(): String {
    val toMove = missing.sumOf { it.toMove }
    return listOfNotNull(
        "$toBuy fehlen".takeIf { toBuy > 0 },
        "$toMove umstecken".takeIf { toMove > 0 },
        "${moves.size} offen".takeIf { moves.isNotEmpty() },
    ).joinToString(" · ")
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun DeckTile(deck: Deck, value: Double?, onClick: () -> Unit, onLongClick: () -> Unit) {
    val commanders = deck.commanders
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
            .background(MaterialTheme.colorScheme.surfaceContainer)
            .combinedClickable(onClick = onClick, onLongClick = onLongClick),
    ) {
        // Artwork der Commander, bei Partnern nebeneinander; Farbidentität unten rechts im Bild.
        Box(Modifier.fillMaxWidth().aspectRatio(ART_RATIO)) {
            if (commanders.isEmpty()) {
                Box(Modifier.fillMaxSize().background(Ink.Surface3), contentAlignment = Alignment.Center) {
                    Icon(DeckBoxIcon, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(40.dp))
                }
            } else {
                Row(Modifier.fillMaxSize()) {
                    commanders.forEach { ArtImage(it.image, it.name, Modifier.weight(1f).fillMaxHeight()) }
                }
                Box(Modifier.align(Alignment.BottomEnd).padding(8.dp)) { ColorPips(identity(commanders), size = 18.dp) }
            }
        }
        Column(Modifier.padding(start = 12.dp, end = 12.dp, top = 10.dp, bottom = 12.dp)) {
            Text(deck.displayName, style = MaterialTheme.typography.titleMedium, minLines = 2, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                val complete = deck.cardCount == 100
                Text(
                    "${deck.cardCount}/100",
                    style = MaterialTheme.typography.labelLarge,
                    color = if (complete) Ink.Canary else Ink.Salmon,
                )
                Spacer(Modifier.weight(1f))
                value?.let { Text(euro(it), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1) }
            }
            val status = deck.statusLine()
            if (status.isNotEmpty()) {
                Text(status, style = MaterialTheme.typography.bodySmall, color = Ink.SalmonSoft, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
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
private fun ColorPips(colors: String, size: androidx.compose.ui.unit.Dp = 20.dp) {
    Row(horizontalArrangement = Arrangement.spacedBy(3.dp)) {
        colors.forEach { ManaSymbol("$it", Modifier.size(size).border(1.dp, Color.Black.copy(alpha = 0.5f), CircleShape)) }
    }
}

private enum class DeckTab(val label: String) { LIST("Liste"), ANALYSIS("Auswertung"), OPEN("Offen"), NOTES("Notizen"), LOG("Protokoll") }

/** Was die Zustands-Chips über der Liste auswählen. */
private enum class LineFilter { ALL, MISSING, PROXY }

/** Höhe des Artworks im Deck-Detail; es schrumpft beim Scrollen bis auf die Leiste. */
private val HERO_HEIGHT = 210.dp
private val BAR_HEIGHT = 64.dp

@Composable
private fun DeckDetail(
    /** Alle Decks, für die Anzeigenamen der anderen. */
    decks: List<Deck>,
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
    var filter by rememberSaveable { mutableStateOf(LineFilter.ALL) }
    val density = LocalDensity.current
    // Das Artwork läuft hinter die Statusleiste; Leiste und Höhe rechnen sie mit ein.
    val statusBar = WindowInsets.statusBars.asPaddingValues().calculateTopPadding()
    val range = with(density) { (HERO_HEIGHT - BAR_HEIGHT).toPx() }
    // 0 = Artwork ganz offen, range = auf die Leiste eingeklappt.
    var collapse by remember { mutableFloatStateOf(0f) }
    val connection = remember(range) {
        object : NestedScrollConnection {
            override fun onPreScroll(available: Offset, source: NestedScrollSource): Offset {
                // Nach oben wischen klappt erst das Artwork ein, dann scrollt die Liste.
                if (available.y >= 0f) return Offset.Zero
                val before = collapse
                collapse = (collapse - available.y).coerceIn(0f, range)
                return Offset(0f, -(collapse - before))
            }

            override fun onPostScroll(consumed: Offset, available: Offset, source: NestedScrollSource): Offset {
                // Am Listenanfang nach unten wischen klappt es wieder auf.
                if (available.y <= 0f) return Offset.Zero
                val before = collapse
                collapse = (collapse - available.y).coerceIn(0f, range)
                return Offset(0f, before - collapse)
            }
        }
    }
    val progress = if (range > 0f) collapse / range else 0f
    val missingCount = deck.missing.sumOf { it.missing }
    val proxyCount = deck.lines.filter { it.section != Section.CANDIDATES && it.proxyPlanned }.sumOf { it.quantity }
    val openCount = deck.missing.size + deck.surplus.size + deck.plannedSwaps.size + deck.moves.size

    Column(Modifier.fillMaxSize().nestedScroll(connection)) {
        // Kopf: Artwork mit Leiste darüber, Name und Farbidentität unten im Bild.
        Box(Modifier.fillMaxWidth().height(with(density) { HERO_HEIGHT + statusBar - collapse.toDp() })) {
            val commanders = deck.commanders
            Row(Modifier.fillMaxSize()) {
                commanders.forEach { ArtImage(it.image, it.name, Modifier.weight(1f).fillMaxHeight()) }
                if (commanders.isEmpty()) Box(Modifier.fillMaxSize().background(Ink.Surface3))
            }
            Box(
                Modifier.fillMaxSize().background(
                    Brush.verticalGradient(
                        0f to Ink.Ground.copy(alpha = 0.55f + 0.45f * progress),
                        0.35f to Ink.Ground.copy(alpha = 0.1f + 0.9f * progress),
                        0.55f to Ink.Ground.copy(alpha = 0.15f + 0.85f * progress),
                        1f to Ink.Ground,
                    ),
                ),
            )
            Row(Modifier.fillMaxWidth().statusBarsPadding().height(BAR_HEIGHT).padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Zurück") }
                Text(
                    deck.displayName,
                    style = MaterialTheme.typography.titleLarge,
                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f).alpha(((progress - 0.6f) / 0.4f).coerceIn(0f, 1f)),
                )
                IconButton(onClick = onRename) { Icon(Icons.Filled.Edit, contentDescription = "Anzeigename ändern") }
            }
            Row(
                Modifier.align(Alignment.BottomStart).fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp)
                    .alpha((1f - progress / 0.6f).coerceIn(0f, 1f)),
                verticalAlignment = Alignment.Bottom,
            ) {
                Column(Modifier.weight(1f)) {
                    Text(deck.displayName, style = MaterialTheme.typography.headlineSmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Text(
                        listOfNotNull(
                            if (deck.built) "Gebautes Deck" else "Deckidee",
                            value?.let { "${euro(it)} ohne Proxies" },
                        ).joinToString(" · "),
                        style = MaterialTheme.typography.bodyMedium,
                        color = Ink.Paper.copy(alpha = 0.78f),
                        maxLines = 1, overflow = TextOverflow.Ellipsis,
                    )
                }
                if (deck.commanders.isNotEmpty()) {
                    Box(Modifier.padding(start = 12.dp, bottom = 4.dp)) { ColorPips(identity(deck.commanders)) }
                }
            }
        }
        // Summenzeile wie auf dem Bogen: Gesamt im Kasten, daneben die Zustände zum Filtern.
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, top = 8.dp),
            horizontalArrangement = ChipSpacing,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            TotalBox(deck.cardCount, 100)
            StatChip(missingCount, "fehlen", filter == LineFilter.MISSING, alert = true, onClick = {
                filter = if (filter == LineFilter.MISSING) LineFilter.ALL else LineFilter.MISSING
                scope.launch { pager.animateScrollToPage(DeckTab.LIST.ordinal) }
            })
            StatChip(proxyCount, if (proxyCount == 1) "Proxy" else "Proxies", filter == LineFilter.PROXY, onClick = {
                filter = if (filter == LineFilter.PROXY) LineFilter.ALL else LineFilter.PROXY
                scope.launch { pager.animateScrollToPage(DeckTab.LIST.ordinal) }
            })
            StatChip(deck.moves.size, "umstecken", false, onClick = {
                scope.launch { pager.animateScrollToPage(DeckTab.OPEN.ordinal) }
            })
        }
        PrimaryScrollableTabRow(
            selectedTabIndex = pager.currentPage,
            edgePadding = 8.dp,
            containerColor = MaterialTheme.colorScheme.background,
            divider = { Hairline() },
        ) {
            DeckTab.entries.forEach { t ->
                val count = if (t == DeckTab.OPEN) openCount else 0
                Tab(
                    selected = pager.currentPage == t.ordinal,
                    onClick = { scope.launch { pager.animateScrollToPage(t.ordinal) } },
                    selectedContentColor = MaterialTheme.colorScheme.onSurface,
                    unselectedContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                    text = {
                        Text(
                            buildAnnotatedString {
                                append(t.label)
                                if (count > 0) withStyle(SpanStyle(color = Ink.Salmon, fontWeight = FontWeight.Bold)) { append("  $count") }
                            },
                            style = MaterialTheme.typography.labelLarge,
                        )
                    },
                )
            }
        }
        HorizontalPager(pager, Modifier.fillMaxSize(), verticalAlignment = Alignment.Top) { page ->
            when (DeckTab.entries[page]) {
                DeckTab.LIST -> DeckList(deck, filter, onClearFilter = { filter = LineFilter.ALL }, onShowCard)
                DeckTab.ANALYSIS -> DeckAnalysisView(deck, cards, value)
                DeckTab.OPEN -> DeckOpen(deck, decks)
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

/** Zustand einer Zeile aus den fehlenden Karten: fehlt ganz, liegt frei woanders, ist da. */
private fun lineState(line: DeckLine, missing: Map<String, MissingCard>): CountState {
    val m = missing[line.name] ?: return if (line.proxyPlanned) CountState.PARTIAL else CountState.PRESENT
    return if (m.toBuy > 0) CountState.MISSING else CountState.PARTIAL
}

@Composable
private fun DeckList(deck: Deck, filter: LineFilter, onClearFilter: () -> Unit, onShowCard: (String) -> Unit) {
    val missing = deck.missing.associateBy { it.name }
    val lines = when (filter) {
        LineFilter.ALL -> deck.lines
        LineFilter.MISSING -> deck.lines.filter { it.name in missing }
        LineFilter.PROXY -> deck.lines.filter { it.proxyPlanned }
    }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
        if (deck.hints.isNotEmpty() && filter == LineFilter.ALL) {
            item("hinweise") {
                Column(Modifier.padding(start = 16.dp, end = 16.dp, top = 12.dp).fillMaxWidth()) {
                    deck.hints.forEach { Text(it, color = Ink.SalmonSoft, style = MaterialTheme.typography.bodyMedium) }
                }
            }
        }
        if (filter != LineFilter.ALL) {
            item("filter") {
                Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp, top = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        if (filter == LineFilter.MISSING) "Nur fehlende Karten" else "Nur Proxies",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = onClearFilter) { Text("Alle zeigen") }
                }
            }
            if (lines.isEmpty()) {
                item("leer") {
                    Text(
                        if (filter == LineFilter.MISSING) "Nichts fehlt." else "Keine Proxies im Deck.",
                        style = MaterialTheme.typography.bodyLarge,
                        modifier = Modifier.padding(16.dp),
                    )
                }
            }
        }
        lineGroup("Commander", lines.filter { it.section == Section.COMMANDER }, missing, onShowCard)
        val main = lines.filter { it.section == Section.DECK }
        TYPE_LABELS.forEach { (type, label) -> lineGroup(label, main.filter { it.mainType == type }, missing, onShowCard) }
        lineGroup("Weitere", main.filter { it.mainType !in TYPE_LABELS }, missing, onShowCard)
        lineGroup("Kandidaten", lines.filter { it.section == Section.CANDIDATES }, emptyMap(), onShowCard)
    }
}

private fun LazyListScope.lineGroup(
    title: String,
    lines: List<DeckLine>,
    missing: Map<String, MissingCard>,
    onShowCard: (String) -> Unit,
) {
    if (lines.isEmpty()) return
    item(key = "gruppe-$title") { SectionHeader(title, lines.sumOf { it.quantity }) }
    items(lines.sortedBy { it.name }, key = { "$title-${it.oracleId}" }) { line ->
        val state = lineState(line, missing)
        Hairline(start = 16.dp)
        Row(
            Modifier.fillMaxWidth().heightIn(min = 60.dp).clickable { onShowCard(line.oracleId) }
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // Kandidaten stehen nicht im Deck; ihre Anzahl ist kein Bestand.
            if (line.section == Section.CANDIDATES) {
                Box(Modifier.width(COUNT_COLUMN))
            } else {
                Box(Modifier.width(COUNT_COLUMN)) { CountCell(line.quantity, state) }
            }
            Spacer(Modifier.width(12.dp))
            CardThumb(line.image, line.name, width = 56.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        line.name, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium,
                        maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false),
                    )
                    if (line.proxyPlanned) Tag("Proxy")
                }
                val m = missing[line.name]
                Text(
                    when {
                        m == null -> line.type
                        m.toBuy > 0 -> "Fehlt · zu beschaffen"
                        else -> "Umstecken aus ${m.lying.joinToString(", ")}"
                    },
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (m == null) MaterialTheme.colorScheme.onSurfaceVariant else Ink.SalmonSoft,
                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                )
            }
            Spacer(Modifier.width(8.dp))
            ManaCost(line.cost, size = 16.dp)
        }
    }
}


// --- Auswertung ---

// --- Offen ---

/** Eine Zeile im Reiter „Offen“: Anzahl-Kästchen, Text, Nebenzeile. */
@Composable
private fun OpenRow(count: Int?, state: CountState, title: String, detail: String?, detailColor: Color = MaterialTheme.colorScheme.onSurfaceVariant) {
    Hairline(start = 16.dp)
    Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.width(COUNT_COLUMN)) { if (count != null) CountCell(count, state) }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
            detail?.let { Text(it, style = MaterialTheme.typography.bodyMedium, color = detailColor) }
        }
    }
}

@Composable
private fun DeckOpen(deck: Deck, decks: List<Deck>) {
    val nothing = deck.missing.isEmpty() && deck.surplus.isEmpty() && deck.plannedSwaps.isEmpty() && deck.moves.isEmpty()
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
        if (nothing) {
            item { Text("Nichts offen. Liste und Lagerort stimmen überein.", style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(16.dp)) }
        }
        if (deck.missing.isNotEmpty()) {
            item { SectionHeader(if (deck.built) "Fehlt im Lagerort" else "Fehlt", deck.missing.sumOf { it.missing }) }
            items(deck.missing) { m ->
                val detail = listOfNotNull(
                    "${m.toMove} frei in ${m.lying.joinToString(", ")}".takeIf { m.toMove > 0 },
                    ("${m.toBuy} zu beschaffen" + if (m.onlyInOtherDecks.isNotEmpty()) ", steckt in ${m.otherDeckNames(decks).joinToString(", ")}" else "")
                        .takeIf { m.toBuy > 0 },
                ).joinToString(" · ")
                OpenRow(m.missing, if (m.toBuy > 0) CountState.MISSING else CountState.PARTIAL, m.name, detail, if (m.toBuy > 0) Ink.SalmonSoft else MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        if (deck.surplus.isNotEmpty()) {
            item { SectionHeader("Im Lagerort, nicht auf der Liste", deck.surplus.sumOf { it.second }) }
            items(deck.surplus) { (name, n) -> OpenRow(n, CountState.PRESENT, name, null) }
        }
        if (deck.plannedSwaps.isNotEmpty()) {
            item { SectionHeader("Geplante Tausche", deck.plannedSwaps.size) }
            items(deck.plannedSwaps) { s ->
                OpenRow(
                    s.quantity, if (s.possibleNow) CountState.PARTIAL else CountState.MISSING,
                    "${s.out ?: "–"}  →  ${s.into ?: "–"}",
                    listOfNotNull(
                        if (s.possibleNow) "jetzt möglich, Claude fragen" else "${s.toBuy} zu beschaffen",
                        "als Proxy geplant".takeIf { s.proxyPlanned },
                        s.reason,
                    ).joinToString(" · "),
                    if (s.possibleNow) Ink.Sky else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (deck.moves.isNotEmpty()) {
            item { SectionHeader("Umstecken", deck.moves.sumOf { it.quantity }, trailing = "abhaken unter Umstecken") }
            items(deck.moves) { m ->
                OpenRow(
                    m.quantity, CountState.PARTIAL, m.card,
                    listOfNotNull(
                        "${m.source} → ${m.target}",
                        m.printing.ifEmpty { null }, "Foil".takeIf { m.foil }, "Proxy".takeIf { m.proxy },
                    ).joinToString(" · "),
                )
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
            else -> withStyle(SpanStyle(background = Ink.Surface4)) { append(code) }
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
                Text("$time · ${entry.author}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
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
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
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
