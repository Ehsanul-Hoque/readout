package dev.ehsanfahad.readout.playback

import android.app.PendingIntent
import android.content.Intent
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import dev.ehsanfahad.readout.BuildConfig
import dev.ehsanfahad.readout.MainActivity
import dev.ehsanfahad.readout.ReadoutApp
import dev.ehsanfahad.readout.data.ApiError
import dev.ehsanfahad.readout.data.costAfterRepost
import dev.ehsanfahad.readout.data.toApiError
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.NumberFormat

/**
 * Owns the one ExoPlayer and its media session. Media3 turns the session into the media notification and
 * keeps this a foreground service while it plays, so audio carries on with the screen off or in another app;
 * the notification and Bluetooth headphones control it through the session. The resume point is saved here,
 * next to the player, so it is kept even when no screen is open.
 */
@OptIn(UnstableApi::class) // HttpDataSource's response-code exception, to spot an expired chunk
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
                .setUsage(C.USAGE_MEDIA)
                .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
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
            val (index, positionMs) =
                chunk.resumePoint(
                    player.playbackState == Player.STATE_ENDED,
                    player.currentPosition,
                )
            container.scope.launch(saves) { container.repository.saveResume(chunk.documentId, index, positionMs) }
        }
        // The chunk last re-created after a 404, so a second 404 on it stops instead of looping.
        var reposted: ChunkRef? = null

        // The server forgot this chunk (its spec expired): post the document again, which re-creates every chunk,
        // and return the same queue to play again, or null (with the reason reported) to stop. Runs after the
        // resume point taken at the error is saved. A 404 means the audio is gone too, so playing on would generate
        // it: that only happens when it is free (costAfterRepost); otherwise playback stops with the cost, and the
        // next play asks as usual.
        suspend fun queueAfterRepost(
            chunk: ChunkRef,
            single: Boolean,
        ): Queue? {
            val doc =
                try {
                    withContext(saves) { container.repository.repost(chunk.documentId) }
                } catch (e: Exception) {
                    container.chunks.report(e.toApiError().message)
                    return null
                } ?: return null // deleted meanwhile
            doc.costAfterRepost(onlyChunk = if (single) chunk.index else null)?.let { cost ->
                val credits = NumberFormat.getIntegerInstance().format(cost.credits)
                container.chunks.report("Expired on the server. Play again to generate it (~$credits credits).")
                return null
            }
            if (!single) return Queue.all(doc, BuildConfig.BASE_URL)
            val again = doc.chunks.find { it.index == chunk.index }
            if (again == null) container.chunks.report(ApiError.NotFound.message) // the new manifest is shorter
            return again?.let { Queue.one(doc, it, BuildConfig.BASE_URL) }
        }

        // Playback ends here: show why (unless already shown) and drop this tap's time-to-first-audio reading.
        fun stop(message: String?) {
            if (message != null) container.chunks.report(message)
            container.firstAudio.cancel()
        }

        fun recreate(chunk: ChunkRef) {
            reposted = chunk
            val single = player.mediaItemCount == 1
            scope.launch {
                val queue = queueAfterRepost(chunk, single)
                if (queue == null) return@launch stop(null) // queueAfterRepost reported why
                player.setMediaItems(queue.items, queue.startIndex, queue.startPositionMs)
                player.prepare()
                player.play()
            }
        }
        player.addListener(
            object : Player.Listener {
                override fun onEvents(
                    player: Player,
                    events: Player.Events,
                ) {
                    val paused = events.contains(Player.EVENT_IS_PLAYING_CHANGED) && !player.isPlaying
                    if (paused || events.contains(Player.EVENT_MEDIA_ITEM_TRANSITION)) saveResume()
                    if (player.isPlaying) reposted = null
                }

                override fun onPlayerError(error: PlaybackException) {
                    val status = (error.cause as? HttpDataSource.InvalidResponseCodeException)?.responseCode
                    val chunk = ChunkRef.of(player.currentMediaItem?.mediaId) ?: return
                    // A first 404 is re-created and keeps its time-to-first-audio clock; any other failure ends it.
                    when {
                        status == 404 && reposted != chunk -> recreate(chunk)

                        status == 404 -> stop(ApiError.NotFound.message)

                        // gone again after the re-post: give up
                        else -> stop(null) // ChunkSource has already reported it
                    }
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
        player.logMeasurements(container.firstAudio) { reading, variant ->
            container.scope.launch { container.settings.saveFirstAudio(reading.ms, reading.hit, variant) }
        }

        // Tapping the notification opens the app.
        val openApp =
            PendingIntent.getActivity(
                this,
                0,
                Intent(this, MainActivity::class.java),
                PendingIntent.FLAG_IMMUTABLE,
            )
        session =
            MediaSession
                .Builder(this, player)
                .setSessionActivity(openApp)
                .setCallback(onlyReadoutQueues)
                .build()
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

    /**
     * The service is exported so the system UI, Bluetooth and other media controllers can reach it. They may play,
     * pause and skip, but only Readout itself may choose what plays: a queued item from another app could point the
     * key at its own server, or spend credits on chunks the user never chose.
     */
    private val onlyReadoutQueues =
        object : MediaSession.Callback {
            override fun onConnect(
                session: MediaSession,
                controller: MediaSession.ControllerInfo,
            ): MediaSession.ConnectionResult {
                if (controller.packageName == packageName) return super.onConnect(session, controller)
                val commands =
                    MediaSession.ConnectionResult.DEFAULT_PLAYER_COMMANDS
                        .buildUpon()
                        .remove(Player.COMMAND_SET_MEDIA_ITEM)
                        .remove(Player.COMMAND_CHANGE_MEDIA_ITEMS)
                        .build()
                return MediaSession.ConnectionResult
                    .AcceptedResultBuilder(session)
                    .setAvailablePlayerCommands(commands)
                    .build()
            }
        }

    private companion object {
        const val RESUME_TICK_MS = 5_000L
    }
}
