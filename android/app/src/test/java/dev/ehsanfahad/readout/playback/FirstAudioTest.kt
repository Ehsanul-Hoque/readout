package dev.ehsanfahad.readout.playback

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FirstAudioTest {
    private var clock = 0L
    private val firstAudio = FirstAudio { clock }

    @Test
    fun aReadingRunsFromTheTapToTheFirstAudioTaggedByTheChunkThatStarted() {
        clock = 1_000
        firstAudio.tapped()
        firstAudio.served("one", "miss")
        firstAudio.served("two", "hit") // the next chunk, fetched ahead: not what the listener waited for
        clock = 2_240

        assertEquals(FirstAudioReading(1_240, FirstChunk.FRESH), firstAudio.audioStarted("one"))
    }

    @Test
    fun aCacheHitOnTheServerIsTaggedAsOne() {
        firstAudio.tapped()
        firstAudio.served("one", "hit")
        clock = 310

        assertEquals(FirstAudioReading(310, FirstChunk.SERVER), firstAudio.audioStarted("one"))
    }

    @Test
    fun aChunkTheServerNeverAnsweredForCameFromThePhone() {
        firstAudio.tapped()
        // Read from the phone; the player already fetched the next chunk before audio started.
        firstAudio.served("two", "hit")
        clock = 40

        assertEquals(FirstAudioReading(40, FirstChunk.PHONE), firstAudio.audioStarted("one"))
    }

    @Test
    fun aResponseWithoutACacheHeaderIsNoPhoneHit() {
        firstAudio.tapped()
        firstAudio.served("one", null)

        assertEquals(FirstChunk.FRESH, firstAudio.audioStarted("one")?.from)
    }

    @Test
    fun eachTapGivesOneReading() {
        firstAudio.tapped()
        firstAudio.served("one", "hit")
        firstAudio.audioStarted("one")

        // Resuming after a pause starts audio again without a tap that loaded anything.
        assertNull(firstAudio.audioStarted("one"))
    }

    @Test
    fun noTapOrACancelledTapGivesNoReading() {
        assertNull(firstAudio.audioStarted("one"))

        firstAudio.tapped()
        firstAudio.served("one", "miss")
        firstAudio.cancel()
        assertNull(firstAudio.audioStarted("one"))
    }

    @Test
    fun aResponseBeforeTheTapDoesNotTagIt() {
        // The first play downloaded the chunk; the replay reads it from the phone.
        firstAudio.tapped()
        firstAudio.served("one", "miss")
        firstAudio.audioStarted("one")
        firstAudio.tapped()

        assertEquals(FirstChunk.PHONE, firstAudio.audioStarted("one")?.from)
    }
}
