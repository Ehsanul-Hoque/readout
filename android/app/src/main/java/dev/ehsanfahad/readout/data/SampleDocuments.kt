package dev.ehsanfahad.readout.data

/**
 * Ten sample documents for trying the app. Each is three paragraphs from one pool, and samples share
 * paragraphs, so generating them in order shows some chunks already cached and others costing credits.
 *
 * The server makes one chunk per paragraph and merges a paragraph under 200 spoken characters into its
 * neighbour, so every paragraph here is long enough to stay a chunk of its own. A chunk's cache key ignores
 * the text around it: a shared paragraph replays the same audio in every sample (same voice and variant).
 */
object SampleDocuments {
    internal val PARAGRAPHS =
        listOf(
            "In 1877, Thomas Edison recorded his own voice reciting \"Mary had a little lamb\" on a sheet of " +
                "tinfoil wrapped around a turning cylinder. The phonograph could play the words back only a few " +
                "times before the foil wore out, but it was the first machine to let people hear a recorded voice.",
            "Listening to text frees your eyes and hands. You can follow a long article while cooking, walking " +
                "or waiting for a train, and a good voice carries the rhythm of a sentence. Short paragraphs " +
                "suit listening best, because each one holds a single thought you can replay.",
            "A comfortable reading voice speaks at roughly 150 words a minute, a little slower than everyday " +
                "conversation. At that pace a page of 300 words takes about two minutes. Faster playback saves " +
                "time on familiar material, while slower speeds help with dense or technical text.",
            "# Listening at speed\nMost players change the playback speed without changing the pitch of the " +
                "voice. Readout does this on your phone, so the same audio plays at anywhere from 0.5 to 2 " +
                "times its normal speed without being generated again or spending any more credits.",
            "Three habits make long listening easier:\n" +
                "- pause at the end of a section, not in the middle of a sentence;\n" +
                "- replay a paragraph that slipped past you instead of pushing on;\n" +
                "- keep the speed where you could still repeat the last sentence aloud.",
            "Readout's source code is public at https://github.com/Ehsanul-Hoque/readout, with a README for " +
                "the Android app and one for the server. The \"rules\" variant reads a link like that as its " +
                "domain name, while the \"api\" variant leaves it to ElevenLabs to decide how to say it.",
            "Email addresses are awkward to read aloud. Written as listener@example.com, an address needs its " +
                "at sign and its dots spoken, or it turns into one strange word. Text preparation is the step " +
                "that decides how symbols like these should sound before any audio is made.",
            "A CD stores sound as 44,100 measurements per second, each one a 16-bit number for the left channel " +
                "and another for the right. That adds up to about 1.4 million bits for every second of music, " +
                "which is why compressed formats such as MP3 became so popular for sharing audio.",
            "One evening in 1938, a radio play of **The War of the Worlds** told its story as a series of " +
                "breaking news bulletins. Newspapers reported widespread panic the next day, although historians " +
                "now think far fewer listeners were fooled than the headlines claimed.",
            "Sound travels through air at about 343 metres per second at 20 degrees Celsius, roughly a kilometre " +
                "in three seconds. That is why you can tell how far away a storm is by counting the seconds " +
                "between the flash of lightning and the thunder that follows it.",
            "The word podcast was first suggested in 2004, joining iPod and broadcast. Shows had been shared as " +
                "audio files before then, but the name stuck, and spoken audio that you choose and play whenever " +
                "you like has kept growing ever since, alongside the audiobook.",
            "Recorded books for blind readers date back to the 1930s, when whole novels were pressed onto sets " +
                "of records. Talking books showed early on that a good narrator matters: a steady voice and " +
                "natural pauses make hours of listening much less tiring.",
            "Code is hard to listen to, so a code block is replaced by a short note, and a short name such as " +
                "`play_all()` or `MAX_CHUNK_CHARS` is read as plain words instead of symbol by symbol, much " +
                "closer to how a developer would say it out loud to a colleague.",
            "Human hearing covers roughly 20 to 20,000 hertz, though the top of that range falls steadily with " +
                "age. Speech sits mostly between a few hundred and a few thousand hertz, which is why a voice " +
                "stays clear even through a small phone speaker with no deep bass.",
            "In 1931, the engineer Alan Blumlein applied for a patent on a way of recording sound on two channels, " +
                "so that a voice could seem to come from the left, the right or anywhere in between. Stereo took " +
                "decades to reach most homes, but nearly every recording made today relies on the idea.",
        )

    /** Which paragraphs make up each sample, in order: every sample after the first reuses earlier ones. */
    internal val PLAN =
        listOf(
            listOf(0, 1, 2),
            listOf(1, 3, 4),
            listOf(2, 4, 5),
            listOf(0, 6, 7),
            listOf(7, 3, 8),
            listOf(5, 9, 10),
            listOf(6, 10, 11),
            listOf(8, 11, 12),
            listOf(9, 12, 13),
            listOf(11, 13, 14),
        )

    val COUNT = PLAN.size

    /** Sample [number] (1 to [COUNT]) as one text, paragraphs separated by blank lines. */
    fun text(number: Int): String = PLAN[number - 1].joinToString("\n\n") { PARAGRAPHS[it] }

    /** The sample after [number], wrapping from the last to the first. */
    fun next(number: Int): Int = number % COUNT + 1

    /** Which sample [text] is, or null when it is not exactly one of them (an edited sample is a plain document). */
    fun numberOf(text: String): Int? = (1..COUNT).firstOrNull { text == text(it) }
}
