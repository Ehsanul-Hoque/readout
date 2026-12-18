package dev.ehsanfahad.readout.playback

import android.os.SystemClock

/** One time-to-first-audio reading: [ms] from the Play tap, and whether the first chunk was a cache [hit]. */
data class FirstAudioReading(
    val ms: Long,
    val hit: Boolean,
)

/**
 * Times the wait from a Play tap that loads audio to the moment audio starts advancing, tagged by the
 * first chunk's cache result. Called from the UI (tap), the downloader (each response) and the player
 * (audio started, error, pause), on different threads.
 */
class FirstAudio(
    private val now: () -> Long = SystemClock::elapsedRealtime,
) {
    private var tappedAt: Long? = null
    private var firstCache: String? = null

    @Synchronized
    fun tapped() {
        tappedAt = now()
        firstCache = null
    }

    /** A chunk response arrived with this `X-Readout-Cache` value; the first one after a tap is its tag. */
    @Synchronized
    fun served(cache: String?) {
        if (firstCache == null) firstCache = cache
    }

    /** Playback failed or was paused before audio started: no reading for this tap. */
    @Synchronized
    fun cancel() {
        tappedAt = null
    }

    /** Audio started advancing: the reading for the last tap, once; null if there is none. */
    @Synchronized
    fun audioStarted(): FirstAudioReading? {
        val start = tappedAt ?: return null
        tappedAt = null
        return FirstAudioReading(now() - start, hit = firstCache == "hit")
    }
}
