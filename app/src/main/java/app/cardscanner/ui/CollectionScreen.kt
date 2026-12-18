package app.cardscanner.ui

import androidx.compose.foundation.layout.PaddingValues

import androidx.compose.material3.ButtonDefaults

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults

import androidx.compose.material3.IconButton
import androidx.compose.material.icons.filled.Close
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.TextButton
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.cardscanner.data.CardGroup
import app.cardscanner.data.CollectionExport
import app.cardscanner.data.CollectionItem
import app.cardscanner.data.EntryWithLocation
import app.cardscanner.data.SortOrder
import app.cardscanner.data.StorageLocation

@Composable
fun CollectionScreen(
    viewModel: CollectionViewModel,
    onAddManually: () -> Unit,
    onManageLocations: () -> Unit,
    onConnect: () -> Unit,
    onShowCard: (String) -> Unit,
) {
    val entries by viewModel.entries.collectAsState()
    val items by viewModel.items.collectAsState()
    val groups by viewModel.groups.collectAsState()
    val grouped by viewModel.grouped.collectAsState()
    val filter by viewModel.filter.collectAsState()
    val sort by viewModel.sort.collectAsState()
    val descending by viewModel.descending.collectAsState()
    val locations by viewModel.locations.collectAsState()
    val query by viewModel.query.collectAsState()
    var filtering by remember { mutableStateOf(false) }
    var expanded by remember { mutableStateOf(emptySet<String>()) }
    val listState = rememberLazyListState()
    // Neue Sortierung oder neue Treffer: von oben anfangen, statt am bisher sichtbaren Eintrag zu bleiben.
    LaunchedEffect(sort, descending, filter, query, grouped) { listState.scrollToItem(0) }
    var editing by remember { mutableStateOf<EntryWithLocation?>(null) }
    val selected by viewModel.selected.collectAsState()
    val selecting = selected.isNotEmpty()
    var confirmDelete by remember { mutableStateOf(false) }
    var movingSelected by remember { mutableStateOf(false) }

    BackHandler(enabled = selecting) { viewModel.clearSelection() }

    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            if (selecting) {
                SelectionBar(
                    count = selected.size,
                    onSelectAll = viewModel::selectAllVisible,
                    onDelete = { confirmDelete = true },
                    onMove = { movingSelected = true },
                    onCancel = viewModel::clearSelection,
                )
            } else {
                Row(Modifier.padding(start = 16.dp, end = 4.dp, top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    TextField(
                        value = query,
                        onValueChange = { viewModel.query.value = it },
                        placeholder = { Text("Name, Set oder Lagerort") },
                        leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                        trailingIcon = {
                            if (query.isNotEmpty()) {
                                IconButton(onClick = { viewModel.query.value = "" }) { Icon(Icons.Filled.Close, contentDescription = "Suche leeren") }
                            }
                        },
                        singleLine = true,
                        shape = RoundedCornerShape(28.dp),
                        colors = TextFieldDefaults.colors(
                            focusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
                            unfocusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
                            focusedIndicatorColor = Color.Transparent,
                            unfocusedIndicatorColor = Color.Transparent,
                        ),
                        modifier = Modifier.weight(1f),
                    )
                    CollectionMenu(viewModel, onManageLocations, onConnect)
                }
                ViewControls(
                    grouped = grouped,
                    onGrouped = { viewModel.grouped.value = it },
                    sort = sort,
                    descending = descending,
                    onSort = viewModel::sortBy,
                    activeFilters = filter.activeCount,
                    onFilter = { filtering = true },
                )
            }
            SyncLine(viewModel)
            val notice by viewModel.notice.collectAsState()
            notice?.let {
                Text(
                    it,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.fillMaxWidth().clickable { viewModel.notice.value = null }.padding(horizontal = 16.dp, vertical = 4.dp),
                )
            }
            Row(
                Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                TotalBox(items.sumOf { it.entry.quantity }, null)
                SpacerW(10.dp)
                Text(
                    if (grouped) "Karten, ${groups.size} verschiedene" else "Karten in ${items.size} Einträgen",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                Text(euro(items.sumOf { it.value }), style = MaterialTheme.typography.titleMedium)
            }
            val approximate by viewModel.approximate.collectAsState()
            if (approximate) {
                Text(
                    "Keine genauen Treffer, ähnliche Namen:",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.tertiary,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
                )
            }
            if (items.isEmpty()) {
                Text(
                    if (query.isBlank() && filter.activeCount == 0) "Die Sammlung ist leer. Scanne Karten oder füge sie über + hinzu."
                    else "Keine Treffer.",
                    modifier = Modifier.padding(24.dp),
                )
            }
            @Composable
            fun Entry(item: CollectionItem, indent: Boolean) {
                val id = item.entry.id
                val withLocation = EntryWithLocation(item.entry, item.location)
                EntryRow(
                    item = item,
                    indent = indent,
                    selecting = selecting,
                    selected = id in selected,
                    onClick = { if (selecting) viewModel.toggleSelected(id) else editing = withLocation },
                    onLongClick = { viewModel.toggleSelected(id) },
                    onShowCard = { onShowCard(item.groupKey) },
                )
                Hairline(start = 16.dp)
            }
            LazyColumn(Modifier.fillMaxSize(), state = listState, contentPadding = PaddingValues(bottom = 88.dp)) {
                if (grouped) {
                    groups.forEach { group ->
                        val open = group.key in expanded || selecting
                        item(key = "karte-${group.key}") {
                            GroupRow(
                                group, open,
                                onClick = { onShowCard(group.key) },
                                onToggle = { expanded = if (group.key in expanded) expanded - group.key else expanded + group.key },
                            )
                            Hairline(start = 16.dp)
                        }
                        if (open) items(group.items, key = { it.entry.id }) { Entry(it, indent = true) }
                    }
                } else {
                    items(items, key = { it.entry.id }) { Entry(it, indent = false) }
                }
            }
        }
        if (!selecting) {
            FloatingActionButton(
                onClick = onAddManually,
                modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
            ) { Icon(Icons.Filled.Add, contentDescription = "Karte suchen und hinzufügen") }
        }
    }

    if (filtering) {
        CollectionFilterSheet(filter, locations, onChange = { viewModel.filter.value = it }, onDismiss = { filtering = false })
    }

    if (confirmDelete) {
        val chosen = entries.filter { it.entry.id in selected }
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Einträge löschen?") },
            text = {
                Text(
                    "${selected.size} Einträge mit ${chosen.sumOf { it.entry.quantity }} Karten werden aus der Sammlung " +
                        "gelöscht. Das lässt sich nicht rückgängig machen.",
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    confirmDelete = false
                    viewModel.deleteSelected()
                }) { Text("Löschen") }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("Abbrechen") } },
        )
    }

    if (movingSelected) {
        MoveSelectedDialog(
            entries = entries.filter { it.entry.id in selected },
            locations = locations,
            onMove = {
                movingSelected = false
                viewModel.moveSelected(it)
            },
            onDismiss = { movingSelected = false },
        )
    }

    editing?.let { item ->
        EditEntrySheet(
            item = item,
            locations = locations,
            viewModel = viewModel,
            onDismiss = {
                editing = null
                viewModel.error.value = null
            },
        )
    }
}

@Composable
private fun SelectionBar(count: Int, onSelectAll: () -> Unit, onDelete: () -> Unit, onMove: () -> Unit, onCancel: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().background(Ink.CanaryContainer).padding(horizontal = 4.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onCancel) { Icon(Icons.Filled.Close, contentDescription = "Abbrechen") }
        Text("$count ausgewählt", style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
        TextButton(onClick = onSelectAll) { Text("Alle") }
        FilledTonalButton(onClick = onMove) { Text("Verschieben") }
        IconButton(onClick = onDelete) { Icon(Icons.Filled.Delete, contentDescription = "Löschen") }
    }
}

/** Ansicht (nach Karte oder Einträge), Sortierung und Filter. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ViewControls(
    grouped: Boolean,
    onGrouped: (Boolean) -> Unit,
    sort: SortOrder,
    descending: Boolean,
    onSort: (SortOrder) -> Unit,
    activeFilters: Int,
    onFilter: () -> Unit,
) {
    var sorting by remember { mutableStateOf(false) }
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 4.dp),
        horizontalArrangement = ChipSpacing,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        FilterChip(
            selected = activeFilters > 0,
            onClick = onFilter,
            label = { Text(if (activeFilters > 0) "Filter · $activeFilters" else "Filter") },
            leadingIcon = { Icon(FilterIcon, contentDescription = null, Modifier.size(18.dp)) },
        )
        Box {
            FilterChip(
                selected = false,
                onClick = { sorting = true },
                label = { Text("${sort.label} ${if (descending) "↓" else "↑"}") },
                trailingIcon = { Icon(Icons.Filled.ArrowDropDown, contentDescription = null, Modifier.size(18.dp)) },
            )
            DropdownMenu(expanded = sorting, onDismissRequest = { sorting = false }) {
                SortOrder.entries.forEach { order ->
                    DropdownMenuItem(
                        text = { Text(order.label + if (order == sort) (if (descending) "  ↓" else "  ↑") else "") },
                        onClick = { onSort(order); sorting = false },
                    )
                }
            }
        }
        // Standard ist „nach Karte“; der Chip schaltet auf einzelne Einträge um.
        FilterChip(selected = !grouped, onClick = { onGrouped(!grouped) }, label = { Text("Einzelne Einträge") })
    }
}

/** Eine Karte mit allen ihren Einträgen. Tippen öffnet das Kartendetail, der Pfeil rechts klappt die Einträge auf. */
@Composable
private fun GroupRow(group: CardGroup, open: Boolean, onClick: () -> Unit, onToggle: () -> Unit) {
    val first = group.first.entry
    Row(
        Modifier.fillMaxWidth().heightIn(min = 64.dp).clickable(onClick = onClick).padding(start = 16.dp, end = 4.dp, top = 8.dp, bottom = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.width(COUNT_COLUMN)) { CountCell(group.quantity) }
        SpacerW(12.dp)
        CardThumb(first.imageUrl, group.name, width = 56.dp)
        SpacerW(12.dp)
        Column(Modifier.weight(1f)) {
            Text(group.name, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(
                group.nameDe ?: group.card?.type.orEmpty(),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
        }
        Column(Modifier.padding(start = 8.dp), horizontalAlignment = Alignment.End) {
            Text(if (group.value > 0) euro(group.value) else "–", style = MaterialTheme.typography.bodyMedium)
            Text(
                when (group.freeQuantity) {
                    group.quantity -> "frei"
                    0 -> "in Decks"
                    else -> "${group.freeQuantity} frei"
                },
                style = MaterialTheme.typography.bodySmall,
                color = if (group.freeQuantity == 0) MaterialTheme.colorScheme.onSurfaceVariant else Ink.Paper,
                fontWeight = if (group.freeQuantity == 0) null else FontWeight.SemiBold,
            )
        }
        if (group.items.size > 1) {
            IconButton(onClick = onToggle) {
                Icon(
                    if (open) Icons.Filled.KeyboardArrowUp else Icons.Filled.KeyboardArrowDown,
                    contentDescription = if (open) "Einträge zuklappen" else "${group.items.size} Einträge zeigen",
                )
            }
        } else {
            SpacerW(48.dp)
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun EntryRow(
    item: CollectionItem,
    indent: Boolean,
    selecting: Boolean,
    selected: Boolean,
    onClick: () -> Unit,
    onLongClick: () -> Unit,
    onShowCard: () -> Unit,
) {
    val e = item.entry
    Row(
        Modifier
            .fillMaxWidth()
            .background(if (selected) Ink.CanaryContainer else Color.Transparent)
            .combinedClickable(onClick = onClick, onLongClick = onLongClick)
            .heightIn(min = 64.dp).padding(start = if (indent) 32.dp else 16.dp, end = 16.dp, top = 8.dp, bottom = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        // Im Auswahlmodus wird das Anzahl-Kästchen zum Haken.
        Box(Modifier.width(COUNT_COLUMN)) {
            if (selecting) {
                Checkbox(checked = selected, onCheckedChange = { onClick() })
            } else {
                CountCell(e.quantity)
            }
        }
        SpacerW(12.dp)
        // Das Bild öffnet das Kartendetail, der Rest der Zeile das Bearbeiten.
        Box(Modifier.clickable(enabled = !selecting, onClick = onShowCard)) { CardThumb(e.imageUrl, e.name, width = 56.dp) }
        SpacerW(12.dp)
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    e.printedName ?: e.name, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium,
                    maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false),
                )
                if (e.foil) Tag("Foil", Ink.Sky)
                if (e.proxy) Tag("Proxy")
            }
            Text(
                item.location?.label ?: CollectionExport.UNKNOWN_LOCATION,
                style = MaterialTheme.typography.bodyMedium,
                maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
        }
        Column(Modifier.padding(start = 8.dp), horizontalAlignment = Alignment.End) {
            Text(e.price?.let(::euro) ?: "–", style = MaterialTheme.typography.bodyMedium)
            Text(
                "${e.setCode.uppercase()} ${e.collectorNumber} · ${e.lang.uppercase()}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
            )
        }
    }
}

/** Wie aktuell die Kopie ist und ob Scans warten. Ein Tipp lädt neu. */
@Composable
private fun SyncLine(viewModel: CollectionViewModel) {
    val status by viewModel.status.collectAsState()
    val busy by viewModel.busy.collectAsState()
    var showQueue by remember { mutableStateOf(false) }
    val waiting = status.pending.count { it.error == null }
    val failed = status.pending.count { it.error != null }
    val parts = listOfNotNull(
        if (busy) "Lädt …" else status.loadedAt?.let { "Stand ${timeOf(it)}" } ?: "Noch nicht geladen",
        "$waiting Scans warten".takeIf { waiting > 0 },
        "$failed Scans abgelehnt".takeIf { failed > 0 },
        status.problem,
    )
    Text(
        parts.joinToString(" · "),
        style = MaterialTheme.typography.bodyMedium,
        color = if (failed > 0 || status.problem != null) Ink.Amber else MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.fillMaxWidth()
            .clickable { if (failed > 0) showQueue = true else viewModel.refresh() }
            .padding(horizontal = 16.dp, vertical = 4.dp),
    )
    if (showQueue) {
        AlertDialog(
            onDismissRequest = { showQueue = false },
            title = { Text("Abgelehnte Scans") },
            text = {
                Column {
                    status.pending.filter { it.error != null }.forEach { upload ->
                        Text("${upload.label}: ${upload.cards} Karten", fontWeight = FontWeight.Bold)
                        Text(upload.error.orEmpty(), style = MaterialTheme.typography.bodySmall)
                        Row {
                            TextButton(onClick = { viewModel.retry(upload) }) { Text("Erneut senden") }
                            TextButton(onClick = { viewModel.discard(upload) }) { Text("Verwerfen") }
                        }
                        HorizontalDivider()
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showQueue = false }) { Text("Schließen") } },
        )
    }
}

/** „1.146,81 €“ */
fun euro(value: Double): String = String.format(java.util.Locale.GERMANY, "%,.2f €", value)

private fun timeOf(millis: Long): String =
    java.time.Instant.ofEpochMilli(millis).atZone(java.time.ZoneId.systemDefault()).toLocalTime()
        .withNano(0).withSecond(0).toString()

/** Verschiebt alle Exemplare der ausgewählten Einträge in einen Lagerort. */
@Composable
private fun MoveSelectedDialog(
    entries: List<EntryWithLocation>,
    locations: List<StorageLocation>,
    onMove: (LocationChoice) -> Unit,
    onDismiss: () -> Unit,
) {
    var target by remember { mutableStateOf<LocationChoice?>(null) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Auswahl verschieben") },
        text = {
            Column {
                Text("${entries.size} Einträge mit ${entries.sumOf { it.entry.quantity }} Karten, alle Exemplare.")
                LocationField(target, locations) { target = it }
                RealCardToProxiesHint(target, entries.all { it.entry.proxy })
            }
        },
        confirmButton = { TextButton(enabled = target != null, onClick = { target?.let(onMove) }) { Text("Verschieben") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Abbrechen") } },
    )
}

/** Verschiebt einen Teil der Exemplare in einen anderen Lagerort, z. B. 1 von 3 aus der Box ins Deck. */
@Composable
private fun MoveDialog(
    item: EntryWithLocation,
    locations: List<StorageLocation>,
    viewModel: CollectionViewModel,
    onDismiss: () -> Unit,
    onMoved: () -> Unit,
) {
    val e = item.entry
    val current = LocationChoice.of(item.location)
    var count by remember { mutableStateOf(1) }
    var target by remember { mutableStateOf(current) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Exemplare verschieben") },
        text = {
            Column {
                Text(
                    "${e.printedName ?: e.name} · ${e.setCode.uppercase()} ${e.collectorNumber}" +
                        (if (e.foil) " · Foil" else "") + (if (e.proxy) " · Proxy" else ""),
                )
                Text("Von: ${current?.label ?: CollectionExport.UNKNOWN_LOCATION} (${e.quantity} Stück)", color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(12.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Anzahl", Modifier.weight(1f))
                    QuantityStepper(count, { count = it }, min = 1, max = e.quantity)
                }
                LocationField(target, locations) { target = it }
                RealCardToProxiesHint(target, e.proxy)
            }
        },
        confirmButton = {
            TextButton(
                enabled = target != null && target?.label != current?.label,
                onClick = { target?.let { viewModel.move(item, count, it, onMoved) } },
            ) { Text("Verschieben") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Abbrechen") } },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun EditEntrySheet(
    item: EntryWithLocation,
    locations: List<StorageLocation>,
    viewModel: CollectionViewModel,
    onDismiss: () -> Unit,
) {
    val e = item.entry
    var quantity by remember { mutableStateOf(e.quantity) }
    var foil by remember { mutableStateOf(e.foil) }
    var proxy by remember { mutableStateOf(e.proxy) }
    var lang by remember { mutableStateOf(e.lang) }
    var location by remember { mutableStateOf(LocationChoice.of(item.location)) }
    var confirmDelete by remember { mutableStateOf(false) }
    var moving by remember { mutableStateOf(false) }
    val error by viewModel.error.collectAsState()

    if (moving) {
        MoveDialog(item, locations, viewModel, onDismiss = { moving = false }, onMoved = onDismiss)
    }

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(Modifier.padding(horizontal = 20.dp).padding(bottom = 24.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                CardThumb(e.imageUrl, e.name, width = 112.dp)
                SpacerW(16.dp)
                Column {
                    Text(e.name, style = MaterialTheme.typography.titleLarge)
                    e.printedName?.let { Text(it) }
                    Text("${e.setName} · ${e.setCode.uppercase()} ${e.collectorNumber}", color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Spacer(Modifier.height(16.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Anzahl", Modifier.weight(1f))
                QuantityStepper(quantity, { quantity = it }, min = 1)
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Foil", Modifier.weight(1f))
                Switch(checked = foil, onCheckedChange = { foil = it })
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Proxy", Modifier.weight(1f))
                Switch(checked = proxy, onCheckedChange = { proxy = it })
            }
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(vertical = 8.dp)) {
                Text("Sprache", Modifier.weight(1f))
                LanguageChoice(lang) { lang = it }
            }
            LocationField(location, locations) { location = it }
            // Nur warnen, wenn der Lagerort auf Proxies wechselt, nicht bei Karten, die schon dort liegen.
            if (location != LocationChoice.of(item.location)) RealCardToProxiesHint(location, proxy)
            OutlinedButton(onClick = { moving = true }, modifier = Modifier.fillMaxWidth().padding(top = 8.dp)) { Text("Einen Teil verschieben …") }
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            Spacer(Modifier.height(16.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                if (confirmDelete) {
                    Button(
                        onClick = { viewModel.delete(item, onDismiss) },
                        colors = ButtonDefaults.buttonColors(containerColor = Ink.Salmon, contentColor = MaterialTheme.colorScheme.onError),
                        modifier = Modifier.weight(1f),
                    ) { Text("Wirklich löschen") }
                    OutlinedButton(onClick = { confirmDelete = false }) { Text("Nein") }
                } else {
                    TextButton(
                        onClick = { confirmDelete = true },
                        colors = ButtonDefaults.textButtonColors(contentColor = Ink.Salmon),
                    ) { Text("Löschen") }
                    Spacer(Modifier.weight(1f))
                    Button(
                        enabled = location != null,
                        onClick = { location?.let { viewModel.save(item, quantity, foil, proxy, lang, it, onDismiss) } },
                    ) { Text("Speichern") }
                }
            }
        }
    }
}
