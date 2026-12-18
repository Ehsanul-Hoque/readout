package dev.ehsanfahad.readout.playback

import dev.ehsanfahad.readout.data.Chunk
import dev.ehsanfahad.readout.data.ChunkStatus
import dev.ehsanfahad.readout.data.Document
import dev.ehsanfahad.readout.data.DocumentWithChunks
import dev.ehsanfahad.readout.data.VoiceDto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

// Robolectric: a MediaItem's URI is an android.net.Uri.
@RunWith(RobolectricTestRunner::class)
class QueueTest {
    private val base = "http://localhost:8000"

    private fun document(
        resumeIndex: Int,
        resumePositionMs: Long,
    ) = DocumentWithChunks(
        Document(7, "Doc", "text", "voice", "rules", "rules-1", "model", 0, 0, resumeIndex, resumePositionMs),
        // Out of order, as a Room relation may return them.
        listOf(2, 0, 1).map { Chunk(7, it, "hash$it", "source", "spoken", 10, ChunkStatus.CACHED) },
    )

    private val Queue.ids get() = items.map { it.mediaId }
    private val Queue.urls get() = items.map { it.localConfiguration?.uri.toString() }

    @Test
    fun playAllQueuesEveryChunkInOrderFromTheResumePoint() {
        val queue = Queue.all(document(resumeIndex = 1, resumePositionMs = 4200), base)
        assertEquals(listOf("7:0", "7:1", "7:2"), queue.ids)
        assertEquals((0..2).map { "$base/v1/chunks/hash$it.mp3" }, queue.urls)
        assertEquals(1, queue.startIndex)
        assertEquals(4200, queue.startPositionMs)
    }

    @Test
    fun playAllStartsOverOnceTheLastChunkHasFinished() {
        // Finishing chunk 2 saves the resume point as chunk 3, which doesn't exist; a position there means nothing.
        val queue = Queue.all(document(resumeIndex = 3, resumePositionMs = 900), base)
        assertEquals(0, queue.startIndex)
        assertEquals(0, queue.startPositionMs)
    }

    @Test
    fun playOneQueuesJustThatChunkFromItsStart() {
        val doc = document(resumeIndex = 1, resumePositionMs = 4200)
        val queue = Queue.one(doc, doc.chunks.first { it.index == 2 }, base)
        assertEquals(listOf("7:2"), queue.ids)
        assertEquals(listOf("$base/v1/chunks/hash2.mp3"), queue.urls)
        assertEquals(0, queue.startIndex)
        assertEquals(0, queue.startPositionMs)
    }

    @Test
    fun aStoppedChunkResumesWhereItStands() {
        assertEquals(1 to 4200L, ChunkRef(7, 1).resumePoint(ended = false, positionMs = 4200))
    }

    @Test
    fun aFinishedChunkResumesAtTheNextOneAndTheLastStartsTheDocumentOver() {
        assertEquals(2 to 0L, ChunkRef(7, 1).resumePoint(ended = true, positionMs = 1044))

        val (index, positionMs) = ChunkRef(7, 2).resumePoint(ended = true, positionMs = 1044)
        val queue = Queue.all(document(index, positionMs), base)
        assertEquals(0 to 0L, queue.startIndex to queue.startPositionMs)
    }

    @Test
    fun aVoiceSampleIsItsOwnItemAndNoChunk() {
        val voice = VoiceDto("v1", "Daniel", "Steady broadcaster.", "https://storage.example/daniel.mp3")
        val queue = Queue.sample(voice)

        assertEquals(listOf(Queue.sampleId("v1")), queue.ids)
        assertEquals(listOf("https://storage.example/daniel.mp3"), queue.urls)
        assertEquals(
            "Voice sample: Daniel",
            queue.items
                .single()
                .mediaMetadata.title
                .toString(),
        )
        // Not a chunk: no resume point, no re-post, no listen-through log.
        assertNull(ChunkRef.of(queue.ids.single()))
    }

    @Test
    fun aMediaIdLeadsBackToItsChunk() {
        assertEquals(ChunkRef(7, 2), ChunkRef.of(ChunkRef(7, 2).mediaId))
        assertNull(ChunkRef.of(null))
        assertNull(ChunkRef.of("not-a-chunk"))
        assertNull(ChunkRef.of("abc:2"))
    }
}
