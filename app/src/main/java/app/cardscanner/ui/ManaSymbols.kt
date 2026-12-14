package app.cardscanner.ui

import android.content.Context
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.InlineTextContent
import androidx.compose.foundation.text.appendInlineContent
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.Placeholder
import androidx.compose.ui.text.PlaceholderVerticalAlign
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import coil3.SingletonImageLoader
import coil3.compose.SubcomposeAsyncImage
import coil3.request.ImageRequest

/**
 * Die offiziellen Symbole von den Karten ({W}, {2}, {T}, {W/U} …) als Bilder von Scryfall.
 * Coil legt sie im Plattencache ab; [prefetchSymbols] lädt sie vorab, damit sie auch offline da sind.
 * Ohne Bild steht der Buchstabe in Klammern da.
 */
object ManaSymbols {
    val PATTERN = Regex("\\{([^}]+)\\}")

    /** „{W/U}“ heißt bei Scryfall „WU.svg“, „{½}“ „HALF.svg“, „{∞}“ „INFINITY.svg“. */
    fun url(symbol: String): String {
        val name = when (symbol) {
            "½" -> "HALF"
            "∞" -> "INFINITY"
            else -> symbol.uppercase().replace("/", "")
        }
        return "https://svgs.scryfall.io/card-symbols/$name.svg"
    }

    fun symbols(text: String): Sequence<String> = PATTERN.findAll(text).map { it.groupValues[1] }

    /** Farbidentität „WUB“ oder „C“ als Symbole. */
    val COLORS = listOf("W", "U", "B", "R", "G", "C")
}

/** Lädt die Symbole in den Cache; bereits geladene kosten nichts. */
fun prefetchSymbols(context: Context, symbols: Collection<String>) {
    val loader = SingletonImageLoader.get(context)
    (symbols + ManaSymbols.COLORS).toSet().forEach {
        loader.enqueue(ImageRequest.Builder(context).data(ManaSymbols.url(it)).build())
    }
}

/** Ein Symbol; die Größe kommt über [modifier]. */
@Composable
fun ManaSymbol(symbol: String, modifier: Modifier = Modifier) {
    SubcomposeAsyncImage(
        model = ManaSymbols.url(symbol),
        contentDescription = "{$symbol}",
        modifier = modifier,
        error = {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text(symbol, style = MaterialTheme.typography.bodySmall)
            }
        },
    )
}

/** Manakosten wie „{2}{G}{G}“ als Reihe von Symbolen. */
@Composable
fun ManaCost(cost: String, size: Dp = 18.dp, modifier: Modifier = Modifier) {
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(1.dp), verticalAlignment = Alignment.CenterVertically) {
        cost.split(" // ").forEachIndexed { i, part ->
            if (i > 0) Text(" // ", style = LocalTextStyle.current)
            ManaSymbols.symbols(part).forEach { ManaSymbol(it, Modifier.size(size)) }
        }
    }
}

/** Text mit Symbolen im Fließtext, z. B. Kartentext „{T}: Add {G}.“ */
@Composable
fun SymbolText(
    text: String,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    maxLines: Int = Int.MAX_VALUE,
) {
    val symbols = remember(text) { ManaSymbols.symbols(text).toSet() }
    val annotated = remember(text) {
        buildAnnotatedString {
            var last = 0
            ManaSymbols.PATTERN.findAll(text).forEach { m ->
                append(text.substring(last, m.range.first))
                appendInlineContent(m.groupValues[1], m.value)
                last = m.range.last + 1
            }
            append(text.substring(last))
        }
    }
    val inline = symbols.associateWith { symbol ->
        InlineTextContent(Placeholder(1.1.em, 1.1.em, PlaceholderVerticalAlign.TextCenter)) {
            ManaSymbol(symbol, Modifier.fillMaxSize().padding(horizontal = 0.5.dp))
        }
    }
    Text(annotated, modifier, color = color, style = style, inlineContent = inline, maxLines = maxLines, overflow = TextOverflow.Ellipsis)
}
