package app.cardscanner.ui

import androidx.compose.foundation.layout.size

import androidx.compose.material.icons.automirrored.filled.ArrowForward

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow

import androidx.compose.material.icons.filled.Refresh
import app.cardscanner.data.LocationKind
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/**
 * Umsteck-Liste: Was Claude per Tausch in der Datenbank schon geändert hat, muss hier noch von Hand
 * umgesteckt werden. Ein Tipp auf die Zeile füllt das Anzahl-Kästchen; „Abhaken“ meldet es dem Server.
 */
@Composable
fun MovesScreen(viewModel: CollectionViewModel, onShowCard: (String) -> Unit) {
    val moves by viewModel.moves.collectAsState()
    val busy by viewModel.busy.collectAsState()
    val notice by viewModel.notice.collectAsState()
    val locations by viewModel.locations.collectAsState()
    val cards by viewModel.cardInfo.collectAsState()
    val byName = remember(cards) { cards.values.associateBy { it.name } }
    // Der Server nennt Lagerorte technisch („Deck: vivi-ornitier“), die App zeigt die Anzeigenamen.
    val shown = locations.associate { it.technicalLabel to it.label }
    val deckNames = locations.filter { it.kind == LocationKind.DECK }.associate { it.name to it.shownName }
    var done by remember { mutableStateOf(emptySet<Long>()) }
    val open = moves.count { it.id !in done }

    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.padding(start = 16.dp, end = 4.dp, top = 8.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Umstecken", style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                if (moves.isNotEmpty()) {
                    Text(
                        "$open offen",
                        style = MaterialTheme.typography.titleMedium,
                        color = if (open > 0) Ink.Canary else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                IconButton(onClick = viewModel::refresh) { Icon(Icons.Filled.Refresh, contentDescription = "Neu laden") }
            }
            notice?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(horizontal = 16.dp)) }
            if (moves.isEmpty()) {
                Text(
                    "Nichts umzustecken. Hier erscheint, was nach einem Tausch durch Claude von Hand zu tun ist.",
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                )
            }
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 96.dp)) {
                moves.groupBy { it.deck }.forEach { (deck, items) ->
                    item(key = "deck-$deck") { SectionHeader(deckNames[deck] ?: "Deck $deck", items.sumOf { it.quantity }) }
                    items(items, key = { it.id }) { move ->
                        val checked = move.id in done
                        val card = byName[move.card]
                        Hairline(start = 16.dp)
                        Row(
                            Modifier.fillMaxWidth()
                                .toggleable(value = checked, role = Role.Checkbox) {
                                    done = if (checked) done - move.id else done + move.id
                                }
                                .padding(horizontal = 16.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            // Das Kästchen ist zugleich der Haken: leer heißt offen, voll heißt erledigt.
                            Box(Modifier.width(COUNT_COLUMN)) {
                                CountCell(move.quantity, if (checked) CountState.PRESENT else CountState.PARTIAL)
                            }
                            Spacer(Modifier.width(12.dp))
                            Box(Modifier.clickable { onShowCard(card?.oracleId ?: move.card) }) {
                                CardThumb(card?.image, move.card, width = 72.dp)
                            }
                            Spacer(Modifier.width(12.dp))
                            Column(Modifier.weight(1f).alpha(if (checked) 0.5f else 1f)) {
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Text(
                                        move.card, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold,
                                        maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false),
                                    )
                                    if (move.foil) Tag("Foil", Ink.Sky)
                                    if (move.proxy) Tag("Proxy")
                                }
                                if (move.printing.isNotEmpty()) {
                                    Text(move.printing, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                // Herkunft und Ziel auf je eigener Zeile, damit lange Decknamen nicht mitten im Ziel umbrechen.
                                Text(
                                    shown[move.source] ?: move.source,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.padding(top = 4.dp),
                                )
                                // Pfeil an der ersten Zeile, auch wenn das Ziel umbricht.
                                Row(verticalAlignment = Alignment.Top) {
                                    Icon(
                                        Icons.AutoMirrored.Filled.ArrowForward, contentDescription = "nach",
                                        tint = Ink.Canary, modifier = Modifier.padding(top = 2.dp).size(18.dp),
                                    )
                                    Spacer(Modifier.width(6.dp))
                                    Text(
                                        shown[move.target] ?: move.target,
                                        style = MaterialTheme.typography.bodyLarge,
                                        fontWeight = FontWeight.SemiBold,
                                        maxLines = 2, overflow = TextOverflow.Ellipsis,
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
        if (done.isNotEmpty()) {
            ExtendedFloatingActionButton(
                onClick = { if (!busy) viewModel.checkOff(done) { done = emptySet() } },
                icon = { Icon(Icons.Filled.Check, contentDescription = null) },
                text = { Text("${done.size} abhaken") },
                containerColor = Ink.Canary,
                contentColor = Ink.OnCanary,
                modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
            )
        }
    }
}
