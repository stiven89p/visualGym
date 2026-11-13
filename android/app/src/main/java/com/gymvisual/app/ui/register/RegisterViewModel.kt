package com.gymvisual.app.ui.register

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gymvisual.app.data.AuthRepository
import com.gymvisual.app.data.AuthResult
import com.gymvisual.app.data.GymLookup
import com.gymvisual.app.data.remote.GymBranding
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Estado del código del gimnasio mientras el socio lo escribe. */
sealed interface CodeStatus {
    data object Empty : CodeStatus
    data object Checking : CodeStatus
    data class Valid(val gym: GymBranding) : CodeStatus
    data object Invalid : CodeStatus
    data object Offline : CodeStatus
}

data class RegisterUiState(
    val code: String = "",
    val codeStatus: CodeStatus = CodeStatus.Empty,
    val name: String = "",
    val email: String = "",
    val password: String = "",
    val loading: Boolean = false,
    val error: String? = null,
)

@HiltViewModel
class RegisterViewModel @Inject constructor(private val auth: AuthRepository) : ViewModel() {

    private val _state = MutableStateFlow(RegisterUiState())
    val state: StateFlow<RegisterUiState> = _state.asStateFlow()

    private var lookup: Job? = null

    fun onCodeChange(value: String) {
        val code = value.uppercase().filter { it.isLetterOrDigit() }.take(MAX_CODE)
        lookup?.cancel()
        if (code.length < MIN_CODE) {
            _state.update { it.copy(code = code, codeStatus = CodeStatus.Empty, error = null) }
            return
        }
        _state.update { it.copy(code = code, codeStatus = CodeStatus.Checking, error = null) }
        // Se espera a que deje de escribir antes de preguntar al servidor.
        lookup = viewModelScope.launch {
            delay(400)
            val status = when (val result = auth.findGym(code)) {
                is GymLookup.Found -> CodeStatus.Valid(result.gym)
                GymLookup.NotFound -> CodeStatus.Invalid
                GymLookup.Offline -> CodeStatus.Offline
            }
            _state.update { if (it.code == code) it.copy(codeStatus = status) else it }
        }
    }

    fun onNameChange(value: String) = _state.update { it.copy(name = value, error = null) }
    fun onEmailChange(value: String) = _state.update { it.copy(email = value, error = null) }
    fun onPasswordChange(value: String) = _state.update { it.copy(password = value, error = null) }

    fun submit() {
        val current = _state.value
        if (current.loading) return
        val problem = when {
            current.code.length < MIN_CODE -> "Escribe el código que te dio tu gimnasio."
            current.codeStatus == CodeStatus.Invalid -> "Ese código no es de ningún gimnasio."
            current.name.isBlank() -> "Escribe tu nombre."
            current.email.isBlank() -> "Escribe tu correo."
            current.password.length < MIN_PASSWORD ->
                "La contraseña debe tener al menos $MIN_PASSWORD caracteres."
            else -> null
        }
        if (problem != null) {
            _state.update { it.copy(error = problem) }
            return
        }
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            val result =
                auth.register(current.code, current.name, current.email, current.password)
            _state.update {
                it.copy(loading = false, error = (result as? AuthResult.Error)?.message)
            }
        }
    }

    companion object {
        const val MIN_CODE = 4
        const val MAX_CODE = 12
        const val MIN_PASSWORD = 8
    }
}
