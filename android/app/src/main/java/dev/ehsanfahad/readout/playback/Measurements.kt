package dev.ehsanfahad.readout.playback

import android.util.Log
import androidx.annotation.OptIn
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.analytics.AnalyticsListener

/**
 * The player's measurements, logged to Logcat (no analytics backend):
 * - `TTFA`: time to first audio for each Play tap that loads chunk audio, from [firstAudio]; also passed to
 *   [save]. A pause before audio starts cancels the reading (the service cancels it on a failure too), and so
 *   does audio that starts on a voice sample.
 * - `Experiment`: listen-through for the A/B variant, a chunk heard to its end without a seek, and a chunk
 *   played again after being heard.
 */
@OptIn(UnstableApi::class) // onAudioPositionAdvancing is in Media3's analytics API
fun ExoPlayer.logMeasurements(
    firstAudio: FirstAudio,
    save: (FirstAudioReading, variant: String?) -> Unit,
) {
    addAnalyticsListener(
        object : AnalyticsListener {
            override fun onAudioPositionAdvancing(
                eventTime: AnalyticsListener.EventTime,
                playoutStartSystemTimeMs: Long,
            ) {
                // A voice sample is never the wait being timed: drop a clock still running from a chunk tap.
                if (ChunkRef.of(currentMediaItem?.mediaId) == null) return firstAudio.cancel()
                // The chunk's hash is the last part of its URL, as in the responses FirstAudio was told about.
                val hash =
                    currentMediaItem
                        ?.localConfiguration
                        ?.uri
                        ?.lastPathSegment
                        ?.removeSuffix(".mp3") ?: return
                val reading = firstAudio.audioStarted(hash) ?: return
                val variant = currentMediaItem.variant
                Log.i("TTFA", "${reading.ms} ms, first chunk ${reading.from.label}, variant $variant")
                save(reading, variant)
            }
        },
    )
    addListener(
        object : Player.Listener {
            var seekedIn: String? = null // the chunk last seeked within or skipped from
            var heard: String? = null // the chunk last heard to its end

            fun heardThrough(item: MediaItem?) {
                val id = item?.mediaId?.takeIf { ChunkRef.of(it) != null } ?: return // a voice sample is no chunk
                if (id != seekedIn) Log.i("Experiment", "heard chunk $id, variant ${item.variant}")
                seekedIn = null
                heard = id
            }

            override fun onPositionDiscontinuity(
                oldPosition: Player.PositionInfo,
                newPosition: Player.PositionInfo,
                reason: Int,
            ) {
                when (reason) {
                    Player.DISCONTINUITY_REASON_SEEK -> seekedIn = oldPosition.mediaItem?.mediaId
                    Player.DISCONTINUITY_REASON_AUTO_TRANSITION -> heardThrough(oldPosition.mediaItem)
                }
            }

            override fun onPlaybackStateChanged(state: Int) {
                if (state == Player.STATE_ENDED) heardThrough(currentMediaItem)
            }

            override fun onMediaItemTransition(
                item: MediaItem?,
                reason: Int,
            ) {
                if (reason != Player.MEDIA_ITEM_TRANSITION_REASON_AUTO && item?.mediaId == heard) {
                    Log.i("Experiment", "replayed chunk ${item?.mediaId}, variant ${item.variant}")
                }
            }

            override fun onPlayWhenReadyChanged(
                playWhenReady: Boolean,
                reason: Int,
            ) {
                if (!playWhenReady) firstAudio.cancel()
            }
        },
    )
}

private val MediaItem?.variant: String? get() = this?.mediaMetadata?.extras?.getString(VARIANT)
