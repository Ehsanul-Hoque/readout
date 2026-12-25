package dev.ehsanfahad.readout.playback

import androidx.core.os.bundleOf
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import dev.ehsanfahad.readout.data.Chunk
import dev.ehsanfahad.readout.data.DocumentWithChunks
import dev.ehsanfahad.readout.data.VoiceDto

/**
 * A chunk's place in the Library. It is the media item's id ("<documentId>:<index>"), so the player's current
 * item always leads back to its document, even for a controller that connects while playback is under way.
 */
data class ChunkRef(
    val documentId: Long,
    val index: Int,
) {
    val mediaId: String get() = "$documentId:$index"

    /**
     * Where to resume after this chunk, as (chunk index, position): the next chunk from its start once this one
     * has [ended] (past the last chunk, [Queue.all] starts over), otherwise here at [positionMs].
     */
    fun resumePoint(
        ended: Boolean,
        positionMs: Long,
    ): Pair<Int, Long> = if (ended) index + 1 to 0L else index to positionMs

    companion object {
        fun of(mediaId: String?): ChunkRef? {
            val (documentId, index) = mediaId?.split(':')?.takeIf { it.size == 2 } ?: return null
            return ChunkRef(documentId.toLongOrNull() ?: return null, index.toIntOrNull() ?: return null)
        }
    }
}

/** The media metadata extra holding the document's A/B variant, for the measurement logs. */
const val VARIANT = "variant"

/** What to hand the player: the items, and where to start. */
data class Queue(
    val items: List<MediaItem>,
    val startIndex: Int,
    val startPositionMs: Long,
) {
    companion object {
        /** Every chunk of [doc] in order, from its resume point; a resume point past the end starts over. */
        fun all(
            doc: DocumentWithChunks,
            baseUrl: String,
        ): Queue {
            val chunks = doc.sortedChunks
            val resume = doc.document
            val inside = resume.resumeIndex in chunks.indices
            return Queue(
                chunks.map { it.mediaItem(doc, baseUrl) },
                startIndex = if (inside) resume.resumeIndex else 0,
                startPositionMs = if (inside) resume.resumePositionMs else 0,
            )
        }

        /** A voice's sample: not a chunk, so it is never recorded, timed, resumed or re-posted. */
        fun sample(voice: VoiceDto): Queue {
            val item =
                MediaItem
                    .Builder()
                    .setMediaId(sampleId(voice.id))
                    .setUri(voice.previewUrl)
                    .setMediaMetadata(
                        MediaMetadata
                            .Builder()
                            .setTitle(
                                "Voice sample: ${voice.name}",
                            ).setArtist(voice.description)
                            .build(),
                    ).build()
            return Queue(listOf(item), 0, 0)
        }

        /** The media id of [voice]'s sample, to tell whether it is the one playing. */
        fun sampleId(voiceId: String) = "sample:$voiceId"

        /** Just [chunk], from its start. */
        fun one(
            doc: DocumentWithChunks,
            chunk: Chunk,
            baseUrl: String,
        ): Queue = Queue(listOf(chunk.mediaItem(doc, baseUrl)), 0, 0)

        // The title and "Chunk n of m" are what the notification and the mini player show.
        private fun Chunk.mediaItem(
            doc: DocumentWithChunks,
            baseUrl: String,
        ) = MediaItem
            .Builder()
            .setMediaId(ChunkRef(documentId, index).mediaId)
            .setUri(chunkUrl(baseUrl, hash))
            .setMediaMetadata(
                MediaMetadata
                    .Builder()
                    .setTitle(doc.document.title)
                    .setArtist("Chunk ${index + 1} of ${doc.chunks.size}")
                    .setExtras(bundleOf(VARIANT to doc.document.variant))
                    .build(),
            ).build()
    }
}

/** Where the server serves a chunk's audio: `<server>/v1/chunks/<hash>.mp3`. */
private const val CHUNK_PATH = "/v1/chunks/"

internal fun chunkUrl(
    baseUrl: String,
    hash: String,
) = "$baseUrl$CHUNK_PATH$hash.mp3"

/** The chunk hash in a URL path, or null when the path is no chunk's (a voice sample). */
internal fun chunkHash(path: String?): String? =
    path
        ?.takeIf { it.startsWith(CHUNK_PATH) }
        ?.removePrefix(CHUNK_PATH)
        ?.removeSuffix(".mp3")
