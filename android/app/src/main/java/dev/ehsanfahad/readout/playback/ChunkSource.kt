package dev.ehsanfahad.readout.playback

import android.net.Uri
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.DataSpec
import androidx.media3.datasource.HttpDataSource
import androidx.media3.datasource.TransferListener
import androidx.media3.datasource.cache.CacheDataSource
import androidx.media3.datasource.okhttp.OkHttpDataSource
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.exoplayer.source.MediaSource
import androidx.media3.exoplayer.upstream.DefaultLoadErrorHandlingPolicy
import androidx.media3.exoplayer.upstream.LoadErrorHandlingPolicy
import dev.ehsanfahad.readout.data.ApiError
import dev.ehsanfahad.readout.data.KEY_HEADER
import dev.ehsanfahad.readout.data.Repository
import dev.ehsanfahad.readout.data.apiError
import dev.ehsanfahad.readout.data.keyInterceptor
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Response
import java.io.IOException
import java.text.NumberFormat

/**
 * How the player downloads audio, chunks and voice samples alike: Media3's OkHttp data source over a client
 * that sends the key to the Readout server only, and reads each chunk response. A chunk's success records
 * `X-Readout-Cache` and `X-Readout-Credits` in the Library; its failure becomes the message in [error], with
 * the same wording as the rest of the app. Chunks are read through the phone's cache ([LocalAudio]) first;
 * a chunk found there makes no request, so nothing is recorded again.
 */
@OptIn(UnstableApi::class) // Media3 marks its data-source and load-policy hooks as unstable API
class ChunkSource(
    server: String,
    key: () -> String?,
    private val repository: Repository,
    private val scope: CoroutineScope,
    /** Chunk audio kept on the phone: read before the server, and filled by what the server sends. */
    private val local: LocalAudio,
    /** Told each served chunk's hash and `X-Readout-Cache` value (for time to first audio). */
    private val onServed: (hash: String, cache: String?) -> Unit = { _, _ -> },
) {
    /** Why the last chunk failed to load, or null once one loads. */
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()

    /**
     * What this play's consent covers, set for each play. Only [mayGenerate] chunks may be generated: every other
     * chunk is asked for as cached only, so the server answers 404 (and the expired path asks) instead of
     * charging. [skippedOnPhone] are chunks Play all didn't count because their audio was on the phone (hash to
     * estimate): if one has left it by its turn, it is refused without a request.
     */
    fun consented(
        mayGenerate: Set<String>,
        skippedOnPhone: Map<String, Int> = emptyMap(),
    ) {
        this.mayGenerate = mayGenerate
        this.skippedOnPhone = skippedOnPhone
    }

    @Volatile private var mayGenerate: Set<String> = emptySet()

    @Volatile private var skippedOnPhone: Map<String, Int> = emptyMap()

    /** Whether to refuse [hash]: skipped by the consent and no longer on the phone. Reports why if so. */
    private fun refuse(hash: String): Boolean {
        val credits = skippedOnPhone[hash] ?: return false
        if (local.holds(hash)) return false
        val estimate = NumberFormat.getIntegerInstance().format(credits)
        _error.value = "No longer on this phone. Play again to generate it (~$estimate credits)."
        return true
    }

    /** Shows [message] as the playback error, or clears it with null (when the user tries again). */
    fun report(message: String?) {
        _error.value = message
    }

    private val client =
        OkHttpClient
            .Builder()
            .addInterceptor(keyInterceptor(server, key))
            // After the key interceptor, so it sees whether a key was sent.
            .addInterceptor(::record)
            .build()

    /** Opens audio URLs, chunks through the phone's cache and voice samples straight: what the player reads with. */
    fun dataSourceFactory(): DataSource.Factory {
        val server = OkHttpDataSource.Factory(client)
        val cached =
            CacheDataSource
                .Factory()
                .setCache(local.cache)
                .setCacheKeyFactory(LocalAudio.keyFactory)
                .setUpstreamDataSourceFactory(server)
        return DataSource.Factory {
            ChunkOrSample(cached.createDataSource(), server.createDataSource(), local, ::refuse) { it !in mayGenerate }
        }
    }

    fun mediaSourceFactory(): MediaSource.Factory =
        DefaultMediaSourceFactory(dataSourceFactory()).setLoadErrorHandlingPolicy(NoHttpRetry)

    private fun record(chain: Interceptor.Chain): Response {
        // Only chunk audio is recorded and timed; anything else (a voice sample) just loads.
        val hash = chunkHash(chain.request().url.encodedPath) ?: return chain.proceed(chain.request())
        val keySent = chain.request().header(KEY_HEADER) != null
        val response =
            try {
                chain.proceed(chain.request())
            } catch (e: IOException) {
                // A load the player cancelled (another chunk, a skip, a delete) is not a network failure.
                if (!chain.call().isCanceled()) _error.value = ApiError.Unreachable.message
                throw e
            }
        if (response.isSuccessful) {
            _error.value = null
            val cache = response.header("X-Readout-Cache")
            val credits = response.header("X-Readout-Credits")
            onServed(hash, cache)
            scope.launch { repository.recordChunkResult(hash, cache, credits) }
        } else {
            _error.value =
                when {
                    // PlaybackService re-creates the chunk, and reports not-found itself if that fails.
                    response.code == 404 -> null

                    response.code == 401 && !keySent -> "Add your ElevenLabs key to generate this chunk."

                    else -> apiError(response.code, response.header("Retry-After")).message
                }
        }
        return response
    }

    /** A chunk refused because it left the phone after Play all's consent skipped it. */
    class NotOnPhone : IOException("Chunk no longer on the phone; generating it needs consent")

    /**
     * An HTTP error status is final: retrying a 402 or 429 can't help, and retrying a 502 would ask
     * ElevenLabs to generate again. A refused chunk would only be refused again. Network errors keep
     * Media3's default retries.
     */
    internal object NoHttpRetry : DefaultLoadErrorHandlingPolicy() {
        override fun getRetryDelayMsFor(info: LoadErrorHandlingPolicy.LoadErrorInfo): Long {
            if (info.exception is HttpDataSource.InvalidResponseCodeException) return C.TIME_UNSET
            if (info.exception is NotOnPhone) return C.TIME_UNSET
            return super.getRetryDelayMsFor(info)
        }
    }
}

/**
 * Reads a chunk through the phone's cache and anything else (a voice sample) straight from the network.
 * When a chunk's read ends, the set of chunks on the phone is read again; when it fails, the bytes it left
 * are dropped, since audio generated again may differ and must not be joined onto them.
 */
@OptIn(UnstableApi::class)
private class ChunkOrSample(
    private val chunk: DataSource,
    private val sample: DataSource,
    private val local: LocalAudio,
    private val refuse: (hash: String) -> Boolean,
    /** Whether to ask for [hash] as cached only: the server then answers 404 rather than generate it. */
    private val cachedOnly: (hash: String) -> Boolean,
) : DataSource {
    private var current: DataSource? = null
    private var hash: String? = null
    private var failed = false

    /** Whether the chunk's whole audio was on the phone when this read began: then a failure leaves it. */
    private var wasComplete = false

    override fun addTransferListener(listener: TransferListener) {
        chunk.addTransferListener(listener)
        sample.addTransferListener(listener)
    }

    override fun open(dataSpec: DataSpec): Long {
        hash = chunkHash(dataSpec.uri.path)
        val isChunk = hash != null
        failed = false
        wasComplete = hash in local.complete.value
        if (hash?.let(refuse) == true) throw ChunkSource.NotOnPhone()
        if (!isChunk) {
            current = sample
            return failOnError { sample.open(dataSpec) }
        }
        current = chunk
        // The player asks the cache to skip audio of unknown length (a live stream could be endless). A fresh
        // chunk streams without a length while it is generated, yet always ends: keep it.
        var spec = dataSpec.withoutFlag(DataSpec.FLAG_DONT_CACHE_IF_LENGTH_UNKNOWN)
        if (hash?.let(cachedOnly) == true) spec = spec.withAdditionalHeaders(mapOf(CACHED_ONLY_HEADER to "1"))
        return failOnError { current!!.open(spec) }
    }

    override fun read(
        buffer: ByteArray,
        offset: Int,
        length: Int,
    ): Int = failOnError { current!!.read(buffer, offset, length) }

    override fun getUri(): Uri? = current?.uri

    override fun getResponseHeaders(): Map<String, List<String>> = current?.responseHeaders ?: emptyMap()

    override fun close() {
        try {
            current?.close()
        } finally {
            current = null
            hash?.let { if (failed && !wasComplete) local.remove(it) else local.refresh() }
            hash = null
        }
    }

    private fun DataSpec.withoutFlag(flag: Int) = buildUpon().setFlags(flags and flag.inv()).build()

    private inline fun <T> failOnError(block: () -> T): T =
        try {
            block()
        } catch (e: IOException) {
            failed = true
            throw e
        }
}

/** Asks the server for a chunk's stored audio only: it answers 404 instead of generating (and charging for) it. */
private const val CACHED_ONLY_HEADER = "X-Readout-Cached-Only"
