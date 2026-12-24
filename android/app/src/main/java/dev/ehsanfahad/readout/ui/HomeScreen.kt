package dev.ehsanfahad.readout.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuAnchorType
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.HorizontalDivider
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
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.ehsanfahad.readout.R
import dev.ehsanfahad.readout.data.FirstAudioTimes
import dev.ehsanfahad.readout.data.SampleDocuments
import dev.ehsanfahad.readout.data.estimateCredits
import dev.ehsanfahad.readout.playback.Queue
import dev.ehsanfahad.readout.playback.Speeds
import java.text.NumberFormat

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    model: ReadoutViewModel,
    onOpenLibrary: () -> Unit,
    onOpenAbout: () -> Unit,
    onOpenDocument: (Long) -> Unit,
    modifier: Modifier = Modifier,
) {
    val storedKey by model.storedKey.collectAsStateWithLifecycle()
    val firstAudio by model.firstAudioTimes.collectAsStateWithLifecycle()
    val keyStatus by model.keyStatus.collectAsStateWithLifecycle()
    val voices by model.voices.collectAsStateWithLifecycle()
    val voiceId by model.voiceId.collectAsStateWithLifecycle()
    val speed by model.speed.collectAsStateWithLifecycle()
    val generating by model.generating.collectAsStateWithLifecycle()
    val error by model.homeError.collectAsStateWithLifecycle()
    val voicesError by model.voicesError.collectAsStateWithLifecycle()
    val created by model.created.collectAsStateWithLifecycle()
    val nowPlaying by model.nowPlaying.collectAsStateWithLifecycle()
    val playing by model.playing.collectAsStateWithLifecycle()
    val loading by model.loading.collectAsStateWithLifecycle()
    val nextSample by model.nextSample.collectAsStateWithLifecycle()
    var text by rememberSaveable { mutableStateOf("") }
    val voice = voices.firstOrNull { it.id == voiceId } ?: voices.firstOrNull()
    val openDocument by rememberUpdatedState(onOpenDocument)
    LaunchedEffect(created) {
        created?.let {
            model.openedCreated()
            openDocument(it)
        }
    }

    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("Readout") },
                actions = {
                    IconButton(onClick = onOpenAbout) {
                        Icon(painterResource(R.drawable.ic_info), contentDescription = "About")
                    }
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
                // The keyboard shrinks the scrolling area, so the focused field is brought into view above it
                // and stays there while typing (without this, Android pans the window and snaps back).
                .imePadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            KeySection(storedKey, keyStatus, model::saveKey, model::clearKey, onRefresh = model::refresh)
            HorizontalDivider()
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Box(Modifier.weight(2f)) {
                    val sampled = voice?.takeIf { it.previewUrl != null }
                    Choice(
                        label = "Voice",
                        selected = voice?.name ?: "…",
                        options = voices.map { it.name to it.description },
                        onSelect = { i -> model.selectVoice(voices[i].id) },
                        // Room for the sample button, which is drawn on top: a button inside the field itself
                        // would also open the menu, since the field takes every tap on it.
                        leadingIcon =
                            when {
                                sampled != null -> {
                                    { Spacer(Modifier.size(48.dp)) }
                                }

                                // The voice list is loading (and hasn't failed: its error shows below the field).
                                voices.isEmpty() && voicesError == null -> {
                                    { CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp) }
                                }

                                else -> {
                                    null
                                }
                            },
                    )
                    if (sampled != null) {
                        val sampling = playing && nowPlaying?.mediaId == Queue.sampleId(sampled.id)
                        SampleButton(
                            sampled.name,
                            sampling,
                            loading = sampling && loading,
                            onClick = { model.playSample(sampled) },
                            // The field's outline starts below its floating label, so centre on the outline.
                            modifier = Modifier.align(Alignment.CenterStart).padding(top = 8.dp, start = 4.dp),
                        )
                    }
                }
                Choice(
                    label = "Speed",
                    selected = Speeds.label(speed),
                    options = Speeds.ALL.map { Speeds.label(it) to null },
                    onSelect = { i -> model.selectSpeed(Speeds.ALL[i]) },
                    modifier = Modifier.weight(1f),
                )
            }
            // Retry also re-checks the key: when the server can't be reached, both failed.
            voicesError?.let { ErrorLine(it, onRetry = model::refresh) }
            TextSection(
                text,
                onTextChange = { text = it },
                nextSample = nextSample,
                onLoadSample = { text = model.loadSample() },
            )
            val blocker =
                when {
                    text.isBlank() -> {
                        "Paste some text to narrate."
                    }

                    text.codePointCount(0, text.length) > ReadoutViewModel.MAX_DOCUMENT_CHARS -> {
                        "The text is over 10,000 characters; shorten it to generate."
                    }

                    storedKey == null -> {
                        "Add your ElevenLabs key to generate."
                    }

                    voice == null -> {
                        if (voicesError != null) {
                            "The voice list didn't load; retry above."
                        } else {
                            "Waiting for the voice list."
                        }
                    }

                    else -> {
                        null
                    }
                }
            Button(
                onClick = { voice?.let { model.generate(text, it.id) } },
                enabled = blocker == null && !generating,
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            ) {
                if (generating) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                    Spacer(Modifier.size(ButtonDefaults.IconSpacing))
                }
                Text(if (generating) "Generating…" else "Generate")
            }
            val message = error ?: blocker
            if (message != null) {
                val colors = MaterialTheme.colorScheme
                Text(
                    message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (error != null) colors.error else colors.onSurfaceVariant,
                    modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                )
            }
            FirstAudioLine(firstAudio)
        }
    }
}

@Composable
private fun TextSection(
    text: String,
    onTextChange: (String) -> Unit,
    nextSample: Int,
    onLoadSample: () -> Unit,
) {
    val chars = text.codePointCount(0, text.length)
    val tooLong = chars > ReadoutViewModel.MAX_DOCUMENT_CHARS
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        OutlinedTextField(
            value = text,
            onValueChange = onTextChange,
            label = { Text("Text to narrate") },
            isError = tooLong,
            minLines = 8,
            modifier = Modifier.fillMaxWidth(),
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            val format = NumberFormat.getIntegerInstance()
            val nbsp = '\u00A0' // no-break space: with a large font the line wraps only after the dot
            Text(
                "${format.format(chars)}${nbsp}chars$nbsp· ~${format.format(estimateCredits(text))}${nbsp}credits",
                style = MaterialTheme.typography.labelLarge,
                color = if (tooLong) MaterialTheme.colorScheme.error else Color.Unspecified,
                modifier = Modifier.weight(1f),
            )
            // Replaces the text: the samples share paragraphs, to show cached and fresh chunks side by side.
            TextButton(onClick = onLoadSample) { Text("Load sample $nextSample of ${SampleDocuments.COUNT}") }
        }
        Text(
            "Don't paste personal or sensitive information. Text and generated audio stay on the server " +
                "until 90 days after anyone last generates the same text or first plays its audio, and replay " +
                "for anyone who submits it.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** An error with its Retry button on the right, like the key's status line with Clear and Refresh. */
@Composable
private fun ErrorLine(
    message: String,
    onRetry: () -> Unit,
) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(
            message,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.error,
            modifier = Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite },
        )
        TextButton(onClick = onRetry) { Text("Retry") }
    }
}

/** Plays or pauses a voice's free sample; sits inside the Voice field. */
@Composable
private fun SampleButton(
    name: String,
    sampling: Boolean,
    loading: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    IconButton(onClick = onClick, modifier = modifier) {
        if (loading) {
            CircularProgressIndicator(
                Modifier.size(24.dp).semantics { contentDescription = "Loading the $name sample" },
                strokeWidth = 2.dp,
            )
            return@IconButton
        }
        Icon(
            painterResource(if (sampling) R.drawable.ic_pause_circle else R.drawable.ic_play_circle),
            contentDescription = if (sampling) "Pause the $name sample" else "Play a sample of $name",
            tint = MaterialTheme.colorScheme.primary,
        )
    }
}

/** A labelled dropdown; [options] are (name, optional description) pairs. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Choice(
    label: String,
    selected: String,
    options: List<Pair<String, String?>>,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
    leadingIcon: (@Composable () -> Unit)? = null,
) {
    var open by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(expanded = open, onExpandedChange = { open = it }, modifier = modifier) {
        OutlinedTextField(
            value = selected,
            onValueChange = {},
            readOnly = true,
            singleLine = true,
            label = { Text(label) },
            leadingIcon = leadingIcon,
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = open) },
            modifier = Modifier.menuAnchor(ExposedDropdownMenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
        )
        // DropdownMenu sized to the field: Kotlin 2.4.21 reports the scope's ExposedDropdownMenu unresolved
        // against material3 1.5.0, though the jar has it.
        DropdownMenu(expanded = open, onDismissRequest = { open = false }, modifier = Modifier.exposedDropdownSize()) {
            options.forEachIndexed { i, (name, description) ->
                DropdownMenuItem(
                    text = {
                        Column {
                            Text(name, style = MaterialTheme.typography.bodyLarge)
                            if (description != null) {
                                Text(
                                    description,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    },
                    onClick = {
                        onSelect(i)
                        open = false
                    },
                )
            }
        }
    }
}

@Composable
private fun KeySection(
    storedKey: String?,
    status: KeyStatus,
    onSave: (String) -> Unit,
    onClear: () -> Unit,
    onRefresh: () -> Unit,
) {
    // Plain remember, not rememberSaveable: the saved-state Bundle would hold the key in plaintext, and the
    // effect below refills the field from the stored key whenever the screen is recreated anyway.
    var input by remember { mutableStateOf("") }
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
            // Save while the field holds a new key; otherwise Refresh re-checks the stored one (credits change as
            // audio is generated, here or on another device).
            if (storedKey != null && input.trim() == storedKey) {
                TextButton(onClick = onRefresh, enabled = status !is KeyStatus.Checking) { Text("Refresh") }
            } else {
                TextButton(onClick = { onSave(input) }, enabled = input.isNotBlank()) { Text("Save") }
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
    Row(
        modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        when (status) {
            KeyStatus.None -> {
                Text("No key saved", style = MaterialTheme.typography.bodyMedium)
            }

            KeyStatus.Checking -> {
                CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                Text("Checking key…", style = MaterialTheme.typography.bodyMedium)
            }

            is KeyStatus.Valid -> {
                Icon(
                    painterResource(R.drawable.ic_check_circle),
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp),
                )
                Text(
                    status.credits?.let { "${NumberFormat.getIntegerInstance().format(it)} credits left" }
                        ?: "Key works · credits hidden",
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
                    status.message,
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
        TextButton(
            onClick = { open = !open },
            modifier = Modifier.fillMaxWidth().semantics { stateDescription = if (open) "Expanded" else "Collapsed" },
        ) {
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

/** How fast audio started on the last plays: a first chunk generated fresh, from the server's cache, from the phone. */
@Composable
private fun FirstAudioLine(times: FirstAudioTimes) {
    if (times.freshMs == null && times.serverMs == null && times.phoneMs == null) return
    val format = NumberFormat.getIntegerInstance()

    fun ms(value: Long?) = value?.let { "${format.format(it)} ms" } ?: "–"
    Text(
        "Time to first audio: fresh ${ms(times.freshMs)} · server ${ms(times.serverMs)} · phone ${ms(times.phoneMs)}" +
            (times.variant?.let { " · variant $it" } ?: ""),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}
