package app.cardscanner.data

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** Adresse und Token des Servers. Liegen nur in der App, nie im Code. */
class ServerSettings(context: Context) {
    private val prefs = context.getSharedPreferences("server", Context.MODE_PRIVATE)

    val url: String get() = prefs.getString("url", "").orEmpty()
    val token: String get() = prefs.getString("token", "").orEmpty()
    val configured: Boolean get() = url.isNotEmpty() && token.isNotEmpty()

    fun save(url: String, token: String) {
        prefs.edit().putString("url", normalize(url)).putString("token", token.trim()).apply()
    }

    companion object {
        fun normalize(url: String): String {
            val trimmed = url.trim().trimEnd('/')
            return if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) trimmed else "https://$trimmed"
        }
    }
}

/**
 * Der Server lehnt ab oder ist nicht erreichbar. [offline]: Die Anfrage kam vielleicht nicht an,
 * mit derselben ID darf sie wiederholt werden.
 */
class ServerException(message: String, val offline: Boolean = false, val status: Int = 0) : IOException(message)

/** Zugriff auf die API des Servers. Antworten sind JSON mit „stand“ und bei Änderungen „ergebnis“. */
interface ServerApi {
    /** Der aktuelle Stand (Inhalt von „stand“). */
    suspend fun state(): JSONObject

    /** Kartendaten zu allen Karten der Sammlung (Inhalt von „karten“). */
    suspend fun cards(): JSONArray

    /** Alle Decklisten mit Zeilen, Auswertung, Offenem und Protokoll (Inhalt von „decks“). */
    suspend fun decks(): JSONArray

    /** Eine Änderung. Kommt dieselbe [key] zweimal an, bucht der Server nur einmal. */
    suspend fun change(path: String, body: JSONObject, key: String): JSONObject
}

class HttpServerApi(private val settings: ServerSettings) : ServerApi {

    override suspend fun state(): JSONObject = request("GET", "/api/stand", null, null).getJSONObject("stand")

    override suspend fun cards(): JSONArray = request("GET", "/api/karten", null, null).getJSONArray("karten")

    override suspend fun decks(): JSONArray = request("GET", "/api/decks", null, null).getJSONArray("decks")

    override suspend fun change(path: String, body: JSONObject, key: String): JSONObject {
        // Kam keine Antwort, ist offen, ob der Server gebucht hat. Mit derselben ID ist Wiederholen sicher.
        var last: ServerException? = null
        repeat(RETRIES) {
            try {
                return request("POST", path, body, key)
            } catch (e: ServerException) {
                if (!e.offline) throw e
                last = e
            }
        }
        throw last!!
    }

    private suspend fun request(method: String, path: String, body: JSONObject?, key: String?): JSONObject =
        withContext(Dispatchers.IO) {
            if (!settings.configured) throw ServerException("Der Server ist noch nicht eingerichtet.")
            val connection = try {
                URL(settings.url + path).openConnection() as HttpURLConnection
            } catch (e: IOException) {
                throw ServerException("Ungültige Serveradresse: ${e.message}")
            }
            try {
                connection.requestMethod = method
                connection.connectTimeout = 10_000
                connection.readTimeout = 30_000
                connection.setRequestProperty("Authorization", "Bearer ${settings.token}")
                connection.setRequestProperty("Accept", "application/json")
                key?.let { connection.setRequestProperty("Idempotency-Key", it) }
                if (body != null) {
                    connection.doOutput = true
                    connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                    connection.outputStream.use { it.write(body.toString().toByteArray()) }
                }
                val code = connection.responseCode
                val stream = if (code in 200..299) connection.inputStream else connection.errorStream
                val text = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
                if (code !in 200..299) {
                    val message = runCatching { JSONObject(text).getString("fehler") }.getOrNull()
                    throw ServerException(message ?: "Der Server antwortet mit HTTP $code.", status = code)
                }
                JSONObject(text)
            } catch (e: JSONException) {
                throw ServerException("Unerwartete Antwort vom Server. Stimmt die Adresse?")
            } catch (e: ServerException) {
                throw e
            } catch (e: IOException) {
                throw ServerException("Keine Verbindung zum Server.", offline = true)
            } finally {
                connection.disconnect()
            }
        }

    private companion object {
        const val RETRIES = 3
    }
}
