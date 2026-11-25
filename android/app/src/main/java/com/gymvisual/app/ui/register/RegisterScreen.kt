package com.gymvisual.app.ui.register

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gymvisual.app.ui.components.AccentRings
import com.gymvisual.app.ui.components.FormError
import com.gymvisual.app.ui.components.GvTextField
import com.gymvisual.app.ui.components.GymLogo
import com.gymvisual.app.ui.components.PasswordField
import com.gymvisual.app.ui.components.SubmitButton
import com.gymvisual.app.ui.theme.GymVisualTheme
import com.gymvisual.app.ui.theme.accentColorOf

@Composable
fun RegisterScreen(onBackToLogin: () -> Unit, viewModel: RegisterViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val gym = (state.codeStatus as? CodeStatus.Valid)?.gym

    // En cuanto el código es válido, la pantalla toma el color del gimnasio.
    GymVisualTheme(accent = accentColorOf(gym)) {
        Box(Modifier.fillMaxSize()) {
            AccentRings(Modifier.fillMaxSize())
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .safeDrawingPadding()
                    .imePadding()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 24.dp, vertical = 28.dp),
            ) {
                Spacer(Modifier.height(36.dp))
                GymLogo(gym)
                Spacer(Modifier.height(24.dp))
                Text(gym?.nombre ?: "Crea tu cuenta", Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineLarge)
                Spacer(Modifier.height(10.dp))
                Text(
                    if (gym != null) {
                        "Te vas a inscribir en este gimnasio."
                    } else {
                        "Escribe el código que te dio tu gimnasio para inscribirte."
                    },
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(32.dp))

                Column(verticalArrangement = Arrangement.spacedBy(18.dp)) {
                    GvTextField(
                        label = "Código del gimnasio",
                        value = state.code,
                        onValueChange = viewModel::onCodeChange,
                        placeholder = "Ej. DEMO01",
                        enabled = !state.loading,
                        isError = state.codeStatus == CodeStatus.Invalid,
                        supportingText = when (state.codeStatus) {
                            CodeStatus.Checking -> "Buscando el gimnasio…"
                            CodeStatus.Invalid -> "Ese código no es de ningún gimnasio."
                            CodeStatus.Offline -> "No se pudo comprobar el código. Revisa tu conexión."
                            else -> null
                        },
                        keyboardOptions = KeyboardOptions(
                            capitalization = KeyboardCapitalization.Characters,
                            autoCorrectEnabled = false,
                            imeAction = ImeAction.Next,
                        ),
                    )
                    GvTextField(
                        label = "Nombre",
                        value = state.name,
                        onValueChange = viewModel::onNameChange,
                        enabled = !state.loading,
                        keyboardOptions = KeyboardOptions(
                            capitalization = KeyboardCapitalization.Words,
                            imeAction = ImeAction.Next,
                        ),
                    )
                    GvTextField(
                        label = "Correo",
                        value = state.email,
                        onValueChange = viewModel::onEmailChange,
                        placeholder = "tucorreo@ejemplo.com",
                        enabled = !state.loading,
                        keyboardOptions = KeyboardOptions(
                            keyboardType = KeyboardType.Email,
                            imeAction = ImeAction.Next,
                        ),
                    )
                    PasswordField(
                        label = "Contraseña",
                        value = state.password,
                        onValueChange = viewModel::onPasswordChange,
                        supportingText = "Mínimo ${RegisterViewModel.MIN_PASSWORD} caracteres.",
                        enabled = !state.loading,
                    )
                    state.error?.let { FormError(it) }
                    SubmitButton("Crear cuenta", loading = state.loading, onClick = viewModel::submit)
                    TextButton(
                        onClick = onBackToLogin,
                        modifier = Modifier.align(Alignment.CenterHorizontally).heightIn(min = 48.dp),
                    ) {
                        Text("Ya tengo cuenta", color = MaterialTheme.colorScheme.onBackground)
                    }
                }
            }
        }
    }
}
