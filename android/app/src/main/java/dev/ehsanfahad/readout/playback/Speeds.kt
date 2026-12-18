package dev.ehsanfahad.readout.playback

/** Playback speeds. Speed is applied by the player alone: nothing is sent to ElevenLabs or generated again. */
object Speeds {
    val ALL = listOf(0.5f, 0.75f, 1f, 1.25f, 1.5f, 2f)

    /** The speed after [current], for the notification's speed button: wraps from the fastest to the slowest. */
    fun next(current: Float): Float = ALL.firstOrNull { it > current } ?: ALL.first()

    fun label(speed: Float) = "${speed.toString().removeSuffix(".0")}×"
}
