package app.cardscanner.ui

import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import app.cardscanner.data.CardDetail
import app.cardscanner.data.CollectionExport
import app.cardscanner.data.CollectionItem
import app.cardscanner.data.EntryWithLocation
import app.cardscanner.data.Section

/**
 * Alles zu einer Karte: Artwork, Text EN oder DE, Preis, eigene Exemplare mit Lagerort und die Decklisten.
 * Liegt über dem aktuellen Reiter, damit dessen Zustand (z. B. ein geöffnetes Deck) erhalten bleibt.
 * Ohne Netz fehlt höchstens das Bild, der Text kommt aus der lokalen Kopie.
 */
@Composable
fun CardDetailScreen(key: String, viewModel: CollectionViewModel, onClose: () -> Unit) {
    val detail by remember(key) { viewModel.detail(key) }.collectAsState(initial = null)
    val locations by viewModel.locations.collectAsState()
    var editing by remember { mutableStateOf<CollectionItem?>(null) }
    val prefs = LocalContext.current.getSharedPreferences("ansicht", Context.MODE_PRIVATE)
    var german by remember { mutableStateOf(prefs.getBoolean("deutsch", false)) }
    BackHandler(onBack = onClose)

    Surface(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.padding(end = 16.dp, top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onClose) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Zurück") }
                val nameDe = detail?.card?.nameDe
                Column(Modifier.weight(1f)) {
                    Text((if (german) nameDe else null) ?: detail?.name ?: key, style = MaterialTheme.typography.titleLarge)
                    (if (german) detail?.name?.takeIf { nameDe != null } else nameDe)?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                }
                LanguageMenu(german) {
                    german = it
                    prefs.edit().putBoolean("deutsch", it).apply()
                }
            }
            val d = detail ?: run {
                Text("Zu dieser Karte gibt es keine Daten.", Modifier.padding(16.dp))
                return@Column
            }
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
                ArtImage(
                    d.image, d.name,
                    Modifier.fillMaxWidth().padding(vertical = 8.dp).aspectRatio(ART_RATIO).clip(RoundedCornerShape(12.dp)),
                )
                CardText(d, german)
                Prices(d)
                Copies(d) { editing = it }
                DeckUses(d)
                Spacer(Modifier.height(24.dp))
            }
        }
    }

    editing?.let { item ->
        // Der Eintrag kann sich nach dem Speichern ändern; das Blatt zeigt den Stand beim Öffnen.
        EditEntrySheet(
            item = EntryWithLocation(item.entry, item.location),
            locations = locations,
            viewModel = viewModel,
            onDismiss = {
                editing = null
                viewModel.error.value = null
            },
        )
    }
}

/** Auswahl der Sprache für Name und Kartentext; gilt für alle Karten und bleibt gespeichert. */
@Composable
private fun LanguageMenu(german: Boolean, onChange: (Boolean) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        TextButton(onClick = { open = true }) { Text(if (german) "Deutsch ▾" else "English ▾") }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            DropdownMenuItem(text = { Text("English") }, onClick = { onChange(false); open = false })
            DropdownMenuItem(text = { Text("Deutsch") }, onClick = { onChange(true); open = false })
        }
    }
}

@Composable
private fun CardText(d: CardDetail, german: Boolean) {
    val card = d.card ?: return
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(card.type, Modifier.weight(1f), fontWeight = FontWeight.Medium)
        ManaCost(card.cost, size = 20.dp)
    }
    card.stats?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
    DetailHeading("Text")
    val text = if (german) card.textDe ?: card.text else card.text
    SymbolText(text.ifBlank { "–" }, style = MaterialTheme.typography.bodyLarge)
    if (german && card.textDe == null && card.text.isNotBlank()) {
        Text("Keinen deutschen Text gefunden, hier steht der englische.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun Prices(d: CardDetail) {
    val own = d.copies.mapNotNull { it.entry.price }
    val from = d.card?.priceFrom
    if (own.isEmpty() && from == null) return
    DetailHeading("Preis")
    from?.let { Text("ab ${euro(it)} (günstigster englischer Druck, ohne Foil)") }
    val value = d.copies.sumOf { it.value }
    if (value > 0) Text("Eigene Exemplare: ${euro(value)} ohne Proxies")
}

@Composable
private fun Copies(d: CardDetail, onEdit: (CollectionItem) -> Unit) {
    DetailHeading(if (d.copies.isEmpty()) "Eigene Exemplare: keine" else "Eigene Exemplare: ${d.quantity}, davon ${d.freeQuantity} frei")
    d.copies.forEach { item ->
        val e = item.entry
        Row(
            Modifier.fillMaxWidth().clickable { onEdit(item) }.padding(vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            CardThumb(e.imageUrl, e.name, width = 48.dp)
            SpacerW(12.dp)
            Column(Modifier.weight(1f)) {
                Text(item.location?.label ?: CollectionExport.UNKNOWN_LOCATION, fontWeight = FontWeight.Medium)
                Text(
                    listOfNotNull(
                        "${e.setCode.uppercase()} ${e.collectorNumber}",
                        e.lang.uppercase(),
                        "Foil".takeIf { e.foil },
                        "Proxy".takeIf { e.proxy },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                Text("×${e.quantity}")
                e.price?.let { Text(euro(it), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            }
        }
        HorizontalDivider()
    }
}

@Composable
private fun DeckUses(d: CardDetail) {
    DetailHeading(if (d.decks.isEmpty()) "Decklisten: keine" else "Decklisten")
    d.decks.forEach { use ->
        Row(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
            Text(use.deck + if (use.built) "" else " (Idee)", Modifier.weight(1f))
            Text(
                listOfNotNull(
                    if (use.quantity > 1) "${use.quantity}×" else null,
                    if (use.section == Section.DECK) null else use.section.label,
                    "Proxy geplant".takeIf { use.proxyPlanned },
                ).joinToString(" · "),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun DetailHeading(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 16.dp, bottom = 4.dp))
}

