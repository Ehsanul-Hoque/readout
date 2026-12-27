package dev.ehsanfahad.readout.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dev.ehsanfahad.readout.AppContainer
import dev.ehsanfahad.readout.BuildConfig
import dev.ehsanfahad.readout.data.Chunk
import dev.ehsanfahad.readout.data.ChunkStatus
import dev.ehsanfahad.readout.data.DocumentWithChunks
import dev.ehsanfahad.readout.data.FirstAudioTimes
import dev.ehsanfahad.readout.data.SampleDocuments
import dev.ehsanfahad.readout.data.VoiceDto
import dev.ehsanfahad.readout.data.needsGenerating
import dev.ehsanfahad.readout.data.notFetchedOnPhone
import dev.ehsanfahad.readout.data.toApiError
import dev.ehsanfahad.readout.playback.NowPlaying
import dev.ehsanfahad.readout.playback.PlayerConnection
import dev.ehsanfahad.readout.playback.Queue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** What the app knows about the stored ElevenLabs key. */
sealed interface KeyStatus {
    data object None : KeyStatus

    data object Checking : KeyStatus

    /** [credits] is null for a restricted key without account access: it works, but can't see its credits. */
    data class Valid(
        val credits: Int?,
    ) : KeyStatus

    data class Problem(
        val message: String,
    ) : KeyStatus
}

/** One view model for Home and the Library: they share the key, the voice and the documents. */
class ReadoutViewModel(
    private val container: AppContainer,
    private val player: PlayerConnection,
) : ViewModel() {
    val library: StateFlow<List<DocumentWithChunks>> =
        // Eagerly: loaded while Home is open, so the Library never flashes its empty state on the way in.
        container.repository.library().stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())

    val storedKey: StateFlow<String?> = container.settings.apiKey

    private val _keyStatus = MutableStateFlow<KeyStatus>(KeyStatus.None)
    val keyStatus: StateFlow<KeyStatus> = _keyStatus.asStateFlow()

    private val _voices = MutableStateFlow<List<VoiceDto>>(emptyList())
    val voices: StateFlow<List<VoiceDto>> = _voices.asStateFlow()

    /** The chosen voice, or null until the user picks one (the screen then shows the first voice). */
    val voiceId: StateFlow<String?> = container.settings.voiceId.stateIn(viewModelScope, SharingStarted.Eagerly, null)
    val speed: StateFlow<Float> = container.settings.speed.stateIn(viewModelScope, SharingStarted.Eagerly, 1f)

    /** The last time-to-first-audio readings, for Home's measurement line. */
    val firstAudioTimes: StateFlow<FirstAudioTimes> =
        container.settings.firstAudioTimes.stateIn(
            viewModelScope,
            SharingStarted.Eagerly,
            FirstAudioTimes(null, null, null, null),
        )

    /** Home's message for a failed Generate, or null. */
    private val _homeError = MutableStateFlow<String?>(null)
    val homeError: StateFlow<String?> = _homeError.asStateFlow()

    /** Why the voice list failed to load, shown under the Voice field with Retry; null once it loads. */
    private val _voicesError = MutableStateFlow<String?>(null)
    val voicesError: StateFlow<String?> = _voicesError.asStateFlow()

    private val _generating = MutableStateFlow(false)
    val generating: StateFlow<Boolean> = _generating.asStateFlow()

    init {
        loadVoices()
        // Check the key whenever it changes, including the stored one arriving at start-up.
        viewModelScope.launch {
            storedKey.collectLatest { key -> if (key == null) _keyStatus.value = KeyStatus.None else checkKey() }
        }
    }

    /** Saves a pasted key after a shape check, so an obviously wrong paste is reported rather than stored. */
    fun saveKey(input: String) {
        val key = input.trim()
        if (!KEY_SHAPE.matches(key)) {
            _keyStatus.value = KeyStatus.Problem("That doesn't look like an ElevenLabs API key.")
            return
        }
        viewModelScope.launch { container.settings.saveApiKey(key) }
    }

    fun clearKey() {
        viewModelScope.launch { container.settings.clearApiKey() }
    }

    /** Reloads the voices and checks the stored key again: Retry after a failure, and the key's Refresh button. */
    fun refresh() {
        loadVoices()
        if (storedKey.value != null) viewModelScope.launch { checkKey() }
    }

    private fun loadVoices() {
        _voicesError.value = null // the Voice field shows its spinner again while the list reloads
        viewModelScope.launch {
            try {
                _voices.value = container.api.voices()
                _voicesError.value = null
            } catch (e: Exception) {
                _voicesError.value = e.toApiError().message
            }
        }
    }

    fun selectVoice(id: String) {
        // A sample of the previous voice stops: it no longer matches the field. (Only samples are not chunks.)
        val current = nowPlaying.value
        if (current != null && current.chunk == null && current.mediaId != Queue.sampleId(id)) player.stop()
        viewModelScope.launch { container.settings.setVoiceId(id) }
    }

    fun selectSpeed(speed: Float) {
        viewModelScope.launch { container.settings.setSpeed(speed) }
    }

    val nextSample: StateFlow<Int> = container.settings.nextSample.stateIn(viewModelScope, SharingStarted.Eagerly, 1)

    /** Returns the next sample document's text for Home's field, and moves the button on to the one after. */
    fun loadSample(): String {
        val number = nextSample.value
        viewModelScope.launch { container.settings.setNextSample(SampleDocuments.next(number)) }
        return SampleDocuments.text(number)
    }

    /**
     * The document Generate just created, for the screen to open; cleared with [openedCreated]. State rather
     * than a callback, so a rotation while the post is in flight neither loses it nor keeps the old screen alive.
     */
    private val _created = MutableStateFlow<Long?>(null)
    val created: StateFlow<Long?> = _created.asStateFlow()

    fun openedCreated() {
        _created.value = null
    }

    /** Posts the text (free: no audio is made yet); the new document's id arrives in [created]. */
    fun generate(
        text: String,
        voiceId: String,
    ) {
        if (_generating.value) return
        viewModelScope.launch {
            _generating.value = true
            _homeError.value = null
            try {
                _created.value = container.repository.createDocument(text, voiceId)
            } catch (e: Exception) {
                _homeError.value = e.toApiError().message
            } finally {
                _generating.value = false
            }
        }
    }

    /** Hashes of the chunks whose whole audio is on the phone: the Library's "Cached locally" rows. */
    val localChunks: StateFlow<Set<String>> = container.localAudio.complete

    /** Re-reads what is on the phone, for audio that disappeared while the app was away (Android's "Clear cache"). */
    fun checkLocalAudio() {
        viewModelScope.launch(Dispatchers.IO) { container.localAudio.forgetMissingFiles() }
    }

    /** Drops a chunk's audio from the phone only; the server copy and the recorded credits stay. */
    fun removeFromPhone(hash: String) {
        viewModelScope.launch(Dispatchers.IO) { container.localAudio.remove(hash) }
    }

    fun deleteDocument(id: Long) {
        // Stop first, so the player doesn't go on fetching chunks of a document that no longer exists.
        if (nowPlaying.value?.chunk?.documentId == id) player.stop()
        viewModelScope.launch(Dispatchers.IO) {
            // Its audio leaves the phone too, except chunks another document still has.
            container.localAudio.remove(container.repository.delete(id))
        }
    }

    /** What is in the player and whether it plays: for the Library, its mini player and Home's sample button. */
    val nowPlaying: StateFlow<NowPlaying?> = player.nowPlaying
    val playing: StateFlow<Boolean> = player.playing
    val loading: StateFlow<Boolean> = player.loading

    /** Why the last chunk failed to load (no key, out of credits, ...), or null. */
    val playbackError: StateFlow<String?> = container.chunks.error

    /**
     * Plays the whole document from where it was left. [local] is the set the consent was decided with: only the
     * chunks it counted may be generated, and those it skipped as on the phone are guarded.
     */
    fun playAll(
        doc: DocumentWithChunks,
        local: Set<String>,
    ) {
        container.chunks.consented(doc.needsGenerating(local), doc.notFetchedOnPhone(local))
        play(Queue.all(doc, BuildConfig.BASE_URL))
    }

    /** Plays one chunk (its row shows what it costs), or pauses/resumes it. */
    fun playChunk(
        doc: DocumentWithChunks,
        chunk: Chunk,
    ) {
        // Tapping a chunk is its own consent (its row shows the cost), but only for a chunk not yet fetched.
        container.chunks.consented(if (chunk.status == ChunkStatus.NOT_FETCHED) setOf(chunk.hash) else emptySet())
        play(Queue.one(doc, chunk, BuildConfig.BASE_URL))
    }

    fun togglePlayback() = player.toggle()

    /** Plays (or pauses) [voice]'s free sample through the player. */
    fun playSample(voice: VoiceDto) {
        if (voice.previewUrl != null) play(Queue.sample(voice))
    }

    fun dismissPlaybackError() = container.chunks.report(null)

    private fun play(queue: Queue) {
        container.chunks.report(null)
        player.play(queue)
    }

    override fun onCleared() = player.release()

    private suspend fun checkKey() {
        _keyStatus.value = KeyStatus.Checking
        _keyStatus.value =
            try {
                KeyStatus.Valid(container.api.me().remainingCredits)
            } catch (e: Exception) {
                KeyStatus.Problem(e.toApiError().message)
            }
    }

    companion object {
        // The shape the backend accepts (backend/app/keys.py).
        private val KEY_SHAPE = Regex("[A-Za-z0-9_-]{16,128}")

        /** The backend's cap on pasted text, counted as it counts: in Unicode code points (backend/app/textprep.py). */
        const val MAX_DOCUMENT_CHARS = 10_000
    }
}
