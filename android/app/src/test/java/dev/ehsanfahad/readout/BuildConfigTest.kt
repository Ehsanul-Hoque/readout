package dev.ehsanfahad.readout

import org.junit.Assert.assertEquals
import org.junit.Test

class BuildConfigTest {
    @Test
    fun debugBuildTalksToTheLocalBackend() {
        assertEquals("http://localhost:8000", BuildConfig.BASE_URL)
    }
}
