package com.gymvisual.app.ui.theme

import androidx.compose.ui.graphics.Color
import com.gymvisual.app.data.remote.GymBranding
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class BrandingTest {

    private val base = "http://127.0.0.1:8000/api/v1/"

    @Test
    fun readsTheGymColor() {
        assertEquals(Color(0xFF5CC8FF), parseHexColor("#5CC8FF"))
        assertEquals(Color(0xFFFFB347), parseHexColor(" #ffb347 "))
        assertEquals(Color(0xFF123456), parseHexColor("123456"))
        assertEquals(Color(0xFF5CC8FF), accentColorOf(GymBranding("Titán", null, "#5CC8FF")))
    }

    @Test
    fun anInvalidColorFallsBackToLime() {
        listOf(null, "", "#FFF", "#GG0000", "rojo", "#5CC8FF00", "##5CC8FF").forEach {
            assertNull(it, parseHexColor(it))
        }
        assertEquals(GvAccentLime, accentColorOf(GymBranding("Titán", null, "azul")))
        assertEquals(GvAccentLime, accentColorOf(null))
    }

    @Test
    fun textOnTheAccentIsDarkUnlessTheAccentIsDark() {
        // Los cuatro acentos del diseño llevan texto oscuro.
        GvAccentOptions.forEach { assertEquals(GvOnAccent, onAccentColor(it)) }
        assertEquals(GvOnAccent, onAccentColor(Color.White))
        assertEquals(GvText, onAccentColor(Color(0xFF1E3A8A)))
        assertEquals(GvText, onAccentColor(Color.Black))
        // El elegido siempre se lee (AA para texto grande).
        listOf(Color(0xFF777777), Color(0xFFE53935), Color(0xFF2E7D32)).forEach {
            assertTrue(contrastRatio(it, onAccentColor(it)) >= 3.0)
        }
    }

    @Test
    fun contrastFollowsWcag() {
        assertEquals(21.0, contrastRatio(Color.Black, Color.White), 0.01)
        assertEquals(1.0, contrastRatio(GvAccentLime, GvAccentLime), 0.0001)
    }

    @Test
    fun resolvesTheLogoAgainstTheServer() {
        assertEquals(
            "http://127.0.0.1:8000/media/logos/abc-1f2e.png",
            resolveLogoUrl("/media/logos/abc-1f2e.png", base),
        )
        assertEquals(
            "https://cdn.ejemplo.com/logo.png",
            resolveLogoUrl("https://cdn.ejemplo.com/logo.png", base),
        )
        assertEquals(
            "https://api.ejemplo.com/media/logos/x.png",
            resolveLogoUrl("/media/logos/x.png", "https://api.ejemplo.com/api/v1/"),
        )
    }

    @Test
    fun noLogoWhenMissingOrNotWeb() {
        assertNull(resolveLogoUrl(null, base))
        assertNull(resolveLogoUrl("", base))
        assertNull(resolveLogoUrl("   ", base))
        assertNull(resolveLogoUrl("file:///sdcard/logo.png", base))
        assertNull(resolveLogoUrl("javascript:alert(1)", base))
        assertNull(resolveLogoUrl("http://[roto", base))
    }

    @Test
    fun initialsOfTheGym() {
        assertEquals("GU", gymInitials("Gimnasio Universitario"))
        assertEquals("T", gymInitials("Titán"))
        assertEquals("CF", gymInitials("Club de Fútbol"))
        assertEquals("ÁS", gymInitials("  ágil   sport  "))
        assertEquals("FG", gymInitials("Fit-Gym 24h"))
        assertEquals("DE", gymInitials("de el"))
        assertEquals("", gymInitials(""))
        assertEquals("", gymInitials(null))
        assertEquals("", gymInitials("· · ·"))
    }
}
