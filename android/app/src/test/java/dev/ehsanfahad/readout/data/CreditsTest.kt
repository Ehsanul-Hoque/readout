package dev.ehsanfahad.readout.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CreditsTest {
    private fun chunk(
        index: Int,
        chars: Int,
        status: ChunkStatus,
        credits: Int = 0,
    ) = Chunk(1, index, "hash$index", "source", "spoken", chars, status, credits)

    private fun document(vararg chunks: Chunk) =
        DocumentWithChunks(
            Document(1, "Doc", "text", "voice", "rules", "rules-1", "model", 0, 0),
            chunks.toList(),
        )

    private val mixed =
        document(
            chunk(0, 465, ChunkStatus.CACHED),
            chunk(1, 253, ChunkStatus.FRESH, credits = 102),
            chunk(2, 437, ChunkStatus.NOT_FETCHED),
            chunk(3, 300, ChunkStatus.NOT_FETCHED, credits = 50),
        )

    @Test
    fun aChunkSaysWhereItsAudioIsWhatItCostAndItsLength() {
        val fresh = chunk(0, 266, ChunkStatus.FRESH, credits = 102)
        val cached = chunk(1, 465, ChunkStatus.CACHED)
        assertEquals("Cached locally · 102 cr · 266 ch", fresh.statusLine(local = true))
        assertEquals("Cached locally · 0 cr · 465 ch", cached.statusLine(local = true))
        assertEquals("Cached in server · 102 cr · 266 ch", fresh.statusLine(local = false))
        assertEquals("Cached in server · 0 cr · 465 ch", cached.statusLine(local = false))
        // Marked not fetched again by a re-post after the server forgot it, yet still on the phone.
        assertEquals("Cached locally · 50 cr · 300 ch", chunk(3, 300, ChunkStatus.NOT_FETCHED, 50).statusLine(true))
    }

    @Test
    fun aChunkNotFetchedShowsItsEstimateAsItsLength() {
        // One credit per character, so the estimate already says how long it is.
        assertEquals("Not fetched · ~437 cr", chunk(2, 437, ChunkStatus.NOT_FETCHED).statusLine(local = false))
    }

    @Test
    fun typedTextIsEstimatedAtOneCreditPerCharacterIgnoringOuterSpace() {
        assertEquals(11, estimateCredits("  Hello there \n"))
        assertEquals(0, estimateCredits("   "))
    }

    @Test
    fun onlyChunksNotYetGeneratedCountTowardsWhatPlayingCouldCost() {
        assertEquals(737, mixed.uncachedCredits)
    }

    @Test
    fun spentIsEverythingElevenLabsChargedEvenForChunksTheServerHasSinceForgotten() {
        assertEquals(152, mixed.spentCredits)
    }

    @Test
    fun playAllAsksFirstWhenSomeChunksAreNotGenerated() {
        assertEquals(Consent(chunks = 2, credits = 737), mixed.consentForPlayAll())
    }

    @Test
    fun playAllNeedsNoConfirmationWhenEveryChunkIsFree() {
        val free = document(chunk(0, 465, ChunkStatus.CACHED), chunk(1, 253, ChunkStatus.FRESH, credits = 102))
        assertNull(free.consentForPlayAll())
    }

    @Test
    fun afterARepostPlayAllGoesOnOnlyWhenNothingNeedsGenerating() {
        assertEquals(Consent(chunks = 2, credits = 737), mixed.costAfterRepost(onlyChunk = null))
        val free = document(chunk(0, 465, ChunkStatus.CACHED), chunk(1, 253, ChunkStatus.FRESH, credits = 102))
        assertNull(free.costAfterRepost(onlyChunk = null))
    }

    @Test
    fun afterARepostOneChunkGoesOnOnlyWhenThatChunkIsFree() {
        assertEquals(Consent(chunks = 1, credits = 437), mixed.costAfterRepost(onlyChunk = 2))
        // Chunk 0 is cached; chunks 2 and 3 still need generating, but they are not being played.
        assertNull(mixed.costAfterRepost(onlyChunk = 0))
    }
}
