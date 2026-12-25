package dev.ehsanfahad.readout.data

import kotlinx.coroutines.flow.Flow

/** The one place the screens and playback go for documents: the backend for manifests, Room for the Library. */
class Repository(
    private val api: ReadoutApi,
    private val dao: LibraryDao,
    private val installId: suspend () -> String,
    private val now: () -> Long = System::currentTimeMillis,
) {
    fun library(): Flow<List<DocumentWithChunks>> = dao.library()

    /** Posts the text (free: no audio is generated) and stores the manifest. Returns the new document's id. */
    suspend fun createDocument(
        text: String,
        voiceId: String,
    ): Long {
        val manifest = api.createDocument(DocumentRequest(text, voiceId, installId()))
        val firstLine =
            text
                .lineSequence()
                .map { it.trim() }
                .firstOrNull { it.isNotEmpty() }
                .orEmpty()
        val sample = SampleDocuments.numberOf(text)?.let { "Sample $it · " }.orEmpty()
        val title = (sample + firstLine).take(TITLE_LENGTH)
        return dao.insert(
            Document(
                title = title,
                text = text,
                voiceId = voiceId,
                variant = manifest.variant,
                prepVersion = manifest.prepVersion,
                modelId = manifest.modelId,
                estimatedCredits = manifest.estimatedCredits,
                createdAt = now(),
            ),
            manifest.chunks.map { it.toChunk(documentId = 0) },
        )
    }

    /**
     * Records what the server said about a chunk it served: `X-Readout-Cache` (`hit` or `miss`) and
     * `X-Readout-Credits` (what ElevenLabs charged for a miss).
     */
    suspend fun recordChunkResult(
        hash: String,
        cache: String?,
        credits: String?,
    ) {
        when (cache) {
            "hit" -> dao.recordCached(hash)
            "miss" -> dao.recordFresh(hash, credits?.toIntOrNull() ?: 0)
        }
    }

    suspend fun saveResume(
        documentId: Long,
        index: Int,
        positionMs: Long,
    ) = dao.saveResume(documentId, index, positionMs)

    /**
     * Deletes a document and its chunks. Returns the hashes no other document uses, whose audio can leave the
     * phone; the samples share paragraphs, so a hash can belong to several documents.
     */
    suspend fun delete(documentId: Long): List<String> = dao.deleteFreeing(documentId)

    /**
     * Posts a document again after the server forgot its chunks (a 404), and replaces its chunk list
     * with the new manifest. Each chunk's status comes from the server (what it still has cached decides what
     * Play all asks consent for); a chunk whose hash is unchanged keeps the credits it already cost. The resume
     * point is moved back inside the document if it now has fewer chunks. Returns the updated document, or null
     * if it was deleted.
     */
    suspend fun repost(documentId: Long): DocumentWithChunks? {
        val old = dao.document(documentId) ?: return null
        val doc = old.document
        val manifest = api.createDocument(DocumentRequest(doc.text, doc.voiceId, installId()))
        val known = old.chunks.associateBy { it.hash }
        val chunks =
            manifest.chunks.map { fresh ->
                val chunk = fresh.toChunk(documentId)
                known[chunk.hash]?.let { chunk.copy(credits = it.credits) } ?: chunk
            }
        val inside = doc.resumeIndex < chunks.size
        dao.replace(
            doc.copy(
                variant = manifest.variant,
                prepVersion = manifest.prepVersion,
                modelId = manifest.modelId,
                estimatedCredits = manifest.estimatedCredits,
                resumeIndex = if (inside) doc.resumeIndex else (chunks.size - 1).coerceAtLeast(0),
                resumePositionMs = if (inside) doc.resumePositionMs else 0,
            ),
            chunks,
        )
        return dao.document(documentId)
    }

    // documentId 0 for a new document: LibraryDao.insert(document, chunks) fills in the real id.
    private fun ManifestChunkDto.toChunk(documentId: Long) =
        Chunk(
            documentId = documentId,
            index = index,
            hash = hash,
            sourceText = sourceText,
            spokenText = spokenText,
            chars = chars,
            status = if (cached) ChunkStatus.CACHED else ChunkStatus.NOT_FETCHED,
        )

    private companion object {
        const val TITLE_LENGTH = 80
    }
}
