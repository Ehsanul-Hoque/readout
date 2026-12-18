package dev.ehsanfahad.readout.playback

import org.junit.Assert.assertEquals
import org.junit.Test

class SpeedsTest {
    @Test
    fun theNextSpeedIsTheNextOneUpAndWrapsAfterTheFastest() {
        assertEquals(1.25f, Speeds.next(1f))
        assertEquals(0.75f, Speeds.next(0.5f))
        assertEquals(0.5f, Speeds.next(2f))
    }

    @Test
    fun aSpeedOffTheListMovesToTheNextOneUp() {
        // A speed saved by an older version, or anything else not on the list.
        assertEquals(1f, Speeds.next(0.8f))
        assertEquals(0.5f, Speeds.next(3f))
    }

    @Test
    fun labelsDropATrailingZero() {
        assertEquals("1×", Speeds.label(1f))
        assertEquals("0.75×", Speeds.label(0.75f))
    }
}
