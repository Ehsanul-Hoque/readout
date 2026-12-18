package dev.ehsanfahad.readout

import android.app.Application
import android.content.Context
import dev.ehsanfahad.readout.data.ReadoutDb
import dev.ehsanfahad.readout.data.Repository
import dev.ehsanfahad.readout.data.Settings
import dev.ehsanfahad.readout.data.createApi
import dev.ehsanfahad.readout.playback.ChunkSource
import dev.ehsanfahad.readout.playback.FirstAudio
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob

class ReadoutApp : Application() {
    val container by lazy { AppContainer(this) }
}

/** The app's objects, created once and shared by hand (no DI framework). */
class AppContainer(
    context: Context,
) {
    /** Lives as long as the process: for work that must outlast a screen, such as keeping the key in memory. */
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    val settings = Settings(context, scope)
    val api = createApi(BuildConfig.BASE_URL) { settings.apiKey.value }
    val repository = Repository(api, ReadoutDb.create(context).library(), settings::installId)

    /** Time to first audio: started by a Play tap, tagged by the first chunk, ended by the player. */
    val firstAudio = FirstAudio()

    /** Chunk downloads for the player; shared so the screens can show its errors. */
    val chunks =
        ChunkSource(BuildConfig.BASE_URL, { settings.apiKey.value }, repository, scope, onServed = firstAudio::served)
}
