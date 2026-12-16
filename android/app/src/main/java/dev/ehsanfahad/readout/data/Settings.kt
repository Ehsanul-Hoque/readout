package dev.ehsanfahad.readout.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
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

    /** A random id for this install, created once; the backend uses it to pick the A/B variant. */
    suspend fun installId(): String =
        store.edit { prefs -> if (INSTALL_ID !in prefs) prefs[INSTALL_ID] = UUID.randomUUID().toString() }[INSTALL_ID]!!

    private companion object {
        val API_KEY = stringPreferencesKey("api_key_sealed")
        val VOICE_ID = stringPreferencesKey("voice_id")
        val SPEED = floatPreferencesKey("speed")
        val INSTALL_ID = stringPreferencesKey("install_id")
    }
}
