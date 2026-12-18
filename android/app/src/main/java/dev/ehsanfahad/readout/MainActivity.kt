package dev.ehsanfahad.readout

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute
import dev.ehsanfahad.readout.playback.PlayerConnection
import dev.ehsanfahad.readout.ui.AboutScreen
import dev.ehsanfahad.readout.ui.HomeScreen
import dev.ehsanfahad.readout.ui.LibraryScreen
import dev.ehsanfahad.readout.ui.ReadoutTheme
import dev.ehsanfahad.readout.ui.ReadoutViewModel
import kotlinx.serialization.Serializable

@Serializable
object Home

@Serializable
object About

/** [expand] is the document to open expanded, such as the one Generate just created. */
@Serializable
data class Library(
    val expand: Long? = null,
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val container = (application as ReadoutApp).container
        setContent {
            ReadoutTheme {
                val model =
                    viewModel {
                        ReadoutViewModel(
                            container,
                            PlayerConnection(applicationContext, container.firstAudio::tapped),
                        )
                    }
                val navController = rememberNavController()
                NavHost(navController, startDestination = Home) {
                    composable<Home> {
                        HomeScreen(
                            model = model,
                            onOpenLibrary = { navController.navigate(Library()) },
                            onOpenAbout = { navController.navigate(About) },
                            onOpenDocument = { id -> navController.navigate(Library(expand = id)) },
                        )
                    }
                    composable<About> { AboutScreen(onBack = { navController.popBackStack() }) }
                    composable<Library> { entry ->
                        LibraryScreen(
                            model = model,
                            expandedId = entry.toRoute<Library>().expand,
                            onBack = { navController.popBackStack() },
                        )
                    }
                }
            }
        }
    }
}
