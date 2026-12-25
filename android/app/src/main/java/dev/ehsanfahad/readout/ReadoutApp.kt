package dev.ehsanfahad.readout

import android.app.Application
import android.content.Context
import androidx.annotation.OptIn
import androidx.media3.common.util.UnstableApi
import androidx.media3.database.StandaloneDatabaseProvider
import dev.ehsanfahad.readout.data.ReadoutDb
import dev.ehsanfahad.readout.data.Repository
import dev.ehsanfahad.readout.data.Settings
import dev.ehsanfahad.readout.data.createApi
import dev.ehsanfahad.readout.playback.ChunkSource
import dev.ehsanfahad.readout.playback.FirstAudio
import dev.ehsanfahad.readout.playback.LocalAudio
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import java.io.File

class ReadoutApp : Application() {
    val container by lazy { AppContainer(this) }
}

/** The app's objects, created once and shared by hand (no DI framework). */
@OptIn(UnstableApi::class) // StandaloneDatabaseProvider is Media3 unstable API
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

    /**
     * Chunk audio kept on the phone. In the cache folder, so Android's "Clear cache" empties it; the
     * cache's index lives in its own database, which `SimpleCache` reconciles with the files at start.
     */
    val localAudio =
        LocalAudio(File(context.cacheDir, "audio"), LOCAL_AUDIO_BYTES, StandaloneDatabaseProvider(context)).also {
            scope.launch(Dispatchers.IO) { it.refresh() }
        }

    /** Chunk downloads for the player; shared so the screens can show its errors. */
    val chunks =
        ChunkSource(
            BuildConfig.BASE_URL,
            { settings.apiKey.value },
            repository,
            scope,
            localAudio,
            onServed = firstAudio::served,
        )
}

/** 200 MB: about 650 paragraph chunks at 128 kbps. */
private const val LOCAL_AUDIO_BYTES = 200L * 1024 * 1024
