package dev.ehsanfahad.readout.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query
import java.io.IOException

/** The Readout backend's API (see backend/README.md). */
interface ReadoutApi {
    @GET("v1/voices")
    suspend fun voices(): List<VoiceDto>

    @GET("v1/me")
    suspend fun me(): AccountDto

    @GET("v1/config")
    suspend fun config(
        @Query("install_id") installId: String,
    ): ConfigDto

    @POST("v1/documents")
    suspend fun createDocument(
        @Body request: DocumentRequest,
    ): ManifestDto
}

/** [previewUrl] is ElevenLabs' public sample of the voice (free, keyless); null from a server that predates it. */
@Serializable
data class VoiceDto(
    val id: String,
    val name: String,
    val description: String,
    @SerialName("preview_url") val previewUrl: String? = null,
)

/** A restricted key without account access is valid with [remainingCredits] null. */
@Serializable
data class AccountDto(
    val valid: Boolean,
    @SerialName("remaining_credits") val remainingCredits: Int? = null,
    @SerialName("resets_at") val resetsAt: String? = null,
)

@Serializable
data class ConfigDto(
    @SerialName("text_prep_variant") val textPrepVariant: String,
)

@Serializable
data class DocumentRequest(
    val text: String,
    @SerialName("voice_id") val voiceId: String,
    @SerialName("install_id") val installId: String,
)

@Serializable
data class ManifestDto(
    @SerialName("prep_version") val prepVersion: String,
    val variant: String,
    @SerialName("model_id") val modelId: String,
    @SerialName("estimated_credits") val estimatedCredits: Int,
    val chunks: List<ManifestChunkDto>,
)

@Serializable
data class ManifestChunkDto(
    val index: Int,
    val hash: String,
    @SerialName("source_text") val sourceText: String,
    @SerialName("spoken_text") val spokenText: String,
    val chars: Int,
    val cached: Boolean,
    val url: String,
)

/** Builds the API client; every request carries the stored key (see [keyInterceptor]). */
fun createApi(
    baseUrl: String,
    key: () -> String?,
): ReadoutApi {
    val client = OkHttpClient.Builder().addInterceptor(keyInterceptor(baseUrl, key)).build()
    val json = Json { ignoreUnknownKeys = true }
    return Retrofit
        .Builder()
        .baseUrl(if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/")
        .client(client)
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(ReadoutApi::class.java)
}

const val KEY_HEADER = "X-ElevenLabs-Key"

/**
 * Adds the key to each request to [server] (scheme, host and port), and to no other: a media item queued by another
 * app could point anywhere. [key] is read every time; when it returns a key, the request carries it, trimmed, in
 * `X-ElevenLabs-Key` (the server uses it to call ElevenLabs and never stores it). A key with characters a header
 * can't hold is not sent: OkHttp would throw with the key in the message.
 */
fun keyInterceptor(
    server: String,
    key: () -> String?,
): Interceptor {
    val origin = server.toHttpUrl()
    return Interceptor { chain ->
        val request = chain.request()
        val url = request.url
        val ours = url.scheme == origin.scheme && url.host == origin.host && url.port == origin.port
        val apiKey = key()?.trim()?.takeIf { ours && it.isNotEmpty() && it.all { c -> c in ' '..'~' } }
        chain.proceed(if (apiKey == null) request else request.newBuilder().header(KEY_HEADER, apiKey).build())
    }
}

/** Every way a backend call or a chunk download can fail, with the message the app shows. */
sealed class ApiError(
    val message: String,
) {
    data object KeyRejected : ApiError("ElevenLabs rejected this key.")

    data object OutOfCredits : ApiError("Not enough ElevenLabs credits left for this key.")

    data object NotFound : ApiError("The server no longer has this; it needs to be created again.")

    data object TooLong : ApiError("The text is over 10,000 characters.")

    data object Invalid : ApiError("The server didn't accept this request.")

    data class RateLimited(
        val retryAfterSeconds: Int?,
    ) : ApiError("Too many requests; try again ${retryAfterSeconds?.let { "in $it s" } ?: "shortly"}.")

    data object UpstreamFailed : ApiError("ElevenLabs couldn't complete the request; try again.")

    data object Unreachable : ApiError("Can't reach the Readout server.")

    data class Unexpected(
        val status: Int,
    ) : ApiError("Something went wrong (HTTP $status).")
}

/** Maps an HTTP failure status, with its `Retry-After` header if any, to an [ApiError]. */
fun apiError(
    status: Int,
    retryAfter: String?,
): ApiError =
    when (status) {
        400, 422 -> ApiError.Invalid

        401 -> ApiError.KeyRejected

        402 -> ApiError.OutOfCredits

        404 -> ApiError.NotFound

        413 -> ApiError.TooLong

        // The backend sends whole seconds; an HTTP-date or anything else is treated as unknown.
        429 -> ApiError.RateLimited(retryAfter?.toIntOrNull())

        502 -> ApiError.UpstreamFailed

        else -> ApiError.Unexpected(status)
    }

/**
 * Maps a failed backend call (Retrofit's [HttpException], or an [IOException]) to an [ApiError]. Anything
 * else (a cancellation, a response the app can't parse) is rethrown: it is a bug or not a failure.
 */
fun Throwable.toApiError(): ApiError =
    when (this) {
        is HttpException -> apiError(code(), response()?.headers()?.get("Retry-After"))
        is IOException -> ApiError.Unreachable
        else -> throw this
    }
