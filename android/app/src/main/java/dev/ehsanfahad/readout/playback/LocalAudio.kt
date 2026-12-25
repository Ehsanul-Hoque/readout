package dev.ehsanfahad.readout.playback

import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.database.DatabaseProvider
import androidx.media3.datasource.cache.CacheKeyFactory
import androidx.media3.datasource.cache.ContentMetadata
import androidx.media3.datasource.cache.LeastRecentlyUsedCacheEvictor
import androidx.media3.datasource.cache.SimpleCache
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.io.File

/**
 * Chunk audio kept on the phone: one [SimpleCache] for the app (it locks its folder, so create one per
 * process), keyed by chunk hash, dropping the audio played longest ago past [maxBytes]. [complete] is the
 * set of hashes whose whole audio is on disk: what the Library shows as "Cached locally".
 */
@OptIn(UnstableApi::class) // Media3 marks its cache API as unstable
class LocalAudio(
    folder: File,
    maxBytes: Long,
    database: DatabaseProvider,
) {
    val cache = SimpleCache(folder, LeastRecentlyUsedCacheEvictor(maxBytes), database)

    // Empty until the first refresh: reading the cache waits for its index and folder scan, which the app
    // does off the main thread.
    private val _complete = MutableStateFlow<Set<String>>(emptySet())
    val complete: StateFlow<Set<String>> = _complete.asStateFlow()

    /**
     * Reads which hashes are complete from the cache again. Synchronized: loader threads and the screens call
     * it at once, and a set read earlier must not overwrite a newer one.
     */
    @Synchronized
    fun refresh() {
        _complete.value = completeHashes()
    }

    /**
     * Drops hashes whose files are gone (Android's "Clear cache" while the app runs), so the cache's index
     * matches the disk, then refreshes. Checks every file, so it runs when the Library shows, not per read.
     */
    @Synchronized
    fun forgetMissingFiles() {
        cache.keys
            .filter { key -> cache.getCachedSpans(key).any { it.file?.exists() == false } }
            .forEach(cache::removeResource)
        refresh()
    }

    // Complete: the length is known (the download reached its end, or the server sent it) and every byte is here.
    private fun completeHashes(): Set<String> = cache.keys.filterTo(mutableSetOf(), ::isComplete)

    private fun isComplete(key: String): Boolean {
        val length = ContentMetadata.getContentLength(cache.getContentMetadata(key))
        return length != C.LENGTH_UNSET.toLong() && cache.isCached(key, 0, length)
    }

    /** Whether the phone holds [hash]'s whole audio right now, files included: for decisions about spending. */
    fun holds(hash: String): Boolean = isComplete(hash) && cache.getCachedSpans(hash).all { it.file?.exists() != false }

    fun remove(hash: String) = remove(listOf(hash))

    @Synchronized
    fun remove(hashes: Collection<String>) {
        hashes.forEach(cache::removeResource)
        refresh()
    }

    fun release() = cache.release()

    companion object {
        /** A chunk's cache key is its hash, so it doesn't depend on the server's address. */
        val keyFactory =
            CacheKeyFactory { spec -> chunkHash(spec.uri.path) ?: spec.uri.toString() }
    }
}
