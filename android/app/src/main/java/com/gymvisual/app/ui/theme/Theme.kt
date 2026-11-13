package com.gymvisual.app.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.gymvisual.app.data.remote.GymBranding

private val GvShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(14.dp),
    large = RoundedCornerShape(20.dp),
)

/** Color principal del gimnasio (`#RRGGBB`), o el lima por defecto si falta o no es válido. */
fun accentColorOf(gym: GymBranding?): Color {
    val hex = gym?.colorAcento ?: return GvAccentLime
    return runCatching { Color(android.graphics.Color.parseColor(hex)) }.getOrDefault(GvAccentLime)
}

/** Tema único (oscuro) de GYMVISUAL. [accent] es el color principal del gimnasio. */
@Composable
fun GymVisualTheme(accent: Color = GvAccentLime, content: @Composable () -> Unit) {
    val colors = darkColorScheme(
        primary = accent,
        onPrimary = GvOnAccent,
        secondary = accent,
        onSecondary = GvOnAccent,
        tertiary = GvWarning,
        background = GvBackground,
        onBackground = GvText,
        surface = GvSurface,
        onSurface = GvText,
        surfaceVariant = GvSurfaceRaised,
        onSurfaceVariant = GvTextSecondary,
        surfaceContainer = GvSurface,
        surfaceContainerHigh = GvSurfaceRaised,
        outline = GvLine,
        outlineVariant = GvLine,
        error = Color(0xFFFF8A7A),
    )
    MaterialTheme(colorScheme = colors, typography = GvTypography, shapes = GvShapes) {
        // Sin esto, el texto fuera de un Scaffold o Surface sale negro sobre el fondo oscuro.
        CompositionLocalProvider(LocalContentColor provides colors.onBackground, content = content)
    }
}
