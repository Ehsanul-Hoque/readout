package dev.ehsanfahad.readout.playback

import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.HttpDataSource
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

/**
 * How the player downloads audio, chunks and voice samples alike: Media3's OkHttp data source over a client
 * that sends the key to the Readout server only, and reads each chunk response. A chunk's success records
 * `X-Readout-Cache` and `X-Readout-Credits` in the Library; its failure becomes the message in [error], with
 * the same wording as the rest of the app.
 */
@OptIn(UnstableApi::class) // Media3 marks its data-source and load-policy hooks as unstable API
class ChunkSource(
    server: String,
    key: () -> String?,
    private val repository: Repository,
    private val scope: CoroutineScope,
    /** Told each served chunk's `X-Readout-Cache` value (for time to first audio). */
    private val onServed: (String?) -> Unit = {},
) {
    /** Why the last chunk failed to load, or null once one loads. */
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()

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

    /** Opens audio URLs (chunks and voice samples) through [client]: what the player reads with and the tests drive. */
    fun dataSourceFactory(): DataSource.Factory = OkHttpDataSource.Factory(client)

    fun mediaSourceFactory(): MediaSource.Factory =
        DefaultMediaSourceFactory(dataSourceFactory()).setLoadErrorHandlingPolicy(NoHttpRetry)

    private fun record(chain: Interceptor.Chain): Response {
        // Only chunk audio is recorded and timed; anything else (a voice sample) just loads.
        val path = chain.request().url.encodedPath
        if (!path.startsWith("/v1/chunks/")) return chain.proceed(chain.request())
        val keySent = chain.request().header(KEY_HEADER) != null
        val response =
            try {
                chain.proceed(chain.request())
            } catch (e: IOException) {
                // A load the player cancelled (another chunk, a skip, a delete) is not a network failure.
                if (!chain.call().isCanceled()) _error.value = ApiError.Unreachable.message
                throw e
            }
        val hash =
            response.request.url.pathSegments
                .last()
                .removeSuffix(".mp3")
        if (response.isSuccessful) {
            _error.value = null
            val cache = response.header("X-Readout-Cache")
            val credits = response.header("X-Readout-Credits")
            onServed(cache)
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

    /**
     * An HTTP error status is final: retrying a 402 or 429 can't help, and retrying a 502 would ask
     * ElevenLabs to generate again. Network errors keep Media3's default retries.
     */
    internal object NoHttpRetry : DefaultLoadErrorHandlingPolicy() {
        override fun getRetryDelayMsFor(info: LoadErrorHandlingPolicy.LoadErrorInfo): Long {
            if (info.exception is HttpDataSource.InvalidResponseCodeException) return C.TIME_UNSET
            return super.getRetryDelayMsFor(info)
        }
    }
}
