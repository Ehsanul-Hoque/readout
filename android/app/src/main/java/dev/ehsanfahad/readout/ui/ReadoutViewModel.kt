package dev.ehsanfahad.readout.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dev.ehsanfahad.readout.AppContainer
import dev.ehsanfahad.readout.data.DocumentWithChunks
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

/** One view model for both screens: they share the key, the voice and the Library. */
class ReadoutViewModel(
    container: AppContainer,
) : ViewModel() {
    val library: StateFlow<List<DocumentWithChunks>> =
        container.repository.library().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
}
