package app.cardscanner.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import app.cardscanner.data.CollectionFilter
import app.cardscanner.data.ColorMode
import app.cardscanner.data.RARITIES
import app.cardscanner.data.StorageLocation
import app.cardscanner.data.TriState

private val COLOR_CHIPS = listOf('W' to "Weiß", 'U' to "Blau", 'B' to "Schwarz", 'R' to "Rot", 'G' to "Grün", 'C' to "Farblos")

/** Alle Filter der Sammlung außer der Schnellsuche. Jede Änderung wirkt sofort. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun CollectionFilterSheet(
    filter: CollectionFilter,
    locations: List<StorageLocation>,
    onChange: (CollectionFilter) -> Unit,
    onDismiss: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(bottom = 32.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Filter", style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                TextButton(enabled = filter.activeCount > 0, onClick = { onChange(CollectionFilter(text = filter.text)) }) {
                    Text("Zurücksetzen")
                }
            }

            Label("Regeltext (EN oder DE)")
            OutlinedTextField(
                filter.oracleText, { onChange(filter.copy(oracleText = it)) },
                singleLine = true, modifier = Modifier.fillMaxWidth(), placeholder = { Text("z. B. draw a card") },
            )

            Label(if (filter.identity) "Farbidentität" else "Farbe")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                COLOR_CHIPS.forEach { (symbol, name) ->
                    FilterChip(
                        selected = symbol in filter.colors,
                        onClick = {
                            val colors = when {
                                symbol in filter.colors -> filter.colors - symbol
                                // Farblos schließt Farben aus und umgekehrt.
                                symbol == 'C' -> setOf('C')
                                else -> filter.colors - 'C' + symbol
                            }
                            onChange(filter.copy(colors = colors))
                        },
                        label = { Text(name) },
                    )
                }
            }
            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                ColorMode.entries.forEachIndexed { i, mode ->
                    SegmentedButton(
                        selected = filter.colorMode == mode,
                        onClick = { onChange(filter.copy(colorMode = mode)) },
                        shape = SegmentedButtonDefaults.itemShape(i, ColorMode.entries.size),
                    ) { Text(mode.label) }
                }
            }
            SwitchRow("Farbidentität statt Farbe", filter.identity) { onChange(filter.copy(identity = it)) }

            Label("Typ und Untertyp (englisch)")
            OutlinedTextField(
                filter.type, { onChange(filter.copy(type = it)) },
                singleLine = true, modifier = Modifier.fillMaxWidth(), placeholder = { Text("z. B. Legendary Dwarf") },
            )

            Label("Manawert")
            Range(filter.manaMin?.toString(), filter.manaMax?.toString(), decimal = false) { min, max ->
                onChange(filter.copy(manaMin = min?.toIntOrNull(), manaMax = max?.toIntOrNull()))
            }

            Label("Seltenheit")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                RARITIES.forEach { (key, name) ->
                    FilterChip(
                        selected = key in filter.rarities,
                        onClick = { onChange(filter.copy(rarities = filter.rarities.toggle(key))) },
                        label = { Text(name) },
                    )
                }
            }

            Label("Set (Code oder Name)")
            OutlinedTextField(
                filter.set, { onChange(filter.copy(set = it)) },
                singleLine = true, modifier = Modifier.fillMaxWidth(), placeholder = { Text("z. B. LTR") },
            )

            Label("Lagerort")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = CollectionFilter.NO_LOCATION in filter.locations,
                    onClick = { onChange(filter.copy(locations = filter.locations.toggle(CollectionFilter.NO_LOCATION))) },
                    label = { Text("ohne Lagerort") },
                )
                locations.forEach { location ->
                    FilterChip(
                        selected = location.id in filter.locations,
                        onClick = { onChange(filter.copy(locations = filter.locations.toggle(location.id))) },
                        label = { Text(location.label) },
                    )
                }
            }
            SwitchRow("Nur frei verfügbar (in keinem Deck)", filter.freeOnly) { onChange(filter.copy(freeOnly = it)) }

            Label("Foil")
            Tri(filter.foil) { onChange(filter.copy(foil = it)) }
            Label("Proxy")
            Tri(filter.proxy) { onChange(filter.copy(proxy = it)) }

            Label("Sprache")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("en" to "Englisch", "de" to "Deutsch").forEach { (key, name) ->
                    FilterChip(
                        selected = key in filter.languages,
                        onClick = { onChange(filter.copy(languages = filter.languages.toggle(key))) },
                        label = { Text(name) },
                    )
                }
            }

            Label("Preis je Exemplar (€)")
            Range(filter.priceMin?.let(::plain), filter.priceMax?.let(::plain), decimal = true) { min, max ->
                onChange(filter.copy(priceMin = min?.toPrice(), priceMax = max?.toPrice()))
            }
        }
    }
}

@Composable
private fun Label(text: String) {
    Text(text, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 16.dp, bottom = 6.dp))
}

@Composable
private fun SwitchRow(text: String, checked: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(text, Modifier.weight(1f))
        Switch(checked = checked, onCheckedChange = onChange)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Tri(value: TriState, onChange: (TriState) -> Unit) {
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        TriState.entries.forEachIndexed { i, state ->
            SegmentedButton(
                selected = value == state,
                onClick = { onChange(state) },
                shape = SegmentedButtonDefaults.itemShape(i, TriState.entries.size),
            ) { Text(state.label) }
        }
    }
}

/** Von–bis. Leere Felder heißen: keine Grenze. */
@Composable
private fun Range(min: String?, max: String?, decimal: Boolean, onChange: (String?, String?) -> Unit) {
    val parse: (String?) -> Double? = { it?.replace(',', '.')?.toDoubleOrNull() }
    val keyboard = KeyboardOptions(keyboardType = if (decimal) KeyboardType.Decimal else KeyboardType.Number)
    // Eigener Text, damit „1,“ beim Tippen stehen bleibt. Ändert sich der Wert von außen (Zurücksetzen), folgt er.
    var minText by remember { mutableStateOf(min.orEmpty()) }
    var maxText by remember { mutableStateOf(max.orEmpty()) }
    LaunchedEffect(min) { if (parse(minText) != parse(min)) minText = min.orEmpty() }
    LaunchedEffect(max) { if (parse(maxText) != parse(max)) maxText = max.orEmpty() }
    Row(verticalAlignment = Alignment.CenterVertically) {
        OutlinedTextField(
            minText, { minText = it; onChange(it.ifBlank { null }, maxText.ifBlank { null }) },
            singleLine = true, keyboardOptions = keyboard, modifier = Modifier.weight(1f), placeholder = { Text("von") },
        )
        Spacer(Modifier.width(12.dp))
        OutlinedTextField(
            maxText, { maxText = it; onChange(minText.ifBlank { null }, it.ifBlank { null }) },
            singleLine = true, keyboardOptions = keyboard, modifier = Modifier.weight(1f), placeholder = { Text("bis") },
        )
    }
    Spacer(Modifier.height(4.dp))
}

private fun <T> Set<T>.toggle(value: T) = if (value in this) this - value else this + value

private fun String.toPrice() = replace(',', '.').toDoubleOrNull()

private fun plain(value: Double) = if (value % 1.0 == 0.0) value.toLong().toString() else value.toString().replace('.', ',')
