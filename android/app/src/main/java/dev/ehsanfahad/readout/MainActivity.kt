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
import dev.ehsanfahad.readout.ui.HomeScreen
import dev.ehsanfahad.readout.ui.LibraryScreen
import dev.ehsanfahad.readout.ui.ReadoutTheme
import dev.ehsanfahad.readout.ui.ReadoutViewModel
import kotlinx.serialization.Serializable

@Serializable
object Home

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
                val model = viewModel { ReadoutViewModel(container) }
                val navController = rememberNavController()
                NavHost(navController, startDestination = Home) {
                    composable<Home> {
                        val storedKey by model.storedKey.collectAsStateWithLifecycle()
                        val keyStatus by model.keyStatus.collectAsStateWithLifecycle()
                        HomeScreen(
                            storedKey = storedKey,
                            keyStatus = keyStatus,
                            onSaveKey = model::saveKey,
                            onClearKey = model::clearKey,
                            onOpenLibrary = { navController.navigate(Library()) },
                        )
                    }
                    composable<Library> { entry ->
                        val documents by model.library.collectAsStateWithLifecycle()
                        LibraryScreen(
                            documents = documents,
                            expandedId = entry.toRoute<Library>().expand,
                            onBack = { navController.popBackStack() },
                        )
                    }
                }
            }
        }
    }
}
