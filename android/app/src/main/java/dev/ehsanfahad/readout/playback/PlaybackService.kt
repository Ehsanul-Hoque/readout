package dev.ehsanfahad.readout.playback

import android.app.PendingIntent
import android.content.Intent
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import dev.ehsanfahad.readout.MainActivity
import dev.ehsanfahad.readout.ReadoutApp

/**
 * Owns the one ExoPlayer and its media session. Media3 turns the session into the media notification and
 * keeps this a foreground service while it plays, so audio carries on with the screen off or in another app;
 * the notification and Bluetooth headphones control it through the session.
 */
class PlaybackService : MediaSessionService() {
    private var session: MediaSession? = null

    override fun onCreate() {
        super.onCreate()
        val speech =
            AudioAttributes
                .Builder()
                .setUsage(
                    C.USAGE_MEDIA,
                ).setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
                .build()
        val player =
            ExoPlayer
                .Builder(this)
                .setMediaSourceFactory((application as ReadoutApp).container.chunks.mediaSourceFactory())
                .setAudioAttributes(speech, true) // true: request audio focus, pause or duck for other apps
                .setHandleAudioBecomingNoisy(true) // pause when headphones disconnect
                .build()
        // Tapping the notification opens the app.
        val openApp =
            PendingIntent.getActivity(
                this,
                0,
                Intent(this, MainActivity::class.java),
                PendingIntent.FLAG_IMMUTABLE,
            )
        session = MediaSession.Builder(this, player).setSessionActivity(openApp).build()
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? = session

    override fun onDestroy() {
        session?.run {
            player.release()
            release()
        }
        session = null
        super.onDestroy()
    }
}
