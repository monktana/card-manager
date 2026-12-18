package app.cardscanner.ui

import androidx.compose.foundation.layout.widthIn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.FilledTonalIconButton
import androidx.compose.material3.Icon
import androidx.compose.ui.text.style.TextAlign

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.painter.ColorPainter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import app.cardscanner.data.LocationKind
import app.cardscanner.data.StorageLocation
import coil3.compose.AsyncImage

/**
 * Nur das Artwork einer Karte. Scryfall legt es unter demselben Pfad ab wie das Kartenbild,
 * statt „normal“ heißt der Ordner „art_crop“.
 */
fun artCrop(url: String?): String? =
    url?.replace(Regex("/(normal|large|small|png|border_crop)/"), "/art_crop/")?.replace(Regex("\\.png(\\?|$)"), ".jpg$1")

/** Seitenverhältnis des Artworks (Breite zu Höhe). */
const val ART_RATIO = 1.37f

private val PLACEHOLDER = ColorPainter(Ink.Surface3)

/** Artwork als Bild; grauer Platzhalter beim Laden, rötlicher, wenn das Bild nicht geladen werden konnte. */
@Composable
fun ArtImage(url: String?, description: String, modifier: Modifier = Modifier) {
    AsyncImage(
        model = artCrop(url),
        contentDescription = description,
        placeholder = PLACEHOLDER,
        error = ColorPainter(Ink.SalmonContainer),
        fallback = PLACEHOLDER,
        contentScale = ContentScale.Crop,
        modifier = modifier,
    )
}

/** Kartenvorschau in Listen: nur das Artwork. */
@Composable
fun CardThumb(url: String?, description: String, width: Dp = 64.dp) {
    ArtImage(url, description, Modifier.size(width = width, height = width / ART_RATIO).clip(RoundedCornerShape(6.dp)))
}

@Composable
fun QuantityStepper(value: Int, onChange: (Int) -> Unit, min: Int = 0, max: Int = Int.MAX_VALUE) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        FilledTonalIconButton(onClick = { onChange(value - 1) }, enabled = value > min) {
            Icon(MinusIcon, contentDescription = "Eins weniger")
        }
        Text(
            "$value",
            style = MaterialTheme.typography.titleLarge,
            textAlign = TextAlign.Center,
            modifier = Modifier.widthIn(min = 48.dp),
        )
        FilledTonalIconButton(onClick = { onChange(value + 1) }, enabled = value < max) {
            Icon(Icons.Filled.Add, contentDescription = "Eins mehr")
        }
    }
}

/** Zeigt den gewählten Lagerort; ein Tipp öffnet die Auswahl. Ohne Wahl steht dort „bitte wählen“. */
@Composable
fun LocationField(
    choice: LocationChoice?,
    locations: List<StorageLocation>,
    label: String = "Lagerort",
    kinds: Set<LocationKind> = LocationKind.entries.toSet(),
    onChange: (LocationChoice) -> Unit,
) {
    var open by remember { mutableStateOf(false) }
    Row(
        Modifier
            .fillMaxWidth()
            .clickable { open = true }
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val location = (choice as? LocationChoice.Existing)?.location
        if (location != null) {
            LocationImage(location, Modifier.size(width = 56.dp, height = 42.dp).clip(RoundedCornerShape(6.dp)))
            SpacerW(12.dp)
        }
        Column(Modifier.weight(1f)) {
            Text(label, style = MaterialTheme.typography.bodySmall)
            Text(
                choice?.label ?: "Bitte wählen",
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium,
                color = if (choice == null) MaterialTheme.colorScheme.error else Color.Unspecified,
            )
        }
    }
    if (open) {
        LocationPickerDialog(
            current = choice,
            locations = locations,
            kinds = kinds,
            title = label,
            onPick = {
                onChange(it)
                open = false
            },
            onDismiss = { open = false },
        )
    }
}

@Composable
fun LanguageChoice(lang: String, onChange: (String) -> Unit) {
    val options = listOf("en" to "EN", "de" to "DE")
    // Andere Sprachen (z. B. JA) bleiben wählbar angezeigt, wenn der Eintrag sie schon hat.
    val all = if (options.any { it.first == lang }) options else options + (lang to lang.uppercase())
    SingleChoiceSegmentedButtonRow {
        all.forEachIndexed { i, (code, label) ->
            SegmentedButton(
                selected = lang == code,
                onClick = { onChange(code) },
                shape = SegmentedButtonDefaults.itemShape(i, all.size),
            ) { Text(label) }
        }
    }
}

@Composable
fun SpacerW(width: Dp) = Spacer(Modifier.width(width))

/** Warnt, wenn eine echte Karte in den Lagerort „Proxies“ soll; sie wird dabei nicht zum Proxy. */
@Composable
fun RealCardToProxiesHint(target: LocationChoice?, proxy: Boolean) {
    if (target?.isProxies == true && !proxy) {
        Text(
            "Achtung: Das ist eine echte Karte, kein Proxy. Sie landet im Lagerort Proxies, bleibt aber als echt " +
                "markiert. Ist es ein Proxy, schalte „Proxy“ ein.",
            color = Ink.Amber,
            style = MaterialTheme.typography.bodySmall,
            modifier = Modifier.padding(vertical = 4.dp),
        )
    }
}
