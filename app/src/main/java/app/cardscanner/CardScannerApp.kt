package app.cardscanner

import android.app.Application
import android.net.ConnectivityManager
import android.net.Network
import app.cardscanner.data.AppDatabase
import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.HttpServerApi
import app.cardscanner.data.Outbox
import app.cardscanner.data.ServerSettings
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import java.io.File
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.svg.SvgDecoder
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import okhttp3.OkHttpClient

/** Hält die app-weiten Objekte (Datenbank, Server, Scryfall, Bildlader), damit es sie nur einmal gibt. */
class CardScannerApp : Application(), SingletonImageLoader.Factory {
    val database by lazy { AppDatabase.open(this) }
    val settings by lazy { ServerSettings(this) }
    val repository by lazy { CollectionRepository(database, HttpServerApi(settings), Outbox(File(filesDir, "outbox.json"))) }
    val scryfall by lazy { ScryfallClient() }

    /** Läuft so lange wie die App, z. B. für das Senden wartender Scans. */
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    override fun onCreate() {
        super.onCreate()
        // Kommt das Netz zurück, wartende Scans senden.
        getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(
            object : ConnectivityManager.NetworkCallback() {
                override fun onAvailable(network: Network) {
                    if (settings.configured) scope.launch { runCatching { repository.flush() } }
                }
            },
        )
    }

    /**
     * Bildlader für die Kartenbilder. Ohne eigenen User-Agent schickt OkHttp „okhttp/…“, und
     * cards.scryfall.io antwortet mit 400 statt dem Bild.
     */
    override fun newImageLoader(context: PlatformContext): ImageLoader {
        val client = OkHttpClient.Builder()
            .addInterceptor { chain ->
                chain.proceed(chain.request().newBuilder().header("User-Agent", ScryfallClient.USER_AGENT).build())
            }
            .build()
        return ImageLoader.Builder(context)
            .components {
                add(OkHttpNetworkFetcherFactory(callFactory = { client }))
                add(SvgDecoder.Factory())
            }
            .build()
    }
}
