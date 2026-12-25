package dev.ehsanfahad.readout.playback

import android.net.Uri
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.database.StandaloneDatabaseProvider
import androidx.media3.datasource.ByteArrayDataSource
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.DataSpec
import androidx.media3.datasource.cache.CacheDataSource
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment

/** The phone's chunk cache, on a real SimpleCache in a temporary folder. */
@androidx.annotation.OptIn(UnstableApi::class)
@RunWith(RobolectricTestRunner::class)
class LocalAudioTest {
    @get:Rule val folder = TemporaryFolder()

    private val database = StandaloneDatabaseProvider(RuntimeEnvironment.getApplication())
    private lateinit var local: LocalAudio

    @Before
    fun setUp() {
        local = LocalAudio(folder.root, MAX_BYTES, database)
    }

    @After
    fun tearDown() {
        local.release()
        database.close()
    }

    /** Reads a chunk's audio through the cache, as the player would, stopping after [upTo] bytes. */
    private fun read(
        hash: String,
        upTo: Int = AUDIO.size,
        lengthKnown: Boolean = true,
    ) {
        val source =
            CacheDataSource
                .Factory()
                .setCache(local.cache)
                .setCacheKeyFactory(LocalAudio.keyFactory)
                .setUpstreamDataSourceFactory { if (lengthKnown) ByteArrayDataSource(AUDIO) else Streamed() }
                .createDataSource()
        source.open(DataSpec(Uri.parse("https://readout.example/v1/chunks/$hash.mp3")))
        val buffer = ByteArray(upTo)
        var read = 0
        while (read < upTo) {
            val n = source.read(buffer, read, upTo - read)
            if (n < 0) break
            read += n
        }
        if (upTo == AUDIO.size) source.read(ByteArray(1), 0, 1) // reach the end, as the player does
        source.close()
    }

    @Test
    fun aChunkReadToTheEndIsComplete() {
        read("aaa")
        local.refresh()
        assertEquals(setOf("aaa"), local.complete.value)
    }

    @Test
    fun aChunkReadPartWayIsNotComplete() {
        read("aaa")
        read("bbb", upTo = AUDIO.size / 2)
        local.refresh()
        assertEquals(setOf("aaa"), local.complete.value)
    }

    @Test
    fun audioStreamedWithoutALengthIsCompleteOnlyOnceReadToItsEnd() {
        // A fresh chunk arrives as it is generated, with no Content-Length.
        read("aaa", lengthKnown = false)
        read("bbb", upTo = AUDIO.size / 2, lengthKnown = false)
        local.refresh()
        assertEquals(setOf("aaa"), local.complete.value)
    }

    @Test
    fun aRemovedChunkIsNoLongerComplete() {
        read("aaa")
        read("bbb")
        local.refresh()
        local.remove("aaa")
        assertEquals(setOf("bbb"), local.complete.value)
        assertEquals(0L, local.cache.getCachedBytes("aaa", 0, AUDIO.size.toLong()))
    }

    @Test
    fun removingSeveralChunksRemovesEachOne() {
        read("aaa")
        read("bbb")
        read("ccc")
        local.refresh()
        local.remove(listOf("aaa", "ccc"))
        assertEquals(setOf("bbb"), local.complete.value)
    }

    @Test
    fun theCompleteSetIsReadFromDiskOnTheFirstRefreshAfterARestart() {
        read("aaa")
        read("bbb", upTo = 10)
        local.release()
        local = LocalAudio(folder.root, MAX_BYTES, database)
        // Creating it reads nothing (it is made on the main thread); the app refreshes it in the background.
        assertEquals(emptySet<String>(), local.complete.value)

        local.refresh()

        assertEquals(setOf("aaa"), local.complete.value)
    }

    @Test
    fun audioPlayedLongestAgoLeavesFirstWhenTheCacheIsFull() {
        local.release()
        local = LocalAudio(folder.newFolder(), maxBytes = AUDIO.size * 2L + 100, database)
        // aaa is played again, so bbb is the oldest when ccc arrives. The evictor orders by last use in
        // milliseconds: space the reads so they never tie.
        listOf("aaa", "bbb", "aaa", "ccc").forEach { hash ->
            read(hash)
            Thread.sleep(5)
        }
        local.refresh()
        assertEquals(setOf("aaa", "ccc"), local.complete.value)
    }

    @Test
    fun audioClearedFromDiskBehindTheAppsBackIsNoLongerLocal() {
        // Android's "Clear cache" deletes the files while the app may still be running.
        read("aaa")
        read("bbb")
        local.forgetMissingFiles()
        assertEquals(setOf("aaa", "bbb"), local.complete.value) // files still there: nothing dropped
        folder.root.listFiles()!!.forEach { it.deleteRecursively() }

        local.forgetMissingFiles()

        assertEquals(emptySet<String>(), local.complete.value)
        assertEquals(emptySet<String>(), local.cache.keys)
    }

    /** The audio without a length up front, like a response streamed as ElevenLabs generates it. */
    private class Streamed(
        private val audio: ByteArrayDataSource = ByteArrayDataSource(AUDIO),
    ) : DataSource by audio {
        override fun open(dataSpec: DataSpec): Long {
            audio.open(dataSpec)
            return C.LENGTH_UNSET.toLong()
        }
    }

    private companion object {
        const val MAX_BYTES = 10L * 1024 * 1024
        val AUDIO = ByteArray(4096) { it.toByte() }
    }
}
