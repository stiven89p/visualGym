package com.gymvisual.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import com.gymvisual.app.BuildConfig
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.ui.theme.GvSurfaceRaised
import com.gymvisual.app.ui.theme.SpaceGrotesk
import com.gymvisual.app.ui.theme.gymInitials
import com.gymvisual.app.ui.theme.resolveLogoUrl

private enum class LogoState { LOADING, SHOWN, FAILED }

/**
 * Logo del gimnasio. Si no tiene logo o no se puede cargar, sus iniciales (o una mancuerna)
 * sobre el color del gimnasio. Mientras carga de la caché solo se ve el fondo, para que
 * las iniciales no parpadeen antes del logo.
 */
@Composable
fun GymLogo(gym: GymBranding?, modifier: Modifier = Modifier, size: Dp = 64.dp, corner: Dp = 18.dp) {
    val url = remember(gym?.logoUrl) { resolveLogoUrl(gym?.logoUrl, BuildConfig.API_BASE_URL) }
    var state by remember(url) { mutableStateOf(if (url == null) LogoState.FAILED else LogoState.LOADING) }
    val description = gym?.nombre?.let { "Logo de $it" }
    val shape = RoundedCornerShape(corner)
    val fallback = state == LogoState.FAILED

    Box(
        modifier
            .size(size)
            .clip(shape)
            .background(if (fallback) MaterialTheme.colorScheme.primary else GvSurfaceRaised)
            .then(if (fallback && description != null) Modifier.clearAndSetSemantics { contentDescription = description } else Modifier),
        contentAlignment = Alignment.Center,
    ) {
        if (url != null && !fallback) {
            AsyncImage(
                model = url,
                contentDescription = description,
                modifier = Modifier.fillMaxSize(),
                contentScale = ContentScale.Fit,
                onSuccess = { state = LogoState.SHOWN },
                onError = { state = LogoState.FAILED },
            )
        }
        if (fallback) {
            val initials = gymInitials(gym?.nombre)
            if (initials.isEmpty()) {
                Icon(
                    DumbbellIcon,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimary,
                    modifier = Modifier.size(size * 0.53f),
                )
            } else {
                Text(
                    initials,
                    color = MaterialTheme.colorScheme.onPrimary,
                    fontFamily = SpaceGrotesk,
                    fontWeight = FontWeight.Bold,
                    // Proporcional al logo y sin escalar con el tamaño de letra, para que quepa.
                    fontSize = with(LocalDensity.current) { (size * if (initials.length > 1) 0.38f else 0.46f).toSp() },
                    maxLines = 1,
                )
            }
        }
    }
}
