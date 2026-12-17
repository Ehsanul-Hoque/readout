package dev.ehsanfahad.readout.playback

import android.content.ComponentName
import android.content.Context
import androidx.core.content.ContextCompat
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * The UI's handle on [PlaybackService]: a MediaController that connects on creation. Call [release] when the
 * owner goes away; playback itself lives in the service and keeps going.
 */
class PlayerConnection(
    context: Context,
    private val baseUrl: String,
) {
    /** The hash of the chunk loaded in the player, or null. */
    private val _nowPlaying = MutableStateFlow<String?>(null)
    val nowPlaying: StateFlow<String?> = _nowPlaying.asStateFlow()

    /** True while playback is wanted and not finished (including buffering), so the UI shows Pause. */
    private val _playing = MutableStateFlow(false)
    val playing: StateFlow<Boolean> = _playing.asStateFlow()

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

    /** Plays one chunk, or pauses/resumes it when it is already the one loaded. */
    fun toggle(
        hash: String,
        title: String,
    ) {
        val player = controller ?: return
        // Loaded and not finished or failed: pause or resume. Otherwise (re)load it from the start.
        if (player.currentMediaItem?.mediaId == hash && player.playbackState in ACTIVE) {
            if (player.playWhenReady) player.pause() else player.play()
            return
        }
        val item =
            MediaItem
                .Builder()
                .setMediaId(hash)
                .setUri("$baseUrl/v1/chunks/$hash.mp3")
                .setMediaMetadata(MediaMetadata.Builder().setTitle(title).build())
                .build()
        player.setMediaItem(item)
        player.prepare()
        player.play()
    }

    fun release() = MediaController.releaseFuture(connecting)

    private fun sync(player: Player) {
        _nowPlaying.value = player.currentMediaItem?.mediaId
        _playing.value =
            player.playWhenReady && player.playbackState in ACTIVE
    }

    private companion object {
        val ACTIVE = setOf(Player.STATE_BUFFERING, Player.STATE_READY)
    }
}
