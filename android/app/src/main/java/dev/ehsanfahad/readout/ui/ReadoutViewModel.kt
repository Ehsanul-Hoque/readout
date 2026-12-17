package dev.ehsanfahad.readout.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dev.ehsanfahad.readout.AppContainer
import dev.ehsanfahad.readout.data.DocumentWithChunks
import dev.ehsanfahad.readout.data.toApiError
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

/** What the app knows about the stored ElevenLabs key. */
sealed interface KeyStatus {
    data object None : KeyStatus

    data object Checking : KeyStatus

    /** [credits] is null for a restricted key without account access: it works, but can't see its credits. */
    data class Valid(
        val credits: Int?,
    ) : KeyStatus

    data class Problem(
        val message: String,
    ) : KeyStatus
}

/** One view model for both screens: they share the key, the voice and the Library. */
class ReadoutViewModel(
    private val container: AppContainer,
) : ViewModel() {
    val library: StateFlow<List<DocumentWithChunks>> =
        container.repository.library().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    val storedKey: StateFlow<String?> = container.settings.apiKey

    private val _keyStatus = MutableStateFlow<KeyStatus>(KeyStatus.None)
    val keyStatus: StateFlow<KeyStatus> = _keyStatus.asStateFlow()

    init {
        // Check the key whenever it changes, including the stored one arriving at start-up.
        viewModelScope.launch {
            storedKey.collectLatest { key -> if (key == null) _keyStatus.value = KeyStatus.None else checkKey() }
        }
    }

    /** Saves a pasted key after a shape check, so an obviously wrong paste is reported rather than stored. */
    fun saveKey(input: String) {
        val key = input.trim()
        if (!KEY_SHAPE.matches(key)) {
            _keyStatus.value = KeyStatus.Problem("That doesn't look like an ElevenLabs API key.")
            return
        }
        viewModelScope.launch { container.settings.saveApiKey(key) }
    }

    fun clearKey() {
        viewModelScope.launch { container.settings.clearApiKey() }
    }

    private suspend fun checkKey() {
        _keyStatus.value = KeyStatus.Checking
        _keyStatus.value =
            try {
                KeyStatus.Valid(container.api.me().remainingCredits)
            } catch (e: Exception) {
                KeyStatus.Problem(e.toApiError().message)
            }
    }

    private companion object {
        // The shape the backend accepts (backend/app/keys.py).
        val KEY_SHAPE = Regex("[A-Za-z0-9_-]{16,128}")
    }
}
