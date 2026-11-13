package com.gymvisual.app.ui.today

import androidx.compose.runtime.Composable
import com.gymvisual.app.ui.PlaceholderScreen
import com.gymvisual.app.ui.PrimaryButton

@Composable
fun TodayScreen(onStartRoutine: () -> Unit) {
    PlaceholderScreen(
        title = "Hoy",
        description = "Rutina del día, semana y próximos ejercicios (fase 3).",
    ) {
        PrimaryButton("Empezar rutina", onStartRoutine)
    }
}
