package app.cardscanner.ui

import android.content.ClipData
import android.content.Intent
import androidx.compose.foundation.layout.Box
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.FileProvider
import kotlinx.coroutines.launch
import java.io.File

/** Menü der Sammlung. Importiert wird auf dem Server, nicht mehr in der App. */
@Composable
fun CollectionMenu(viewModel: CollectionViewModel, onManageLocations: () -> Unit, onConnect: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var open by remember { mutableStateOf(false) }

    fun item(label: String, action: () -> Unit) = @Composable {
        DropdownMenuItem(text = { Text(label) }, onClick = {
            open = false
            action()
        })
    }

    Box {
        IconButton(onClick = { open = true }) { Icon(Icons.Filled.MoreVert, contentDescription = "Menü") }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            item("Aktualisieren") { viewModel.refresh() }()
            item("Lagerorte verwalten", onManageLocations)()
            item("Exportieren (teilen)") {
                scope.launch {
                    val files = viewModel.writeExport(File(context.cacheDir, "export"))
                    val authority = context.packageName + ".fileprovider"
                    val uris = ArrayList(files.map { FileProvider.getUriForFile(context, authority, it) })
                    val send = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
                        type = "text/plain"
                        putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
                        // Leserechte für alle Dateien an die Ziel-App weitergeben.
                        clipData = ClipData.newUri(context.contentResolver, "sammlung", uris.first()).apply {
                            uris.drop(1).forEach { addItem(ClipData.Item(it)) }
                        }
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    context.startActivity(Intent.createChooser(send, "Sammlung exportieren"))
                }
            }()
            item("Verbindung zum Server", onConnect)()
        }
    }
}
