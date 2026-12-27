package dev.ehsanfahad.readout.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.ehsanfahad.readout.R
import dev.ehsanfahad.readout.data.Chunk
import dev.ehsanfahad.readout.data.Consent
import dev.ehsanfahad.readout.data.DocumentWithChunks
import dev.ehsanfahad.readout.data.consentForPlayAll
import dev.ehsanfahad.readout.data.spentCredits
import dev.ehsanfahad.readout.data.statusLine
import dev.ehsanfahad.readout.data.uncachedCredits
import dev.ehsanfahad.readout.playback.ChunkRef
import dev.ehsanfahad.readout.playback.NowPlaying
import dev.ehsanfahad.readout.playback.Speeds
import java.text.NumberFormat

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LibraryScreen(
    model: ReadoutViewModel,
    expandedId: Long?,
    onBack: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val documents by model.library.collectAsStateWithLifecycle()
    val nowPlaying by model.nowPlaying.collectAsStateWithLifecycle()
    val playing by model.playing.collectAsStateWithLifecycle()
    val loading by model.loading.collectAsStateWithLifecycle()
    val playbackError by model.playbackError.collectAsStateWithLifecycle()
    val speed by model.speed.collectAsStateWithLifecycle()
    val localChunks by model.localChunks.collectAsStateWithLifecycle()
    // Each time the Library shows: the cache may have been cleared from Android's settings meanwhile.
    LifecycleResumeEffect(Unit) {
        model.checkLocalAudio()
        onPauseOrDispose {}
    }
    var deleting by rememberSaveable { mutableStateOf<Long?>(null) }

    // The document whose Play all is waiting for the user to accept its cost.
    var confirming by rememberSaveable { mutableStateOf<Long?>(null) }

    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("Library") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(painterResource(R.drawable.ic_arrow_back), contentDescription = "Back")
                    }
                },
            )
        },
        bottomBar = {
            nowPlaying?.let {
                MiniPlayer(
                    it,
                    playing,
                    loading,
                    speed,
                    onToggle = model::togglePlayback,
                    onSpeed = model::selectSpeed,
                )
            }
        },
    ) { padding ->
        Column(Modifier.padding(padding)) {
            // Pinned above the list, so a failure shows wherever the list is scrolled.
            playbackError?.let { ErrorBanner(it, onClose = model::dismissPlaybackError) }
            if (documents.isEmpty()) {
                EmptyLibrary()
            } else {
                LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    items(documents, key = { it.document.id }) { doc ->
                        val id = doc.document.id
                        DocumentCard(
                            doc,
                            startExpanded = id == expandedId,
                            current = nowPlaying?.chunk,
                            playing = playing,
                            loading = loading,
                            localChunks = localChunks,
                            onPlayAll = { needsConsent ->
                                if (needsConsent) confirming = id else model.playAll(doc, localChunks)
                            },
                            onPlayChunk = { chunk -> model.playChunk(doc, chunk) },
                            onPause = model::togglePlayback,
                            onRemoveFromPhone = { chunk -> model.removeFromPhone(chunk.hash) },
                            onDelete = { deleting = id },
                        )
                    }
                }
            }
        }
    }

    // Looked up by id, so the sheet shows the document's current cost (and none once all of it is free).
    val toConfirm = confirming?.let { id -> documents.find { it.document.id == id } }
    toConfirm?.consentForPlayAll(localChunks)?.let { consent ->
        ConsentSheet(
            consent,
            onPlay = {
                confirming = null
                model.playAll(toConfirm, localChunks)
            },
            onDismiss = { confirming = null },
        )
    }

    deleting?.let { id ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text("Delete this document?") },
            text = { Text("It is removed from this device. Audio cached on the server is not affected.") },
            confirmButton = {
                TextButton(onClick = {
                    model.deleteDocument(id)
                    deleting = null
                }) { Text("Delete") }
            },
            dismissButton = { TextButton(onClick = { deleting = null }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun DocumentCard(
    doc: DocumentWithChunks,
    startExpanded: Boolean,
    current: ChunkRef?,
    playing: Boolean,
    loading: Boolean,
    localChunks: Set<String>,
    onPlayAll: (needsConsent: Boolean) -> Unit,
    onPlayChunk: (Chunk) -> Unit,
    /** Pauses what plays. A Pause button always pauses: playing the other queue (all vs one chunk) would restart. */
    onPause: () -> Unit,
    onRemoveFromPhone: (Chunk) -> Unit,
    onDelete: () -> Unit,
) {
    var expanded by rememberSaveable(doc.document.id) { mutableStateOf(startExpanded) }
    val format = NumberFormat.getIntegerInstance()
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    doc.document.title,
                    style = MaterialTheme.typography.titleLarge,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                IconButton(onClick = onDelete) {
                    Icon(painterResource(R.drawable.ic_delete), contentDescription = "Delete document")
                }
            }
            val chunks = if (doc.chunks.size == 1) "1 chunk" else "${doc.chunks.size} chunks"
            val toPlay = format.format(doc.uncachedCredits(localChunks))
            val spent = format.format(doc.spentCredits)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "$chunks · ~$toPlay cr to play · $spent spent",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                )
                VariantChip(doc.document.variant)
            }
            // A FlowRow, so with large system text "Show chunks" moves to its own line instead of squeezing.
            FlowRow(
                horizontalArrangement = Arrangement.SpaceBetween,
                itemVerticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth(),
            ) {
                val docPlaying = playing && current?.documentId == doc.document.id
                // Pausing is free; starting asks first when some chunks would be generated.
                FilledTonalButton(
                    onClick = { if (docPlaying) onPause() else onPlayAll(doc.consentForPlayAll(localChunks) != null) },
                ) {
                    // Audio still loading: a spinner in the icon slot (the chunk rows may be hidden), still Pause.
                    if (docPlaying && loading) {
                        CircularProgressIndicator(
                            Modifier.size(ButtonDefaults.IconSize).semantics { contentDescription = "Loading" },
                            strokeWidth = 2.dp,
                        )
                    } else {
                        Icon(
                            painterResource(if (docPlaying) R.drawable.ic_pause else R.drawable.ic_play_arrow),
                            contentDescription = null,
                            modifier = Modifier.size(ButtonDefaults.IconSize),
                        )
                    }
                    Spacer(Modifier.size(ButtonDefaults.IconSpacing))
                    Text(if (docPlaying) "Pause" else "Play all", maxLines = 1)
                }
                TextButton(onClick = { expanded = !expanded }) {
                    Text(if (expanded) "Hide chunks" else "Show chunks", maxLines = 1)
                    Icon(
                        painterResource(if (expanded) R.drawable.ic_expand_less else R.drawable.ic_expand_more),
                        contentDescription = null,
                    )
                }
            }
            AnimatedVisibility(expanded) {
                Column {
                    doc.sortedChunks.forEach { chunk ->
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                        val isCurrent = current == ChunkRef(chunk.documentId, chunk.index)
                        val local = chunk.hash in localChunks
                        ChunkRow(
                            chunk,
                            isCurrent,
                            playing = isCurrent && playing,
                            loading = isCurrent && loading,
                            local = local,
                            onToggle = { if (isCurrent && playing) onPause() else onPlayChunk(chunk) },
                            // Not for the chunk in the player: its audio may still be being read.
                            onRemoveFromPhone = if (local && !isCurrent) ({ onRemoveFromPhone(chunk) }) else null,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun VariantChip(variant: String) {
    Text(
        variant,
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.onPrimaryContainer,
        modifier =
            Modifier
                .background(MaterialTheme.colorScheme.primaryContainer, CircleShape)
                .padding(horizontal = 8.dp, vertical = 2.dp)
                .semantics { contentDescription = "A/B variant: $variant" },
    )
}

@Composable
private fun ChunkRow(
    chunk: Chunk,
    isCurrent: Boolean,
    playing: Boolean,
    loading: Boolean,
    local: Boolean,
    onToggle: () -> Unit,
    /** Null when the chunk's audio isn't on the phone, or it is the one in the player: then no menu. */
    onRemoveFromPhone: (() -> Unit)?,
) {
    var showSpoken by rememberSaveable(chunk.documentId, chunk.index) { mutableStateOf(false) }
    var menuOpen by remember { mutableStateOf(false) }
    Column(
        Modifier
            .fillMaxWidth()
            .combinedClickable(
                onClickLabel = if (showSpoken) "Hide spoken text" else "Show spoken text",
                onLongClickLabel = if (onRemoveFromPhone != null) "Remove from phone" else null,
                onLongClick = onRemoveFromPhone?.let { { menuOpen = true } },
            ) { showSpoken = !showSpoken }
            .padding(vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(
                Modifier.size(28.dp).background(MaterialTheme.colorScheme.secondaryContainer, CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                if (isCurrent) {
                    Icon(
                        painterResource(R.drawable.ic_graphic_eq),
                        contentDescription = "Now playing",
                        tint = MaterialTheme.colorScheme.onSecondaryContainer,
                        modifier = Modifier.size(18.dp),
                    )
                } else {
                    Text(
                        "${chunk.index + 1}",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                    )
                }
            }
            Column(Modifier.weight(1f)) {
                Text(chunk.sourceText.lineSequence().first(), maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(
                    chunk.statusLine(local),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                DropdownMenu(
                    expanded = menuOpen && onRemoveFromPhone != null,
                    onDismissRequest = { menuOpen = false },
                ) {
                    DropdownMenuItem(
                        text = {
                            Column {
                                Text("Remove from phone")
                                Text(
                                    "Playing it again downloads it again.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        },
                        onClick = {
                            menuOpen = false
                            onRemoveFromPhone?.invoke()
                        },
                    )
                }
            }
            IconButton(onClick = onToggle) {
                if (loading) {
                    CircularProgressIndicator(
                        Modifier.size(24.dp).semantics { contentDescription = "Loading chunk ${chunk.index + 1}" },
                        strokeWidth = 2.dp,
                    )
                } else {
                    Icon(
                        painterResource(if (playing) R.drawable.ic_pause else R.drawable.ic_play_arrow),
                        contentDescription = "${if (playing) "Pause" else "Play"} chunk ${chunk.index + 1}",
                    )
                }
            }
        }
        AnimatedVisibility(showSpoken) {
            Surface(color = MaterialTheme.colorScheme.surfaceContainer, shape = MaterialTheme.shapes.small) {
                Column(Modifier.padding(12.dp)) {
                    Text(
                        "Spoken as",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Text(chunk.spokenText, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
    }
}

/** Why playback stopped, until the user closes it or plays again. */
@Composable
private fun ErrorBanner(
    message: String,
    onClose: () -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.errorContainer,
        shape = MaterialTheme.shapes.medium,
        // The bottom gap keeps scrolled cards from running into the banner; the live region reads it out.
        modifier =
            Modifier
                .padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 8.dp)
                .semantics { liveRegion = LiveRegionMode.Polite },
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                message,
                color = MaterialTheme.colorScheme.onErrorContainer,
                modifier = Modifier.weight(1f).padding(start = 16.dp, top = 12.dp, bottom = 12.dp),
            )
            IconButton(onClick = onClose) {
                Icon(
                    painterResource(R.drawable.ic_close),
                    contentDescription = "Close error",
                    tint = MaterialTheme.colorScheme.onErrorContainer,
                )
            }
        }
    }
}

/** Asks before Play all spends credits: how many chunks would be generated, and about what they cost. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ConsentSheet(
    consent: Consent,
    onPlay: () -> Unit,
    onDismiss: () -> Unit,
) {
    val format = NumberFormat.getIntegerInstance()
    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            Modifier.padding(start = 24.dp, end = 24.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            val chunks = if (consent.chunks == 1) "1 chunk" else "${consent.chunks} chunks"
            Text(
                "$chunks not cached · ~${format.format(consent.credits)} credits",
                style = MaterialTheme.typography.titleLarge,
            )
            Text(
                "Playing all of this document generates them with your ElevenLabs key, using up to about this many " +
                    "credits. Chunks already generated or cached play for free.",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp, Alignment.End)) {
                TextButton(onClick = onDismiss) { Text("Cancel") }
                Button(onClick = onPlay) { Text("Play") }
            }
        }
    }
}

/** The bar under the Library while something is loaded: what it is, and play/pause. */
@Composable
private fun MiniPlayer(
    nowPlaying: NowPlaying,
    playing: Boolean,
    loading: Boolean,
    speed: Float,
    onToggle: () -> Unit,
    onSpeed: (Float) -> Unit,
) {
    Surface(color = MaterialTheme.colorScheme.surfaceContainer) {
        Row(
            Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Icon(
                painterResource(R.drawable.ic_graphic_eq),
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
            )
            Column(Modifier.weight(1f)) {
                Text(nowPlaying.title, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(
                    nowPlaying.detail,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            SpeedButton(speed, onSpeed)
            IconButton(onClick = onToggle) {
                // Audio still loading (a fresh chunk takes a few seconds): a spinner, still tappable to pause.
                if (loading) {
                    CircularProgressIndicator(
                        Modifier.size(24.dp).semantics { contentDescription = "Loading" },
                        strokeWidth = 2.dp,
                    )
                } else {
                    Icon(
                        painterResource(if (playing) R.drawable.ic_pause else R.drawable.ic_play_arrow),
                        contentDescription = if (playing) "Pause" else "Play",
                    )
                }
            }
        }
    }
}

/** The current speed; opens the speed list. The same setting as Home's, applied by the player at once. */
@Composable
private fun SpeedButton(
    speed: Float,
    onSpeed: (Float) -> Unit,
) {
    var open by remember { mutableStateOf(false) }
    Box {
        TextButton(
            onClick = { open = true },
            modifier = Modifier.semantics { contentDescription = "Speed ${Speeds.label(speed)}" },
        ) { Text(Speeds.label(speed)) }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Speeds.ALL.forEach { option ->
                DropdownMenuItem(
                    text = { Text(Speeds.label(option)) },
                    onClick = {
                        onSpeed(option)
                        open = false
                    },
                )
            }
        }
    }
}

@Composable
private fun EmptyLibrary(modifier: Modifier = Modifier) {
    Column(
        modifier.fillMaxSize().padding(32.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Image(painterResource(R.drawable.library_empty), contentDescription = null, modifier = Modifier.size(180.dp))
        Text(
            "Nothing here yet",
            style = MaterialTheme.typography.headlineSmall,
            modifier = Modifier.padding(top = 16.dp),
        )
        Text(
            "Paste some text on Home and tap Generate. Your documents appear here, ready to play.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
}
