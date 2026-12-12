package app.cardscanner.data

import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * Eine abgeschlossene Scan-Sitzung, die zum Server muss. Die [id] bleibt bei jedem Versuch gleich,
 * damit der Server sie nur einmal bucht.
 */
data class ScanUpload(
    val id: String,
    val label: String,
    val cards: Int,
    val body: JSONObject,
    /** Der Server hat die Sitzung abgelehnt; sie wartet, bis der Nutzer sie erneut sendet oder verwirft. */
    val error: String? = null,
) {
    fun toJson(): JSONObject = JSONObject()
        .put("id", id).put("label", label).put("cards", cards).put("body", body).put("error", error ?: JSONObject.NULL)

    companion object {
        fun fromJson(json: JSONObject) = ScanUpload(
            id = json.getString("id"),
            label = json.getString("label"),
            cards = json.getInt("cards"),
            body = json.getJSONObject("body"),
            error = json.optStringOrNull("error"),
        )
    }
}

/** Warteschlange der Scan-Sitzungen in einer Datei, damit sie Neustart und Funkloch übersteht. */
class Outbox(private val file: File) {

    @Synchronized
    fun all(): List<ScanUpload> = try {
        if (file.exists()) JSONArray(file.readText()).objects().map(ScanUpload::fromJson) else emptyList()
    } catch (e: Exception) {
        // Eine kaputte Datei nie stillschweigend leeren: zur Seite legen und neu anfangen.
        file.renameTo(File(file.parentFile, file.name + ".kaputt-" + System.currentTimeMillis()))
        emptyList()
    }

    @Synchronized
    fun add(upload: ScanUpload) = write(all() + upload)

    @Synchronized
    fun remove(id: String) = write(all().filter { it.id != id })

    @Synchronized
    fun update(upload: ScanUpload) = write(all().map { if (it.id == upload.id) upload else it })

    /**
     * Sendet alle offenen Sitzungen der Reihe nach. Ohne Netz bleibt der Rest liegen und die Meldung
     * kommt zurück. Lehnt der Server eine Sitzung ab, wird sie markiert und blockiert die übrigen nicht.
     */
    suspend fun sendAll(send: suspend (ScanUpload) -> Unit): String? {
        for (upload in all().filter { it.error == null }) {
            try {
                send(upload)
                remove(upload.id)
            } catch (e: ServerException) {
                if (e.offline) return e.message
                update(upload.copy(error = e.message))
            }
        }
        return null
    }

    private fun write(uploads: List<ScanUpload>) {
        val tmp = File(file.parentFile, file.name + ".tmp")
        tmp.writeText(JSONArray(uploads.map { it.toJson() }).toString())
        if (!tmp.renameTo(file)) {
            file.delete()
            tmp.renameTo(file)
        }
    }
}
