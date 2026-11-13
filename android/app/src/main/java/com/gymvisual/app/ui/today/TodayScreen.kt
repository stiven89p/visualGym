package com.gymvisual.app.ui.today

import androidx.compose.runtime.Composable
import com.gymvisual.app.data.remote.Me
import com.gymvisual.app.ui.PlaceholderScreen
import com.gymvisual.app.ui.PrimaryButton
import com.gymvisual.app.ui.SecondaryButton

@Composable
fun TodayScreen(me: Me, onStartRoutine: () -> Unit, onLogout: () -> Unit) {
    PlaceholderScreen(
        title = "Hola, ${me.nombre.substringBefore(' ')}",
        description = "${me.gym.nombre} · La rutina del día llega en la fase 3.",
    ) {
        PrimaryButton("Empezar rutina", onStartRoutine)
        SecondaryButton("Cerrar sesión", onLogout)
    }
}
