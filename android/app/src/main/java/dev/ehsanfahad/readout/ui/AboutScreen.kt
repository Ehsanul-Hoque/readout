package dev.ehsanfahad.readout.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import dev.ehsanfahad.readout.R

private const val REPO = "https://github.com/Ehsanul-Hoque/readout/blob/main"

/** What a new user needs to know, in a minute's reading; the READMEs have the details. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AboutScreen(
    onBack: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val uri = LocalUriHandler.current
    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("About Readout") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(painterResource(R.drawable.ic_arrow_back), contentDescription = "Back")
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
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Section(
                "What it is",
                "Paste text and hear it read aloud by an ElevenLabs voice. Readout splits it into paragraph-sized " +
                    "chunks, so the first one plays within seconds while the rest load, and remembers where you " +
                    "stopped.",
            )
            Section(
                "Your key",
                "Readout uses your own ElevenLabs API key. It is stored encrypted on this phone and sent only to " +
                    "the Readout server, which uses it to call ElevenLabs and never saves or logs it. Home lists " +
                    "the permissions the key needs.",
            )
            Section(
                "Credits",
                "Generate is free: it prepares the text without making audio. A chunk spends your credits the first " +
                    "time it plays: at most one per character, often less on your plan. Replaying a chunk that is " +
                    "already on this phone or on the server is free. Play all asks first when it would spend " +
                    "credits, and each document shows what it has cost.",
            )
            Section(
                "Cache on the server",
                "The server keeps your text and its generated audio until 90 days after anyone last generates the " +
                    "same text or first plays its audio, and replays the audio for anyone who sends it, so audio " +
                    "someone already paid for plays at once and free. A chunk is the same when its spoken text, " +
                    "voice, model, voice settings and text-preparation version match. Playback speed and the text " +
                    "around a chunk are not part of it.",
            )
            Section(
                "Cache on this phone",
                "Once a chunk's audio has downloaded, it stays on this phone, so it replays at once, even offline or " +
                    "after the server has forgotten it. Each chunk says where its audio is: Cached locally (on this " +
                    "phone), Cached in server (only the server has it) or Not fetched (it costs credits the first " +
                    "time it plays). Long-press a Cached locally chunk and choose Remove from phone to free its " +
                    "space; playing it again downloads it again. Readout keeps up to 200\u00A0MB, dropping the audio " +
                    "played longest ago first. Deleting a document removes its audio, except chunks another document " +
                    "shares, and Android's Clear cache for Readout removes all of it. The audio stays in Readout's " +
                    "private storage, which other apps can't read; it isn't encrypted beyond that.",
            )
            Section(
                "Sample documents",
                "Home's Load sample button fills in one of ten samples, numbered in the Library once generated. The " +
                    "samples share some paragraphs, and each paragraph is a chunk, so a sample can show some chunks " +
                    "as cached and free, and others as Not fetched yet, costing credits when first played. Chunks " +
                    "someone else already played with the same voice and variant show as Cached in server; choose " +
                    "another voice to hear fresh ones.",
            )
            Section(
                "Rules or api",
                "Each install is given one of two ways to prepare text, half and half, and the chip on each " +
                    "document shows which. \"rules\": Readout's own rules rewrite numbers, maths, links and " +
                    "email addresses for speech. \"api\": ElevenLabs' own normalization reads those instead. " +
                    "Both drop Markdown, skip code blocks and read code names aloud. The app logs how many " +
                    "chunks are heard to the end, to compare the two.",
            )
            Column {
                Text(
                    "More detail",
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.semantics { heading() },
                )
                TextButton(onClick = { uri.openUri("$REPO/README.md") }) { Text("Readout README") }
                TextButton(onClick = { uri.openUri("$REPO/android/README.md") }) { Text("Android app README") }
                TextButton(onClick = { uri.openUri("$REPO/backend/README.md") }) { Text("Backend README") }
            }
        }
    }
}

@Composable
private fun Section(
    title: String,
    body: String,
) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
        Text(body, style = MaterialTheme.typography.bodyMedium)
    }
}
