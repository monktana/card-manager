package app.cardscanner.ui


import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.path
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/*
 * Bausteine im Stil eines Decklistenbogens: Anzahl vorne in fester Spalte, Summen in Kästen,
 * Haarlinien zwischen den Zeilen. Jede Liste der App benutzt dieselben Spalten.
 */

/** Wie vollständig eine Zeile ist: da, nur teilweise (umzustecken), fehlt. */
enum class CountState { PRESENT, PARTIAL, MISSING }

/** Breite der Anzahl-Spalte, überall gleich. */
val COUNT_COLUMN = 30.dp

/**
 * Die Anzahl als Kästchen: voll = da, hell gerahmt = umzustecken oder Proxy, roter Rahmen = fehlt.
 * Die Füllung trägt den Zustand, damit die Zeile darunter keinen Text dafür braucht.
 */
@Composable
fun CountCell(count: Int, state: CountState = CountState.PRESENT, modifier: Modifier = Modifier) {
    val shape = RoundedCornerShape(6.dp)
    val description = when (state) {
        CountState.PRESENT -> "$count Stück"
        CountState.PARTIAL -> "$count Stück, umzustecken"
        CountState.MISSING -> "$count Stück, fehlt"
    }
    Box(
        modifier
            .size(28.dp)
            .clip(shape)
            .then(
                when (state) {
                    CountState.PRESENT -> Modifier.background(Ink.Paper)
                    CountState.PARTIAL -> Modifier.background(Ink.Paper.copy(alpha = 0.22f)).border(1.5.dp, Ink.Paper, shape)
                    CountState.MISSING -> Modifier.border(1.5.dp, Ink.Salmon, shape)
                },
            )
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Text(
            "$count",
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.Bold,
            color = when (state) {
                CountState.PRESENT -> Ink.Ground
                CountState.PARTIAL -> Ink.Paper
                CountState.MISSING -> Ink.Salmon
            },
        )
    }
}

/** Abschnittskopf mit Summe rechts, z. B. „Kreaturen 27“. */
@Composable
fun SectionHeader(title: String, total: Int? = null, modifier: Modifier = Modifier, trailing: String? = null) {
    Row(
        modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 20.dp, bottom = 6.dp),
        verticalAlignment = Alignment.Bottom,
    ) {
        Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
        trailing?.let {
            Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (total != null) SpacerW(12.dp)
        }
        total?.let { Text("$it", style = MaterialTheme.typography.titleMedium, color = Ink.Canary) }
    }
}

/** Der Summenkasten: „96/100“ in Kanariengelb. Rot gerahmt, wenn die Summe nicht stimmt. */
@Composable
fun TotalBox(value: Int, of: Int?, modifier: Modifier = Modifier) {
    val complete = of == null || value == of
    Row(
        modifier
            .height(36.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(Ink.Canary)
            .then(if (complete) Modifier else Modifier.border(2.dp, Ink.Salmon, RoundedCornerShape(8.dp)))
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            buildAnnotatedString {
                withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("$value") }
                if (of != null) withStyle(SpanStyle(color = Ink.OnCanary.copy(alpha = 0.7f))) { append("/$of") }
            },
            style = MaterialTheme.typography.titleMedium,
            color = Ink.OnCanary,
        )
    }
}

/**
 * Zustand als tippbarer Chip („4 fehlen“). Tippen filtert die Liste darunter.
 * Bei 0 bleibt er sichtbar, aber leise, damit die Spalten nicht springen.
 */
@Composable
fun StatChip(count: Int, label: String, selected: Boolean, onClick: () -> Unit, alert: Boolean = false) {
    // Ohne Zähler kein Chip, außer er ist gerade als Filter gewählt.
    if (count == 0 && !selected) return
    val quiet = count == 0
    FilterChip(
        selected = selected,
        onClick = onClick,
        enabled = !quiet || selected,
        label = {
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append("$count") }
                    append(" $label")
                },
            )
        },
        colors = FilterChipDefaults.filterChipColors(
            labelColor = if (alert && !quiet) Ink.SalmonSoft else MaterialTheme.colorScheme.onSurface,
            selectedContainerColor = if (alert) Ink.SalmonContainer else Ink.CanaryContainer,
            selectedLabelColor = if (alert) Ink.SalmonSoft else Ink.Canary,
            disabledLabelColor = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f),
        ),
        border = FilterChipDefaults.filterChipBorder(
            enabled = !quiet || selected,
            selected = selected,
            borderColor = if (alert && !quiet) Ink.Salmon.copy(alpha = 0.55f) else MaterialTheme.colorScheme.outline,
            disabledBorderColor = MaterialTheme.colorScheme.outlineVariant,
        ),
    )
}

/** Kleine Markierung hinter dem Namen: „PROXY“, „FOIL“. */
@Composable
fun Tag(text: String, color: Color = Ink.Canary) {
    Text(
        text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        color = color,
        modifier = Modifier.padding(start = 6.dp),
    )
}

/** Haarlinie zwischen Zeilen. */
@Composable
fun Hairline(modifier: Modifier = Modifier, start: Dp = 0.dp) {
    HorizontalDivider(modifier.padding(start = start), thickness = 1.dp, color = MaterialTheme.colorScheme.outlineVariant)
}

/** Zeilenabstand der Chips unter einer Kopfzeile. */
val ChipSpacing = Arrangement.spacedBy(8.dp)

/** Zwei Pfeile gegeneinander: Umstecken. */
val SwapIcon: ImageVector by lazy {
    ImageVector.Builder("Umstecken", 24.dp, 24.dp, 24f, 24f).apply {
        path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round) {
            moveTo(4f, 8f); lineTo(18f, 8f)
            moveTo(14f, 4f); lineTo(18f, 8f); lineTo(14f, 12f)
            moveTo(20f, 16f); lineTo(6f, 16f)
            moveTo(10f, 12f); lineTo(6f, 16f); lineTo(10f, 20f)
        }
    }.build()
}

/** Offene Deckbox: Decks. */
val DeckBoxIcon: ImageVector by lazy {
    ImageVector.Builder("Decks", 24.dp, 24.dp, 24f, 24f).apply {
        path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round) {
            // Box
            moveTo(4f, 11f); lineTo(20f, 11f); lineTo(20f, 20f); lineTo(4f, 20f); close()
            // zwei Karten, die herausragen
            moveTo(7f, 11f); lineTo(7f, 4f); lineTo(14f, 4f); lineTo(14f, 11f)
            moveTo(11f, 7f); lineTo(17f, 6f); lineTo(17.5f, 11f)
        }
    }.build()
}

/** Kamera-Sucher: Scannen. */
val ScanIcon: ImageVector by lazy {
    ImageVector.Builder("Scannen", 24.dp, 24.dp, 24f, 24f).apply {
        path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round) {
            moveTo(4f, 9f); lineTo(4f, 4f); lineTo(9f, 4f)
            moveTo(15f, 4f); lineTo(20f, 4f); lineTo(20f, 9f)
            moveTo(20f, 15f); lineTo(20f, 20f); lineTo(15f, 20f)
            moveTo(9f, 20f); lineTo(4f, 20f); lineTo(4f, 15f)
            moveTo(9f, 8f); lineTo(15f, 8f); lineTo(15f, 16f); lineTo(9f, 16f); close()
        }
    }.build()
}

/** Gestapelte Karten: Sammlung. */
val StackIcon: ImageVector by lazy {
    ImageVector.Builder("Sammlung", 24.dp, 24.dp, 24f, 24f).apply {
        path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round) {
            moveTo(8f, 6f); lineTo(18f, 6f); lineTo(18f, 20f); lineTo(8f, 20f); close()
            moveTo(5f, 17f); lineTo(5f, 3f); lineTo(14f, 3f)
        }
    }.build()
}

@Composable
fun SpacerH(height: Dp) = androidx.compose.foundation.layout.Spacer(Modifier.height(height))

/** Drei kürzer werdende Linien: Filter. */
val FilterIcon: ImageVector by lazy {
    ImageVector.Builder("Filter", 24.dp, 24.dp, 24f, 24f).apply {
        path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round) {
            moveTo(4f, 7f); lineTo(20f, 7f)
            moveTo(7f, 12f); lineTo(17f, 12f)
            moveTo(10f, 17f); lineTo(14f, 17f)
        }
    }.build()
}

/** Minus für den Mengen-Stepper. */
val MinusIcon: ImageVector by lazy {
    ImageVector.Builder("Minus", 24.dp, 24.dp, 24f, 24f).apply {
        path(stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round) {
            moveTo(5f, 12f); lineTo(19f, 12f)
        }
    }.build()
}
