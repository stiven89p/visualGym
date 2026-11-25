package com.gymvisual.app.ui.login

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gymvisual.app.data.remote.GymBranding
import com.gymvisual.app.ui.components.AccentRings
import com.gymvisual.app.ui.components.FormError
import com.gymvisual.app.ui.components.GvTextField
import com.gymvisual.app.ui.components.GymLogo
import com.gymvisual.app.ui.components.PasswordField
import com.gymvisual.app.ui.components.SubmitButton

/** [gym] es el último gimnasio usado en este teléfono, si lo hay. */
@Composable
fun LoginScreen(
    gym: GymBranding?,
    onCreateAccount: () -> Unit,
    viewModel: LoginViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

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
            Text(gym?.nombre ?: "GYMVISUAL", Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineLarge)
            Spacer(Modifier.height(10.dp))
            Text(
                "Entra con tu cuenta para ver tu rutina.",
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(40.dp))

            Column(verticalArrangement = Arrangement.spacedBy(18.dp)) {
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
                    enabled = !state.loading,
                )
                state.error?.let { FormError(it) }
                SubmitButton("Entrar", loading = state.loading, onClick = viewModel::submit)
                TextButton(
                    onClick = onCreateAccount,
                    modifier = Modifier.align(Alignment.CenterHorizontally).heightIn(min = 48.dp),
                ) {
                    Text("Tengo un código de mi gimnasio", color = MaterialTheme.colorScheme.onBackground)
                }
            }

            Spacer(Modifier.weight(1f).heightIn(min = 24.dp))
            Text(
                "Con tecnología de GYMVISUAL",
                modifier = Modifier.fillMaxWidth(),
                textAlign = TextAlign.Center,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
