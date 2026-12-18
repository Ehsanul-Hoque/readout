package dev.ehsanfahad.readout.playback

import android.content.ComponentName
import android.content.Context
import androidx.core.content.ContextCompat
import androidx.media3.common.Player
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** What the player holds: the chunk, and the lines the notification shows. */
data class NowPlaying(
    val mediaId: String,
    /** Null for something that is not a chunk, such as a voice sample. */
    val chunk: ChunkRef?,
    val title: String,
    val detail: String,
)

/**
 * The UI's handle on [PlaybackService]: a MediaController that connects on creation. Call [release] when the
 * owner goes away; playback itself lives in the service and keeps going.
 */
class PlayerConnection(
    context: Context,
    /** Called when a tap loads audio (not when it pauses or resumes): starts the time-to-first-audio clock. */
    private val onLoad: () -> Unit,
) {
    private val _nowPlaying = MutableStateFlow<NowPlaying?>(null)
    val nowPlaying: StateFlow<NowPlaying?> = _nowPlaying.asStateFlow()

    /** True while playback is wanted and not finished (including buffering), so the UI shows Pause. */
    private val _playing = MutableStateFlow(false)
    val playing: StateFlow<Boolean> = _playing.asStateFlow()

    /** True while playback is wanted but audio is still loading (a fresh chunk takes a few seconds). */
    private val _loading = MutableStateFlow(false)
    val loading: StateFlow<Boolean> = _loading.asStateFlow()

    private var controller: MediaController? = null
    private val connecting =
        MediaController
            .Builder(
                context,
                SessionToken(context, ComponentName(context, PlaybackService::class.java)),
            ).buildAsync()

    init {
        connecting.addListener({
            controller =
                connecting.get().apply {
                    addListener(
                        object : Player.Listener {
                            override fun onEvents(
                                player: Player,
                                events: Player.Events,
                            ) = sync(player)
                        },
                    )
                    sync(this)
                }
        }, ContextCompat.getMainExecutor(context))
    }

    /**
     * Plays [queue]. If the player already holds the same queue at the same chunk, and has not finished or
     * failed, this pauses or resumes it instead of starting again.
     */
    fun play(queue: Queue) {
        val player = controller ?: return
        val same =
            player.currentMediaItem?.mediaId == queue.items[queue.startIndex].mediaId &&
                player.mediaItemCount == queue.items.size &&
                player.playbackState in ACTIVE
        if (same) {
            toggle()
            return
        }
        // Only chunk audio is timed (a voice sample is not what the listener waits for).
        if (ChunkRef.of(queue.items.first().mediaId) != null) onLoad()
        player.setMediaItems(queue.items, queue.startIndex, queue.startPositionMs)
        player.prepare()
        player.play()
    }

    /** Pauses or resumes whatever is loaded (the mini player's button). */
    fun toggle() {
        val player = controller ?: return
        when {
            player.playWhenReady && player.playbackState in ACTIVE -> player.pause()
            player.playbackState == Player.STATE_IDLE -> player.prepare().also { player.play() }
            player.playbackState == Player.STATE_ENDED -> player.seekTo(0, 0).also { player.play() }
            else -> player.play()
        }
    }

    /** Stops and empties the player. */
    fun stop() {
        controller?.run {
            stop()
            clearMediaItems()
        }
    }

    fun release() = MediaController.releaseFuture(connecting)

    private fun sync(player: Player) {
        val item = player.currentMediaItem
        val metadata = item?.mediaMetadata
        _nowPlaying.value =
            item?.let {
                NowPlaying(
                    it.mediaId,
                    ChunkRef.of(it.mediaId),
                    metadata?.title?.toString().orEmpty(),
                    metadata?.artist?.toString().orEmpty(),
                )
            }
        _playing.value = player.playWhenReady && player.playbackState in ACTIVE
        _loading.value = player.playWhenReady && player.playbackState == Player.STATE_BUFFERING
    }

    private companion object {
        val ACTIVE = setOf(Player.STATE_BUFFERING, Player.STATE_READY)
    }
}
