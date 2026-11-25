package com.gymvisual.app.ui.theme

import androidx.compose.ui.graphics.Color
import com.gymvisual.app.data.remote.GymBranding
import java.net.URI
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow

// Lógica de la marca del gimnasio sin dependencias de Android, para probarla con JUnit.

private val HEX = Regex("^#?([0-9a-fA-F]{6})$")

/** Color `#RRGGBB` (con o sin `#`), o null si el texto no es un color válido. */
fun parseHexColor(hex: String?): Color? {
    val digits = HEX.find(hex?.trim() ?: return null)?.groupValues?.get(1) ?: return null
    return Color(0xFF000000 or digits.toLong(16))
}

/** Color principal del gimnasio, o el lima por defecto si falta o no es válido. */
fun accentColorOf(gym: GymBranding?): Color = parseHexColor(gym?.colorAcento) ?: GvAccentLime

/** Luminancia relativa (WCAG 2.x) de un color opaco, de 0 (negro) a 1 (blanco). */
fun relativeLuminance(color: Color): Double {
    fun channel(c: Float): Double {
        val v = c.toDouble()
        return if (v <= 0.04045) v / 12.92 else ((v + 0.055) / 1.055).pow(2.4)
    }
    return 0.2126 * channel(color.red) + 0.7152 * channel(color.green) + 0.0722 * channel(color.blue)
}

/** Contraste WCAG entre dos colores, de 1 a 21. */
fun contrastRatio(a: Color, b: Color): Double {
    val la = relativeLuminance(a)
    val lb = relativeLuminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)
}

/**
 * Texto e iconos sobre el color del gimnasio: oscuro (como en el diseño) salvo que el
 * claro se lea mejor, como ocurre con acentos oscuros que el gimnasio pueda elegir.
 */
fun onAccentColor(accent: Color): Color =
    if (contrastRatio(accent, GvOnAccent) >= contrastRatio(accent, GvText)) GvOnAccent else GvText

/**
 * Dirección completa del logo. La API lo da relativo al servidor (`/media/logos/…`), así
 * que se resuelve contra [apiBaseUrl]. Devuelve null si no hay logo o no es http(s).
 */
fun resolveLogoUrl(logoUrl: String?, apiBaseUrl: String): String? {
    val raw = logoUrl?.trim().takeUnless { it.isNullOrEmpty() } ?: return null
    val resolved = runCatching { URI(apiBaseUrl).resolve(raw) }.getOrNull() ?: return null
    val scheme = resolved.scheme?.lowercase()
    return if ((scheme == "http" || scheme == "https") && resolved.host != null) resolved.toString() else null
}

private val CONNECTORS = setOf("de", "del", "la", "las", "el", "los", "y", "e", "the", "of")

/** Iniciales para el logo provisional: "Gimnasio Universitario" → "GU", "Titán" → "T". */
fun gymInitials(nombre: String?): String {
    val words = nombre.orEmpty()
        .split(Regex("[^\\p{L}\\p{N}]+"))
        .filter { it.isNotEmpty() }
    val main = words.filter { it.lowercase() !in CONNECTORS }.ifEmpty { words }
    return main.take(2).joinToString("") { it.substring(0, it.offsetByCodePoints(0, 1)).uppercase() }
}
