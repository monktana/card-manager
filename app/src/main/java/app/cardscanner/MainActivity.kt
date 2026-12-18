package app.cardscanner

import androidx.compose.foundation.layout.statusBarsPadding

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import app.cardscanner.scan.ScanController
import app.cardscanner.ui.CollectionScreen
import app.cardscanner.ui.CardManagerTheme
import app.cardscanner.ui.Ink
import androidx.compose.material3.NavigationBarItemDefaults
import app.cardscanner.ui.DeckBoxIcon
import app.cardscanner.ui.ScanIcon
import app.cardscanner.ui.StackIcon
import app.cardscanner.ui.SwapIcon
import app.cardscanner.ui.CardDetailScreen
import app.cardscanner.ui.CollectionViewModel
import app.cardscanner.ui.DecksScreen
import app.cardscanner.ui.ConnectScreen
import app.cardscanner.ui.LocationsScreen
import app.cardscanner.ui.ManaSymbols
import app.cardscanner.ui.ManualSearchScreen
import app.cardscanner.ui.prefetchSymbols
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import app.cardscanner.ui.MovesScreen
import app.cardscanner.ui.ScanTab
import app.cardscanner.ui.SearchViewModel

class MainActivity : ComponentActivity() {

    private lateinit var controller: ScanController

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as CardScannerApp
        controller = ScanController(applicationContext, lifecycleScope, app.repository, app.scryfall)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        // Mana-Symbole aller bekannten Karten vorab laden, damit sie offline da sind.
        lifecycleScope.launch {
            app.repository.cards
                .map { cards -> cards.flatMap { ManaSymbols.symbols(it.cost + " " + it.text + " " + it.textDe.orEmpty()).toList() }.toSet() }
                .distinctUntilChanged()
                .collect { prefetchSymbols(applicationContext, it) }
        }

        val factory = viewModelFactory {
            initializer { CollectionViewModel(app.repository, app.scryfall) }
            initializer { SearchViewModel(app.repository, app.scryfall) }
        }

        setContent {
            CardManagerTheme {
                var connecting by rememberSaveable { mutableStateOf(!app.settings.configured) }
                if (connecting) {
                    ConnectScreen(
                        app.settings, app.repository,
                        onDone = if (app.settings.configured) ({ connecting = false }) else null,
                        onConnected = { connecting = false },
                    )
                    return@CardManagerTheme
                }
                val collectionViewModel: CollectionViewModel = viewModel(factory = factory)
                val locations by collectionViewModel.locations.collectAsState()
                val status by collectionViewModel.status.collectAsState()
                val scanState by controller.state.collectAsState()
                // Beim Öffnen den aktuellen Stand holen; ohne Netz bleibt die Kopie.
                LaunchedEffect(Unit) { collectionViewModel.refresh() }
                val target = scanState.session?.target
                AppRoot(
                    scan = { ScanTab(controller, locations, status, this@MainActivity) },
                    collectionViewModel = collectionViewModel,
                    searchViewModel = viewModel(factory = factory),
                    activeSessionLocationId = locations.find { it.kind == target?.kind && it.name == target.name }?.id,
                    onConnect = { connecting = true },
                )
            }
        }
    }

    override fun onDestroy() {
        controller.close()
        super.onDestroy()
    }
}

private enum class Tab(val label: String) { COLLECTION("Sammlung"), DECKS("Decks"), SCAN("Scannen"), MOVES("Umstecken") }

@Composable
private fun AppRoot(
    scan: @Composable () -> Unit,
    collectionViewModel: CollectionViewModel,
    searchViewModel: SearchViewModel,
    activeSessionLocationId: Long?,
    onConnect: () -> Unit,
) {
    var tab by rememberSaveable { mutableStateOf(Tab.COLLECTION) }
    var searching by rememberSaveable { mutableStateOf(false) }
    var managingLocations by rememberSaveable { mutableStateOf(false) }
    /** Offenes Kartendetail: Oracle-ID oder Name. */
    var cardKey by rememberSaveable { mutableStateOf<String?>(null) }
    val showCard: (String) -> Unit = { cardKey = it }
    val moves by collectionViewModel.moves.collectAsState()

    Scaffold(
        bottomBar = {
            if (!searching && !managingLocations) {
                NavigationBar {
                    Tab.entries.forEach { t ->
                        NavigationBarItem(
                            selected = tab == t,
                            onClick = { tab = t; cardKey = null },
                            icon = {
                                val icon = when (t) {
                                    Tab.SCAN -> ScanIcon
                                    Tab.COLLECTION -> StackIcon
                                    Tab.DECKS -> DeckBoxIcon
                                    Tab.MOVES -> SwapIcon
                                }
                                BadgedBox(badge = { if (t == Tab.MOVES && moves.isNotEmpty()) Badge { Text("${moves.size}") } }) {
                                    Icon(icon, contentDescription = null)
                                }
                            },
                            label = { Text(t.label) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = Ink.Canary,
                                selectedTextColor = Ink.Paper,
                                indicatorColor = Ink.CanaryContainer,
                            ),
                        )
                    }
                }
            }
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(bottom = padding.calculateBottomPadding())) {
            when {
                // Das Deck-Detail legt sein Artwork hinter die Statusleiste, alle anderen beginnen darunter.
                tab == Tab.DECKS && !searching && !managingLocations -> DecksScreen(collectionViewModel, showCard)
                else -> Box(Modifier.fillMaxSize().statusBarsPadding()) {
                    when {
                        searching -> ManualSearchScreen(searchViewModel, onClose = { searching = false })
                        managingLocations -> LocationsScreen(
                            collectionViewModel,
                            activeSessionLocationId,
                            onClose = { managingLocations = false },
                        )
                        tab == Tab.SCAN -> scan()
                        tab == Tab.MOVES -> MovesScreen(collectionViewModel, showCard)
                        else -> CollectionScreen(
                            collectionViewModel,
                            onAddManually = { searching = true },
                            onManageLocations = { managingLocations = true },
                            onConnect = onConnect,
                            onShowCard = showCard,
                        )
                    }
                }
            }
            // Über dem Reiter, damit dessen Zustand (geöffnetes Deck, Scrollposition) erhalten bleibt.
            if (!searching && !managingLocations) {
                cardKey?.let { Box(Modifier.fillMaxSize().statusBarsPadding()) { CardDetailScreen(it, collectionViewModel, onClose = { cardKey = null }) } }
            }
        }
    }
}
