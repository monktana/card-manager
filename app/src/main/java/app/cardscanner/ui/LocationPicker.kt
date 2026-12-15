package app.cardscanner.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.InputChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import app.cardscanner.CardScannerApp
import app.cardscanner.R
import app.cardscanner.ScryfallCard
import app.cardscanner.data.Container
import app.cardscanner.data.LocationKind
import app.cardscanner.data.Search
import app.cardscanner.data.StorageLocation
import kotlinx.coroutines.launch
import java.io.IOException

private val TILE_SHAPE = RoundedCornerShape(12.dp)

/**
 * Lagerort-Auswahl im Vollbild: oben die Suche, darunter Bulk und Decks als Kacheln mit Bild und Anzahl.
 * Am Ende jeder Gruppe legt „Neu“ einen Lagerort an; ein neues Deck braucht einen Commander.
 * [kinds] schränkt die Auswahl ein, z. B. nur Bulk für den Rest einer Inventur.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LocationPickerDialog(
    current: LocationChoice?,
    locations: List<StorageLocation>,
    onPick: (LocationChoice) -> Unit,
    onDismiss: () -> Unit,
    title: String = "Lagerort wählen",
    kinds: Set<LocationKind> = LocationKind.entries.toSet(),
) {
    val repository = (LocalContext.current.applicationContext as CardScannerApp).repository
    val stats by repository.locationStats.collectAsState(emptyList())
    val counts = stats.associate { it.location.id to it.cardCount }
    var query by remember { mutableStateOf("") }
    var newBulk by remember { mutableStateOf(false) }
    var newDeck by remember { mutableStateOf(false) }

    val words = Search.words(query)
    fun matches(l: StorageLocation) = words.all { Search.contains(listOfNotNull(l.name, l.displayName), it) }
    val bulk = locations.filter { it.kind == LocationKind.BULK && matches(it) }
        .sortedWith(compareBy({ it.isProxies }, { it.shownName.lowercase() }))
    val decks = locations.filter { it.kind == LocationKind.DECK && matches(it) }.sortedBy { it.shownName.lowercase() }

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
            Column(Modifier.fillMaxSize()) {
                TopAppBar(
                    title = { Text(title) },
                    navigationIcon = { IconButton(onClick = onDismiss) { Icon(Icons.Filled.Close, "Schließen") } },
                )
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    singleLine = true,
                    placeholder = { Text("Lagerort suchen") },
                    leadingIcon = { Icon(Icons.Filled.Search, null) },
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp),
                )
                LazyVerticalGrid(
                    columns = GridCells.Fixed(3),
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    if (LocationKind.BULK in kinds) {
                        item(key = "titel-bulk", span = { GridItemSpan(maxLineSpan) }) { GroupTitle("Bulk") }
                        items(bulk, key = { it.id }) { location ->
                            LocationTile(location, counts[location.id] ?: 0, current.isFor(location)) {
                                onPick(LocationChoice.Existing(location))
                            }
                        }
                        (current as? LocationChoice.New)?.let { new ->
                            item(key = "neu-gewaehlt") {
                                Tile(new.name.trim(), "neu", selected = true, onClick = { onPick(new) }) {
                                    ContainerImage(new.container)
                                }
                            }
                        }
                        item(key = "neu-bulk") { NewTile("Neuer Bulk") { newBulk = true } }
                    }
                    if (LocationKind.DECK in kinds) {
                        item(key = "titel-decks", span = { GridItemSpan(maxLineSpan) }) { GroupTitle("Decks") }
                        items(decks, key = { it.id }) { location ->
                            LocationTile(location, counts[location.id] ?: 0, current.isFor(location)) {
                                onPick(LocationChoice.Existing(location))
                            }
                        }
                        item(key = "neu-deck") { NewTile("Neues Deck") { newDeck = true } }
                    }
                }
            }
        }
    }

    if (newBulk) {
        NewBulkDialog(
            locations = locations,
            onDone = { name, container ->
                newBulk = false
                // Gibt es den Lagerort schon, wird er gewählt statt neu angelegt.
                val existing = locations.find { it.kind == LocationKind.BULK && it.name == name.trim() }
                onPick(existing?.let { LocationChoice.Existing(it) } ?: LocationChoice.New(name, container))
            },
            onDismiss = { newBulk = false },
        )
    }
    if (newDeck) {
        NewDeckDialog(
            locations = locations,
            onCreated = {
                newDeck = false
                onPick(LocationChoice.Existing(it))
            },
            onDismiss = { newDeck = false },
        )
    }
}

private fun LocationChoice?.isFor(location: StorageLocation) =
    this is LocationChoice.Existing && this.location.id == location.id

@Composable
private fun GroupTitle(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp, bottom = 2.dp))
}

@Composable
private fun LocationTile(location: StorageLocation, count: Int, selected: Boolean, onClick: () -> Unit) {
    Tile(location.shownName, if (count == 1) "1 Karte" else "$count Karten", selected, onClick) {
        LocationImage(location, Modifier.fillMaxSize())
    }
}

/** Kachel: Bild im Querformat, darunter Name (höchstens zwei Zeilen) und eine Zeile Nebeninfo. */
@Composable
private fun Tile(title: String, subtitle: String, selected: Boolean, onClick: () -> Unit, image: @Composable () -> Unit) {
    val border = if (selected) BorderStroke(3.dp, MaterialTheme.colorScheme.primary) else null
    Column(
        Modifier.fillMaxWidth().clip(TILE_SHAPE)
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .then(if (border != null) Modifier.border(border, TILE_SHAPE) else Modifier)
            .clickable(onClick = onClick),
    ) {
        Box(Modifier.fillMaxWidth().aspectRatio(4f / 3f).clip(TILE_SHAPE)) {
            image()
            if (selected) {
                Icon(
                    Icons.Filled.Check, "gewählt",
                    tint = MaterialTheme.colorScheme.onPrimary,
                    modifier = Modifier.align(Alignment.TopEnd).padding(4.dp).size(22.dp)
                        .background(MaterialTheme.colorScheme.primary, CircleShape).padding(2.dp),
                )
            }
        }
        Column(Modifier.padding(horizontal = 8.dp, vertical = 6.dp)) {
            Text(
                title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium,
                maxLines = 2, overflow = TextOverflow.Ellipsis, minLines = 2,
            )
            Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun NewTile(title: String, onClick: () -> Unit) {
    Tile(title, "anlegen", selected = false, onClick = onClick) {
        Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.surface), contentAlignment = Alignment.Center) {
            Icon(Icons.Filled.Add, null, Modifier.size(36.dp), tint = MaterialTheme.colorScheme.primary)
        }
    }
}

/** Bild eines Lagerorts: Commander-Artwork bei Decks (bei Partnern nebeneinander), sonst Box oder Ordner. */
@Composable
fun LocationImage(location: StorageLocation, modifier: Modifier = Modifier) {
    val images = location.imageList
    if (location.kind == LocationKind.DECK && images.isNotEmpty()) {
        Row(modifier) { images.forEach { ArtImage(it, location.shownName, Modifier.weight(1f).fillMaxHeight()) } }
    } else {
        Box(modifier) { ContainerImage(if (location.kind == LocationKind.DECK) null else location.container ?: Container.BOX) }
    }
}

/** Platzhalter: Box, Ordner oder (ohne Behälter) Deckbox. */
@Composable
private fun ContainerImage(container: Container?) {
    val drawable = when (container) {
        Container.BOX -> R.drawable.placeholder_box
        Container.FOLDER -> R.drawable.placeholder_folder
        null -> R.drawable.placeholder_deckbox
    }
    Box(Modifier.fillMaxSize().background(Color(0xFF2A2A2A)), contentAlignment = Alignment.Center) {
        Image(painterResource(drawable), null, Modifier.fillMaxSize(0.7f))
    }
}

@Composable
private fun NewBulkDialog(locations: List<StorageLocation>, onDone: (String, Container) -> Unit, onDismiss: () -> Unit) {
    var name by remember { mutableStateOf("") }
    var container by remember { mutableStateOf(Container.BOX) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Neuer Bulk-Lagerort") },
        text = {
            Column {
                OutlinedTextField(
                    value = name, onValueChange = { name = it }, singleLine = true,
                    label = { Text("Name, z. B. Box 1") }, modifier = Modifier.fillMaxWidth(),
                )
                Spacer(Modifier.height(12.dp))
                ContainerChoice(container) { container = it }
                if (locations.any { it.kind == LocationKind.BULK && it.name == name.trim() }) {
                    Text("Den gibt es schon, er wird gewählt.", style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = { TextButton(enabled = name.isNotBlank(), onClick = { onDone(name.trim(), container) }) { Text("Übernehmen") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Abbrechen") } },
    )
}

@Composable
fun ContainerChoice(container: Container, onChange: (Container) -> Unit) {
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        Container.entries.forEachIndexed { i, c ->
            SegmentedButton(
                selected = container == c,
                onClick = { onChange(c) },
                shape = SegmentedButtonDefaults.itemShape(i, Container.entries.size),
            ) { Text(c.label) }
        }
    }
}

/**
 * Neues Deck: technischer Name und Commander (einer oder zwei, Suche bei Scryfall). Wird sofort auf dem
 * Server angelegt, deshalb nur online.
 */
@Composable
internal fun NewDeckDialog(
    locations: List<StorageLocation>,
    onCreated: (StorageLocation) -> Unit,
    onDismiss: () -> Unit,
) {
    val app = LocalContext.current.applicationContext as CardScannerApp
    val scope = rememberCoroutineScope()
    var name by remember { mutableStateOf("") }
    var query by remember { mutableStateOf("") }
    var results by remember { mutableStateOf<List<ScryfallCard>>(emptyList()) }
    val commanders = remember { mutableStateListOf<ScryfallCard>() }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val slug = name.trim()
    val taken = locations.any { it.kind == LocationKind.DECK && it.name == slug }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Neues Deck") },
        text = {
            Column {
                OutlinedTextField(
                    value = name, onValueChange = { name = it }, singleLine = true,
                    label = { Text("Technischer Name, z. B. vivi-ornitier") }, modifier = Modifier.fillMaxWidth(),
                    isError = taken,
                    supportingText = { if (taken) Text("Dieses Deck gibt es schon.") },
                )
                Text("Commander", style = MaterialTheme.typography.bodySmall)
                commanders.forEach { card ->
                    InputChip(
                        selected = true,
                        onClick = { commanders.remove(card) },
                        label = { Text(card.name) },
                        trailingIcon = { Icon(Icons.Filled.Close, "entfernen", Modifier.size(16.dp)) },
                    )
                }
                if (commanders.size < 2) {
                    OutlinedTextField(
                        value = query,
                        onValueChange = { query = it },
                        singleLine = true,
                        label = { Text(if (commanders.isEmpty()) "Commander suchen" else "Partner suchen") },
                        trailingIcon = {
                            IconButton(enabled = query.isNotBlank() && !busy, onClick = {
                                busy = true
                                error = null
                                scope.launch {
                                    results = try {
                                        app.scryfall.searchCommanders(query.trim())
                                            .also { if (it.isEmpty()) error = "Kein Commander zu „$query“ gefunden." }
                                    } catch (e: IOException) {
                                        error = "Scryfall nicht erreichbar: ${e.message}"
                                        emptyList()
                                    }
                                    busy = false
                                }
                            }) { Icon(Icons.Filled.Search, "Suchen") }
                        },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    LazyColumn(Modifier.fillMaxWidth().height(if (results.isEmpty()) 0.dp else 200.dp)) {
                        items(results, key = { it.id }) { card ->
                            Row(
                                Modifier.fillMaxWidth().clickable {
                                    if (commanders.none { it.oracleId == card.oracleId }) commanders.add(card)
                                    results = emptyList()
                                    query = ""
                                }.padding(vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                CardThumb(card.imageUrl, card.name, width = 56.dp)
                                SpacerW(8.dp)
                                Column {
                                    Text(card.name, fontWeight = FontWeight.Medium)
                                    card.printedName?.takeIf { it != card.name }?.let {
                                        Text(it, style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                    }
                }
                if (busy) CircularProgressIndicator(Modifier.padding(8.dp).size(24.dp))
                error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirmButton = {
            TextButton(
                enabled = slug.isNotEmpty() && !taken && commanders.isNotEmpty() && !busy,
                onClick = {
                    busy = true
                    error = null
                    scope.launch {
                        try {
                            onCreated(app.repository.createDeck(slug, commanders.toList()))
                        } catch (e: IOException) {
                            error = "Nicht angelegt: ${e.message}"
                        }
                        busy = false
                    }
                },
            ) { Text("Anlegen") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Abbrechen") } },
    )
}
