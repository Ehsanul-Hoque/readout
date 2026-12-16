package dev.ehsanfahad.readout

import org.junit.Assert.assertEquals
import org.junit.Test

// Checks only a value from the build file, but it stays: it is the fixture that proves the mutation
// script works (.claude/features/android-app/mutations/TASK-003.json).
class BuildConfigTest {
    @Test
    fun debugBuildTalksToTheLocalBackend() {
        assertEquals("http://localhost:8000", BuildConfig.BASE_URL)
    }
}
