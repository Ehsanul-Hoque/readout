package dev.ehsanfahad.readout.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dev.ehsanfahad.readout.playback.FirstChunk
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.withContext
import java.util.UUID

private val Context.store by preferencesDataStore("settings")

/**
 * The last time-to-first-audio for a first chunk generated fresh, served from the server's cache and read
 * from the phone, and the variant they played under.
 */
data class FirstAudioTimes(
    val freshMs: Long?,
    val serverMs: Long?,
    val phoneMs: Long?,
    val variant: String?,
)

/** The app's small settings, kept in DataStore. The API key is stored only encrypted (see [KeyVault]). */
class Settings(
    context: Context,
    scope: CoroutineScope,
) {
    private val store = context.store
    private val vaultKey by lazy { KeyVault.keystoreKey() }

    /** The decrypted key, kept in memory so the HTTP client can read it on every request. */
    val apiKey: StateFlow<String?> =
        store.data
            .map { prefs -> prefs[API_KEY]?.let { KeyVault.decrypt(vaultKey, it) } }
            .flowOn(Dispatchers.IO) // Keystore calls (and the key's creation on first use) block
            .stateIn(scope, SharingStarted.Eagerly, null)

    val voiceId: Flow<String?> = store.data.map { it[VOICE_ID] }
    val speed: Flow<Float> = store.data.map { it[SPEED] ?: 1f }

    suspend fun saveApiKey(key: String) {
        val sealed = withContext(Dispatchers.IO) { KeyVault.encrypt(vaultKey, key) }
        store.edit { it[API_KEY] = sealed }
    }

    suspend fun clearApiKey() {
        store.edit { it.remove(API_KEY) }
    }

    suspend fun setVoiceId(id: String) {
        store.edit { it[VOICE_ID] = id }
    }

    suspend fun setSpeed(speed: Float) {
        store.edit { it[SPEED] = speed }
    }

    /** The sample document Home's button loads next (see [SampleDocuments]). */
    val nextSample: Flow<Int> = store.data.map { it[NEXT_SAMPLE] ?: 1 }

    suspend fun setNextSample(number: Int) {
        store.edit { it[NEXT_SAMPLE] = number }
    }

    /** The last time-to-first-audio readings, shown on Home. */
    val firstAudioTimes: Flow<FirstAudioTimes> =
        store.data.map {
            FirstAudioTimes(
                it[FIRST_AUDIO_FRESH_MS],
                it[FIRST_AUDIO_SERVER_MS],
                it[FIRST_AUDIO_PHONE_MS],
                it[FIRST_AUDIO_VARIANT],
            )
        }

    suspend fun saveFirstAudio(
        ms: Long,
        from: FirstChunk,
        variant: String?,
    ) {
        store.edit {
            val key =
                when (from) {
                    FirstChunk.FRESH -> FIRST_AUDIO_FRESH_MS
                    FirstChunk.SERVER -> FIRST_AUDIO_SERVER_MS
                    FirstChunk.PHONE -> FIRST_AUDIO_PHONE_MS
                }
            it[key] = ms
            if (variant != null) it[FIRST_AUDIO_VARIANT] = variant
        }
    }

    /** A random id for this install, created once; the backend uses it to pick the A/B variant. */
    suspend fun installId(): String =
        store.edit { prefs -> if (INSTALL_ID !in prefs) prefs[INSTALL_ID] = UUID.randomUUID().toString() }[INSTALL_ID]!!

    private companion object {
        val API_KEY = stringPreferencesKey("api_key_sealed")
        val VOICE_ID = stringPreferencesKey("voice_id")
        val SPEED = floatPreferencesKey("speed")
        val NEXT_SAMPLE = intPreferencesKey("next_sample")
        val INSTALL_ID = stringPreferencesKey("install_id")
        val FIRST_AUDIO_FRESH_MS = longPreferencesKey("first_audio_fresh_ms")

        // Stored under its old name, from before the phone cache, so an updated app keeps the last reading.
        val FIRST_AUDIO_SERVER_MS = longPreferencesKey("first_audio_cached_ms")
        val FIRST_AUDIO_PHONE_MS = longPreferencesKey("first_audio_phone_ms")
        val FIRST_AUDIO_VARIANT = stringPreferencesKey("first_audio_variant")
    }
}
