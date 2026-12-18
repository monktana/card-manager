package app.cardscanner.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import app.cardscanner.R

/**
 * Farben der App: dunkel wie Tinte, Text in Papierweiß, Kanariengelb für Summen, Auswahl und
 * Hauptaktion, Lachsrot nur für Fehlendes und Fehler. Mana-Farben bleiben den Daten vorbehalten.
 */
object Ink {
    val Ground = Color(0xFF121419)
    val Surface1 = Color(0xFF171A20)
    val Surface2 = Color(0xFF1C1F27)
    val Surface3 = Color(0xFF22262F)
    val Surface4 = Color(0xFF2A2E38)
    val Hairline = Color(0xFF262A33)
    val Outline = Color(0xFF3A3F4A)
    val Paper = Color(0xFFECE6D8)
    val PaperMuted = Color(0xFFA8A294)
    val Canary = Color(0xFFE9C46A)
    val OnCanary = Color(0xFF1B1606)
    val CanaryContainer = Color(0xFF3B3424)
    val Salmon = Color(0xFFF08A72)
    val SalmonSoft = Color(0xFFF7B4A3)
    val SalmonContainer = Color(0xFF45231B)
    /** Hinweise, die keine Fehler sind (z. B. „jetzt möglich“). */
    val Sky = Color(0xFF9DBAD9)
    /** Warnung, die nichts kaputt macht (abgelehnte Scans, Proxy-Hinweis). */
    val Amber = Color(0xFFE8A85C)
}

private val Colors = darkColorScheme(
    primary = Ink.Canary,
    onPrimary = Ink.OnCanary,
    primaryContainer = Ink.CanaryContainer,
    onPrimaryContainer = Color(0xFFF3DC9A),
    inversePrimary = Color(0xFF6E5A1E),
    secondary = Color(0xFFC9C2B3),
    onSecondary = Ink.Ground,
    secondaryContainer = Ink.Surface4,
    onSecondaryContainer = Ink.Paper,
    tertiary = Ink.Sky,
    onTertiary = Ink.Ground,
    tertiaryContainer = Color(0xFF233142),
    onTertiaryContainer = Color(0xFFCFE0F2),
    background = Ink.Ground,
    onBackground = Ink.Paper,
    surface = Ink.Ground,
    onSurface = Ink.Paper,
    surfaceVariant = Ink.Surface3,
    onSurfaceVariant = Ink.PaperMuted,
    surfaceTint = Ink.Canary,
    inverseSurface = Ink.Paper,
    inverseOnSurface = Ink.Ground,
    error = Ink.Salmon,
    onError = Color(0xFF1A0E0A),
    errorContainer = Ink.SalmonContainer,
    onErrorContainer = Ink.SalmonSoft,
    outline = Ink.Outline,
    outlineVariant = Ink.Hairline,
    scrim = Color.Black,
    surfaceBright = Color(0xFF30343F),
    surfaceDim = Ink.Ground,
    surfaceContainerLowest = Color(0xFF0E1014),
    surfaceContainerLow = Ink.Surface1,
    surfaceContainer = Ink.Surface2,
    surfaceContainerHigh = Ink.Surface3,
    surfaceContainerHighest = Ink.Surface4,
)

/** Roboto Flex, variabel: eine Familie für alles. */
private fun flex(weight: Int, width: Float = 100f) = Font(
    R.font.roboto_flex,
    weight = FontWeight(weight),
    variationSettings = FontVariation.Settings(FontVariation.weight(weight), FontVariation.width(width)),
)

private val Body = FontFamily(flex(400), flex(500), flex(600), flex(700))

/** Etwas schmaler für Titel, damit lange Kartennamen und Decknamen Platz finden. */
private val Title = FontFamily(flex(500, 90f), flex(600, 90f), flex(650, 90f), flex(700, 90f))

/** Tabellenziffern überall: Anzahlen, Preise und Summen stehen in festen Spalten. */
private const val TNUM = "tnum"

private fun style(family: FontFamily, size: Int, line: Int, weight: Int, tracking: Double = 0.0) = TextStyle(
    fontFamily = family,
    fontSize = size.sp,
    lineHeight = line.sp,
    fontWeight = FontWeight(weight),
    letterSpacing = tracking.em,
    fontFeatureSettings = TNUM,
)

private val Type = Typography(
    displayLarge = style(Title, 57, 64, 600, -0.02),
    displayMedium = style(Title, 45, 52, 600, -0.02),
    displaySmall = style(Title, 36, 44, 600, -0.015),
    headlineLarge = style(Title, 32, 40, 650),
    headlineMedium = style(Title, 28, 36, 650),
    headlineSmall = style(Title, 24, 30, 650, -0.01),
    titleLarge = style(Title, 22, 28, 600, -0.005),
    titleMedium = style(Body, 16, 22, 600),
    titleSmall = style(Body, 14, 20, 600),
    bodyLarge = style(Body, 16, 22, 400),
    bodyMedium = style(Body, 14, 20, 400),
    bodySmall = style(Body, 12, 16, 400, 0.01),
    labelLarge = style(Body, 14, 20, 600),
    labelMedium = style(Body, 12, 16, 600, 0.01),
    labelSmall = style(Body, 11, 16, 600, 0.02),
)

private val Shape = Shapes(
    extraSmall = RoundedCornerShape(6.dp),
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
    extraLarge = RoundedCornerShape(24.dp),
)

@Composable
fun CardManagerTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Colors, typography = Type, shapes = Shape, content = content)
}
