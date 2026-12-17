package dev.ehsanfahad.readout.playback

import android.app.PendingIntent
import android.content.Intent
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import dev.ehsanfahad.readout.MainActivity
import dev.ehsanfahad.readout.ReadoutApp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Owns the one ExoPlayer and its media session. Media3 turns the session into the media notification and
 * keeps this a foreground service while it plays, so audio carries on with the screen off or in another app;
 * the notification and Bluetooth headphones control it through the session. The resume point is saved here,
 * next to the player, so it is kept even when no screen is open.
 */
class PlaybackService : MediaSessionService() {
    private var session: MediaSession? = null

    /** Main thread: the player may only be used there. */
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    // One lane, so resume points are written in the order they were taken.
    private val saves = Dispatchers.IO.limitedParallelism(1)

    override fun onCreate() {
        super.onCreate()
        val container = (application as ReadoutApp).container
        val speech =
            AudioAttributes
                .Builder()
                .setUsage(
                    C.USAGE_MEDIA,
                ).setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
                .build()
        val player =
            ExoPlayer
                .Builder(this)
                .setMediaSourceFactory(container.chunks.mediaSourceFactory())
                .setAudioAttributes(speech, true) // true: request audio focus, pause or duck for other apps
                .setHandleAudioBecomingNoisy(true) // pause when headphones disconnect
                .build()

        fun saveResume() {
            val chunk = ChunkRef.of(player.currentMediaItem?.mediaId) ?: return
            // A finished chunk resumes at the next one; past the last, Play all starts over (Queue.all).
            val (index, positionMs) =
                if (player.playbackState ==
                    Player.STATE_ENDED
                ) {
                    chunk.index + 1 to 0L
                } else {
                    chunk.index to player.currentPosition
                }
            container.scope.launch(saves) { container.repository.saveResume(chunk.documentId, index, positionMs) }
        }
        player.addListener(
            object : Player.Listener {
                override fun onEvents(
                    player: Player,
                    events: Player.Events,
                ) {
                    val paused = events.contains(Player.EVENT_IS_PLAYING_CHANGED) && !player.isPlaying
                    if (paused || events.contains(Player.EVENT_MEDIA_ITEM_TRANSITION)) saveResume()
                }
            },
        )
        scope.launch {
            while (true) {
                delay(RESUME_TICK_MS)
                if (player.isPlaying) saveResume()
            }
        }
        scope.launch { container.settings.speed.collect { player.setPlaybackSpeed(it) } }

        // Tapping the notification opens the app.
        val openApp =
            PendingIntent.getActivity(
                this,
                0,
                Intent(this, MainActivity::class.java),
                PendingIntent.FLAG_IMMUTABLE,
            )
        session = MediaSession.Builder(this, player).setSessionActivity(openApp).build()
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? = session

    override fun onDestroy() {
        scope.cancel()
        session?.run {
            player.release()
            release()
        }
        session = null
        super.onDestroy()
    }

    private companion object {
        const val RESUME_TICK_MS = 5_000L
    }
}
