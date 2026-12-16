package dev.ehsanfahad.readout.data

import okhttp3.Headers.Companion.headersOf
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response
import java.io.IOException

class ApiErrorTest {
    @Test
    fun eachStatusTheBackendSendsHasItsOwnError() {
        val expected =
            mapOf(
                400 to ApiError.Invalid,
                401 to ApiError.KeyRejected,
                402 to ApiError.OutOfCredits,
                404 to ApiError.NotFound,
                413 to ApiError.TooLong,
                422 to ApiError.Invalid,
                502 to ApiError.UpstreamFailed,
                500 to ApiError.Unexpected(500),
            )
        expected.forEach { (status, error) -> assertEquals("HTTP $status", error, apiError(status, null)) }
    }

    @Test
    fun rateLimitCarriesTheSecondsToWait() {
        assertEquals(ApiError.RateLimited(30), apiError(429, "30"))
    }

    @Test
    fun rateLimitWithoutAUsableRetryAfterStillSaysRateLimited() {
        assertEquals(ApiError.RateLimited(null), apiError(429, null))
        assertEquals(ApiError.RateLimited(null), apiError(429, "Wed, 21 Oct 2026 07:28:00 GMT"))
    }

    @Test
    fun retrofitFailureIsMappedWithItsRetryAfterHeader() {
        val raw =
            okhttp3.Response
                .Builder()
                .request(Request.Builder().url("http://localhost/v1/documents").build())
                .protocol(Protocol.HTTP_1_1)
                .code(429)
                .message("Too Many Requests")
                .headers(headersOf("Retry-After", "12"))
                .build()
        val failure = HttpException(Response.error<Unit>("".toResponseBody(), raw))

        assertEquals(ApiError.RateLimited(12), failure.toApiError())
    }

    @Test
    fun networkFailureMeansTheServerIsUnreachable() {
        assertEquals(ApiError.Unreachable, IOException("connection refused").toApiError())
    }
}
