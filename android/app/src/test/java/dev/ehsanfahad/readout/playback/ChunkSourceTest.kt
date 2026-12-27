package dev.ehsanfahad.readout.playback

import android.net.Uri
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.database.StandaloneDatabaseProvider
import androidx.media3.datasource.DataSpec
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.source.LoadEventInfo
import androidx.media3.exoplayer.source.MediaLoadData
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy
import androidx.room.Room
import dev.ehsanfahad.readout.data.ApiError
import dev.ehsanfahad.readout.data.Chunk
import dev.ehsanfahad.readout.data.ChunkStatus
import dev.ehsanfahad.readout.data.Document
import dev.ehsanfahad.readout.data.KEY_HEADER
import dev.ehsanfahad.readout.data.ReadoutDb
import dev.ehsanfahad.readout.data.Repository
import dev.ehsanfahad.readout.data.createApi
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.SocketEffect
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

/** Chunk downloads through Media3's real OkHttp data source, against a MockWebServer standing in for the backend. */
@androidx.annotation.OptIn(UnstableApi::class)
@RunWith(RobolectricTestRunner::class)
class ChunkSourceTest {
    @get:Rule val folder = TemporaryFolder()
    private val server = MockWebServer()
    private val database = StandaloneDatabaseProvider(RuntimeEnvironment.getApplication())
    private lateinit var local: LocalAudio
    private lateinit var db: ReadoutDb
    private var key: String? = "sk_test_key_0123456789"
    private lateinit var chunks: ChunkSource

    @Before
    fun setUp() {
        server.start()
        // Direct executors and an unconfined scope: a response is recorded before open() returns.
        db =
            Room
                .inMemoryDatabaseBuilder(RuntimeEnvironment.getApplication(), ReadoutDb::class.java)
                .allowMainThreadQueries()
                .setQueryExecutor { it.run() }
                .setTransactionExecutor { it.run() }
                .build()
        local = LocalAudio(folder.root, 10L * 1024 * 1024, database)
        chunks =
            ChunkSource(
                server.url("/").toString(),
                { key },
                repository(),
                CoroutineScope(Dispatchers.Unconfined),
                local,
            )
    }

    private fun repository() = Repository(createApi(server.url("/").toString()) { key }, db.library(), { "install-1" })

    @After
    fun tearDown() {
        db.close()
        local.release()
        database.close()
        server.close()
    }

    private fun library(vararg hashes: String): Long =
        runBlocking {
            db.library().insert(
                Document(
                    title = "Doc",
                    text = "text",
                    voiceId = "voice",
                    variant = "rules",
                    prepVersion = "rules-1",
                    modelId = "m",
                    estimatedCredits = 0,
                    createdAt = 0,
                ),
                hashes.mapIndexed { i, hash -> Chunk(0, i, hash, "source", "spoken", 100, ChunkStatus.NOT_FETCHED) },
            )
        }

    /** Opens the chunk as the player would; an error status throws, as it does for the player. */
    private fun open(hash: String) {
        val source = chunks.dataSourceFactory().createDataSource()
        try {
            source.open(DataSpec(Uri.parse(server.url("/v1/chunks/$hash.mp3").toString())))
        } catch (_: HttpDataSource.InvalidResponseCodeException) {
        } finally {
            source.close()
        }
    }

    /**
     * Reads a URL's audio as the player does, stopping after [upTo] bytes (all by default); what was read.
     * A failed read throws, as it does for the player.
     */
    private fun read(
        url: String,
        upTo: Int = Int.MAX_VALUE,
    ): ByteArray {
        val source = chunks.dataSourceFactory().createDataSource()
        val out = java.io.ByteArrayOutputStream()
        try {
            source.open(playerSpec(url))
            val buffer = ByteArray(512)
            while (out.size() < upTo) {
                val n = source.read(buffer, 0, minOf(buffer.size, upTo - out.size()))
                if (n < 0) break
                out.write(buffer, 0, n)
            }
        } finally {
            source.close()
        }
        return out.toByteArray()
    }

    /** A request as the player's progressive loader makes it, with its cache flags. */
    private fun playerSpec(url: String) =
        DataSpec
            .Builder()
            .setUri(url)
            .setFlags(DataSpec.FLAG_DONT_CACHE_IF_LENGTH_UNKNOWN or DataSpec.FLAG_ALLOW_CACHE_FRAGMENTATION)
            .build()

    private fun chunkUrl(hash: String) = server.url("/v1/chunks/$hash.mp3").toString()

    private fun stored(id: Long) =
        runBlocking {
            db
                .library()
                .document(id)!!
                .sortedChunks
                .map { it.status to it.credits }
        }

    /** A fresh chunk as the server streams it while ElevenLabs generates: chunked, no Content-Length. */
    private fun answerFresh(credits: Int) =
        server.enqueue(
            MockResponse
                .Builder()
                .addHeader("X-Readout-Cache", "miss")
                .addHeader("X-Readout-Credits", "$credits")
                .chunkedBody(okio.Buffer().write(AUDIO), 700)
                .build(),
        )

    private fun answer(
        status: Int,
        vararg headers: Pair<String, String>,
    ) = server.enqueue(
        MockResponse
            .Builder()
            .code(status)
            .apply {
                headers.forEach { (k, v) ->
                    addHeader(k, v)
                }
            }.body("mp3")
            .build(),
    )

    @Test
    fun aChunkPlayedOnceReplaysFromThePhoneWithoutCountingItsCreditsAgain() {
        val id = library("aaaa")
        answerFresh(credits = 253)

        repeat(3) { assertEquals(AUDIO.toList(), read(chunkUrl("aaaa")).toList()) }

        assertEquals(1, server.requestCount)
        assertEquals(listOf(ChunkStatus.FRESH to 253), stored(id))
        assertEquals(setOf("aaaa"), local.complete.value)
    }

    @Test
    fun aChunkStoppedPartWayFinishesWithARangeRequestAndKeepsItsCredits() {
        val id = library("aaaa")
        answerFresh(credits = 253)
        read(chunkUrl("aaaa"), upTo = 1000)
        assertEquals(emptySet<String>(), local.complete.value)
        // The server stored the generation, so the rest is a hit, sent as a range.
        server.enqueue(
            MockResponse
                .Builder()
                .code(206)
                .addHeader("X-Readout-Cache", "hit")
                .addHeader("X-Readout-Credits", "0")
                .addHeader("Content-Range", "bytes 1000-${AUDIO.size - 1}/${AUDIO.size}")
                .body(okio.Buffer().write(AUDIO, 1000, AUDIO.size - 1000))
                .build(),
        )

        assertEquals(AUDIO.toList(), read(chunkUrl("aaaa")).toList())

        server.takeRequest(5, TimeUnit.SECONDS)
        assertEquals("bytes=1000-", server.takeRequest(5, TimeUnit.SECONDS)!!.headers["Range"])
        assertEquals(listOf(ChunkStatus.FRESH to 253), stored(id))
        assertEquals(setOf("aaaa"), local.complete.value)
    }

    @Test
    fun aChunkStoppedPartWayWhileStillGeneratingFinishesFromTheSameStreamWithoutCountingCreditsAgain() {
        val id = library("aaaa")
        answerFresh(credits = 253)
        read(chunkUrl("aaaa"), upTo = 1000)
        // Still generating: the server joins the request to the running generation, from its start, ignoring the
        // range, and charges the joiner nothing.
        answerFresh(credits = 0)

        assertEquals(AUDIO.toList(), read(chunkUrl("aaaa")).toList())

        assertEquals(listOf(ChunkStatus.FRESH to 253), stored(id))
        assertEquals(setOf("aaaa"), local.complete.value)
    }

    @Test
    fun aChunkWhoseDownloadFailsLeavesNothingOnThePhone() {
        library("aaaa")
        server.enqueue(
            MockResponse
                .Builder()
                .addHeader("X-Readout-Cache", "miss")
                .addHeader("X-Readout-Credits", "253")
                .chunkedBody(okio.Buffer().write(AUDIO), 700)
                .onResponseBody(SocketEffect.ShutdownConnection)
                .build(),
        )
        try {
            read(chunkUrl("aaaa"))
        } catch (_: IOException) {
        }
        answerFresh(credits = 253)

        // Audio generated again may differ: it must not be joined onto the failed attempt's bytes.
        assertEquals(AUDIO.toList(), read(chunkUrl("aaaa")).toList())
        server.takeRequest(5, TimeUnit.SECONDS)
        assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers["Range"])
    }

    @Test
    fun aFailedLoadDoesNotSpoilTheNextOneOnTheSameSource() {
        // The player reuses one data source for a media item's loads: a retry after an error must still be kept.
        library("aaaa")
        answer(402)
        answerFresh(credits = 253)
        val source = chunks.dataSourceFactory().createDataSource()
        val spec = playerSpec(chunkUrl("aaaa"))
        try {
            source.open(spec)
        } catch (_: HttpDataSource.InvalidResponseCodeException) {
        } finally {
            source.close()
        }

        source.open(spec)
        val buffer = ByteArray(512)
        while (source.read(buffer, 0, buffer.size) >= 0) Unit
        source.close()

        assertEquals(setOf("aaaa"), local.complete.value)
    }

    @Test
    fun aFailedReadOfAChunkAlreadyOnThePhoneKeepsIt() {
        // E.g. a skip that interrupts reading the phone's copy: only partial bytes are ever dropped.
        library("aaaa")
        answerFresh(credits = 253)
        read(chunkUrl("aaaa"))
        val source = chunks.dataSourceFactory().createDataSource()
        val pastTheEnd =
            playerSpec(chunkUrl("aaaa"))
                .buildUpon()
                .setPosition(AUDIO.size + 100L)
                .build()
        try {
            source.open(pastTheEnd)
        } catch (_: IOException) {
        } finally {
            source.close()
        }

        assertEquals(setOf("aaaa"), local.complete.value)
        assertEquals(1, server.requestCount)
    }

    @Test
    fun aChunkThatLeftThePhoneAfterTheConsentSkippedItIsRefusedWithoutARequest() {
        // After a re-post the chunk is marked not fetched; Play all didn't count it because it was local.
        library("aaaa")
        chunks.consented(emptySet(), mapOf("aaaa" to 237))

        try {
            read(chunkUrl("aaaa"))
            fail("expected the chunk to be refused")
        } catch (_: ChunkSource.NotOnPhone) {
        }

        assertEquals(0, server.requestCount)
        assertEquals("No longer on this phone. Play again to generate it (~237 credits).", chunks.error.value)

        // A play that doesn't skip it (a single chunk's tap is its own consent) loads it as usual.
        chunks.consented(setOf("aaaa"))
        answerFresh(credits = 253)
        assertEquals(AUDIO.toList(), read(chunkUrl("aaaa")).toList())
    }

    @Test
    fun aChunkExpectedOnThePhoneAndStillThereReadsFromIt() {
        library("aaaa")
        answerFresh(credits = 253)
        read(chunkUrl("aaaa"))
        chunks.consented(emptySet(), mapOf("aaaa" to 237))

        assertEquals(AUDIO.toList(), read(chunkUrl("aaaa")).toList())
        assertEquals(1, server.requestCount)
    }

    @Test
    fun aChunkWhoseFilesWereClearedIsRefusedEvenBeforeTheLibraryNotices() {
        // Android's Clear cache while the app runs: the local set still lists it until the next sweep.
        library("aaaa")
        answerFresh(credits = 253)
        read(chunkUrl("aaaa"))
        folder.root
            .walkBottomUp()
            .filter { it.isFile && !it.name.endsWith(".uid") }
            .forEach { it.delete() }
        chunks.consented(emptySet(), mapOf("aaaa" to 237))

        try {
            read(chunkUrl("aaaa"))
            fail("expected the chunk to be refused")
        } catch (_: ChunkSource.NotOnPhone) {
        }
        assertEquals(1, server.requestCount)
    }

    @Test
    fun onlyChunksTheConsentCoveredMayBeGenerated() {
        // Every other chunk is asked for as cached only: if the server lost its audio, it answers 404, not a charge.
        library("aaaa", "bbbb")
        chunks.consented(mayGenerate = setOf("aaaa"))
        answerFresh(credits = 253)
        answer(404)

        read(chunkUrl("aaaa"))
        try {
            read(chunkUrl("bbbb"))
        } catch (_: HttpDataSource.InvalidResponseCodeException) {
        }

        assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers["X-Readout-Cached-Only"])
        assertEquals("1", server.takeRequest(5, TimeUnit.SECONDS)!!.headers["X-Readout-Cached-Only"])
    }

    @Test
    fun aVoiceSampleIsNeverAskedForAsCachedOnly() {
        answer(200)
        read(server.url("/voices/preview.mp3").toString())
        assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers["X-Readout-Cached-Only"])
    }

    @Test
    fun aVoiceSampleIsNotKeptOnThePhone() {
        answer(200)
        answer(200)

        read(server.url("/voices/preview.mp3").toString())
        read(server.url("/voices/preview.mp3").toString())

        assertEquals(2, server.requestCount)
        assertEquals(emptySet<String>(), local.complete.value)
    }

    @Test
    fun aMissAndAHitAreRecordedForTheChunkInTheUrlWithTheKeySent() {
        val id = library("aaaa", "bbbb")
        answer(200, "X-Readout-Cache" to "miss", "X-Readout-Credits" to "253")
        answer(200, "X-Readout-Cache" to "hit", "X-Readout-Credits" to "0")

        open("aaaa")
        open("bbbb")

        val stored = runBlocking { db.library().document(id)!!.sortedChunks }
        assertEquals(listOf(ChunkStatus.FRESH to 253, ChunkStatus.CACHED to 0), stored.map { it.status to it.credits })
        assertEquals("sk_test_key_0123456789", server.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
        assertNull(chunks.error.value)
    }

    @Test
    fun theKeyGoesOnlyToTheReadoutServer() {
        // A queued URL elsewhere (another app could queue one through the media session) gets no key:
        // another port on the same host, and the same port under another host name.
        fun openUrl(url: String) {
            val source = chunks.dataSourceFactory().createDataSource()
            source.open(DataSpec(Uri.parse(url)))
            source.close()
        }
        MockWebServer().use { other ->
            other.start()
            other.enqueue(MockResponse.Builder().body("mp3").build())
            openUrl(other.url("/x.mp3").toString())
            assertNull(other.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
        }
        assertEquals("localhost", server.url("/").host)
        answer(200)
        openUrl("http://127.0.0.1:${server.port}/x.mp3")
        assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
    }

    @Test
    fun aRequestThatIsNoChunkIsNeitherRecordedNorTimed() {
        // A voice sample: whatever its headers say, it is not a chunk the Library or the audio clock knows.
        val served = mutableListOf<String?>()
        chunks =
            ChunkSource(
                server.url("/").toString(),
                { key },
                repository(),
                CoroutineScope(Dispatchers.Unconfined),
                local,
            ) { _, cache ->
                served += cache
            }
        val id = library("preview")
        answer(200, "X-Readout-Cache" to "miss", "X-Readout-Credits" to "253")

        val source = chunks.dataSourceFactory().createDataSource()
        source.open(DataSpec(Uri.parse(server.url("/voices/preview.mp3").toString())))
        source.close()

        assertEquals(emptyList<String?>(), served)
        assertEquals(
            ChunkStatus.NOT_FETCHED,
            runBlocking {
                db
                    .library()
                    .document(id)!!
                    .chunks
                    .single()
                    .status
            },
        )
    }

    @Test
    fun errorStatusesBecomeTheAppsMessages() {
        val cases =
            listOf(
                Triple(402, null, ApiError.OutOfCredits.message),
                Triple(429, "7", "Too many requests; try again in 7 s."),
                Triple(502, null, ApiError.UpstreamFailed.message),
                Triple(401, null, ApiError.KeyRejected.message),
            )
        for ((status, retryAfter, message) in cases) {
            if (retryAfter == null) answer(status) else answer(status, "Retry-After" to retryAfter)
            open("aaaa")
            assertEquals("HTTP $status", message, chunks.error.value)
        }
    }

    @Test
    fun aNotFoundShowsNothingWhileTheServiceRecreatesTheChunk() {
        answer(402)
        open("aaaa")
        answer(404)

        open("aaaa")

        // PlaybackService re-posts the document; it shows a message only if it gives up.
        assertNull(chunks.error.value)
    }

    @Test
    fun aKeyRequiredWithoutAStoredKeyAsksForOne() {
        key = null
        answer(401)

        open("aaaa")

        assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
        assertEquals("Add your ElevenLabs key to generate this chunk.", chunks.error.value)
    }

    @Test
    fun aSuccessClearsTheLastError() {
        answer(402)
        answer(200, "X-Readout-Cache" to "hit")
        open("aaaa")

        open("aaaa")

        assertNull(chunks.error.value)
    }

    @Test
    fun aLoadThePlayerCancelsShowsNoError() {
        // The player cancels a load by interrupting its thread (another chunk tapped, a skip, a delete).
        server.enqueue(
            MockResponse
                .Builder()
                .headersDelay(2, TimeUnit.SECONDS)
                .body("mp3")
                .build(),
        )
        val loader =
            thread {
                try {
                    open("aaaa")
                } catch (_: IOException) {
                }
            }
        Thread.sleep(300)
        loader.interrupt()
        loader.join(5_000)
        Thread.sleep(500) // the cancelled call finishes on OkHttp's thread

        assertNull(chunks.error.value)
    }

    @Test
    fun anUnreachableServerSaysSo() {
        server.close()

        try {
            chunks.dataSourceFactory().createDataSource().open(
                DataSpec(Uri.parse(server.url("/v1/chunks/aaaa.mp3").toString())),
            )
        } catch (_: IOException) {
        }

        assertEquals(ApiError.Unreachable.message, chunks.error.value)
    }

    @Test
    fun anHttpErrorIsNeverRetriedButANetworkErrorIs() {
        val spec = DataSpec(Uri.parse("http://localhost/v1/chunks/aaaa.mp3"))

        fun retryDelay(error: IOException) =
            ChunkSource.NoHttpRetry.getRetryDelayMsFor(
                LoadErrorHandlingPolicy.LoadErrorInfo(
                    LoadEventInfo(0, spec, 0),
                    MediaLoadData(C.DATA_TYPE_MEDIA),
                    error,
                    1,
                ),
            )
        val badGateway =
            HttpDataSource.InvalidResponseCodeException(
                502,
                "Bad Gateway",
                null,
                emptyMap(),
                spec,
                ByteArray(0),
            )

        // A retried 502 would ask ElevenLabs to generate (and charge for) the chunk again.
        assertEquals(C.TIME_UNSET, retryDelay(badGateway))
        assertNotEquals(C.TIME_UNSET, retryDelay(IOException("connection reset")))
        // Retrying a refused chunk can only be refused again: stop at once.
        assertEquals(C.TIME_UNSET, retryDelay(ChunkSource.NotOnPhone()))
    }

    private companion object {
        val AUDIO = ByteArray(4096) { (it % 251).toByte() }
    }
}
