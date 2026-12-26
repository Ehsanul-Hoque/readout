package dev.ehsanfahad.readout.data

import androidx.room.Room
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import java.util.concurrent.TimeUnit

@RunWith(RobolectricTestRunner::class)
class RepositoryTest {
    private val server = MockWebServer()
    private lateinit var db: ReadoutDb
    private var key: String? = "sk_test_key_0123456789"

    @Before
    fun setUp() {
        server.start()
        db =
            Room
                .inMemoryDatabaseBuilder(RuntimeEnvironment.getApplication(), ReadoutDb::class.java)
                .allowMainThreadQueries()
                .build()
    }

    @After
    fun tearDown() {
        db.close()
        server.close()
    }

    private fun repository() =
        Repository(
            api = createApi(server.url("/").toString()) { key },
            dao = db.library(),
            installId = { "install-1" },
            now = { 1_000L },
        )

    private fun manifest(vararg chunks: Pair<String, Boolean>): MockResponse {
        val items =
            chunks.mapIndexed { i, (hash, cached) ->
                """{"index":$i,"hash":"$hash","source_text":"Source $i","spoken_text":"Spoken $i",""" +
                    """"chars":${100 + i},"cached":$cached,"url":"/v1/chunks/$hash.mp3"}"""
            }
        val body =
            """{"prep_version":"rules-1","variant":"rules","model_id":"eleven_multilingual_v2",""" +
                """"estimated_credits":300,"chunks":[${items.joinToString(",")}]}"""
        return MockResponse.Builder().body(body).build()
    }

    @Test
    fun createdDocumentSendsInstallIdAndKeyAndStoresTheManifest() =
        runTest {
            server.enqueue(manifest("aaaa" to true, "bbbb" to false))

            val id = repository().createDocument("\n  The Missing Number  \n\nBody text.", "voice-1")

            val request = server.takeRequest(5, TimeUnit.SECONDS)!!
            assertEquals("/v1/documents", request.url.encodedPath)
            assertEquals("sk_test_key_0123456789", request.headers[KEY_HEADER])
            val body = request.body!!.utf8()
            assertTrue(body, body.contains(""""install_id":"install-1""""))
            assertTrue(body, body.contains(""""voice_id":"voice-1""""))

            val stored = db.library().document(id)!!
            assertEquals("The Missing Number", stored.document.title)
            assertEquals("rules", stored.document.variant)
            assertEquals(300, stored.document.estimatedCredits)
            assertEquals(
                listOf("aaaa" to ChunkStatus.CACHED, "bbbb" to ChunkStatus.NOT_FETCHED),
                stored.sortedChunks.map { it.hash to it.status },
            )
        }

    @Test
    fun aSampleDocumentIsTitledWithItsNumber() =
        runTest {
            server.enqueue(manifest("aaaa" to false))
            server.enqueue(manifest("aaaa" to false))
            val sample = SampleDocuments.text(2)

            val exact = repository().createDocument(sample, "voice-1")
            val edited = repository().createDocument("$sample More.", "voice-1")

            val firstLine = sample.lineSequence().first()
            assertEquals(
                "Sample 2 · $firstLine".take(80),
                db
                    .library()
                    .document(exact)!!
                    .document.title,
            )
            assertEquals(
                firstLine.take(80),
                db
                    .library()
                    .document(edited)!!
                    .document.title,
            )
        }

    @Test
    fun withoutAStoredKeyNoKeyHeaderIsSent() =
        runTest {
            key = null
            server.enqueue(manifest("aaaa" to false))

            repository().createDocument("Text", "voice-1")

            assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
        }

    @Test
    fun aPastedKeyIsSentTrimmedAndOneThatIsNoValidHeaderIsNotSent() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false))
            server.enqueue(manifest("aaaa" to false))

            key = " sk_test_key_0123456789\n"
            repository.createDocument("Text", "voice-1")
            key = "sk_test_kéy_0123456789"
            repository.createDocument("Text", "voice-1")

            assertEquals("sk_test_key_0123456789", server.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
            assertNull(server.takeRequest(5, TimeUnit.SECONDS)!!.headers[KEY_HEADER])
        }

    @Test
    fun chunkResultsUpdateEveryDocumentHoldingTheChunk() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false, "bbbb" to false))
            server.enqueue(manifest("aaaa" to false))
            val first = repository.createDocument("One", "voice-1")
            val second = repository.createDocument("Two", "voice-1")

            repository.recordChunkResult("aaaa", cache = "miss", credits = "253")
            repository.recordChunkResult("bbbb", cache = "hit", credits = "0")

            val one = db.library().document(first)!!.sortedChunks
            assertEquals(ChunkStatus.FRESH to 253, one[0].status to one[0].credits)
            assertEquals(ChunkStatus.CACHED to 0, one[1].status to one[1].credits)
            val two = db.library().document(second)!!.sortedChunks
            assertEquals(ChunkStatus.FRESH to 253, two[0].status to two[0].credits)
        }

    @Test
    fun aChunkRepeatedInADocumentShowsItsCostOnceInSpent() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false, "bbbb" to false, "aaaa" to false))
            val id = repository.createDocument("Doc", "voice-1")

            repository.recordChunkResult("aaaa", cache = "miss", credits = "253") // generated once
            repository.recordChunkResult("aaaa", cache = "hit", credits = "0") // its repeat, served from the cache

            val doc = db.library().document(id)!!
            assertEquals(253, doc.spentCredits)
            // Each row still shows what its chunk cost.
            assertEquals(listOf(253, 0, 253), doc.sortedChunks.map { it.credits })
        }

    @Test
    fun replayingAFreshChunkKeepsWhatItCost() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false))
            val id = repository.createDocument("Doc", "voice-1")

            repository.recordChunkResult("aaaa", cache = "miss", credits = "253")
            repository.recordChunkResult("aaaa", cache = "hit", credits = "0")

            val chunk =
                db
                    .library()
                    .document(id)!!
                    .sortedChunks
                    .single()
            assertEquals(ChunkStatus.FRESH to 253, chunk.status to chunk.credits)
        }

    @Test
    fun aCacheHitAfterARepostKeepsWhatTheChunkCost() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false))
            val id = repository.createDocument("Doc", "voice-1")
            repository.recordChunkResult("aaaa", cache = "miss", credits = "253")
            // The re-post marks the chunk CACHED (the server has it now), keeping the 253 it cost here.
            server.enqueue(manifest("aaaa" to true))
            repository.repost(id)

            repository.recordChunkResult("aaaa", cache = "hit", credits = "0")

            val doc = db.library().document(id)!!
            assertEquals(ChunkStatus.CACHED to 253, doc.chunks.single().let { it.status to it.credits })
            assertEquals(253, doc.spentCredits)
        }

    @Test
    fun generatingAChunkAgainAddsToWhatItCost() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false))
            val id = repository.createDocument("Doc", "voice-1")
            repository.recordChunkResult("aaaa", cache = "miss", credits = "253")
            // The server's copy expired: the re-post reports it not cached, and playing it generates it again.
            server.enqueue(manifest("aaaa" to false))
            repository.repost(id)

            repository.recordChunkResult("aaaa", cache = "miss", credits = "253")

            val doc = db.library().document(id)!!
            assertEquals(ChunkStatus.FRESH to 506, doc.chunks.single().let { it.status to it.credits })
            assertEquals(506, doc.spentCredits)
        }

    /** What the Library shows for a one-chunk document: the chunk's status and credits, spent, and to play. */
    private data class Shown(
        val status: ChunkStatus,
        val credits: Int,
        val spent: Int,
        val toPlay: Int,
    )

    /**
     * One chunk through every transition, in order. Each rule is tested on its own above; this replays them
     * together, because credits were once lost only in sequence (FIX-016). The chunk is 100 characters.
     */
    @Test
    fun aChunksCreditsAreRightThroughItsWholeLifecycle() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false))
            val id = repository.createDocument("Doc", "voice-1")
            val miss: suspend () -> Unit = { repository.recordChunkResult("aaaa", "miss", "253") }
            val hit: suspend () -> Unit = { repository.recordChunkResult("aaaa", "hit", "0") }
            val repostCached: suspend () -> Unit = {
                server.enqueue(manifest("aaaa" to true))
                repository.repost(id)
            }
            val repostExpired: suspend () -> Unit = {
                server.enqueue(manifest("aaaa" to false))
                repository.repost(id)
            }
            val steps: List<Triple<String, suspend () -> Unit, Shown>> =
                listOf(
                    Triple("created", {}, Shown(ChunkStatus.NOT_FETCHED, 0, 0, 100)),
                    Triple("served from cache, generated elsewhere", hit, Shown(ChunkStatus.CACHED, 0, 0, 0)),
                    Triple("re-posted, cache expired", repostExpired, Shown(ChunkStatus.NOT_FETCHED, 0, 0, 100)),
                    Triple("generated", miss, Shown(ChunkStatus.FRESH, 253, 253, 0)),
                    Triple("replayed", hit, Shown(ChunkStatus.FRESH, 253, 253, 0)),
                    Triple("re-posted, still cached", repostCached, Shown(ChunkStatus.CACHED, 253, 253, 0)),
                    Triple("replayed after re-post", hit, Shown(ChunkStatus.CACHED, 253, 253, 0)),
                    Triple("re-posted, expired again", repostExpired, Shown(ChunkStatus.NOT_FETCHED, 253, 253, 100)),
                    Triple("generated again", miss, Shown(ChunkStatus.FRESH, 506, 506, 0)),
                )

            for ((step, action, expected) in steps) {
                action()
                val doc = db.library().document(id)!!
                val chunk = doc.chunks.single()
                assertEquals(
                    step,
                    expected,
                    Shown(chunk.status, chunk.credits, doc.spentCredits, doc.uncachedCredits(emptySet())),
                )
            }
        }

    @Test
    fun repostTakesStatusFromTheServerKeepsCreditsAndMovesTheResumePointInside() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false, "bbbb" to false, "cccc" to false))
            val id = repository.createDocument("Doc", "voice-1")
            repository.recordChunkResult("aaaa", cache = "miss", credits = "100")
            repository.saveResume(id, index = 2, positionMs = 4_000)
            server.takeRequest(5, TimeUnit.SECONDS)!!

            server.enqueue(manifest("aaaa" to false, "dddd" to true))
            repository.repost(id)

            assertTrue(
                server
                    .takeRequest()
                    .body!!
                    .utf8()
                    .contains(""""install_id":"install-1""""),
            )
            val stored = db.library().document(id)!!
            assertEquals(
                listOf(Triple("aaaa", ChunkStatus.NOT_FETCHED, 100), Triple("dddd", ChunkStatus.CACHED, 0)),
                stored.sortedChunks.map { Triple(it.hash, it.status, it.credits) },
            )
            assertEquals(1 to 0L, stored.document.resumeIndex to stored.document.resumePositionMs)
        }

    @Test
    fun deletingADocumentFreesOnlyTheAudioNoOtherDocumentUses() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false, "shared" to false, "bbbb" to false))
            val first = repository.createDocument("First", "voice-1")
            server.enqueue(manifest("shared" to true, "cccc" to false))
            val second = repository.createDocument("Second", "voice-1")

            assertEquals(listOf("aaaa", "bbbb"), repository.delete(first).sorted())
            // Now the last document holding it, the shared chunk goes too.
            assertEquals(listOf("cccc", "shared"), repository.delete(second).sorted())
        }

    @Test
    fun deletingADocumentRemovesItFromTheLibrary() =
        runTest {
            val repository = repository()
            server.enqueue(manifest("aaaa" to false))
            val id = repository.createDocument("Doc", "voice-1")

            repository.delete(id)

            assertEquals(emptyList<DocumentWithChunks>(), repository.library().first())
        }
}
