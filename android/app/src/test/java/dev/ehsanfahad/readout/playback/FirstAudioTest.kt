package dev.ehsanfahad.readout.playback

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FirstAudioTest {
    private var clock = 0L
    private val firstAudio = FirstAudio { clock }

    @Test
    fun aReadingRunsFromTheTapToTheFirstAudioTaggedByTheFirstChunk() {
        clock = 1_000
        firstAudio.tapped()
        firstAudio.served("miss")
        firstAudio.served("hit") // the next chunk, fetched ahead: not what the listener waited for
        clock = 2_240

        assertEquals(FirstAudioReading(1_240, hit = false), firstAudio.audioStarted())
    }

    @Test
    fun aCacheHitIsTaggedAsOne() {
        firstAudio.tapped()
        firstAudio.served("hit")
        clock = 310

        assertEquals(FirstAudioReading(310, hit = true), firstAudio.audioStarted())
    }

    @Test
    fun eachTapGivesOneReading() {
        firstAudio.tapped()
        firstAudio.served("hit")
        firstAudio.audioStarted()

        // Resuming after a pause starts audio again without a tap that loaded anything.
        assertNull(firstAudio.audioStarted())
    }

    @Test
    fun noTapOrACancelledTapGivesNoReading() {
        assertNull(firstAudio.audioStarted())

        firstAudio.tapped()
        firstAudio.served("miss")
        firstAudio.cancel()
        assertNull(firstAudio.audioStarted())
    }

    @Test
    fun aResponseBeforeTheTapDoesNotTagIt() {
        firstAudio.served("hit") // the end of the previous play
        firstAudio.tapped()
        firstAudio.served("miss")

        assertEquals(false, firstAudio.audioStarted()?.hit)
    }
}
