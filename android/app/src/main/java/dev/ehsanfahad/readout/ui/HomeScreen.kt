package dev.ehsanfahad.readout.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import dev.ehsanfahad.readout.R
import java.text.NumberFormat

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    storedKey: String?,
    keyStatus: KeyStatus,
    onSaveKey: (String) -> Unit,
    onClearKey: () -> Unit,
    onOpenLibrary: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("Readout") },
                actions = {
                    IconButton(onClick = onOpenLibrary) {
                        Icon(painterResource(R.drawable.ic_menu_book), contentDescription = "Library")
                    }
                },
            )
        },
    ) { padding ->
        Column(
            Modifier
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            KeySection(storedKey, keyStatus, onSaveKey, onClearKey)
        }
    }
}

@Composable
private fun KeySection(
    storedKey: String?,
    status: KeyStatus,
    onSave: (String) -> Unit,
    onClear: () -> Unit,
) {
    var input by rememberSaveable { mutableStateOf("") }
    var visible by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(storedKey) { input = storedKey.orEmpty() }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        OutlinedTextField(
            value = input,
            onValueChange = { input = it },
            label = { Text("ElevenLabs API key") },
            singleLine = true,
            visualTransformation = if (visible) VisualTransformation.None else PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            trailingIcon = {
                IconButton(onClick = { visible = !visible }) {
                    Icon(
                        painterResource(if (visible) R.drawable.ic_visibility_off else R.drawable.ic_visibility),
                        contentDescription = if (visible) "Hide key" else "Show key",
                    )
                }
            },
            modifier = Modifier.fillMaxWidth(),
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            KeyStatusLine(status, Modifier.weight(1f))
            if (storedKey != null) {
                TextButton(onClick = onClear) { Text("Clear") }
            }
            TextButton(onClick = { onSave(input) }, enabled = input.isNotBlank() && input.trim() != storedKey) {
                Text("Save")
            }
        }
        Text(
            "Stored only on this device, encrypted with Android Keystore. Sent with each request so the server " +
                "can call ElevenLabs for you; the server never saves or logs it.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        KeyPermissions()
    }
}

@Composable
private fun KeyStatusLine(
    status: KeyStatus,
    modifier: Modifier = Modifier,
) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        when (status) {
            KeyStatus.None -> {
                Text("No key saved", style = MaterialTheme.typography.bodyMedium)
            }

            KeyStatus.Checking -> {
                CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                Text("  Checking key…", style = MaterialTheme.typography.bodyMedium)
            }

            is KeyStatus.Valid -> {
                Icon(
                    painterResource(R.drawable.ic_check_circle),
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp),
                )
                Text(
                    status.credits?.let { "  ${NumberFormat.getIntegerInstance().format(it)} credits left" }
                        ?: "  Key works · credits hidden",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }

            is KeyStatus.Problem -> {
                Icon(
                    painterResource(R.drawable.ic_error),
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.error,
                    modifier = Modifier.size(18.dp),
                )
                Text(
                    "  ${status.message}",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.error,
                )
            }
        }
    }
}

@Composable
private fun KeyPermissions() {
    var open by rememberSaveable { mutableStateOf(false) }
    Column {
        TextButton(onClick = { open = !open }, modifier = Modifier.fillMaxWidth()) {
            Text("Which permissions does the key need?", Modifier.weight(1f))
            Icon(
                painterResource(if (open) R.drawable.ic_expand_less else R.drawable.ic_expand_more),
                contentDescription = null,
            )
        }
        AnimatedVisibility(open) {
            Text(
                "When you create a restricted key in ElevenLabs, grant:\n" +
                    "• Text to Speech: Access (required)\n" +
                    "• Administration → User: Access (optional; shows your remaining credits)\n" +
                    "Nothing else is needed. Consider setting a credit limit on the key, to cap what the app " +
                    "can ever spend.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
