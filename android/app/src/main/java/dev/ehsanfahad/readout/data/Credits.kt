package dev.ehsanfahad.readout.data

// Credit arithmetic for the screens. Estimates are one credit per character (the listed rate for
// eleven_multilingual_v2); what a chunk really cost comes from the server's X-Readout-Credits header
// and is stored on the chunk.

/**
 * The live estimate shown under the text field while typing. It counts the typed text; the manifest
 * counts the spoken text, which text preparation can make longer (numbers read out as words).
 */
fun estimateCredits(text: String): Int = text.trim().length

/**
 * Chunks marked not fetched whose audio is on the phone anyway ([local]): after a re-post the server's status
 * comes back for every chunk, but these play from the phone without a request. Hash to its estimate.
 */
fun DocumentWithChunks.notFetchedOnPhone(local: Set<String>): Map<String, Int> =
    chunks.filter { it.status == ChunkStatus.NOT_FETCHED && it.hash in local }.associate { it.hash to it.chars }

private fun DocumentWithChunks.toGenerate(local: Set<String>) =
    chunks.filter { it.status == ChunkStatus.NOT_FETCHED && it.hash !in local }

// A chunk repeated in a document (same hash) is generated once: the next play finds it cached.
private fun DocumentWithChunks.toGenerateOnce(local: Set<String>) = toGenerate(local).distinctBy { it.hash }

/** The chunks Play all's consent counts, by hash: the only ones it may have generated. */
fun DocumentWithChunks.needsGenerating(local: Set<String>): Set<String> =
    toGenerateOnce(local).mapTo(mutableSetOf()) { it.hash }

/** What playing the whole document could still cost: the chunks not yet generated and not on the phone. */
fun DocumentWithChunks.uncachedCredits(local: Set<String>): Int = toGenerateOnce(local).sumOf { it.chars }

/**
 * What ElevenLabs actually charged for this document's chunks, including ones the server has since forgotten.
 * A charge is recorded on every row with the chunk's hash, so a chunk repeated in the document counts once.
 */
val DocumentWithChunks.spentCredits: Int
    get() = chunks.distinctBy { it.hash }.sumOf { it.credits }

/** What Play all asks the user to confirm: [chunks] not yet generated, about [credits] credits. */
data class Consent(
    val chunks: Int,
    val credits: Int,
)

/** The confirmation Play all needs first, or null when every chunk is already free to play. */
fun DocumentWithChunks.consentForPlayAll(local: Set<String>): Consent? {
    val unpaid = toGenerateOnce(local)
    return if (unpaid.isEmpty()) null else Consent(unpaid.size, unpaid.sumOf { it.chars })
}

/**
 * What going on after a re-post would cost: the re-post is free, but a chunk the server lost must be generated
 * again, which the listener hasn't agreed to. For one chunk ([onlyChunk]), its estimate if it needs generating;
 * for Play all, the same confirmation Play all asks. Null when playback can go on for free.
 */
fun DocumentWithChunks.costAfterRepost(
    onlyChunk: Int?,
    local: Set<String>,
): Consent? {
    if (onlyChunk == null) return consentForPlayAll(local)
    val chunk = toGenerate(local).find { it.index == onlyChunk } ?: return null
    return Consent(chunks = 1, credits = chunk.chars)
}

/**
 * The status line under a chunk row: where its audio is, what it cost and its length. [local] is whether
 * the phone holds its whole audio, read from the cache rather than stored, since the cache can be cleared.
 */
fun Chunk.statusLine(local: Boolean): String =
    when {
        local -> "Cached locally · $credits cr · $chars ch"

        // One credit per character, so the estimate already says how long it is.
        status == ChunkStatus.NOT_FETCHED -> "Not fetched · ~$chars cr"

        else -> "Cached in server · $credits cr · $chars ch"
    }
