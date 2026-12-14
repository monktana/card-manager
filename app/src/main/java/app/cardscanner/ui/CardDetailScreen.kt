package app.cardscanner.ui

import androidx.activity.compose.BackHandler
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
import app.cardscanner.data.CollectionItem
import app.cardscanner.data.EntryWithLocation
import app.cardscanner.data.Section

/**
 * Alles zu einer Karte: Bild, Text EN/DE, Preis, eigene Exemplare mit Lagerort und die Decklisten.
 * Liegt über dem aktuellen Reiter, damit dessen Zustand (z. B. ein geöffnetes Deck) erhalten bleibt.
 * Ohne Netz fehlt höchstens das Bild, der Text kommt aus der lokalen Kopie.
 */
@Composable
fun CardDetailScreen(key: String, viewModel: CollectionViewModel, onClose: () -> Unit) {
    val detail by remember(key) { viewModel.detail(key) }.collectAsState(initial = null)
    val locations by viewModel.locations.collectAsState()
    var editing by remember { mutableStateOf<CollectionItem?>(null) }
    BackHandler(onBack = onClose)

    Surface(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.padding(end = 16.dp, top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onClose) { Text("←") }
                Column(Modifier.weight(1f)) {
                    Text(detail?.name ?: key, style = MaterialTheme.typography.titleLarge)
                    detail?.card?.nameDe?.let { Text(it, color = Color.Gray) }
                }
            }
            val d = detail ?: run {
                Text("Zu dieser Karte gibt es keine Daten.", Modifier.padding(16.dp))
                return@Column
            }
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
                Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.Center) {
                    CardThumb(d.image, d.name, width = 240.dp)
                }
                CardText(d)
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

@Composable
private fun CardText(d: CardDetail) {
    val card = d.card ?: return
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(card.type, Modifier.weight(1f), fontWeight = FontWeight.Medium)
        Text(cardCost(card.cost))
    }
    card.stats?.let { Text(it, color = Color.Gray) }
    DetailHeading("Text")
    Text(card.text.ifBlank { "–" }, style = MaterialTheme.typography.bodyMedium)
    card.textDe?.let {
        DetailHeading("Text (deutsch)")
        Text(it, style = MaterialTheme.typography.bodyMedium)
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
            CardThumb(e.imageUrl, e.name, width = 36.dp)
            SpacerW(12.dp)
            Column(Modifier.weight(1f)) {
                Text(item.location?.label ?: "ohne Lagerort", fontWeight = FontWeight.Medium)
                Text(
                    listOfNotNull(
                        "${e.setCode.uppercase()} ${e.collectorNumber}",
                        e.lang.uppercase(),
                        "Foil".takeIf { e.foil },
                        "Proxy".takeIf { e.proxy },
                    ).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall,
                    color = Color.Gray,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                Text("×${e.quantity}")
                e.price?.let { Text(euro(it), style = MaterialTheme.typography.bodySmall, color = Color.Gray) }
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
                color = Color.Gray,
            )
        }
    }
}

@Composable
private fun DetailHeading(text: String) {
    Text(text, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 16.dp, bottom = 4.dp))
}

/** „{2}{G}{G}“ → „2GG“, Hybrid „{W/B}“ → „(W/B)“. */
internal fun cardCost(raw: String) = Regex("\\{([^}]*)\\}").replace(raw) { m ->
    val symbol = m.groupValues[1]
    if ("/" in symbol) "($symbol)" else symbol
}
