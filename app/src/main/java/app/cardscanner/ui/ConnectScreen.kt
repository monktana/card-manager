package app.cardscanner.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import app.cardscanner.data.CollectionRepository
import app.cardscanner.data.ServerSettings
import kotlinx.coroutines.launch
import java.io.IOException

/** Adresse und Token des Servers eintragen. Gilt erst, wenn der Server damit antwortet. */
@Composable
fun ConnectScreen(settings: ServerSettings, repository: CollectionRepository, onDone: (() -> Unit)?, onConnected: () -> Unit) {
    val scope = rememberCoroutineScope()
    var url by remember { mutableStateOf(settings.url) }
    var token by remember { mutableStateOf(settings.token) }
    var message by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }

    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Verbindung zum Server", style = MaterialTheme.typography.titleLarge)
        Text(
            "Die Sammlung liegt auf deinem Server. Trag dessen Adresse und den Token aus APP_TOKEN ein.",
            style = MaterialTheme.typography.bodySmall,
        )
        OutlinedTextField(
            value = url, onValueChange = { url = it }, singleLine = true, label = { Text("Adresse, z. B. cards.example.com") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri), modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = token, onValueChange = { token = it }, singleLine = true, label = { Text("Token") },
            visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(),
        )
        message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        Button(
            enabled = !busy && url.isNotBlank() && token.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
            onClick = {
                busy = true
                message = null
                val oldUrl = settings.url
                val oldToken = settings.token
                settings.save(url, token)
                scope.launch {
                    try {
                        repository.refresh()
                        onConnected()
                    } catch (e: IOException) {
                        settings.save(oldUrl, oldToken)
                        message = e.message
                    } finally {
                        busy = false
                    }
                }
            },
        ) { Text(if (busy) "Verbinde …" else "Verbinden") }
        onDone?.let { TextButton(onClick = it) { Text("Abbrechen") } }
    }
}
