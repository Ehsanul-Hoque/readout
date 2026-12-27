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
        hash: String = "hash$index",
    ) = Chunk(1, index, hash, "source", "spoken", chars, status, credits)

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
        assertEquals(737, mixed.uncachedCredits(emptySet()))
    }

    @Test
    fun spentIsEverythingElevenLabsChargedEvenForChunksTheServerHasSinceForgotten() {
        assertEquals(152, mixed.spentCredits)
    }

    @Test
    fun playAllAsksFirstWhenSomeChunksAreNotGenerated() {
        assertEquals(Consent(chunks = 2, credits = 737), mixed.consentForPlayAll(emptySet()))
    }

    @Test
    fun playAllNeedsNoConfirmationWhenEveryChunkIsFree() {
        val free = document(chunk(0, 465, ChunkStatus.CACHED), chunk(1, 253, ChunkStatus.FRESH, credits = 102))
        assertNull(free.consentForPlayAll(emptySet()))
    }

    @Test
    fun afterARepostPlayAllGoesOnOnlyWhenNothingNeedsGenerating() {
        assertEquals(Consent(chunks = 2, credits = 737), mixed.costAfterRepost(onlyChunk = null, emptySet()))
        val free = document(chunk(0, 465, ChunkStatus.CACHED), chunk(1, 253, ChunkStatus.FRESH, credits = 102))
        assertNull(free.costAfterRepost(onlyChunk = null, emptySet()))
    }

    @Test
    fun afterARepostOneChunkGoesOnOnlyWhenThatChunkIsFree() {
        assertEquals(Consent(chunks = 1, credits = 437), mixed.costAfterRepost(onlyChunk = 2, emptySet()))
        // Chunk 0 is cached; chunks 2 and 3 still need generating, but they are not being played.
        assertNull(mixed.costAfterRepost(onlyChunk = 0, emptySet()))
    }

    @Test
    fun chunksMarkedNotFetchedButOnThePhoneCostNothingToPlay() {
        // After a re-post: chunk 2 is marked not fetched again, but the phone still holds its audio.
        val local = setOf("hash2")
        assertEquals(mapOf("hash2" to 437), mixed.notFetchedOnPhone(local))
        assertEquals(300, mixed.uncachedCredits(local))
        assertEquals(Consent(chunks = 1, credits = 300), mixed.consentForPlayAll(local))
        assertEquals(Consent(chunks = 1, credits = 300), mixed.costAfterRepost(onlyChunk = null, local))
        assertNull(mixed.costAfterRepost(onlyChunk = 2, local))
        // A local chunk that isn't marked not fetched is no exception: it was never counted.
        assertEquals(emptyMap<String, Int>(), mixed.notFetchedOnPhone(setOf("hash0")))
    }

    @Test
    fun playAllNeedsNoConfirmationWhenEveryUnfetchedChunkIsOnThePhone() {
        assertNull(mixed.consentForPlayAll(setOf("hash2", "hash3")))
    }

    @Test
    fun aChunkRepeatedInADocumentIsCountedOnceSinceItIsGeneratedOnce() {
        val repeated =
            document(
                chunk(0, 300, ChunkStatus.NOT_FETCHED, hash = "same"),
                chunk(1, 300, ChunkStatus.NOT_FETCHED), // another chunk of the same size counts too
                chunk(2, 300, ChunkStatus.NOT_FETCHED, hash = "same"),
                chunk(3, 100, ChunkStatus.CACHED),
            )
        assertEquals(600, repeated.uncachedCredits(emptySet()))
        assertEquals(Consent(chunks = 2, credits = 600), repeated.consentForPlayAll(emptySet()))
        assertEquals(Consent(chunks = 2, credits = 600), repeated.costAfterRepost(onlyChunk = null, emptySet()))
        // Playing just the repeat still costs its own estimate.
        assertEquals(Consent(chunks = 1, credits = 300), repeated.costAfterRepost(onlyChunk = 2, emptySet()))
    }

    @Test
    fun spentCountsARepeatedChunkOnce() {
        val repeated =
            document(
                chunk(0, 300, ChunkStatus.FRESH, credits = 120, hash = "same"),
                chunk(1, 300, ChunkStatus.FRESH, credits = 120), // another chunk that cost the same counts too
                chunk(2, 300, ChunkStatus.FRESH, credits = 120, hash = "same"),
            )
        assertEquals(240, repeated.spentCredits)
    }

    @Test
    fun theConsentCoversOnlyTheChunksItCounted() {
        // Chunk 2 is on the phone, so not counted; chunk 3 is: only it may be generated.
        assertEquals(setOf("hash3"), mixed.needsGenerating(setOf("hash2")))
        assertEquals(setOf("hash2", "hash3"), mixed.needsGenerating(emptySet()))
    }
}
