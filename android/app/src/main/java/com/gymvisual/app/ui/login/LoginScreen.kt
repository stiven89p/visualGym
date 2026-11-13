package com.gymvisual.app.ui.login

import androidx.compose.runtime.Composable
import com.gymvisual.app.ui.PlaceholderScreen
import com.gymvisual.app.ui.PrimaryButton

@Composable
fun LoginScreen(onLoggedIn: () -> Unit) {
    PlaceholderScreen(
        title = "GYMVISUAL",
        description = "Inicio de sesión. El formulario real (correo y contraseña) llega en la fase 1.",
    ) {
        PrimaryButton("Entrar", onLoggedIn)
    }
}
