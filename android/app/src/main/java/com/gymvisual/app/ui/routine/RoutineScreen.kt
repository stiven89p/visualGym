package com.gymvisual.app.ui.routine

import androidx.compose.runtime.Composable
import com.gymvisual.app.ui.PlaceholderScreen
import com.gymvisual.app.ui.SecondaryButton

@Composable
fun RoutineScreen(onClose: () -> Unit) {
    PlaceholderScreen(
        title = "Rutina en curso",
        description = "Registro de series, cronómetro de descanso y modo sin conexión (fase 3).",
    ) {
        SecondaryButton("Terminar", onClose)
    }
}
