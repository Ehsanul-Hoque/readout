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
}
