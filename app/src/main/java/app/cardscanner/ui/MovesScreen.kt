package app.cardscanner.ui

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
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Checkbox
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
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

/**
 * Umsteck-Liste: Was Claude per Tausch in der Datenbank schon geändert hat, muss hier noch von Hand
 * umgesteckt werden. Abgehakt wird, was physisch erledigt ist.
 */
@Composable
fun MovesScreen(viewModel: CollectionViewModel, onShowCard: (String) -> Unit) {
    val moves by viewModel.moves.collectAsState()
    val busy by viewModel.busy.collectAsState()
    val notice by viewModel.notice.collectAsState()
    val locations by viewModel.locations.collectAsState()
    // Der Server nennt Lagerorte technisch („Deck: vivi-ornitier“), die App zeigt die Anzeigenamen.
    val shown = locations.associate { it.technicalLabel to it.label }
    val deckNames = locations.filter { it.kind == LocationKind.DECK }.associate { it.name to it.shownName }
    var done by remember { mutableStateOf(emptySet<Long>()) }
    val open = moves.filter { it.id !in done }.size

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Umstecken", style = MaterialTheme.typography.titleLarge)
                Text("$open offen", style = MaterialTheme.typography.bodyMedium, color = Color.Gray)
            }
            TextButton(onClick = viewModel::refresh) { Text("↻") }
            Button(enabled = done.isNotEmpty() && !busy, onClick = { viewModel.checkOff(done) { done = emptySet() } }) {
                Text("Abhaken (${done.size})")
            }
        }
        notice?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(horizontal = 16.dp)) }
        if (moves.isEmpty()) {
            Text("Nichts umzustecken. Hier erscheint, was nach einem Tausch durch Claude von Hand zu tun ist.", Modifier.padding(24.dp))
        }
        LazyColumn(Modifier.fillMaxSize()) {
            moves.groupBy { it.deck }.forEach { (deck, items) ->
                item(key = "deck-$deck") {
                    Text(
                        deckNames[deck] ?: "Deck $deck",
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(start = 16.dp, top = 16.dp, bottom = 4.dp),
                    )
                }
                items(items, key = { it.id }) { move ->
                    val checked = move.id in done
                    Row(
                        Modifier.fillMaxWidth().clickable { done = if (checked) done - move.id else done + move.id }
                            .padding(horizontal = 8.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Checkbox(checked = checked, onCheckedChange = { done = if (checked) done - move.id else done + move.id })
                        Column(Modifier.weight(1f)) {
                            Text(
                                (if (move.quantity > 1) "${move.quantity}× " else "") + move.card,
                                fontWeight = FontWeight.Medium,
                            )
                            Text(
                                listOfNotNull(move.printing, "Foil".takeIf { move.foil }, "Proxy".takeIf { move.proxy })
                                    .joinToString(" · "),
                                style = MaterialTheme.typography.bodyMedium, color = Color.Gray,
                            )
                            Text(
                                "${shown[move.source] ?: move.source}  →  ${shown[move.target] ?: move.target}",
                                style = MaterialTheme.typography.bodyLarge,
                            )
                        }
                        IconButton(onClick = { onShowCard(move.card) }) {
                            Icon(Icons.Outlined.Info, contentDescription = "Kartendetail")
                        }
                    }
                    HorizontalDivider()
                }
            }
        }
    }
}
