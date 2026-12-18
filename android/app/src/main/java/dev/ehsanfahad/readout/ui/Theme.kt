package dev.ehsanfahad.readout.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import dev.ehsanfahad.readout.R

// "Paper": a warm reading look. Light is a cream page with ink text and an amber accent; dark
// ("Warm night") is espresso brown with warm off-white text and the same amber. Every text colour
// here has at least 4.5:1 contrast against every surface and container it can sit on; the tightest
// is the light amber #A34A07 on surfaceContainerHighest, at 4.78.

private val Paper =
    lightColorScheme(
        primary = Color(0xFFA34A07),
        onPrimary = Color(0xFFFFFFFF),
        primaryContainer = Color(0xFFFDECC8),
        onPrimaryContainer = Color(0xFF7C2D12),
        inversePrimary = Color(0xFFF59E0B),
        secondary = Color(0xFF92400E),
        onSecondary = Color(0xFFFFFFFF),
        secondaryContainer = Color(0xFFF3EBDA),
        onSecondaryContainer = Color(0xFF7C2D12),
        tertiary = Color(0xFFF59E0B),
        onTertiary = Color(0xFF1C1917),
        background = Color(0xFFFBF7EE),
        onBackground = Color(0xFF1C1917),
        surface = Color(0xFFFBF7EE),
        onSurface = Color(0xFF1C1917),
        surfaceVariant = Color(0xFFF3EBDA),
        onSurfaceVariant = Color(0xFF57534E),
        surfaceContainerLowest = Color(0xFFFFFFFF),
        surfaceContainerLow = Color(0xFFFFFFFF),
        surfaceContainer = Color(0xFFF6F0E3),
        surfaceContainerHigh = Color(0xFFF3EBDA),
        surfaceContainerHighest = Color(0xFFEFE6D3),
        inverseSurface = Color(0xFF1C1917),
        inverseOnSurface = Color(0xFFFBF7EE),
        outline = Color(0xFF8A817A),
        outlineVariant = Color(0xFFD8CCB8), // dividers: about 1.5:1 on cards and the page, visible but quiet
        error = Color(0xFFB91C1C),
        onError = Color(0xFFFFFFFF),
        errorContainer = Color(0xFFFEE2E2),
        onErrorContainer = Color(0xFF7F1D1D),
    )

private val WarmNight =
    darkColorScheme(
        primary = Color(0xFFF59E0B),
        onPrimary = Color(0xFF16130F),
        primaryContainer = Color(0xFF3A2C17),
        onPrimaryContainer = Color(0xFFFBBF5C),
        inversePrimary = Color(0xFFA34A07),
        secondary = Color(0xFFE8B677),
        onSecondary = Color(0xFF16130F),
        secondaryContainer = Color(0xFF2F2820),
        onSecondaryContainer = Color(0xFFFBBF5C),
        tertiary = Color(0xFFF59E0B),
        onTertiary = Color(0xFF16130F),
        background = Color(0xFF16130F),
        onBackground = Color(0xFFEDE6D8),
        surface = Color(0xFF16130F),
        onSurface = Color(0xFFEDE6D8),
        surfaceVariant = Color(0xFF2F2820),
        onSurfaceVariant = Color(0xFFBDB3A3),
        surfaceContainerLowest = Color(0xFF110E0B),
        surfaceContainerLow = Color(0xFF201B16),
        surfaceContainer = Color(0xFF221D17),
        surfaceContainerHigh = Color(0xFF2A241C),
        surfaceContainerHighest = Color(0xFF2F2820),
        inverseSurface = Color(0xFFEDE6D8),
        inverseOnSurface = Color(0xFF16130F),
        outline = Color(0xFF8C8172),
        outlineVariant = Color(0xFF443A2F),
        error = Color(0xFFF87171),
        onError = Color(0xFF16130F),
        errorContainer = Color(0xFF4C1D1D),
        onErrorContainer = Color(0xFFFECACA),
    )

private val Lora = FontFamily(Font(R.font.lora_semibold, FontWeight.SemiBold))

private val WorkSans =
    FontFamily(
        Font(R.font.worksans_regular, FontWeight.Normal),
        Font(R.font.worksans_medium, FontWeight.Medium),
        Font(R.font.worksans_semibold, FontWeight.SemiBold),
    )

// Lora for display, headline and large titles (screen and document names); Work Sans for the rest.
private val ReadoutTypography =
    Typography().run {
        val lora = { style: androidx.compose.ui.text.TextStyle ->
            style.copy(fontFamily = Lora, fontWeight = FontWeight.SemiBold)
        }
        val workSans = { style: androidx.compose.ui.text.TextStyle, weight: FontWeight ->
            style.copy(fontFamily = WorkSans, fontWeight = weight)
        }
        Typography(
            displayLarge = lora(displayLarge),
            displayMedium = lora(displayMedium),
            displaySmall = lora(displaySmall),
            headlineLarge = lora(headlineLarge),
            headlineMedium = lora(headlineMedium),
            headlineSmall = lora(headlineSmall),
            titleLarge = lora(titleLarge),
            titleMedium = workSans(titleMedium, FontWeight.SemiBold),
            titleSmall = workSans(titleSmall, FontWeight.SemiBold),
            bodyLarge = workSans(bodyLarge, FontWeight.Normal),
            bodyMedium = workSans(bodyMedium, FontWeight.Normal),
            bodySmall = workSans(bodySmall, FontWeight.Normal),
            labelLarge = workSans(labelLarge, FontWeight.Medium),
            labelMedium = workSans(labelMedium, FontWeight.Medium),
            labelSmall = workSans(labelSmall, FontWeight.Medium),
        )
    }

/** Follows the system light/dark setting. Dynamic colour (Material You) is off so the look stays Paper. */
@Composable
fun ReadoutTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) WarmNight else Paper,
        typography = ReadoutTypography,
        content = content,
    )
}
